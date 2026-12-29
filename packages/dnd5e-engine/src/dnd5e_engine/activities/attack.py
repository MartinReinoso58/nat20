"""``attack`` kind handler for the Activity resolver.

A Foundry ``AttackActivity`` (``attack-data.mjs``) rolls a d20 attack vs the
target's AC; on a hit it rolls the weapon's base damage (when
``damage.include_base``) plus the activity's own ``damage.parts``, doubling the
dice and adding ``damage.critical.bonus`` on a crit. Canonical SRD 5.2 examples:
Fire Bolt (a ranged spell attack, single ``1d10`` fire activity part, no base
weapon), the Longsword (base ``1d8`` slashing, no activity parts), and the Mace
of Smiting (+1 weapon, base ``1d6`` bludgeoning, ``damage.critical.bonus == "7"``).

* The natural-d20 roll goes through the single SRD 5.2 D20 Test primitive
  ``activities/d20.py::roll_d20_test``, honoring ``ctx.variables["force_d20"]``
  (the test seam, first target only) as ``forced_natural``. Advantage /
  disadvantage is LIVE (F2b): the mode is resolved from two typed source
  families — the attacker's own ``flags.advantage.attack`` /
  ``flags.disadvantage.attack`` effect changes (``attacker_advantage_flags`` →
  source ``"flag"``) and the condition-derived half
  (``rules/conditions.py::conditions_grant_advantage_on_attack``, called once
  per side over ``ctx.attacker_conditions`` / ``ctx.target_conditions[target]``
  so the emitted source names the side that produced it — ``"condition:attacker"``
  / ``"condition:target"``; both sides can produce either direction). Any advantage plus any
  disadvantage cancel to ``normal`` (SRD §Advantage and Disadvantage). A mode is
  only ever active when a source exists, so a combat with no advantage
  producer still consumes exactly ONE d20 draw per target and its seeded stream
  is unchanged. The same flags additionally GATE the SRD §Sneak Attack trigger
  below. Prone (distance-aware via ``ctx.target_distance_ft``) and Grappled (via
  ``ctx.attacker_grappler_id``) are live since C12; unseen / long-range sources
  are C15/C16b.
* Hit / crit / miss: natural
  20 → auto crit+hit, natural 1 → auto miss, else ``total >= AC`` (SRD §Rolling
  1 or 20 / §Making an Attack). The crit threshold is ``attack.critical.threshold
  or 20``.
* Crit dice doubling + the modifier-once rule run through
  ``dice.roll_damage_part(crit=...)`` (SRD §Critical Hits). The activity-level
  ``damage.critical.bonus`` is a flat formula added ONCE on a crit, assigned to
  the first resolved damage type, as in ``activities/damage.py``.

Attack-bonus model (Foundry-structural / SRD-2024 ground truth):

* ``attack.flat`` True → the parsed ``attack.bonus`` formula ALONE — no ability
  mod, no proficiency, no weapon bonus (Foundry's flat-attack escape hatch).
* Otherwise → governing ability mod + proficiency (when ``ctx.is_proficient_attack``)
  + parsed ``attack.bonus`` formula + the weapon's ``magical_bonus`` (a +N weapon
  adds N to the attack roll). The governing ability is ``attack.ability`` when set;
  else the weapon's SRD default (melee non-finesse → STR, ranged → DEX, finesse →
  the better of STR/DEX) when a weapon is supplied; else the caster's spellcasting
  ability for a spell attack (Foundry stores ``""`` and resolves the default at
  runtime — see ``_governing_ability`` / ``_weapon_default_ability``).

Base weapon damage (``damage.include_base`` with a weapon supplied): each
``Weapon.damage_parts`` entry is rolled (crit-doubled on a crit) keyed by its
``damage_type``; the governing ability mod AND the weapon's ``magical_bonus`` are
added to the FIRST weapon damage part (Foundry folds ``@mod`` into the first
weapon damage term, and a +N weapon adds N to damage as well as to-hit — SRD
§Magic Weapons). The weapon ``DamagePart.dice`` is a bare ``"1d8"`` with no mod
baked in, so the mod is added here, not double-counted.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dnd5e_srd_data.schema.item import WeaponProperty
from dnd5e_srd_data.schema.monster import MonsterTraitMechanic

from dnd5e_engine.activities.apply import apply_damage
from dnd5e_engine.activities.context import add_spell_damage_bonus, spend_favored_by_the_gods
from dnd5e_engine.activities.d20 import AdvantageSources, roll_d20_test
from dnd5e_engine.activities.dice import roll_damage_part, roll_expr, roll_typed_expr
from dnd5e_engine.activities.effects import apply_activity_effects
from dnd5e_engine.activities.formula import resolve_damage_block, resolve_roll_data
from dnd5e_engine.activities.mastery import apply_mastery_on_hit, apply_mastery_on_miss
from dnd5e_engine.activities.save_primitive import spend_lucky
from dnd5e_engine.events import AdvantageMode, AdvantageSource, AttackRolled
from dnd5e_engine.lib_loader import is_2014
from dnd5e_engine.rules.conditions import (
    active_condition_names,
    conditions_auto_crit_within_5ft,
    conditions_grant_advantage_on_attack,
)
from dnd5e_engine.rules.defenses import weapon_material
from dnd5e_engine.rules.sheet_2014 import finesse_for
from dnd5e_engine.spatial import cover_bonus

if TYPE_CHECKING:
    from dnd5e_srd_data.schema.common import AttackActivity, DamagePart, DamagePartBlock
    from dnd5e_srd_data.schema.item import Weapon

    from dnd5e_engine.types.combat import Combatant

    from .context import ActivityResolutionContext

_LOGGER = logging.getLogger(__name__)

# In-crit signal key consumed by the shared dice helper's crit path — the same
# convention ``activities/damage.py`` reads. Scoped to a single target+call here.
_IN_CRIT = "in_crit"

# SRD 5.2 Archery: "You gain a +2 bonus to attack rolls you make with Ranged weapons."
_ARCHERY_BONUS: Final = 2

# SRD 5.2 feat slugs the attack resolver applies (``Combatant.feats``).
_GRAPPLER: Final = "grappler"
_SAVAGE_ATTACKER: Final = "savage-attacker"
# Dotes 2014 (PHB) que el resolutor aplica.
_SHARPSHOOTER: Final = "sharpshooter"
_CROSSBOW_EXPERT: Final = "crossbow-expert"
_SPELL_SNIPER: Final = "spell-sniper"
_BRACERS_OF_ARCHERY: Final = "bracers-of-archery"
_BRACERS_OF_ARCHERY_DAMAGE: Final = 2
_THROWN_WEAPON_FIGHTING_BONUS: Final = 2
# SRD 5.2 Unarmed Strike: "Instead of using a weapon to make a melee attack,
# you can use a punch, kick, head-butt, or similar forceful blow" — the corpus
# files it as a Simple Melee weapon, but it is not a weapon.
_UNARMED_STRIKE: Final = "unarmed-strike"


def _fighting_style_attack_bonus(ctx: ActivityResolutionContext, weapon: Weapon | None) -> int:
    """Archery's +2 on a Ranged weapon's attack roll. It stacks on a host-pinned
    to-hit bonus, like the engine's other situational bonuses (Bless, a magic
    weapon's sidecar): the pin is the character's base bonus, not a total."""
    bonus = 0
    if "archery" in ctx.caster.fighting_styles and _is_ranged_weapon(weapon):
        bonus += _ARCHERY_BONUS
    if _power_attack_applies(ctx, weapon):
        bonus -= _POWER_ATTACK_PENALTY
    return bonus


_POWER_ATTACK_PENALTY: Final = 5
_POWER_ATTACK_DAMAGE: Final = 10


_DAMAGE_TYPES: Final = frozenset(
    {
        "acid",
        "bludgeoning",
        "cold",
        "fire",
        "force",
        "lightning",
        "necrotic",
        "piercing",
        "poison",
        "psychic",
        "radiant",
        "slashing",
        "thunder",
    }
)


# Marca de un efecto 2014 que da ventaja solo en el próximo ataque cuerpo a
# cuerpo (Paso de sombra); el combate lo gasta después de la tirada.
NEXT_MELEE_ADVANTAGE_2014: Final = "next_melee_advantage_2014"

# Marca de un bono de daño que exige atacar con Fuerza (``2[strength]``).
STRENGTH_ONLY: Final = "strength"


def _fold_bonus(
    by_type: dict[str, int],
    first_type: str,
    expr: str,
    ctx: ActivityResolutionContext,
    *,
    governing_ability: str | None = None,
) -> None:
    """Suma un bono de daño pasivo al golpe. Un término con tipo
    (``1d4[radiant]`` de Favor divino) va con su tipo; el resto, al primer
    tipo del arma. PHB 2014: un crítico duplica también estos dados, y el
    término marcado ``STRENGTH_ONLY`` (Furia) solo vale atacando con Fuerza."""
    crit = is_2014() and bool(ctx.variables.get(_IN_CRIT))
    for label, amount in roll_typed_expr(expr, ctx.rng, crit=crit):
        if label == STRENGTH_ONLY and governing_ability != "str":
            continue
        by_type[label if label in _DAMAGE_TYPES else first_type] += amount


def _style_and_feat_damage_bonus(
    ctx: ActivityResolutionContext, weapon: Weapon | None, distance_ft: int | None = None
) -> int:
    """Daño plano de estilos y dotes 2014: Combate con un arma (Dueling, +2 con
    un arma cuerpo a cuerpo a una mano, sin agarre a dos manos) y el +10 de
    Maestro de armas grandes / Tirador de primera."""
    bonus = 0
    if (
        weapon is not None
        and "dueling" in ctx.caster.fighting_styles
        and _is_melee_weapon(weapon)
        and WeaponProperty.TWO_HANDED not in weapon.properties
        and not ctx.use_versatile_damage
    ):
        bonus += _DUELING_BONUS
    if _power_attack_applies(ctx, weapon):
        bonus += _POWER_ATTACK_DAMAGE
    if (
        weapon is not None
        and "thrown-weapon-fighting" in ctx.caster.fighting_styles
        and WeaponProperty.THROWN in weapon.properties
        and _attack_is_effectively_ranged(weapon, distance_ft)
    ):
        bonus += _THROWN_WEAPON_FIGHTING_BONUS  # Tasha: +2 al lanzarla
    if (
        weapon is not None
        and is_2014()
        and _BRACERS_OF_ARCHERY in ctx.caster.attuned_items
        and weapon.slug.split("-")[0] in ("longbow", "shortbow")
    ):
        bonus += _BRACERS_OF_ARCHERY_DAMAGE  # DMG 2014: +2 al daño con arcos
    return bonus


def _power_attack_applies(ctx: ActivityResolutionContext, weapon: Weapon | None) -> bool:
    """PHB 2014: Maestro de armas grandes (arma cuerpo a cuerpo pesada) y
    Tirador de primera (arma a distancia) permiten -5 al ataque para +10 al
    daño, si la intención lo pide (``power_attack``)."""
    if not ctx.power_attack or weapon is None:
        return False
    feats = ctx.caster.feats
    if "great-weapon-master" in feats and _is_melee_weapon(weapon):
        return WeaponProperty.HEAVY in weapon.properties
    return "sharpshooter" in feats and _is_ranged_weapon(weapon)


def resolve_attack(
    activity: AttackActivity,
    ctx: ActivityResolutionContext,
    *,
    weapon: Weapon | None = None,
) -> None:
    """Roll an attack vs each target and apply on-hit damage.

    For each target: compute the attack bonus once (it does not vary per target),
    roll the natural d20, derive hit/crit, emit ``AttackRolled``, and on a hit roll
    + apply the base weapon damage and the activity damage parts (crit-doubled, with
    the activity crit bonus on a crit), then fire the activity's effect riders
    (``EffectApplied`` then ``ConditionApplied``). Foundry applies attack riders on
    a HIT only — a miss applies no rider.
    """
    governing_ability = _governing_ability(activity, ctx, weapon)
    # SRD 5.2 Exhaustion — an attack roll is a D20 Test, so the flat
    # ``-2 x level`` penalty rides on the attack bonus (no extra draw).
    attack_bonus = (
        _attack_bonus(activity, ctx, weapon, governing_ability)
        + ctx.d20_test_penalty.get(ctx.caster.entity_id, 0)
        + _fighting_style_attack_bonus(ctx, weapon)
        + ctx.weapon_enchantment_to_hit
    )
    cast_level = ctx.slot_level or ctx.base_spell_level or 0
    # SRD §Bless / §Bane apply a signed d4 to the affected creature's OWN attack
    # rolls (keyed on the attacker). Rolled once per attack so each swing draws a
    # fresh d4 in the seeded stream — mirrors save_primitive's passive_save_bonus.
    attack_bonus_expr = ctx.passive_attack_bonus.get(ctx.caster.entity_id)
    # SRD §Making an Attack / §Magic Items — a magic weapon's bonus applies to
    # BOTH the attack roll and the damage roll made with it (the to-hit
    # analogue of ``passive_weapon_damage_bonus``, gated on a weapon being
    # present so it never leaks into a spell attack). Folded into the SAME
    # signed-dice-expr sum as the Bless/Bane bonus above so both draws land in
    # one roll_expr call, keeping the seeded stream shape unchanged when
    # neither sidecar is populated (the default/empty case).
    category_bonus_expr = (
        ctx.passive_weapon_attack_bonus.get(ctx.caster.entity_id)
        if weapon is not None
        else ctx.passive_spell_attack_bonus.get(ctx.caster.entity_id)
    )
    if category_bonus_expr:
        attack_bonus_expr = (
            f"{attack_bonus_expr} + {category_bonus_expr}"
            if attack_bonus_expr
            else category_bonus_expr
        )

    # SRD §Advantage and Disadvantage — the attacker's own
    # ``flags.advantage.attack`` / ``flags.disadvantage.attack`` override
    # changes (both present cancel to normal). These both feed the d20 mode below (F2b) and gate the
    # SRD §Sneak Attack trigger.
    attacker_has_advantage, attacker_has_disadvantage = attacker_advantage_flags(ctx)
    next_melee_advantage = any(
        eff.flags.get(NEXT_MELEE_ADVANTAGE_2014) and eff.target_id == ctx.caster.entity_id
        for eff in ctx.active_effects
    )
    # SRD 5.2 Heavy — ability-score-invariant per attack (see docstring);
    # computed once, outside the per-target loop, like the flag half above.
    heavy_disadvantage = _weapon_heavy_disadvantage(weapon, ctx.caster) or (
        # PHB 2014: armadura sin competencia, en ataques con Fuerza o Destreza.
        is_2014() and ctx.caster.untrained_armor and governing_ability in ("str", "dex")
    )

    # SRD 5.2 §Weapon Mastery — Cleave: "You can make this
    # extra attack only once per turn." ``ctx.cleave_available`` already
    # carries the per-turn cap from the orchestrator; this local flag caps
    # the chain to once per RESOLUTION as well (a multi-target attack
    # activity must not chain off every hit).
    cleave_fired = False

    for index, target in enumerate(ctx.targets):
        distance_ft = ctx.target_distance_ft.get(target.entity_id)
        sources, target_vex_advantage = _attack_roll_sources(
            ctx,
            target,
            weapon,
            distance_ft=distance_ft,
            target_conditions=ctx.target_conditions.get(target.entity_id, []),
            attacker_has_advantage=attacker_has_advantage
            or (next_melee_advantage and is_melee_attack(activity, weapon, distance_ft)),
            attacker_has_disadvantage=attacker_has_disadvantage,
            heavy_disadvantage=heavy_disadvantage,
            ranged_without_weapon=weapon is None and activity.attack.type.value == "ranged",
        )
        roll = roll_d20_test(ctx.rng, attack_bonus, sources, forced_natural=_forced_d20(ctx, index))
        mode: AdvantageMode = roll.mode
        natural, total = roll.kept, roll.total
        if attack_bonus_expr:
            total += roll_expr(attack_bonus_expr, ctx.rng)
        # SRD 5.2 §Cover — half (+2) / three-quarters (+5) cover raises the
        # target's EFFECTIVE AC for this attack only; total cover is filtered
        # upstream (the target is never reachable as a resolver target at all).
        # SRD Shield — "+5 bonus to AC, including against the triggering
        # attack" a pre-armed reaction can land an AC-bonus active
        # effect on the target between the trigger and this comparison; the
        # natural roll itself is never touched, only this comparison.
        effective_ac = (
            target.ac
            + cover_bonus(_cover_for(ctx, weapon, target.entity_id, distance_ft))
            + ctx.passive_ac_bonus.get(target.entity_id, 0)
        )
        auto_crit = (
            distance_ft is not None
            and distance_ft <= 5
            and conditions_auto_crit_within_5ft(ctx.target_conditions.get(target.entity_id, []))
        ) or target.entity_id in ctx.auto_crit_targets
        is_crit, is_hit = _resolve_hit_outcome(
            natural,
            total,
            effective_ac,
            activity,
            auto_crit_on_hit=auto_crit,
            crit_threshold=_weapon_crit_threshold(ctx, weapon),
        )

        # SRD 5.2 Bardic Inspiration: "Once within the next hour when the
        # creature fails a D20 Test, the creature can roll the Bardic
        # Inspiration die and add the number rolled to the d20, potentially
        # turning the failure into a success." Drawn after the d20 and the
        # Bless-style dice, only on a miss the die could turn — a natural 1
        # "misses regardless of any modifiers or the target's AC" — and once
        # ("A Bardic Inspiration die is expended when it's rolled").
        if ctx.granted_die and not is_hit and natural != 1 and not ctx.granted_die_rolls:
            inspiration = roll_expr(ctx.granted_die, ctx.rng)
            ctx.granted_die_rolls.append(inspiration)
            total += inspiration
            is_crit, is_hit = _resolve_hit_outcome(
                natural,
                total,
                effective_ac,
                activity,
                auto_crit_on_hit=auto_crit,
                crit_threshold=_weapon_crit_threshold(ctx, weapon),
            )
        if not is_hit and (lucky := _lucky_reroll(ctx, natural, total)) is not None:
            natural, total = lucky
            is_crit, is_hit = _resolve_hit_outcome(
                natural,
                total,
                effective_ac,
                activity,
                auto_crit_on_hit=auto_crit,
                crit_threshold=_weapon_crit_threshold(ctx, weapon),
            )
        if not is_hit and natural != 1 and spend_favored_by_the_gods(ctx, ctx.caster):
            total += roll_expr("2d4", ctx.rng)
            is_crit, is_hit = _resolve_hit_outcome(
                natural,
                total,
                effective_ac,
                activity,
                auto_crit_on_hit=auto_crit,
                crit_threshold=_weapon_crit_threshold(ctx, weapon),
            )
        if not is_hit and natural != 1 and _maneuver_free(ctx, weapon, "precision"):
            # PHB 2014 Ataque preciso: suma el dado de superioridad al ataque.
            assert ctx.maneuver is not None
            total += roll_expr(ctx.maneuver[1], ctx.rng)
            ctx.maneuver_used.append(target.entity_id)
            is_crit, is_hit = _resolve_hit_outcome(
                natural,
                total,
                effective_ac,
                activity,
                auto_crit_on_hit=auto_crit,
                crit_threshold=_weapon_crit_threshold(ctx, weapon),
            )

        ctx.event_emitter(
            AttackRolled(
                attacker_id=ctx.caster.entity_id,
                target_id=target.entity_id,
                roll_total=total,
                advantage=mode,
                is_crit=is_crit,
                is_hit=is_hit,
                is_opportunity_attack=ctx.is_opportunity_attack,
                natural=roll.kept,
                modifier=attack_bonus,
                sources=list(roll.sources),
                advantage_sources=list(sources.advantage),
                disadvantage_sources=list(sources.disadvantage),
            )
        )

        ctx.variables["natural_d20"] = natural
        if is_hit:
            # Vex synergy: a vex-advantaged swing feeds the SAME
            # boolean ``sneak_attack_triggers`` reads as
            # ``attacker_has_advantage`` (the flag-based override), so a
            # vex-advantaged Rogue attack can Sneak Attack even without the
            # flag itself set.
            damage_dealt = _apply_on_hit_damage(
                activity,
                ctx,
                target,
                weapon,
                governing_ability,
                is_crit=is_crit,
                # PHB 2014 Ataque furtivo: cuenta la ventaja o desventaja con la
                # que de verdad se tiró (estados, visión, distancia...).
                attacker_has_advantage=(
                    mode == "advantage"
                    if is_2014()
                    else attacker_has_advantage or target_vex_advantage
                ),
                attacker_has_disadvantage=(
                    mode == "disadvantage" if is_2014() else attacker_has_disadvantage
                ),
            )
            apply_mastery_on_hit(weapon, ctx, target, governing_ability, damage_dealt=damage_dealt)
            apply_activity_effects(
                activity, ctx, target, save_succeeded=None, cast_level=cast_level
            )
            # SRD 5.2 §Weapon Mastery — Cleave: "If you hit a
            # creature with a melee attack roll using this weapon, you can
            # make a melee attack roll with the weapon against a second
            # creature ...". Gate + candidate are orchestrator-precomputed
            # (``ctx.cleave_available`` / ``ctx.cleave_candidate``); the
            # chain draws dice ONLY when it actually fires.
            if (
                ctx.cleave_available
                and ctx.cleave_candidate is not None
                and weapon is not None
                and not cleave_fired
            ):
                cleave_fired = True
                _resolve_cleave_chain(
                    activity,
                    ctx,
                    weapon,
                    ctx.cleave_candidate,
                    governing_ability,
                    attack_bonus,
                    attack_bonus_expr,
                    attacker_has_advantage=attacker_has_advantage,
                    attacker_has_disadvantage=attacker_has_disadvantage,
                    heavy_disadvantage=heavy_disadvantage,
                )
        else:
            apply_mastery_on_miss(
                weapon,
                ctx,
                target,
                governing_ability,
                knock_out=_pulls_blow(activity, ctx, weapon, target),
            )
            _smite_on_miss(ctx, weapon, target)


def _resolve_cleave_chain(
    activity: AttackActivity,
    ctx: ActivityResolutionContext,
    weapon: Weapon,
    candidate: Combatant,
    governing_ability: str | None,
    attack_bonus: int,
    attack_bonus_expr: str | None,
    *,
    attacker_has_advantage: bool,
    attacker_has_disadvantage: bool,
    heavy_disadvantage: bool,
) -> None:
    """SRD 5.2 §Weapon Mastery — Cleave: roll the ONE chained melee attack
    against ``candidate`` (the orchestrator's deterministic pick) and, on a hit, apply
    "the weapon's damage, but don't add your ability modifier to that damage
    unless that modifier is negative".

    * To-hit is the FULL main-swing bonus (ability + proficiency + parsed
      ``attack.bonus`` + magical bonus, plus the same Bless/Bane + magic-
      weapon dice sidecar), with a FRESH d20 through ``ctx.rng`` — never the
      ``force_d20`` test seam (that is scoped to the first main target).
      Advantage geometry goes through ``_attack_roll_sources`` exactly like
      a main swing with the candidate's FULL per-target geometry: the
      orchestrator builds every per-target sidecar (visibility, cover,
      distance, range tier, Dodge, Help, Vex, conditions) over the primary
      targets PLUS the candidate, while ``ctx.targets`` stays
      the primary list. A Help or Vex grant held against the candidate is
      therefore honored on — and consumed by — the chained roll ("the next
      attack roll against that creature"). The ``active_condition_names``
      fallback only covers a hand-built context that omitted the candidate.
    * Damage reuses ``_apply_on_hit_damage`` under a LOCAL
      ``dataclasses.replace`` of the context with
      ``suppress_positive_ability_damage_mod=True`` (the Light-property
      mechanic, same wording) — the shared ``ctx`` is never flipped. The
      shallow copy shares ``rng`` / ``variables`` / ``mastery_procs`` /
      ``event_emitter``, so the seeded stream and the writeback channel are
      the same objects. Attribution is ``source_id="mastery:cleave"``.
    * NO re-proc: this chain never calls ``apply_mastery_on_hit`` /
      ``apply_mastery_on_miss`` or ``apply_activity_effects`` — a chained
      hit cannot cleave again (or vex/sap/slow/push/topple), by construction.
    * The ``("cleave", candidate_id)`` marker is appended to
      ``ctx.mastery_procs`` whenever the chain ROLLS (hit or miss — "you can
      make this extra attack only once per turn" caps the attack, not the
      hit); the orchestrator folds it into ``cleave_spent_this_turn``.
    """
    cid = candidate.entity_id
    distance_ft = ctx.target_distance_ft.get(cid)
    candidate_conditions = ctx.target_conditions.get(cid) or active_condition_names(
        candidate.conditions
    )
    sources, _vex = _attack_roll_sources(
        ctx,
        candidate,
        weapon,
        distance_ft=distance_ft,
        target_conditions=candidate_conditions,
        attacker_has_advantage=attacker_has_advantage,
        attacker_has_disadvantage=attacker_has_disadvantage,
        heavy_disadvantage=heavy_disadvantage,
    )
    roll = roll_d20_test(ctx.rng, attack_bonus, sources, forced_natural=None)
    total = roll.total
    if attack_bonus_expr:
        total += roll_expr(attack_bonus_expr, ctx.rng)
    effective_ac = (
        candidate.ac
        + cover_bonus(_cover_for(ctx, weapon, cid, distance_ft))
        + ctx.passive_ac_bonus.get(cid, 0)
    )
    auto_crit = (
        distance_ft is not None
        and distance_ft <= 5
        and conditions_auto_crit_within_5ft(candidate_conditions)
    )
    is_crit, is_hit = _resolve_hit_outcome(
        roll.kept,
        total,
        effective_ac,
        activity,
        auto_crit_on_hit=auto_crit,
        crit_threshold=_weapon_crit_threshold(ctx, weapon),
    )
    ctx.event_emitter(
        AttackRolled(
            attacker_id=ctx.caster.entity_id,
            target_id=cid,
            roll_total=total,
            advantage=roll.mode,
            is_crit=is_crit,
            is_hit=is_hit,
            is_opportunity_attack=ctx.is_opportunity_attack,
            natural=roll.kept,
            modifier=attack_bonus,
            sources=list(roll.sources),
            advantage_sources=list(sources.advantage),
            disadvantage_sources=list(sources.disadvantage),
        )
    )
    ctx.mastery_procs.append(("cleave", cid))
    if not is_hit:
        return
    chain_ctx = replace(ctx, suppress_positive_ability_damage_mod=True)
    _apply_on_hit_damage(
        activity,
        chain_ctx,
        candidate,
        weapon,
        governing_ability,
        is_crit=is_crit,
        source_id_override="mastery:cleave",
    )


def _attack_roll_sources(
    ctx: ActivityResolutionContext,
    target: Combatant,
    weapon: Weapon | None,
    *,
    distance_ft: int | None,
    target_conditions: list[str],
    attacker_has_advantage: bool,
    attacker_has_disadvantage: bool,
    heavy_disadvantage: bool,
    ranged_without_weapon: bool = False,
) -> tuple[AdvantageSources, bool]:
    """Collect every advantage / disadvantage source for ONE attack roll by
    ``ctx.caster`` against ``target`` — the per-target half of
    ``resolve_attack`` (source ORDER is load-bearing: it is the order
    ``AttackRolled.sources`` reports). Returns the typed sources plus the
    target-keyed Vex flag (which ``resolve_attack`` ALSO feeds into the
    Sneak Attack trigger). Split out so the Cleave chain rolls
    its second attack through the exact same source geometry — for the
    chain's candidate the per-target maps (cover / help / vex / dodge /
    range) simply hold no entry, and its conditions are read off the
    ``Combatant`` directly by the caller.
    """
    # Condition-derived half. The helper is called once PER SIDE (the other
    # side's list empty) purely so the emitted source can name which side
    # produced it: neither direction is one-way any more — an Invisible
    # attacker grants itself advantage while an Invisible TARGET imposes
    # disadvantage, and a Restrained attacker takes disadvantage while a
    # Restrained TARGET grants advantage. Every row in the helper reads
    # exactly one of its two arguments, so the split is exact.
    attacker_cond_adv, attacker_cond_dis = conditions_grant_advantage_on_attack(
        ctx.attacker_conditions,
        [],
        grappler_id=ctx.attacker_grappler_id,
        target_id=target.entity_id,
        # C16b — SRD 5.2 Invisible "can somehow see you" carve-out: does THIS
        # target's own Blindsight/Truesight pierce the attacker's Invisible
        # condition (``_invisibility_pierced_maps`` via the orchestrator)?
        attacker_invisibility_pierced=ctx.attacker_invisibility_pierced_by.get(
            target.entity_id, False
        ),
        # C16b — SRD 5.2 Frightened line-of-sight gate: does the attacker's
        # own fear source stay in sight (``_fear_source_in_sight`` via the
        # orchestrator)? Not per-target — a property of the attacker's own
        # perception.
        fear_source_in_sight=ctx.attacker_fear_source_in_sight,
    )
    target_cond_adv, target_cond_dis = conditions_grant_advantage_on_attack(
        [],
        target_conditions,
        distance_ft=distance_ft,
        # C16b — the reverse: does the ATTACKER's own Blindsight/Truesight
        # pierce THIS target's Invisible condition?
        target_invisibility_pierced=ctx.target_invisibility_pierced.get(target.entity_id, False),
    )
    adv_sources: list[AdvantageSource] = []
    dis_sources: list[AdvantageSource] = []
    if attacker_has_advantage:
        adv_sources.append("flag")
    if attacker_cond_adv:
        adv_sources.append("condition:attacker")
    if target_cond_adv:
        adv_sources.append("condition:target")
    if attacker_has_disadvantage:
        dis_sources.append("flag")
    if attacker_cond_dis:
        dis_sources.append("condition:attacker")
    if target_cond_dis:
        dis_sources.append("condition:target")
    # C16b — SRD 5.2 "Unseen Attackers and Targets": "When you make an
    # attack roll against a target you can't see, you have Disadvantage";
    # "When a creature can't see you, you have Advantage on attack rolls
    # against it." Both present cancel to normal in ``resolve_mode``.
    if ctx.attacker_unseen_by.get(target.entity_id):
        adv_sources.append("unseen")
    if ctx.target_unseen.get(target.entity_id):
        dis_sources.append("unseen")
    # SRD 5.2 §Actions in Combat — Dodge: "any attack roll made against
    # you has Disadvantage if you can see the attacker". The "can see
    # the attacker" conjunct now lives in ``target_dodging`` itself —
    # the orchestrator ANDs ``_dodge_benefit_active`` (SRD loss clause:
    # Incapacitated / Speed 0) with ``_combatant_can_see(live, target,
    # attacker)`` before this resolver ever sees the flag (C16b).
    if ctx.target_dodging.get(target.entity_id):
        dis_sources.append("dodge")
    if ctx.target_protected.get(target.entity_id):
        dis_sources.append("protection")
    # SRD 5.2 §Range — "Your attack roll has Disadvantage when your
    # target is beyond normal range" (a target beyond a weapon's LONG
    # range is illegal and never reaches this resolver at all — gated
    # upstream, ``_pc_attack_out_of_range``). Pre-resolved per-target by
    # the orchestrator (``_target_beyond_normal_range_map``).
    sharpshooter_2014 = is_2014() and _SHARPSHOOTER in ctx.caster.feats and weapon is not None
    if ctx.target_beyond_normal_range.get(target.entity_id) and not sharpshooter_2014:
        dis_sources.append("range:long")
    # SRD 5.2 "Ranged Attacks in Close Combat": "you have
    # Disadvantage on the roll if you are within 5 feet of an enemy who
    # can see you and doesn't have the Incapacitated condition." The
    # spatial/incapacitated/vision predicate is pre-resolved orchestrator
    # -side (``_hostile_adjacent_to_attacker``) into the per-ATTACKER
    # ``ctx.attacker_ranged_in_melee`` flag; this pure resolver only
    # gates it on the attack itself being effectively ranged (a melee
    # swing, even with a hostile adjacent, is never penalized).
    if (
        ctx.attacker_ranged_in_melee
        and (
            _attack_is_effectively_ranged(weapon, distance_ft)
            # PHB 2014: todo ataque a distancia, también de conjuro o de un
            # monstruo (que no trae arma).
            or (is_2014() and ranged_without_weapon)
        )
        and not (is_2014() and _CROSSBOW_EXPERT in ctx.caster.feats)
    ):
        dis_sources.append("ranged_in_melee")
    # SRD 5.2 Heavy — no dedicated ``AdvantageSource`` exists, so it
    # reuses ``"trait"``. Ability-invariant
    # per attack, computed once above.
    if heavy_disadvantage:
        dis_sources.append("trait")
    # PHB 2014 Lanza de caballería: desventaja contra un objetivo a 5 pies.
    if (
        is_2014()
        and weapon is not None
        and "lance" in weapon.slug.split("-")
        and distance_ft is not None
        and distance_ft <= 5
    ):
        dis_sources.append("trait")
    # SRD 5.2 §Actions in Combat — Help, Assist an Attack Roll: "giving
    # Advantage to the next attack roll by one of your allies against
    # that enemy". ``target_help_advantage`` is already gated to an
    # ally-of-this-attacker grant (orchestrator-side); the one-use pop
    # happens after resolution regardless of hit/miss/cancellation — see
    # ``target_help_advantage`` docstring.
    if ctx.target_help_advantage.get(target.entity_id):
        adv_sources.append("help")
    # SRD 5.2 §Weapon Mastery — Vex: "you have Advantage on
    # your next attack roll against that creature". No dedicated
    # ``AdvantageSource`` exists for mastery riders (the same "trait"
    # reuse as Heavy's) — the Literal is closed.
    # ``target_attacker_has_advantage`` (below) folds this into the SAME
    # boolean ``sneak_attack_triggers`` reads, so a vex-advantaged Rogue
    # swing can Sneak Attack.
    target_vex_advantage = bool(ctx.attacker_vex_advantage.get(target.entity_id))
    if target_vex_advantage:
        adv_sources.append("trait")
    # SRD 5.2 §Weapon Mastery — Sap: "that creature has
    # Disadvantage on its next attack roll". Per-ATTACKER (the acting
    # caster may itself be sapped); reuses the SAME "trait" token.
    if ctx.attacker_sapped:
        dis_sources.append("trait")
    # C18 §Monster action economy — SRD 5.2 stat-block trait "Pack
    # Tactics": "Advantage on an attack roll against a creature if at
    # least one of the [monster]'s allies is within 5 feet of the
    # creature and the ally doesn't have the Incapacitated condition."
    # The geometry/Incapacitated predicate is PRE-RESOLVED per-target by
    # the orchestrator (``_pack_tactics_map``); this pure resolver only
    # gates it on the attacker actually carrying the trait. Reuses the
    # SAME "trait" token as Heavy/Sap/Vex (no dedicated
    # ``AdvantageSource`` for mastery/trait riders).
    if (
        MonsterTraitMechanic.PACK_TACTICS in ctx.caster.trait_mechanics
        and ctx.pack_tactics_ally_adjacent.get(target.entity_id)
    ):
        adv_sources.append("trait")
    # SRD 5.2 Grappler: "You have Advantage on attack rolls against a creature
    # Grappled by you." Who grapples the target is PRE-RESOLVED in
    # ``orchestrator.py`` (``target_grappled_by_attacker``); the feat gates it
    # here.
    # Reuses the SAME "trait" token (the ``AdvantageSource`` Literal is closed).
    if _GRAPPLER in ctx.caster.feats and ctx.target_grappled_by_attacker.get(target.entity_id):
        adv_sources.append("trait")
    # C18 §Monster action economy — SRD 5.2 stat-block trait "Sunlight
    # Sensitivity" (bundled corpus text): "While in sunlight, the monster
    # has Disadvantage on ability checks and attack rolls." This is the
    # attack-roll half (ability checks are not modelled — BACKLOG). Scene-
    # wide flag PRE-RESOLVED by the orchestrator (``live.scene_sunlight``);
    # gated on the attacker actually carrying the trait.
    if (
        MonsterTraitMechanic.SUNLIGHT_SENSITIVITY in ctx.caster.trait_mechanics
        and ctx.attacker_in_sunlight
    ):
        dis_sources.append("trait")
    # F3 — Heavy and Sap (and, on the advantage side, Vex) all reuse the
    # SAME "trait" token (no dedicated ``AdvantageSource`` exists for any
    # of the three). When two of them are simultaneously active on one
    # attack roll, "trait" would otherwise be appended twice; dedupe here
    # (order-preserving) so ``AttackRolled.sources`` stays set-like, as its
    # docstring promises.
    return (
        AdvantageSources(
            advantage=tuple(_dedupe_preserve_order(adv_sources)),
            disadvantage=tuple(_dedupe_preserve_order(dis_sources)),
        ),
        target_vex_advantage,
    )


def _dedupe_preserve_order(sources: list[AdvantageSource]) -> list[AdvantageSource]:
    """Drop repeated entries from ``sources`` while preserving first-seen
    order (F3) — used because multiple advantage/disadvantage causes can
    share the same closed ``AdvantageSource`` token (e.g. Heavy and Sap
    both reuse ``"trait"``)."""
    seen: set[AdvantageSource] = set()
    deduped: list[AdvantageSource] = []
    for source in sources:
        if source not in seen:
            seen.add(source)
            deduped.append(source)
    return deduped


# ── attacker advantage / Sneak Attack production ─────────────────────────────


def attacker_advantage_flags(ctx: ActivityResolutionContext) -> tuple[bool, bool]:
    """Read the attacker's ``flags.advantage/disadvantage.attack`` override changes.

    SRD §Advantage and Disadvantage. Mirrors the attacker-flag half of
    ``rules/combat.py``'s reconciliation: an ``override``-mode change with value
    ``True`` on an effect the CASTER carries flips the corresponding flag. Only
    the caster's own effects count here (target-side Faerie-Fire production is
    deferred — see the migration note); an absent/empty ``active_effects`` yields
    ``(False, False)`` (``normal``), byte-identical to the prior hardcode.
    """
    has_advantage = False
    has_disadvantage = False
    for eff in ctx.active_effects:
        if eff.target_id != ctx.caster.entity_id:
            continue
        for ch in eff.changes:
            if ch.mode != "override" or ch.value is not True:
                continue
            if ch.key == "flags.advantage.attack":
                has_advantage = True
            elif ch.key == "flags.disadvantage.attack":
                has_disadvantage = True
    # Both present cancel to normal (SRD §Advantage and Disadvantage).
    if has_advantage and has_disadvantage:
        return False, False
    return has_advantage, has_disadvantage


def sneak_attack_dice(ctx: ActivityResolutionContext) -> str | None:
    """The caster's Sneak Attack extra-damage dice expression, if granted.

    SRD §Sneak Attack (Rogue): the feature's ``damage.parts[0]`` formula is
    ``@scale.<class>.sneak-attack`` (``"3d6"`` at Rogue level 5). The
    orchestrator pre-resolves that ``@scale`` token into ``ctx.scale_values``
    at the build-party seam (loader access there); this pure resolver reads the
    already-resolved dice STRING keyed ``"<class>.sneak-attack"``. Absent ⇒ the
    caster has no Sneak Attack (``None``, no rider).
    """
    for key, value in ctx.scale_values.items():
        if key.endswith(".sneak-attack") and isinstance(value, str) and value:
            return value
    return None


def sneak_attack_triggers(
    ctx: ActivityResolutionContext,
    weapon: Weapon | None,
    target: Combatant,
    *,
    attacker_has_advantage: bool,
    attacker_has_disadvantage: bool,
) -> bool:
    """SRD §Sneak Attack trigger: a Finesse-or-Ranged weapon hit made with
    Advantage, OR (the ally-adjacent alternative) an ally within 5 ft of the
    target who is not Incapacitated while the attacker is not at Disadvantage.

    The ally-adjacent spatial predicate is evaluated orchestrator-side (a new
    consumer of ``spatial.py``) and delivered as the per-target
    ``ctx.sneak_attack_ally_adjacent`` flag; this pure resolver only reads it.
    A spell attack (no weapon) never qualifies.
    """
    if weapon is None:
        return False
    is_finesse = _is_finesse(weapon, ctx)
    is_ranged = weapon.weapon_category in _RANGED_CATEGORIES
    if not (is_finesse or is_ranged):
        return False
    if attacker_has_advantage:
        return True
    # Ally-adjacent alternative: an adjacent, non-Incapacitated ally (computed
    # orchestrator-side) while the attacker is not at Disadvantage.
    ally_adjacent = bool(ctx.sneak_attack_ally_adjacent.get(target.entity_id))
    return ally_adjacent and not attacker_has_disadvantage


# ── attack-bonus resolution ──────────────────────────────────────────────────


def _is_monk_weapon(weapon: Weapon | None) -> bool:
    """SRD 5.2 Martial Arts — "Monk weapons, which are the following: Simple
    Melee weapons; Martial Melee weapons that have the Light property". The
    corpus files the Unarmed Strike as a Simple Melee weapon."""
    if weapon is None:
        return False
    if is_2014():
        # PHB 2014, Artes marciales: "las espadas cortas y cualquier arma
        # cuerpo a cuerpo sencilla que no tenga la propiedad a dos manos ni
        # pesada". El golpe sin armas figura como arma sencilla cuerpo a cuerpo.
        if weapon.weapon_category == "simple_melee":
            return not ({WeaponProperty.HEAVY, WeaponProperty.TWO_HANDED} & weapon.properties)
        return weapon.slug == "shortsword"
    if weapon.weapon_category == "simple_melee":
        return True
    return weapon.weapon_category == "martial_melee" and WeaponProperty.LIGHT in weapon.properties


def _martial_arts_applies(ctx: ActivityResolutionContext, weapon: Weapon | None) -> bool:
    return ctx.martial_arts and _is_monk_weapon(weapon)


def _governing_ability(
    activity: AttackActivity, ctx: ActivityResolutionContext, weapon: Weapon | None
) -> str | None:
    """The ability that governs the attack roll and base weapon damage.

    Resolution order (Foundry stores ``""`` and resolves the default at runtime):

    0. Martial Arts (Dexterous Attacks) active for an Unarmed Strike or a Monk
       weapon → the better of STR/DEX, ties keeping STR (as for Finesse).
    1. ``attack.ability`` when set (non-empty) → use it verbatim.
    2. else if a ``weapon`` is supplied → the weapon's SRD default ability
       (``_weapon_default_ability``): a melee non-finesse weapon uses STR, a
       ranged weapon uses DEX, and a finesse weapon uses whichever of STR/DEX
       has the higher modifier.
    3. else under a stat-block carrier (``ctx.stat_block_magnitudes``, C21) →
       DEX for a ranged attack, STR otherwise;
    4. else (a spell attack with no weapon) → the caster's spellcasting ability.

    ``None`` only when neither a weapon nor a spellcasting ability is available
    (a flat attack needs no ability and simply contributes a +0 mod).
    """
    if _martial_arts_applies(ctx, weapon):
        # Dexterous Attacks: DEX instead of STR — the Unarmed Strike's own
        # ``attack.ability`` is "str"; ties keep STR, as for Finesse.
        return "dex" if ctx.ability_mod("dex") > ctx.ability_mod("str") else "str"
    if activity.attack.ability:
        return activity.attack.ability
    if weapon is not None:
        return _weapon_default_ability(weapon, ctx)
    if ctx.stat_block_magnitudes is not None:
        # A stat-block natural weapon (C21: a transformed creature's form).
        # Foundry gives an attack with no ability of its own the weapon's
        # default: DEX for a ranged attack, STR otherwise.
        return "dex" if activity.attack.type.value == "ranged" else "str"
    return ctx.spellcasting_ability


# Foundry ``weapon_category`` values that are ranged (DEX-governed by default).
_RANGED_CATEGORIES = frozenset({"simple_ranged", "martial_ranged"})


def _is_melee_weapon(weapon: Weapon | None) -> bool:
    """True iff ``weapon`` is a melee weapon (Foundry mwak scope).

    A melee weapon attack is the scope of ``system.bonuses.mwak.damage`` (Rage's
    Rage Damage). A spell attack (no weapon) and a ranged weapon are excluded.
    """
    return weapon is not None and weapon.weapon_category not in _RANGED_CATEGORIES


def _is_ranged_weapon(weapon: Weapon | None) -> bool:
    """True iff ``weapon`` is a ranged weapon (Foundry rwak scope).

    The ranged analog of ``_is_melee_weapon`` — the scope of
    ``system.bonuses.rwak.damage``.
    """
    return weapon is not None and weapon.weapon_category in _RANGED_CATEGORIES


def _cover_for(
    ctx: ActivityResolutionContext, weapon: Weapon | None, target_id: str, distance_ft: int | None
) -> str:
    """La cobertura del objetivo para este ataque. PHB 2014: Tirador de primera
    ignora la media y la de tres cuartos con armas a distancia; Francotirador
    de conjuros, con ataques de conjuro."""
    cover = ctx.target_cover.get(target_id, "none")
    if cover not in ("half", "three_quarters") or not is_2014():
        return cover
    feats = ctx.caster.feats
    if (
        weapon is not None
        and _SHARPSHOOTER in feats
        and _attack_is_effectively_ranged(weapon, distance_ft)
    ):
        return "none"
    if weapon is None and _SPELL_SNIPER in feats:
        return "none"
    return cover


def _attack_is_effectively_ranged(weapon: Weapon | None, distance_ft: int | None) -> bool:
    """SRD 5.2 "Ranged Attacks in Close Combat" — is THIS attack, against
    THIS target, a ranged attack?

    A ranged-category weapon (bow/crossbow) always qualifies. A melee
    weapon carrying the Thrown property becomes a ranged attack only once
    it's actually being THROWN — i.e. the target is beyond the weapon's
    melee reach (5 ft, or 10 ft with the Reach property) — mirroring the
    orchestrator's range-tier split (``_weapon_attack_range_ft``): within
    reach it's an ordinary melee swing (never penalized here), beyond reach
    it's a thrown ranged attack. An ordinary melee-only weapon (no Thrown)
    is never ranged, and a spell attack (no weapon) never triggers this
    weapon-keyed gate — see the migration note on the monster attack ctx
    site (``orchestrator.py``) for why.
    """
    if weapon is None:
        return False
    if weapon.weapon_category in _RANGED_CATEGORIES:
        return True
    if WeaponProperty.THROWN not in weapon.properties:
        return False
    reach = 10 if WeaponProperty.REACH in weapon.properties else 5
    return distance_ft is not None and distance_ft > reach


def _pulls_blow(
    activity: AttackActivity,
    ctx: ActivityResolutionContext,
    weapon: Weapon | None,
    target: Combatant,
) -> bool:
    """SRD 5.2 Knocking Out a Creature: "When you would reduce a creature to 0
    Hit Points with a melee attack, you can instead reduce the creature to 1
    Hit Point." True when the attacker chose that (``ctx.knock_out``) and this
    attack against ``target`` is a melee attack: a melee attack activity whose
    weapon is not a ranged weapon and not a Thrown weapon thrown beyond its
    reach (``_attack_is_effectively_ranged``)."""
    return ctx.knock_out and is_melee_attack(
        activity, weapon, ctx.target_distance_ft.get(target.entity_id)
    )


def is_melee_attack(
    activity: AttackActivity, weapon: Weapon | None, distance_ft: int | None
) -> bool:
    """Is this attack, at ``distance_ft`` from its target, a melee attack? A
    melee attack activity whose weapon is not a ranged weapon and not a Thrown
    weapon thrown beyond its reach. An activity that names no attack type (the
    Javelin, several magic weapons) is classified by its weapon
    (``_is_melee_weapon``); with no weapon either, it cannot be told apart
    from a ranged attack and is not one. The orchestrator refuses a knock-out
    choice before anything is spent unless every attack of the intent passes
    this rule; a save-based rider after the hit is not pulled."""
    attack_type = activity.attack.type.value
    melee = _is_melee_weapon(weapon) if attack_type == "" else attack_type == "melee"
    return melee and not _attack_is_effectively_ranged(weapon, distance_ft)


def _weapon_heavy_disadvantage(weapon: Weapon | None, caster: Combatant) -> bool:
    """SRD 5.2 Heavy: "You have Disadvantage on attack rolls with a Heavy
    weapon if it's a Melee weapon and your Strength score isn't at least 13
    or if it's a Ranged weapon and your Dexterity score isn't at least 13."

    Ability-score-invariant per attack (unlike ``_attack_is_effectively_
    ranged``, this does not vary per target): a melee weapon with Thrown
    stays STR-gated even when thrown at range (SRD §Thrown — same ability
    as a melee attack with that weapon). No dedicated ``AdvantageSource``
    exists for Heavy, so the caller
    appends the existing ``"trait"`` source.
    """
    if weapon is None or WeaponProperty.HEAVY not in weapon.properties:
        return False
    if is_2014():
        # PHB 2014: depende del tamaño, no hay puntuación mínima.
        return caster.creature_size in ("tiny", "small")
    governing_score = (
        caster.dexterity if weapon.weapon_category in _RANGED_CATEGORIES else caster.strength
    )
    return governing_score < 13


def _is_melee_spell_attack(activity: AttackActivity, weapon: Weapon | None) -> bool:
    """True iff this is a melee SPELL attack (Foundry msak scope: no weapon,
    ``attack.type.value == "melee"`` — e.g. Shocking Grasp)."""
    return weapon is None and activity.attack.type.value == "melee"


def _is_ranged_spell_attack(activity: AttackActivity, weapon: Weapon | None) -> bool:
    """True iff this is a ranged SPELL attack (Foundry rsak scope: no weapon,
    ``attack.type.value == "ranged"`` — e.g. Fire Bolt)."""
    return weapon is None and activity.attack.type.value == "ranged"


def _is_finesse(weapon: Weapon, ctx: ActivityResolutionContext) -> bool:
    if WeaponProperty.FINESSE in weapon.properties:
        return True
    return is_2014() and finesse_for(weapon.slug, ctx.caster.feats)


def _weapon_default_ability(weapon: Weapon, ctx: ActivityResolutionContext) -> str:
    """SRD default attack/damage ability for a weapon with no explicit ability.

    * ranged weapon (``weapon_category`` in the ranged set) → DEX.
    * finesse weapon (the ``finesse`` ``WeaponProperty``) → the better of the
      caster's STR/DEX modifier (SRD §Finesse: the wielder chooses).
    * otherwise (melee non-finesse) → STR.

    A weapon that is both ranged AND finesse (none in the SRD corpus, but the
    schema permits it) takes the finesse better-of branch, matching SRD intent
    that finesse always grants the STR/DEX choice.
    """
    if _is_finesse(weapon, ctx):
        return "str" if ctx.ability_mod("str") >= ctx.ability_mod("dex") else "dex"
    if weapon.weapon_category in _RANGED_CATEGORIES:
        return "dex"
    return "str"


def _attack_bonus(
    activity: AttackActivity,
    ctx: ActivityResolutionContext,
    weapon: Weapon | None,
    governing_ability: str | None,
) -> int:
    """Compute the to-hit modifier added to the natural d20.

    Flat attacks use the parsed ``attack.bonus`` formula alone. Otherwise the
    governing ability mod, proficiency (when proficient), the parsed
    ``attack.bonus`` formula, and the weapon's ``magical_bonus`` are summed.

    A cast wrapper's fixed challenge override (``ctx.attack_bonus_override``)
    bypasses all of that — a scroll/item to-hit (Circlet of Blasting +5) is used
    verbatim, since the item carries its own attack bonus, not the wielder's.
    """
    if ctx.attack_bonus_override is not None:
        return ctx.attack_bonus_override
    flat_formula = _resolve_flat_bonus(activity, ctx, governing_ability)
    if activity.attack.flat:
        return flat_formula

    bonus = flat_formula
    if governing_ability is not None:
        bonus += ctx.ability_mod(governing_ability)
    if ctx.is_proficient_attack:
        bonus += ctx.caster_proficiency_bonus
    if weapon is not None:
        bonus += weapon.magical_bonus
    return bonus


def _resolve_flat_bonus(
    activity: AttackActivity, ctx: ActivityResolutionContext, governing_ability: str | None
) -> int:
    """Resolve roll-data tokens in ``attack.bonus`` and fold it to an int.

    The bonus is a flat formula (canonical attacks ship it empty; magic weapons
    like the Mace of Smiting ship ``"2"``). It may carry ``@``-tokens, resolved
    against the governing ability before the seeded eval.
    """
    formula = activity.attack.bonus
    if not formula:
        return 0
    resolved = resolve_roll_data(formula, ctx, ability=governing_ability)
    return roll_expr(resolved, ctx.rng)


# ── natural d20 + hit/crit/miss ──────────────────────────────────────────────


def _forced_d20(ctx: ActivityResolutionContext, target_index: int) -> int | None:
    """The ``variables["force_d20"]`` determinism seam, or ``None``.

    A TEST hook scoped to the FIRST target only (``target_index == 0``); every
    other target rolls live off ``ctx.rng`` so a forced value never silently
    reuses one kept d20 across a multi-target attack.
    """
    forced = ctx.variables.get("force_d20")
    if forced is not None and target_index == 0:
        return int(forced)
    return None


def _weapon_crit_threshold(ctx: ActivityResolutionContext, weapon: Weapon | None) -> int | None:
    """PHB 2014 Crítico mejorado/superior (Campeón): crítico con 19 (18 en
    nivel 15) en los ataques con arma."""
    if weapon is None:
        # XGE Maldición del filo maléfico: 19-20 en cualquier tirada de ataque.
        return ctx.any_attack_crit_threshold
    return ctx.weapon_crit_threshold


def _resolve_hit_outcome(
    natural: int,
    total: int,
    target_ac: int,
    activity: AttackActivity,
    *,
    auto_crit_on_hit: bool = False,
    crit_threshold: int | None = None,
) -> tuple[bool, bool]:
    """Derive ``(is_crit, is_hit)`` per SRD §Rolling 1 or 20 / §Making an Attack.

    Precedence: a natural 1 is ALWAYS an auto-miss (and never a crit), even when a
    degenerate ``critical.threshold`` of 1 would otherwise classify it as a crit —
    the SRD nat-1 rule wins. Then natural ≥ crit threshold
    (``attack.critical.threshold or 20``) → crit + hit; else ``total >= AC``, and
    a hit is upgraded to a crit when ``auto_crit_on_hit`` (SRD 5.2 Paralyzed /
    Unconscious: "Any attack roll that hits you is a Critical Hit if the attacker
    is within 5 feet of you").
    """
    if natural == 1:
        return False, False
    threshold = min(activity.attack.critical.threshold or 20, crit_threshold or 20)
    if natural >= threshold:
        return True, True
    is_hit = total >= target_ac
    return (is_hit and auto_crit_on_hit), is_hit


# ── on-hit damage ────────────────────────────────────────────────────────────

# SRD 5.2 Great Weapon Fighting: "you can treat any 1 or 2 on a damage die as a 3".
_GREAT_WEAPON_FIGHTING_FLOOR: Final = 3
_DUELING_BONUS: Final = 2


def _great_weapon_fighting_floor(
    ctx: ActivityResolutionContext, weapon: Weapon | None
) -> int | None:
    """The damage-die floor for this swing, or ``None``. SRD 5.2 Great Weapon
    Fighting: "When you roll damage for an attack you make with a Melee weapon
    that you are holding with two hands ... The weapon must have the Two-Handed
    or Versatile property to gain this benefit." A Versatile weapon counts only
    under the declared two-handed melee grip (``ctx.use_versatile_damage``). A
    Shield occupies a hand, so no weapon is held with two while one is
    equipped."""
    if (
        weapon is None
        or "great-weapon-fighting" not in ctx.caster.fighting_styles
        or not _is_melee_weapon(weapon)
        or ctx.caster.shield_equipped
    ):
        return None
    two_hands = WeaponProperty.TWO_HANDED in weapon.properties or (
        WeaponProperty.VERSATILE in weapon.properties and ctx.use_versatile_damage
    )
    if not two_hands:
        return None
    # PHB 2014: se vuelve a tirar el 1 o el 2 (piso negativo, ver dice._eval_node).
    return -_GREAT_WEAPON_FIGHTING_FLOOR if is_2014() else _GREAT_WEAPON_FIGHTING_FLOOR


def _lucky_reroll(
    ctx: ActivityResolutionContext, natural: int, total: int
) -> tuple[int, int] | None:
    """PHB 2014 Afortunado: tras fallar un ataque, gasta un punto de suerte y
    tira otro d20; se queda con el mejor. Devuelve ``(natural, total)``."""
    if not spend_lucky(ctx, ctx.caster):
        return None
    again = ctx.rng.randint(1, 20)
    if again <= natural:
        return None
    return again, total - natural + again


def _smite_applies(
    ctx: ActivityResolutionContext, weapon: Weapon | None, target: Combatant
) -> bool:
    """¿El castigo preparado vale para este ataque? Hace falta un arma, que no
    se haya usado ya y que el ataque sea del alcance que pide el conjuro."""
    smite = ctx.pending_smite
    if smite is None or weapon is None or ctx.smite_hit:
        return False
    ranged = _attack_is_effectively_ranged(weapon, ctx.target_distance_ft.get(target.entity_id))
    return smite.reach == "any" or ranged == (smite.reach == "ranged")


def _smite_replacing_weapon(
    ctx: ActivityResolutionContext,
    weapon: Weapon,
    target: Combatant,
    by_type: dict[str, int],
    first_type: str | None,
    *,
    is_crit: bool,
) -> str | None:
    """PHB 2014 Flecha de relámpago: su daño va en lugar del daño del arma.
    Devuelve el tipo al que se suman los demás bonos."""
    smite = ctx.pending_smite
    if smite is None or not smite.replaces_weapon or not _smite_applies(ctx, weapon, target):
        return first_type
    by_type.clear()
    by_type[smite.damage_type] += roll_expr(smite.dice, ctx.rng, crit=is_crit)
    ctx.smite_hit.append(target.entity_id)
    return smite.damage_type


def _smite_on_miss(
    ctx: ActivityResolutionContext, weapon: Weapon | None, target: Combatant
) -> None:
    """PHB 2014 Flecha de relámpago: si el ataque falla, la mitad del daño."""
    smite = ctx.pending_smite
    if smite is None or not smite.replaces_weapon or not _smite_applies(ctx, weapon, target):
        return
    ctx.smite_hit.append(target.entity_id)
    amount = roll_expr(smite.dice, ctx.rng) // 2
    apply_damage(target, {smite.damage_type: amount}, ctx, magical=True)


def _fold_marks(
    ctx: ActivityResolutionContext,
    target: Combatant,
    weapon: Weapon | None,
    by_type: dict[str, int],
    first_type: str | None,
    *,
    is_crit: bool,
) -> None:
    """PHB 2014 Marca del cazador (1d6 en cada golpe con arma) y Maleficio
    (1d6 necrótico en cada golpe) del atacante sobre este objetivo, el castigo
    preparado, Golpe divino (una vez por turno) y el bono de subclase al daño
    de conjuros. Los dados se duplican con un crítico."""
    for dice, damage_type, weapon_only in ctx.mark_damage.get(target.entity_id, ()):
        if weapon_only and weapon is None:
            continue
        kind = damage_type or first_type
        if kind is not None:
            by_type[kind] += roll_expr(dice, ctx.rng, crit=is_crit)
    if (smite := ctx.pending_smite) is not None and _smite_applies(ctx, weapon, target):
        if smite.dice:
            by_type[smite.damage_type] += roll_expr(smite.dice, ctx.rng, crit=is_crit)
        ctx.smite_hit.append(target.entity_id)
    strike = ctx.divine_strike
    if strike is not None and (weapon is not None or not strike[2]) and not ctx.divine_strike_hit:
        dice, strike_type, _ = strike
        kind = strike_type or first_type
        if kind is not None:
            by_type[kind] += roll_expr(dice, ctx.rng, crit=is_crit)
            ctx.divine_strike_hit.append(target.entity_id)
    if weapon is None and ctx.base_spell_level is not None:
        add_spell_damage_bonus(ctx, by_type)
    if _maneuver_free(ctx, weapon, None):
        # PHB 2014 maniobras que suman el dado de superioridad al daño.
        assert ctx.maneuver is not None
        kind = first_type or "bludgeoning"
        by_type[kind] += roll_expr(ctx.maneuver[1], ctx.rng, crit=is_crit)
        ctx.maneuver_used.append(target.entity_id)
    if is_2014() and weapon is not None and ctx.variables.get("natural_d20") == 20:
        _natural_twenty_weapon(ctx, target, weapon, by_type)


def _maneuver_free(ctx: ActivityResolutionContext, weapon: Weapon | None, only: str | None) -> bool:
    """La maniobra pedida está libre para este ataque con arma: ``only`` =
    ``"precision"`` para la que va a la tirada de ataque; ``None`` para las
    que suman al daño."""
    if ctx.maneuver is None or weapon is None or ctx.maneuver_used:
        return False
    is_precision = ctx.maneuver[0] == "precision"
    return is_precision if only == "precision" else not is_precision


_SLASHING: Final = "slashing"


def _natural_twenty_weapon(
    ctx: ActivityResolutionContext, target: Combatant, weapon: Weapon, by_type: dict[str, int]
) -> None:
    """DMG 2014, con un 20 natural: Espada vorpal corta la cabeza (muere; si
    no tiene cabeza, es inmune al cortante o tiene acciones legendarias, 6d8
    cortante extra). El 4d6 de Espada afilada ya va en su ``critical.bonus``."""
    slug = weapon.slug
    if slug.startswith("vorpal-"):
        headless = (target.creature_type or "") in ("ooze", "elemental", "plant")
        if headless or target.legendary_actions_max > 0 or _SLASHING in target.damage_immunities:
            by_type[_SLASHING] += roll_expr("6d8", ctx.rng, crit=True)
        else:
            by_type[_SLASHING] += max(target.hp_current, 1) * 2


def _reduce_damage(by_type: dict[str, int], reduction: int) -> dict[str, int]:
    """Resta ``reduction`` al daño, tipo por tipo, sin bajar de 0."""
    reduced: dict[str, int] = defaultdict(int)
    for damage_type, amount in by_type.items():
        taken = min(amount, max(0, reduction))
        reduction -= taken
        reduced[damage_type] = amount - taken
    return reduced


def _defensive_reaction(
    ctx: ActivityResolutionContext,
    activity: AttackActivity,
    weapon: Weapon | None,
    target: Combatant,
    by_type: dict[str, int],
) -> dict[str, int]:
    """PHB 2014: el objetivo usa su reacción para bajar el daño del ataque que
    lo golpea (una vez; el orquestador gasta la reacción). Desviar proyectiles
    (monje 3) contra un ataque a distancia con arma: 1d10 + DES + nivel de
    monje menos; si no, Esquiva asombrosa (pícaro 5): la mitad."""
    options = ctx.defensive_reactions.get(target.entity_id)
    if not options:
        return by_type
    distance = ctx.target_distance_ft.get(target.entity_id)
    ranged_weapon = (
        _attack_is_effectively_ranged(weapon, distance)
        if weapon is not None
        else activity.attack.type.value == "ranged"
        and activity.attack.type.classification == "weapon"
    )
    if "deflect-missiles" in options and ranged_weapon:
        reduction = roll_expr("1d10", ctx.rng) + options["deflect-missiles"]
        used, by_type = "deflect-missiles", _reduce_damage(by_type, reduction)
    elif "uncanny-dodge" in options:
        used = "uncanny-dodge"
        by_type = defaultdict(int, {k: v // 2 for k, v in by_type.items()})
    elif "interception" in options:
        used = "interception"
        by_type = _reduce_damage(by_type, roll_expr("1d10", ctx.rng) + options["interception"])
    else:
        return by_type
    del ctx.defensive_reactions[target.entity_id]
    ctx.defensive_reactions_used[target.entity_id] = used
    return by_type


def _apply_on_hit_damage(
    activity: AttackActivity,
    ctx: ActivityResolutionContext,
    target: Combatant,
    weapon: Weapon | None,
    governing_ability: str | None,
    *,
    is_crit: bool,
    attacker_has_advantage: bool = False,
    attacker_has_disadvantage: bool = False,
    source_id_override: str | None = None,
) -> int:
    """Roll base weapon damage + activity parts for one hit target and apply.

    ``source_id_override`` replaces the default attribution below
    — the Cleave chain passes ``"mastery:cleave"`` so its ``DamageApplied``
    is distinguishable from the main weapon hit.

    Sets ``variables["in_crit"]`` for the duration of this target's damage rolls so
    the shared dice helper doubles dice on a crit, then restores the prior value so
    the signal never leaks to a sibling target or a later caller (push/pop
    discipline).

    Returns the total (post-modifier) damage actually dealt to ``target``
    (``apply_damage``'s return) — Vex needs this to gate its
    on-hit proc on damage actually landing, not merely a hit.
    """
    previous = ctx.variables.get(_IN_CRIT)
    if is_crit:
        ctx.variables[_IN_CRIT] = 1
    total_dealt = 0
    try:
        die_floor = _great_weapon_fighting_floor(ctx, weapon)
        by_type: dict[str, int] = defaultdict(int)
        first_type: str | None = None

        if activity.damage.include_base and weapon is not None:
            first_type = _roll_base_weapon_damage(
                weapon,
                ctx,
                by_type,
                governing_ability,
                is_crit=is_crit,
                die_floor=die_floor,
                distance_ft=ctx.target_distance_ft.get(target.entity_id),
            )
            first_type = _smite_replacing_weapon(
                ctx, weapon, target, by_type, first_type, is_crit=is_crit
            )

        for part in _stat_block_damage_parts(activity, ctx, weapon):
            damage_type = _part_type(part, activity.id, ctx)
            if damage_type is None:
                continue
            if first_type is None:
                first_type = damage_type
            resolved = resolve_damage_block(part, ctx, ability=governing_ability)
            by_type[damage_type] += roll_damage_part(
                resolved,
                ctx.rng,
                crit=is_crit,
                die_floor=die_floor,
                character_level=ctx.caster_level,
                slot_level=ctx.slot_level,
                base_level=ctx.base_spell_level,
            )

        if is_crit and activity.damage.critical.bonus and first_type is not None:
            by_type[first_type] += _resolve_critical_bonus(
                activity.damage.critical.bonus, ctx, governing_ability
            )

        # SRD §Rage / Foundry ``system.bonuses.mwak.damage`` — a melee weapon
        # attack damage bonus (Rage's +2 at L5) the caster carries as an active
        # effect, folded into the ``passive_melee_damage_bonus`` sidecar by the
        # orchestrator. Add it once to the first damage type, MELEE WEAPON only
        # (a weapon present that is not a ranged category) — never ranged or
        # spell. Rolled through ``ctx.rng`` so a dice-valued bonus lands in the
        # same seed stream (numeric bonuses are seed-inert).
        # PHB 2014: un arma arrojada es un ataque a distancia y no lo recibe.
        thrown_2014 = is_2014() and _attack_is_effectively_ranged(
            weapon, ctx.target_distance_ft.get(target.entity_id)
        )
        if first_type is not None and _is_melee_weapon(weapon) and not thrown_2014:
            melee_bonus_expr = ctx.passive_melee_damage_bonus.get(ctx.caster.entity_id)
            if melee_bonus_expr:
                _fold_bonus(
                    by_type,
                    first_type,
                    melee_bonus_expr,
                    ctx,
                    governing_ability=governing_ability,
                )

        # / Foundry ``system.bonuses.rwak.damage`` — a ranged weapon
        # attack damage bonus, the ranged analog of the melee-only bonus just
        # above. Add it once to the first damage type, RANGED WEAPON only.
        if first_type is not None and _is_ranged_weapon(weapon):
            ranged_bonus_expr = ctx.passive_ranged_damage_bonus.get(ctx.caster.entity_id)
            if ranged_bonus_expr:
                _fold_bonus(by_type, first_type, ranged_bonus_expr, ctx)

        # Foundry ``system.bonuses.msak.damage`` / ``system.bonuses.rsak.damage``
        # — melee / ranged SPELL-attack damage bonuses (e.g. Shocking Grasp /
        # Fire Bolt). No weapon is present for a spell attack; gate on the
        # activity's own melee/ranged classification instead.
        if first_type is not None and _is_melee_spell_attack(activity, weapon):
            melee_spell_bonus_expr = ctx.passive_melee_spell_damage_bonus.get(ctx.caster.entity_id)
            if melee_spell_bonus_expr:
                _fold_bonus(by_type, first_type, melee_spell_bonus_expr, ctx)
        if first_type is not None and _is_ranged_spell_attack(activity, weapon):
            ranged_spell_bonus_expr = ctx.passive_ranged_spell_damage_bonus.get(
                ctx.caster.entity_id
            )
            if ranged_spell_bonus_expr:
                _fold_bonus(by_type, first_type, ranged_spell_bonus_expr, ctx)

        # SRD §Making an Attack / §Magic Items — a magic weapon's bonus
        # applies to BOTH the attack roll and the damage roll made with it.
        # Folded into the ``passive_weapon_damage_bonus`` sidecar by the
        # orchestrator (action-type-tagged so it never leaks into spell
        # attacks). Applies to ANY weapon swing (melee or ranged), unlike the
        # Rage-only melee bonus above. Add it once to the first damage type,
        # rolled through ``ctx.rng`` so a dice-valued bonus lands in the same
        # seed stream.
        if first_type is not None and weapon is not None:
            weapon_bonus_expr = ctx.passive_weapon_damage_bonus.get(ctx.caster.entity_id)
            if weapon_bonus_expr:
                _fold_bonus(by_type, first_type, weapon_bonus_expr, ctx)
            by_type[first_type] += _style_and_feat_damage_bonus(
                ctx, weapon, ctx.target_distance_ft.get(target.entity_id)
            )

        # An untagged ``damage.bonus`` effect restricts itself to no action
        # type, so like its to-hit sibling (``passive_attack_bonus``) it rides
        # every attack roll that hits, weapon or spell. Added once to the first
        # damage type, rolled exactly as the weapon bonus above (no crit
        # doubling) so the two buckets of one item stay consistent.
        if first_type is not None:
            any_attack_bonus_expr = ctx.passive_damage_bonus.get(ctx.caster.entity_id)
            if any_attack_bonus_expr:
                _fold_bonus(by_type, first_type, any_attack_bonus_expr, ctx)

        # SRD §Sneak Attack (Rogue) — once per turn, on a qualifying hit (Finesse
        # or Ranged weapon, made with Advantage OR the ally-adjacent alternative,
        # rider unspent this turn), add the feature's extra dice. Folded into the
        # FIRST damage type ("the extra damage's type is the same as the
        # weapon's"). Rolled through ``ctx.rng`` (via ``roll_expr``, matching the
        # passive-bonus fold pattern) so the dice land in the same seed stream.
        # On a crit the rider dice DOUBLE — SRD 5.2 §Critical Hit ("Roll all of
        # the attack's damage dice twice and add them together",
        # 09_rules_glossary.md; the rider is part of the attack's damage dice) —
        # via the SAME ``_double_dice`` count-doubling idiom the base-weapon
        # crit path (``roll_damage_part(crit=...)``) uses.
        # The once-per-turn cap gates the FOLD itself (``sneak_attack_spent``);
        # recording "spent" is an orchestrator-side concern (a per-turn
        # ``Combatant`` flag cleared at ``TurnStarted``).
        if (
            first_type is not None
            and weapon is not None
            and not ctx.sneak_attack_spent.get(ctx.caster.entity_id)
            and sneak_attack_triggers(
                ctx,
                weapon,
                target,
                attacker_has_advantage=attacker_has_advantage,
                attacker_has_disadvantage=attacker_has_disadvantage,
            )
        ):
            sneak_dice = sneak_attack_dice(ctx)
            if sneak_dice:
                by_type[first_type] += roll_expr(sneak_dice, ctx.rng, crit=is_crit)
                ctx.sneak_attack_hit.append(target.entity_id)

        _fold_marks(ctx, target, weapon, by_type, first_type, is_crit=is_crit)
        by_type = _defensive_reaction(ctx, activity, weapon, target, by_type)

        # spell-delivered attack rolls are magical too (spells are magical effects)
        total_dealt = apply_damage(
            target,
            dict(by_type),
            ctx,
            magical=_attack_is_magical(ctx, weapon),
            material=weapon_material(weapon),
            source_id=_damage_source_id(activity, weapon, source_id_override),
            is_crit=is_crit,
            knock_out=_pulls_blow(activity, ctx, weapon, target),
        )
    finally:
        if is_crit:
            if previous is None:
                ctx.variables.pop(_IN_CRIT, None)
            else:
                ctx.variables[_IN_CRIT] = previous
    return total_dealt


def _attack_is_magical(ctx: ActivityResolutionContext, weapon: Weapon | None) -> bool:
    """¿Supera este ataque las defensas "contra ataques no mágicos"? Un arma
    mágica o un conjuro, siempre. PHB 2014, además: un arma encantada por un
    conjuro o rasgo, los golpes sin armas del monje de nivel 6 (Golpes
    potenciados por ki) y los ataques del druida de la Luna de nivel 6 en su
    forma de bestia (Golpe primigenio)."""
    if ctx.base_spell_level is not None or (weapon is not None and weapon.magical):
        return True
    if not is_2014():
        return False
    who = ctx.caster
    levels = who.classes or ({who.class_slug: who.character_level} if who.class_slug else {})
    if weapon is not None and weapon.slug == _UNARMED_STRIKE:
        return levels.get("monk", 0) >= _MAGICAL_STRIKES_LEVEL
    if weapon is None:
        return (
            who.entity_type == "Character"
            and "circle-of-the-moon" in who.subclass_slugs
            and levels.get("druid", 0) >= _MAGICAL_STRIKES_LEVEL
        )
    return ctx.weapon_enchantment_to_hit > 0


_MAGICAL_STRIKES_LEVEL: Final = 6


def _stat_block_damage_parts(
    activity: AttackActivity, ctx: ActivityResolutionContext, weapon: Weapon | None
) -> list[DamagePartBlock]:
    """The damage parts a hit rolls: the stat block's implicit ``@mod``
    (``_implicit_mod_damage_parts``), then a summoner's flat damage bonus
    (``_with_attack_damage_bonus``). Every attack without a stat-block carrier
    rolls its parts as shipped."""
    magnitudes = ctx.stat_block_magnitudes
    return _with_attack_damage_bonus(
        _implicit_mod_damage_parts(activity, ctx, weapon),
        magnitudes.attack_damage_bonus if magnitudes is not None else 0,
    )


def _with_attack_damage_bonus(parts: list[DamagePartBlock], bonus: int) -> list[DamagePartBlock]:
    """``parts`` with ``bonus`` added to the first part's flat bonus. SRD 5.2
    Draconic Spirit, Rend: "Hit: 1d6 + 4 + the spell's level Piercing damage"
    (Foundry ``bonuses.attackDamage``). A flat bonus is never doubled on a
    Critical Hit: only dice are. ``parts`` itself for a zero bonus or no part."""
    if not bonus or not parts:
        return parts
    first = parts[0]
    text = f"{first.bonus} + {bonus}" if first.bonus else str(bonus)
    return [first.model_copy(update={"bonus": text}), *parts[1:]]


def _implicit_mod_damage_parts(
    activity: AttackActivity, ctx: ActivityResolutionContext, weapon: Weapon | None
) -> list[DamagePartBlock]:
    """The damage parts with a stat block's implicit ability modifier.

    Foundry adds the ability modifier to a weapon's base damage as it rolls it
    (``AttackActivityData._processDamagePart``: "Ensure `@mod` is present in
    damage unless it is positive and an off-hand attack or damage is a flat
    value"), and the dataset folds a stat-block attack's base damage into
    ``parts[0]`` without that ``@mod``. Under a stat-block carrier (C21: a
    transformed creature's form, a summon) the modifier comes back — for an
    ``include_base`` attack with no weapon, a first part that rolls dice, and
    no part already carrying ``@mod`` — so the Wolf's Bite is 1d6 + 2. Every
    other attack rolls its parts as shipped.
    """
    parts = list(activity.damage.parts)
    first = parts[0] if parts else None
    if (
        ctx.stat_block_magnitudes is None
        or weapon is not None
        or not activity.damage.include_base
        or first is None
        or not (first.number and first.denomination)
        or any("@mod" in part.bonus or "@mod" in part.custom.formula for part in parts)
    ):
        return parts
    bonus = f"{first.bonus} + @mod" if first.bonus else "@mod"
    return [first.model_copy(update={"bonus": bonus}), *parts[1:]]


def _damage_source_id(
    activity: AttackActivity, weapon: Weapon | None, override: str | None
) -> str | None:
    """C15 — damage-source attribution (``DamageApplied.source_id``): an
    explicit ``override`` (the Cleave chain's ``"mastery:cleave"``) wins;
    else base weapon damage attributes to the weapon's slug; a synthesized
    legacy-fixture swing (no weapon, see
    ``orchestrator._synthesize_attack_from_legacy_fields``) attributes to its
    synthesized activity id instead. A non-weapon, non-synthesized attack
    (e.g. a spell attack) yields ``None`` — cast attribution is a
    C17+ seam.
    """
    if override is not None:
        return override
    if weapon is not None:
        return weapon.slug
    if activity.id.startswith("synth:"):
        return activity.id
    return None


_SINGLE_DIE_RE = re.compile(r"^(\d*)d(\d+)$")


def _average_damage(dice: str) -> float | None:
    """Mean of a flat number or one ``NdM`` term; ``None`` for anything else."""
    if dice.isdigit():
        return float(dice)
    match = _SINGLE_DIE_RE.match(dice)
    if match is None:
        return None
    return int(match.group(1) or 1) * (int(match.group(2)) + 1) / 2


# Armas naturales de raza 2014: el golpe sin armas hace este daño en lugar
# del normal (garras, cuernos, cascos, mordisco).
_NATURAL_WEAPONS_2014: Final[dict[str, tuple[str, str]]] = {
    "aarakocra-motm": ("1d6", "slashing"),
    "centaur-moot": ("1d4", "bludgeoning"),
    "centaur-motm": ("1d6", "bludgeoning"),
    "leonin-moot": ("1d4", "slashing"),
    "lizardfolk-motm": ("1d6", "slashing"),
    "lizardfolk-volo": ("1d6", "piercing"),
    "minotaur-moot": ("1d6", "piercing"),
    "minotaur-motm": ("1d6", "piercing"),
    "satyr-moot": ("1d4", "bludgeoning"),
    "satyr-motm": ("1d6", "bludgeoning"),
    "tabaxi-motm": ("1d6", "slashing"),
    "tabaxi-volo": ("1d4", "slashing"),
    "tortle-motm": ("1d6", "slashing"),
}


def _natural_weapon_2014(species: str | None) -> tuple[str, str] | None:
    if species is None or not is_2014():
        return None
    return _NATURAL_WEAPONS_2014.get(species)


def _martial_arts_parts(parts: list[DamagePart], die: int | str | None) -> list[DamagePart]:
    """SRD 5.2 Martial Arts Die: "You can roll 1d6 in place of the normal damage
    of your Unarmed Strike or Monk weapons" — taken only when it beats the
    weapon's own damage on average (the Unarmed Strike's flat 1 always loses)."""
    if not parts or not isinstance(die, str):
        return parts
    martial_die = f"1{die}" if die.startswith("d") else die
    martial, own = _average_damage(martial_die), _average_damage(parts[0].dice)
    if martial is None or own is None or martial <= own:
        return parts
    return [parts[0].model_copy(update={"dice": martial_die}), *parts[1:]]


def _savage_attacker_applies(
    ctx: ActivityResolutionContext, weapon: Weapon, distance_ft: int | None = None
) -> bool:
    """SRD 5.2 Savage Attacker: "Once per turn when you hit a target with a
    weapon, you can roll the weapon's damage dice twice and use either roll
    against the target." The attacker has the feat and has not used it this
    turn (``ctx.savage_attacker_spent``), and the hit is a weapon's — an
    Unarmed Strike is not a weapon. PHB 2014: only a melee weapon attack."""
    if is_2014() and _attack_is_effectively_ranged(weapon, distance_ft):
        return False
    return (
        _SAVAGE_ATTACKER in ctx.caster.feats
        and weapon.slug != _UNARMED_STRIKE
        and not ctx.savage_attacker_spent.get(ctx.caster.entity_id, False)
    )


def _roll_weapon_dice(
    parts: list[DamagePart],
    ctx: ActivityResolutionContext,
    *,
    is_crit: bool,
    die_floor: int | None,
) -> list[int]:
    """One roll of each base damage part's dice, in part order."""
    return [roll_damage_part(part, ctx.rng, crit=is_crit, die_floor=die_floor) for part in parts]


def _roll_base_weapon_damage(
    weapon: Weapon,
    ctx: ActivityResolutionContext,
    by_type: dict[str, int],
    governing_ability: str | None,
    *,
    is_crit: bool,
    die_floor: int | None = None,
    distance_ft: int | None = None,
) -> str | None:
    """Roll the weapon's base ``damage_parts`` into ``by_type``; return first type.

    Each part's bare ``.dice`` is rolled (crit-doubled). The governing ability mod
    and the weapon's ``magical_bonus`` are added once, to the FIRST part — Foundry
    folds ``@mod`` into the first weapon damage term, and a +N weapon adds N to
    damage (SRD §Magic Weapons). The weapon dice carry no mod, so adding here does
    not double-count.

    SRD 5.2 Versatile property — "The weapon deals that damage when used with
    two hands to make a melee attack." When ``ctx.use_versatile_damage`` is set
    (the orchestrator has already confirmed a two-handed grip + VERSATILE +
    melee swing) AND the weapon carries ``versatile_damage``, that single part
    is rolled INSTEAD OF ``damage_parts`` — crit doubling and the ability-mod
    fold apply identically to either die.

    ``die_floor`` (from ``_great_weapon_fighting_floor``) raises every rolled
    face on these dice to at least that value; ``None`` for every swing without
    the feat, keeping today's rolls byte-identical.

    SRD 5.2 Martial Arts — when it applies to this swing (``_martial_arts_
    applies``), the FIRST part's dice are swapped for the caster's Martial
    Arts die via ``_martial_arts_parts`` (only when that die rolls higher on
    average; the Unarmed Strike's flat 1 always loses to it).

    SRD 5.2 Savage Attacker (``_savage_attacker_applies``) rolls these dice a
    second time, the same way, and keeps the higher total — the engine takes
    the better roll for the attacker, as it does for every option it applies
    automatically — then marks the feat used for this turn. The modifier and
    the magic bonus are added once, to the roll it keeps (the first on a tie).
    Skipped when the weapon's own damage part(s) roll no dice (e.g. the
    Blowgun's flat ``"1"``) — spending the once-per-turn second roll there
    would deny it to a later weapon hit this turn that actually rolls dice.
    """
    first_type: str | None = None
    flat_addition = weapon.magical_bonus
    if governing_ability is not None:
        mod = ctx.ability_mod(governing_ability)
        # SRD 5.2 Light property: "you don't add your ability modifier to the
        # extra attack's damage unless that modifier is negative."
        if ctx.suppress_positive_ability_damage_mod and mod > 0:
            mod = 0
        flat_addition += mod

    parts = weapon.damage_parts
    if ctx.use_versatile_damage and weapon.versatile_damage is not None:
        parts = [weapon.versatile_damage]

    if ctx.polearm_butt and parts:
        parts = [parts[0].model_copy(update={"dice": "1d4", "damage_type": "bludgeoning"})]
    if weapon.slug == _UNARMED_STRIKE and parts:
        natural = _natural_weapon_2014(ctx.caster.species_slug)
        if natural is not None:
            parts = [parts[0].model_copy(update={"dice": natural[0], "damage_type": natural[1]})]
    if _martial_arts_applies(ctx, weapon):
        parts = _martial_arts_parts(parts, ctx.scale_values.get("monk.die"))
    if weapon.slug == _UNARMED_STRIKE and "unarmed-fighting" in ctx.caster.fighting_styles:
        # Tasha, Combate sin armas: 1d6 (1d8 sin escudo; el motor no sabe si
        # empuña otra arma). Se queda con el mayor si también es monje.
        parts = _martial_arts_parts(parts, "d6" if ctx.caster.shield_equipped else "d8")

    rolls = _roll_weapon_dice(parts, ctx, is_crit=is_crit, die_floor=die_floor)
    if _savage_attacker_applies(ctx, weapon, distance_ft) and any(
        "d" in part.dice for part in parts
    ):
        ctx.savage_attacker_spent[ctx.caster.entity_id] = True
        again = _roll_weapon_dice(parts, ctx, is_crit=is_crit, die_floor=die_floor)
        if sum(again) > sum(rolls):
            rolls = again
    for index, (part, rolled) in enumerate(zip(parts, rolls, strict=True)):
        if index == 0:
            rolled += flat_addition
            first_type = part.damage_type
        by_type[part.damage_type] += rolled
    return first_type


def _part_type(
    part: DamagePartBlock, activity_id: str, ctx: ActivityResolutionContext
) -> str | None:
    """The single damage type an activity part applies as.

    Mirrors ``activities/damage.py:_part_type``: a single-type part applies as that
    type; a multi-type part resolves the player's ``ctx.damage_type_choices`` (or
    defaults to the first, logged at INFO); a typeless part is logged and skipped.
    """
    if not part.types:
        _LOGGER.warning(
            "damage_part_untyped activity_id=%s denomination=%s number=%s",
            activity_id,
            part.denomination,
            part.number,
        )
        return None
    if len(part.types) == 1:
        return part.types[0]

    chosen = ctx.damage_type_choices.get(activity_id)
    if chosen is not None and chosen in part.types:
        return chosen
    if chosen is not None:
        _LOGGER.warning(
            "damage_type_choice_invalid activity_id=%s chose=%s options=%s",
            activity_id,
            chosen,
            part.types,
        )
    _LOGGER.info(
        "damage_type_defaulted activity_id=%s chose=%s options=%s",
        activity_id,
        part.types[0],
        part.types,
    )
    return part.types[0]


def _resolve_critical_bonus(
    bonus: str, ctx: ActivityResolutionContext, governing_ability: str | None
) -> int:
    """Resolve @-tokens in ``damage.critical.bonus`` and fold it to an int.

    The crit bonus is a flat formula (the Mace of Smiting ships ``"7"``); it folds
    via the seeded rng for parity with the dice path even though the SRD corpus
    carries no dice in it.
    """
    resolved = resolve_roll_data(bonus, ctx, ability=governing_ability)
    return roll_expr(resolved, ctx.rng)
