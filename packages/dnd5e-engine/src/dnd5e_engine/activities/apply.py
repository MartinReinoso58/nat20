"""Damage application for the Activity resolver — partition by type, apply
target-side vulnerability / resistance / immunity, emit ``DamageApplied``.

* Apply order is vulnerability ×2 → resistance //2 (integer floor) → immunity ⇒ 0
  (``_apply_resistance``). An ``"all"`` wildcard is honored in each list
  (SRD §Conditions/Petrified emits "all").
* ``is_overkill`` is ``final_amount > target.hp_current`` (strictly greater).
* The ``DamageApplied`` event is emitted UNCONDITIONALLY after applying
  modifiers: an immune type yields ``DamageApplied(amount=0)``, never a
  suppressed event.

Modifier sources: the resolver MERGES the static ``Combatant`` lists
(``damage_resistances`` / ``damage_immunities``) with the sidecar lists at
``ctx.passive_damage_modifiers[entity_id]``. Vulnerabilities have no static
field on ``Combatant`` and come ONLY from the sidecar.

Unknown damage types (outside the SRD 13-type set) are logged with the
``damage_type_invalid`` marker and skipped — the rolled dict is keyed by free
strings supplied upstream, so an unrecognized key must be loud-but-non-fatal,
not silently dropped (and not raised: a single bad key must not abort the whole
multi-type application).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, cast, get_args

from dnd5e_srd_data.schema.monster import MonsterTraitMechanic

from dnd5e_engine.activities.actor_stats import save_modifier
from dnd5e_engine.activities.d20 import AdvantageSources, roll_d20_test
from dnd5e_engine.events import DamageApplied, DamageType, SaveRolled
from dnd5e_engine.lib_loader import is_2014

if TYPE_CHECKING:
    from dnd5e_engine.activities.context import ActivityResolutionContext
    from dnd5e_engine.types.combat import Combatant

_LOGGER = logging.getLogger(__name__)

# SRD 5.1 §Damage Types — the closed 13-type set, sourced from the DamageType
# Literal so the two never drift.
_SRD_DAMAGE_TYPES: Final[frozenset[str]] = frozenset(get_args(DamageType))

# C22 — the SRD Bludgeoning / Piercing / Slashing triple. A magical source
# (``Weapon.magical`` or a spell) overcomes a target's B/P/S resistance when
# that resistance is the "nonmagical attacks" flavor (see
# ``Combatant.physical_resistances_nonmagical_only``).
_PHYSICAL_TYPES: Final[frozenset[str]] = frozenset({"bludgeoning", "piercing", "slashing"})


def _effective_resistances(
    target: Combatant,
    sidecar: dict[str, list[str]],
    *,
    magical: bool,
    material: str | None = None,
) -> set[str]:
    """Static ``Combatant.damage_resistances`` + sidecar (effect-granted)
    resistances, minus the B/P/S entries a magical source overcomes.

    The nonmagical-only qualifier (``Combatant.physical_resistances_nonmagical_only``)
    applies ONLY to the static stat-block list. Effect-granted resistances
    (e.g. Rage's unconditional resistance to Bludgeoning / Piercing /
    Slashing) are always unconditional and are never bypassed by ``magical``.

    The orchestrator's ``_project_target_modifiers`` ALSO copies
    ``Combatant.damage_resistances`` into the sidecar's ``"resistances"``
    entry as a convenience (so a single sidecar dict carries every passive
    damage modifier). That copy is not itself effect-granted — it is the
    same static entry appearing twice — so it must not defeat the bypass.
    The genuinely effect-granted sidecar entries are therefore isolated by
    subtracting the target's own static list from the sidecar list BEFORE
    unioning back in; only what remains (added by an active effect, not by
    the stat block) is treated as unconditional.
    """
    static_resistances = set(target.damage_resistances)
    sidecar_resistances = set(sidecar.get("resistances", ()))
    effect_granted = sidecar_resistances - static_resistances
    overcomes = magical or _material_overcomes(target, material)
    if overcomes and target.physical_resistances_nonmagical_only:
        static_resistances -= _PHYSICAL_TYPES
    return static_resistances | effect_granted


def _material_overcomes(target: Combatant, material: str | None) -> bool:
    """PHB/MM 2014: un arma plateada o de adamantina supera las defensas
    físicas de las criaturas cuyo perfil la nombra
    (``Combatant.physical_defense_materials``)."""
    return material is not None and material in target.physical_defense_materials


def _effective_immunities(
    target: Combatant,
    sidecar: dict[str, list[str]],
    *,
    magical: bool,
    material: str | None = None,
) -> set[str]:
    """Las inmunidades del perfil más las que dan los efectos. MM 2014: la
    inmunidad "contra ataques no mágicos" (``physical_immunities_nonmagical_
    only``) no vale contra un arma mágica, un conjuro o el material indicado;
    las que da un efecto son siempre incondicionales."""
    static = set(target.damage_immunities)
    granted = set(sidecar.get("immunities", ())) - static
    if target.physical_immunities_nonmagical_only and (
        magical or _material_overcomes(target, material)
    ):
        static -= _PHYSICAL_TYPES
    return static | granted


def apply_damage(
    target: Combatant,
    rolled_by_type: dict[str, int],
    ctx: ActivityResolutionContext,
    *,
    magical: bool = False,
    source_id: str | None = None,
    is_crit: bool = False,
    knock_out: bool = False,
    material: str | None = None,
) -> int:
    """Apply a per-damage-type rolled amount to ``target`` and emit one
    ``DamageApplied`` per valid type.

    For each ``(damage_type, amount)``: validate the type against the SRD set
    (skip + log ``damage_type_invalid`` on miss), merge the static ``Combatant``
    resist/immune lists with the sidecar resist/immune/vuln lists, apply
    vuln→resist→immune, compute ``is_overkill``, and emit ``DamageApplied``.

    ``magical`` — the damage comes from a magic weapon (``Weapon.magical``) or
    a spell. SRD "resistance to Bludgeoning, Piercing, and Slashing from
    nonmagical attacks" does not apply to it (see
    ``Combatant.physical_resistances_nonmagical_only``); the ``"all"``
    wildcard (Petrified) and non-physical types are unaffected. This qualifier
    applies ONLY to the static stat-block resistance list — effect-granted
    (sidecar) resistances, such as Rage's, are always unconditional and are
    never bypassed by ``magical`` (see ``_effective_resistances``).

    ``source_id`` / ``is_crit`` — C15 damage-attribution metadata threaded
    straight into the emitted ``DamageApplied`` event(s); see
    ``DamageApplied.source_id`` / ``.is_crit`` for the source-id policy.

    ``knock_out`` — SRD 5.2 Knocking Out a Creature: the attacker of a melee
    attack chose to pull the blow. Stamped on every emitted ``DamageApplied``;
    the orchestrator's fold leaves a creature it would have dropped at 1 Hit
    Point, Unconscious.

    ``material`` — ``"silvered"`` or ``"adamantine"``, the attacking weapon's
    special material (PHB 2014), for the stat blocks whose physical defenses
    it overcomes (``Combatant.physical_defense_materials``).

    PHB 2014 — a hit with several damage types is ONE damage: Undead Fortitude,
    ``is_overkill`` and (through ``DamageApplied._more_parts``) concentration,
    dropping to 0 Hit Points and instant death read the sum of its parts.

    Returns the TOTAL final (post-modifier) amount actually dealt across every
    valid type — Vex: "hit a creature ... and deal damage to the
    creature" needs the AFTER-immunity total (a damage-immune target dealt 0
    final damage must not proc the rider), not the pre-modifier rolled sum.
    Existing callers that ignore the return are unaffected.
    """
    sidecar = ctx.passive_damage_modifiers.get(target.entity_id, {})
    resistances = _effective_resistances(target, sidecar, magical=magical, material=material)
    immunities = _effective_immunities(target, sidecar, magical=magical, material=material)
    vulnerabilities = set(sidecar.get("vulnerabilities", ()))

    total_dealt = 0
    finals: list[tuple[DamageType, int]] = []
    for damage_type_str, amount in rolled_by_type.items():
        if damage_type_str not in _SRD_DAMAGE_TYPES:
            _LOGGER.warning(
                "damage_type_invalid damage_type=%s target_id=%s",
                damage_type_str,
                target.entity_id,
            )
            continue
        srd_type = cast(DamageType, damage_type_str)
        # Un dado bajo con modificador negativo (1d4 - 2) no puede curar: el
        # daño nunca baja de 0.
        final_amount = _apply_modifiers(
            max(0, amount), srd_type, resistances, immunities, vulnerabilities
        )
        finals.append((srd_type, final_amount))

    one_hit = is_2014()
    hit_total = sum(amount for _, amount in finals)
    hit_has_radiant = any(kind == "radiant" and amount > 0 for kind, amount in finals)
    for index, (srd_type, final_amount) in enumerate(finals):
        total_dealt += final_amount
        last = index == len(finals) - 1
        # PHB 2014: el golpe entero cuenta como un solo daño (con la última
        # parte); 2024 sigue tratando cada tipo por separado.
        judged = hit_total if one_hit else final_amount
        is_radiant = hit_has_radiant if one_hit else srd_type == "radiant"
        is_overkill = (total_dealt if one_hit else final_amount) > target.hp_current
        # C18 §Monster action economy — SRD 5.2 stat-block trait "Undead
        # Fortitude": "If damage reduces the [monster] to 0 Hit Points, it
        # makes a Constitution saving throw (DC 5 plus the damage taken)
        # unless the damage is Radiant or from a Critical Hit. On a
        # successful save, the [monster] drops to 1 Hit Point instead."
        # One draw, gated so a non-triggering hit never touches ``ctx.rng``
        # (determinism — C18 global constraint). The ``DamageApplied``
        # emitted below still reports the FULL folded ``final_amount`` (the
        # narration is "took 12 damage but held on"); only ``is_overkill``
        # and ``target.hp_current`` reflect the trait's save.
        if (
            (last or not one_hit)
            and judged >= target.hp_current
            and MonsterTraitMechanic.UNDEAD_FORTITUDE in target.trait_mechanics
            and not is_radiant
            and not is_crit
            # A pulled blow reduces the creature to 1 Hit Point "instead" of
            # 0, so the trait's trigger never happens and no die is drawn; a
            # creature the blow cannot knock out still drops to 0.
            and not (knock_out and target.entity_id not in ctx.knock_out_exempt_ids)
        ):
            dc = 5 + judged
            roll = roll_d20_test(ctx.rng, save_modifier(target, "con").total, AdvantageSources())
            succeeded = roll.total >= dc
            ctx.event_emitter(
                SaveRolled(
                    target_id=target.entity_id,
                    ability="con",
                    dc=dc,
                    roll_total=roll.total,
                    succeeded=succeeded,
                    advantage=roll.mode,
                    natural=roll.kept,
                    modifier=roll.modifier,
                    sources=list(roll.sources),
                )
            )
            if succeeded:
                target.hp_current = 1
                is_overkill = False
                # Live-combat write-back: the ORCHESTRATOR's
                # own HP fold (``_emit_apply_damage``) computes the
                # authoritative post-damage HP from ``live.tracked_hp`` and
                # this event's UNMODIFIED ``amount``, independent of this
                # snapshot ``target`` object; without this signal it would
                # still floor at 0 and fire Death. Setting the flag BEFORE
                # emitting ``DamageApplied`` below matters: the event
                # emitter call synchronously re-enters the orchestrator's
                # fold for THIS exact event.
                ctx.undead_fortitude_holds[target.entity_id] = True
        event = DamageApplied(
            target_id=target.entity_id,
            amount=final_amount,
            damage_type=srd_type,
            is_overkill=is_overkill,
            source_id=source_id,
            is_crit=is_crit,
            knock_out=knock_out,
        )
        if one_hit and not last:
            event._more_parts = True
        ctx.event_emitter(event)
    return total_dealt


def _apply_modifiers(
    amount: int,
    damage_type: DamageType,
    resistances: set[str],
    immunities: set[str],
    vulnerabilities: set[str],
) -> int:
    """Apply vuln (×2) → resist (//2 floor) → immune (⇒0), in that order.

    The ``"all"`` wildcard is
    honored in each list (SRD §Conditions/Petrified resistance-to-all).
    """
    if damage_type in vulnerabilities or "all" in vulnerabilities:
        amount *= 2
    if damage_type in resistances or "all" in resistances:
        amount //= 2
    if damage_type in immunities or "all" in immunities:
        amount = 0
    return amount
