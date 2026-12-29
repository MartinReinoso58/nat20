"""The build-spec contract: the typed input that resolves into a complete PC.

A host's character builder or a test fixture produces these. Resolution
(build_party_member) is pure; selection (who fills the build-spec) is the producer's job.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, TypedDict, cast

from dnd5e_srd_data.listas_conjuros import conjuros_siempre, listas_conjuros
from dnd5e_srd_data.loader import AssetLoader
from dnd5e_srd_data.schema.advancement import AdvancementEntry
from dnd5e_srd_data.schema.background import Background
from dnd5e_srd_data.schema.class_ import Class, Subclass
from dnd5e_srd_data.schema.common import PassiveEffectChange
from dnd5e_srd_data.schema.feat import FeatCategory
from dnd5e_srd_data.schema.item import Armor
from dnd5e_srd_data.schema.species import Species
from pydantic import BaseModel, ConfigDict, Field, model_validator

from dnd5e_engine.activities.passive_stats import (
    CombatantMovementModes,
    CombatantSenses,
    interpret_passive_stats,
)
from dnd5e_engine.events import Ability
from dnd5e_engine.rules import sheet_2014
from dnd5e_engine.rules.character import (
    ABILITY_NAME_BY_CODE,
    AbilityName,
    AbilityScoreMethod,
    AcCalcMode,
    ArmorTraining,
    HpMode,
    ProficiencyGrants,
    ability_score_improvement,
    ac_mode_eligible,
    ac_modes_from_changes,
    apply_ability_increases,
    armor_class,
    armor_speed_penalty,
    armor_training_from_changes,
    attunement_limit,
    defense_ac_bonus,
    extra_attack_count,
    has_flag,
    hit_dice_pool,
    hit_die_size,
    hit_point_bonus,
    hit_points_max,
    leveled_feature_slugs,
    proficiency_grants,
    subclass_gate_level,
    validate_ability_score_method,
    validate_increase_budget,
    weapon_proficiencies_from_changes,
)
from dnd5e_engine.rules.choices import (
    MagicInitiatePick,
    ParsedChoices,
    StrixhavenInitiatePick,
    parse_selected_choices,
)
from dnd5e_engine.rules.dice import ability_modifier, proficiency_bonus
from dnd5e_engine.rules.skills import SKILL_CODE_TO_SLUG, Skill, passive_perception
from dnd5e_engine.spellcasting import (
    SpellcastingProgression,
    derive_pact_slots,
    derive_spell_slots,
    effective_caster_level,
    multiclass_caster_level,
    slots_for_caster_level,
)
from dnd5e_engine.types.combat import SpellcastingAbility

# Long-form -> the canonical field; short-form aliases the backend cache / lib may pass.
# A plain ``dict(ABILITY_NAME_BY_CODE)`` keeps the source's Literal key/value types,
# which mypy then rejects at ``_normalize_abilities``'s ``str`` lookups (dict is
# invariant); the comprehension widens both to ``str`` at the assignment.
_ABILITY_ALIASES: dict[str, str] = {code: name for code, name in ABILITY_NAME_BY_CODE.items()}
_LONG = set(_ABILITY_ALIASES.values())


class AbilityScores(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    strength: int = 10
    dexterity: int = 10
    constitution: int = 10
    intelligence: int = 10
    wisdom: int = 10
    charisma: int = 10


class CharacterBuildSpec(BaseModel):
    """The typed input that resolves into a complete PC.

    ``classes`` is the multiclass carrier — a ``{class_slug: level}``
    map. ``class_slug`` (= the FIRST key, the primary class) and ``level`` (= the SUM
    of class levels) are kept as single-class aliases and always populated, so
    existing single-class callers (``CharacterBuildSpec(class_slug=..., level=...)``)
    keep working exactly as before.

    Caveat: ``model_copy(update=...)`` bypasses the ``mode="before"``
    validator below (Pydantic does not re-run before-validators on
    ``model_copy``), so a ``model_copy`` that changes only ``level`` or only
    ``classes`` can desync the two fields. Construct a fresh
    ``CharacterBuildSpec(...)`` instead of ``model_copy`` when changing
    either field.

    C19 derivation inputs — see ``derive_sheet``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
    species_slug: str
    class_slug: str = ""
    classes: dict[str, int] = Field(default_factory=dict)
    subclass_slug: str | None = None
    # Multiclase: la subclase de cada clase que no es la de ``subclass_slug``
    # (PHB: cada clase elige su propia subclase al llegar a su nivel).
    extra_subclass_slugs: tuple[str, ...] = ()
    level: int = Field(ge=1, le=20, default=1)
    ability_scores: AbilityScores = Field(default_factory=AbilityScores)
    equipment: tuple[str, ...] = ()
    selected_choices: tuple[str, ...] = ()
    background_slug: str | None = None
    hp_mode: HpMode = "fixed"
    # Host-recorded Hit Die results per class for ``hp_mode="rolled"``: the
    # first class records ``level - 1`` rolls (its level 1 is the maximum),
    # every other class ``level``. Recorded, never re-rolled, so a sheet
    # re-derives identically.
    hp_rolls: dict[str, tuple[int, ...]] = Field(default_factory=dict)
    # ``None`` lets derive_sheet pick the best mode the character's features and
    # worn equipment allow; a value forces that mode (SRD 5.2: "you can benefit
    # from only one at a time").
    ac_calc_mode: AcCalcMode | None = None
    attuned_items: tuple[str, ...] = ()
    ability_score_method: AbilityScoreMethod | None = None

    @model_validator(mode="before")
    @classmethod
    def _reconcile_classes(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        data = dict(data)
        classes = dict(data.get("classes") or {})
        class_slug = data.get("class_slug")
        level = data.get("level")
        if classes:
            for slug, lvl in classes.items():
                if not isinstance(lvl, int) or lvl < 1:
                    raise ValueError(
                        f"class level for {slug!r} must be a positive int, got {lvl!r}"
                    )
            total = sum(classes.values())
            primary = next(iter(classes))
            if class_slug and class_slug not in classes:
                raise ValueError(
                    f"class_slug {class_slug!r} is not one of classes {sorted(classes)}"
                )
            if level is not None and level != total:
                raise ValueError(f"level {level} does not equal the sum of classes ({total})")
            data["class_slug"] = class_slug or primary
            data["level"] = total
            data["classes"] = classes
        elif class_slug:
            data["classes"] = {class_slug: level if level is not None else 1}
        else:
            raise ValueError("CharacterBuildSpec needs class_slug or classes")
        return data


class CombatInstance(BaseModel):
    """Combat-instance values a host may pin, overriding derivation.

    Entity identity (entity_id/name) always comes from here. Character values
    such as HP, AC, attack bonus and speed may be pinned here; leaving any of
    ``hp_current``/``hp_max``/``ac``/``attack_bonus``/``base_speed`` as its
    ``None`` default lets ``build_party_member`` derive it from the build
    spec instead. Deciding by ``is None`` (rather than a
    ``model_fields_set`` sentinel) means a ``CombatInstance`` rebuilt from
    ``CombatInstance(**inst.model_dump())``, or round-tripped through JSON,
    still derives whatever it left unset. ``initiative`` is seated as given
    (``0`` by default); ``None`` lets ``start_combat`` roll it — d20 + the
    derived Dexterity modifier, plus the Proficiency Bonus for a character
    with Alert (SRD 5.2 Initiative: "every participant rolls Initiative; they
    make a Dexterity check").
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
    entity_id: str
    name: str
    hp_current: int | None = None
    hp_max: int | None = None
    ac: int | None = None
    attack_bonus: int | None = None
    base_speed: int | None = None
    initiative: int | None = 0
    zone_id: str = ""
    concentration_effect_id: str | None = None
    spell_slots: dict[int, int] = Field(default_factory=dict)
    # SRD Pact Magic — the Warlock's separately-recovering slot pool
    # ``{slot_level: count_remaining}``, spent by the orchestrator.
    pact_slots: dict[int, int] = Field(default_factory=dict)
    spells_known: tuple[str, ...] = ()


def _normalize_abilities(raw: dict[str, int]) -> AbilityScores:
    out: dict[str, int] = {}
    for k, v in raw.items():
        key = _ABILITY_ALIASES.get(k, k)
        if key not in _LONG:
            raise ValueError(f"unknown ability key: {k!r}")
        out[key] = int(v)
    return AbilityScores(**out)


def make_build_spec(
    *,
    species_slug: str,
    class_slug: str | None = None,
    level: int | None = None,
    classes: Mapping[str, int] | None = None,
    subclass_slug: str | None = None,
    extra_subclass_slugs: tuple[str, ...] = (),
    ability_scores: dict[str, int] | None = None,
    equipment: tuple[str, ...] = (),
    selected_choices: tuple[str, ...] = (),
    background_slug: str | None = None,
    hp_mode: HpMode = "fixed",
    hp_rolls: Mapping[str, Sequence[int]] | None = None,
    ac_calc_mode: AcCalcMode | None = None,
    attuned_items: tuple[str, ...] = (),
    ability_score_method: AbilityScoreMethod | None = None,
) -> CharacterBuildSpec:
    payload: dict[str, Any] = {
        "species_slug": species_slug,
        "subclass_slug": subclass_slug,
        "extra_subclass_slugs": tuple(extra_subclass_slugs),
        "ability_scores": _normalize_abilities(ability_scores or {}),
        "equipment": equipment,
        "selected_choices": selected_choices,
        "background_slug": background_slug,
        "hp_mode": hp_mode,
        "hp_rolls": {k: tuple(v) for k, v in (hp_rolls or {}).items()},
        "ac_calc_mode": ac_calc_mode,
        "attuned_items": attuned_items,
        "ability_score_method": ability_score_method,
    }
    if classes:
        payload["classes"] = dict(classes)
    if class_slug is not None:
        payload["class_slug"] = class_slug
    if level is not None:
        payload["level"] = level
    return CharacterBuildSpec(**payload)


def _progressions(
    classes: Mapping[str, int],
    loader: AssetLoader,
    subclass_slug: str | None = None,
    extra_subclass_slugs: Sequence[str] = (),
) -> dict[str, tuple[SpellcastingProgression, int]]:
    out: dict[str, tuple[SpellcastingProgression, int]] = {}
    for slug, lvl in classes.items():
        cls = loader.get_class(slug)
        if cls is None:
            raise ValueError(f"unknown class: {slug!r}")
        out[slug] = (cast(SpellcastingProgression, str(cls.spellcasting.progression)), lvl)
    for sub_slug in (subclass_slug, *extra_subclass_slugs):
        sub = loader.get_subclass(sub_slug) if sub_slug else None
        if sub is None or sub.class_identifier not in out:
            continue
        progression = str(sub.spellcasting.progression)
        level = out[sub.class_identifier][1]
        # Caballero arcano / Embaucador arcano: lanzadores de un tercio desde el nivel 3.
        if progression != "none" and level >= 3:
            out[sub.class_identifier] = (cast(SpellcastingProgression, progression), level)
    return out


def derive_multiclass_slots(
    classes: Mapping[str, int],
    *,
    loader: AssetLoader | None = None,
    subclass_slug: str | None = None,
    extra_subclass_slugs: Sequence[str] = (),
) -> dict[int, int]:
    """Multiclass Spellcasting-feature slots for a ``{class_slug: level}`` map.

    Reads each class's ``spellcasting.progression`` through ``loader`` (default:
    the configured lib loader), applies the SRD per-class rounding and looks
    the total up in the Multiclass Spellcaster table. A single-class map returns
    exactly ``derive_spell_slots(...)`` for that class.
    """
    if loader is None:
        from dnd5e_engine.lib_loader import get_lib_loader

        loader = get_lib_loader()
    progressions = _progressions(classes, loader, subclass_slug, extra_subclass_slugs)
    if getattr(loader, "edition", "2024") == "2014":
        return _slots_2014(progressions)
    return slots_for_caster_level(multiclass_caster_level(progressions))


def _slots_2014(progressions: Mapping[str, tuple[SpellcastingProgression, int]]) -> dict[int, int]:
    """PHB 2014. Con una sola clase lanzadora se usa la tabla de esa clase
    (paladín y explorador: sin espacios en el nivel 1, y nivel / 2 redondeado
    hacia arriba desde el 2). Con varias, la tabla de multiclase: niveles
    completos, la mitad de paladín y explorador redondeando hacia abajo, un
    tercio de Caballero arcano y Embaucador arcano hacia abajo, y la mitad del
    artífice hacia arriba."""
    casters = [(p, lvl) for p, lvl in progressions.values() if p not in ("none", "pact")]
    if len(casters) == 1:
        progression, level = casters[0]
        if progression == "half" and level == 1:
            return {}
        if progression == "third":
            return slots_for_caster_level(-(-level // 3))
        return slots_for_caster_level(effective_caster_level(progression, level))
    total = 0
    for progression, level in casters:
        if progression == "half":
            total += level // 2
        else:
            total += effective_caster_level(progression, level)
    return slots_for_caster_level(total)


def derive_multiclass_pact_slots(
    classes: Mapping[str, int], *, loader: AssetLoader | None = None
) -> dict[int, int]:
    """Pact Magic pool for the ``pact``-progression class levels in ``classes`` (``{}`` if none)."""
    if loader is None:
        from dnd5e_engine.lib_loader import get_lib_loader

        loader = get_lib_loader()
    pact_levels = [lvl for prog, lvl in _progressions(classes, loader).values() if prog == "pact"]
    return derive_pact_slots(sum(pact_levels)) if pact_levels else {}


_log = logging.getLogger(__name__)

_LeveledSource = tuple[Class | Subclass | Species | None, int]

# SRD 5.2 Epic Boon feats: "Epic Boon Feat (Prerequisite: Level 19+)". Two boons
# carry no level prerequisite in the dataset, so the floor comes from the
# category.
_EPIC_BOON_LEVEL: Final = 19
_MAGIC_INITIATE: Final = "magic-initiate"


class DerivedSheet(BaseModel):
    """Everything ``derive_sheet`` derives from a ``CharacterBuildSpec``.

    Vocabularies match the engine inputs a host feeds next: ability modifiers
    keyed by the long ability name (the ``AbilityScores`` fields), save
    proficiencies by 3-letter ``Ability`` code and skills by long-form slug —
    as ``PartyMemberSpec`` and ``CheckSpec`` take them.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    ability_scores: AbilityScores
    ability_modifiers: dict[AbilityName, int]
    proficiency_bonus: int
    base_speed: int
    movement_modes: CombatantMovementModes
    senses: CombatantSenses
    damage_resistances: tuple[str, ...]
    damage_immunities: tuple[str, ...]
    condition_immunities: tuple[str, ...]
    save_proficiencies: frozenset[Ability]
    skill_proficiencies: frozenset[Skill]
    skill_expertise: frozenset[Skill]
    weapon_proficiencies: frozenset[str]
    armor_training: frozenset[ArmorTraining]
    # PHB 2014: lleva puesta una armadura o un escudo sin competencia. Siempre
    # ``False`` en 2024.
    untrained_armor: bool
    passive_perception: int
    jack_of_all_trades: bool
    reliable_talent: bool
    stealth_disadvantage: bool
    extra_attack_count: int
    features: tuple[str, ...]
    feats: tuple[str, ...]
    # The ``features`` picked from feature-choice pools, and the trait choices
    # (``dr:<type>``) as Foundry trait keys.
    chosen_features: tuple[str, ...] = ()
    chosen_traits: tuple[str, ...] = ()
    # SRD 5.2 Magic Initiate: each spell the ``magic-initiate:`` tokens chose →
    # the ability that casts it, and the level 1 spells cast once per Long Rest
    # without a spell slot.
    spell_abilities: dict[str, SpellcastingAbility] = Field(default_factory=dict)
    slotless_casts: tuple[str, ...] = ()
    spell_slots: dict[int, int]
    pact_slots: dict[int, int]
    hp_max: int
    hit_dice: dict[int, int]
    ac: int
    ac_calc_mode: AcCalcMode
    # 2014: el tamaño elegido (``size:``); ``None`` si no se eligió ninguno.
    size: str | None = None


def _class_docs(classes: Mapping[str, int], loader: AssetLoader) -> dict[str, Class]:
    docs: dict[str, Class] = {}
    for slug in classes:
        cls = loader.get_class(slug)
        if cls is None:
            raise ValueError(f"unknown class: {slug!r}")
        docs[slug] = cls
    return docs


def _species(slug: str, loader: AssetLoader) -> Species:
    species = loader.get_species(slug)
    if species is None:
        raise ValueError(f"unknown species: {slug!r}")
    return species


def _subclasses(
    spec: CharacterBuildSpec, class_docs: Mapping[str, Class], loader: AssetLoader
) -> list[tuple[Subclass, int]]:
    """Each subclass and its owning class's level. SRD 5.2 grants a subclass at
    the class's ``Subclass`` advancement level, so naming one earlier is not a
    legal build; a multiclass subclass may belong to any class taken, and each
    class takes at most one (``subclass_slug`` plus ``extra_subclass_slugs``)."""
    out: list[tuple[Subclass, int]] = []
    owners: set[str] = set()
    for slug in [s for s in (spec.subclass_slug, *spec.extra_subclass_slugs) if s]:
        sub = loader.get_subclass(slug)
        if sub is None:
            raise ValueError(f"unknown subclass: {slug!r}")
        owner = sub.class_identifier
        if owner not in spec.classes:
            raise ValueError(
                f"subclass {slug!r} is not a subclass of any of {sorted(spec.classes)}"
            )
        if owner in owners:
            raise ValueError(f"two subclasses for {owner!r}: a class takes only one")
        owners.add(owner)
        gate = subclass_gate_level(class_docs[owner])
        level = spec.classes[owner]
        if gate is not None and level < gate:
            raise ValueError(f"subclass {slug!r} needs {owner} level {gate}; the build has {level}")
        out.append((sub, level))
    return out


def _always_on_changes(features: Sequence[str], loader: AssetLoader) -> list[PassiveEffectChange]:
    """Changes of every always-on passive effect (``transfer`` and not
    ``disabled``) on the character's features. An unresolved slug is logged and
    skipped: a dataset gap must not block a sheet."""
    changes: list[PassiveEffectChange] = []
    for slug in features:
        feature = loader.get_feature(slug)
        if feature is None:
            _log.warning(
                "derive_sheet: granted feature slug did not resolve to a canonical "
                "feature; skipping",
                extra={"granted_feature_slug": slug},
            )
            continue
        for passive in feature.passive_effects:
            if passive.transfer and not passive.disabled:
                changes.extend(passive.changes)
    return changes


def _hit_points(
    spec: CharacterBuildSpec,
    die_sizes: Mapping[str, int],
    con_modifier: int,
    changes: Sequence[PassiveEffectChange],
) -> int:
    if spec.hp_mode == "fixed" and spec.hp_rolls:
        raise ValueError("hp_rolls given with hp_mode='fixed'; set hp_mode='rolled' to use them")
    rolls = spec.hp_rolls if spec.hp_mode == "rolled" else None
    return hit_points_max(spec.classes, die_sizes, con_modifier, rolls=rolls) + hit_point_bonus(
        changes, total_level=spec.level, classes=spec.classes
    )


def _background(slug: str | None, loader: AssetLoader) -> Background | None:
    if slug is None:
        return None
    background = loader.get_background(slug)
    if background is None:
        raise ValueError(f"unknown background: {slug!r}")
    return background


def _background_feats(background: Background | None, loader: AssetLoader) -> list[str]:
    """The background's feat — SRD 5.2: "A background gives your character a
    specified Origin feat"."""
    if background is None or not background.starting_feat_slug:
        return []
    if loader.get_feat(background.starting_feat_slug) is None:
        raise ValueError(
            f"background {background.slug!r} grants unknown feat {background.starting_feat_slug!r}"
        )
    return [background.starting_feat_slug]


def _skills(
    grants: ProficiencyGrants,
    background: Background | None,
    choices: ParsedChoices,
    from_features: frozenset[Skill] = frozenset(),
) -> tuple[frozenset[Skill], frozenset[Skill]]:
    skills = set(grants.skills) | set(choices.skills) | from_features
    if background is not None:
        skills |= {
            SKILL_CODE_TO_SLUG[c] for c in background.skill_proficiencies if c in SKILL_CODE_TO_SLUG
        }
    for skill in choices.expertise:
        if skill not in skills:
            raise ValueError(f"Expertise in {skill} needs proficiency in {skill}")
    return frozenset(skills), frozenset(choices.expertise)


def _choice_options(level_sources: Sequence[_LeveledSource]) -> dict[str, str]:
    """Every option of every feature-choice pool the build has reached (a pool
    opens at its first schedule level with a non-zero count) and every optional
    grant at or below its source's level → its ref type."""
    options: dict[str, str] = {}
    for source, level in level_sources:
        if source is None:
            continue
        for choice in source.feature_choices:
            if any(step.count > 0 and step.level <= level for step in choice.schedule):
                for option in choice.pool:
                    options.setdefault(option.slug, option.ref_type)
        for grant in source.granted_features:
            if grant.optional and grant.level <= level:
                options.setdefault(grant.slug, grant.ref_type)
    return options


def _trait_choices(
    tokens: Sequence[str], species: Species, level_sources: Sequence[_LeveledSource] = ()
) -> tuple[str, ...]:
    """The trait choices ``tokens`` pick, checked against the trait choice pools
    of the species (SRD 5.2 Dragonborn, Damage Resistance: "You have Resistance
    to the damage type determined by your Draconic Ancestry trait") and of the
    classes and subclass at the levels reached (Draconic Sorcery's Elemental
    Affinity): each token in a pool, no more than its count."""
    pools = [
        (choice.get("count", 1), set(choice.get("pool", ())))
        for entry in species.advancement
        if entry.type == "Trait"
        for choice in entry.configuration.get("choices", ())
        if any(str(p).startswith("dr:") for p in choice.get("pool", ()))
    ]
    for source, level in level_sources:
        if source is None or source is species:
            continue
        pools += [
            (choice.get("count", 1), set(choice.get("pool", ())))
            for entry in source.advancement
            if entry.type == "Trait" and entry.level <= level
            for choice in entry.configuration.get("choices", ())
            if any(str(p).startswith("dr:") for p in choice.get("pool", ()))
        ]
    for token in tokens:
        if not any(token in pool for _, pool in pools):
            raise ValueError(
                f"selected_choices token {token!r} is not a trait choice of the species"
            )
    remaining = list(tokens)
    for count, pool in pools:
        picked = [t for t in remaining if t in pool][:count]
        for t in picked:
            remaining.remove(t)
    if remaining:
        allowed = sum(count for count, _ in pools)
        raise ValueError(f"selected_choices picks {list(tokens)} where the build allows {allowed}")
    return tuple(tokens)


def _split_picks(picks: Sequence[str], options: Mapping[str, str]) -> tuple[list[str], list[str]]:
    features: list[str] = []
    feats: list[str] = []
    for slug in picks:
        ref_type = options.get(slug)
        if ref_type is None:
            raise ValueError(
                f"selected_choices pick {slug!r} is not an option of any feature choice "
                "this build has reached"
            )
        (feats if ref_type == "feat" else features).append(slug)
    return features, feats


def _asi_slot(
    kind: str,
    class_slug: str,
    level: int,
    spec: CharacterBuildSpec,
    class_docs: Mapping[str, Class],
    used: set[tuple[str, int]],
) -> AdvancementEntry:
    token = f"{kind}:{class_slug}:{level}"
    if class_slug not in spec.classes:
        raise ValueError(
            f"{token}: {class_slug!r} is not one of the build's classes {sorted(spec.classes)}"
        )
    if level > spec.classes[class_slug]:
        raise ValueError(
            f"{token} needs {class_slug} level {level}; the build has {spec.classes[class_slug]}"
        )
    entry = ability_score_improvement(class_docs[class_slug], level)
    if entry is None:
        raise ValueError(
            f"{token}: there is no Ability Score Improvement at {class_slug} level {level}"
        )
    if (class_slug, level) in used:
        raise ValueError(
            f"the Ability Score Improvement at {class_slug} level {level} is already used"
        )
    used.add((class_slug, level))
    return entry


def _ability_scores(
    spec: CharacterBuildSpec,
    choices: ParsedChoices,
    class_docs: Mapping[str, Class],
    background: Background | None,
    used: set[tuple[str, int]],
) -> dict[AbilityName, int]:
    """Base scores, the background adjustment, then each ASI in token order."""
    scores = cast(dict[AbilityName, int], spec.ability_scores.model_dump())
    if spec.ability_score_method is not None:
        validate_ability_score_method(scores, spec.ability_score_method)
    if choices.background is not None:
        if background is None:
            raise ValueError("a background: choice needs background_slug")
        options = background.ability_options
        source = f"background {background.slug!r}"
        validate_increase_budget(
            choices.background,
            allowed={ABILITY_NAME_BY_CODE[code] for code in options.options},
            points=options.points,
            cap=options.cap,
            source=source,
        )
        scores = apply_ability_increases(scores, choices.background, source=source)
    all_names = set(ABILITY_NAME_BY_CODE.values())
    for pick in choices.asis:
        config = _asi_slot("asi", pick.class_slug, pick.level, spec, class_docs, used).configuration
        locked = {
            ABILITY_NAME_BY_CODE[c] for c in config.get("locked") or () if c in ABILITY_NAME_BY_CODE
        }
        source = f"asi:{pick.class_slug}:{pick.level}"
        validate_increase_budget(
            pick.increases,
            allowed=all_names - locked,
            points=int(config.get("points") or 0),
            cap=int(config.get("cap") or 2),
            source=source,
        )
        scores = apply_ability_increases(scores, pick.increases, source=source)
    return scores


def _equipped_item_changes(
    spec: CharacterBuildSpec, loader: AssetLoader
) -> list[PassiveEffectChange]:
    """Modo 2014: los efectos pasivos de los objetos equipados (los que piden
    sintonía, solo si están sintonizados): Anillo y Capa de protección,
    Guanteletes de poder de ogro, Cinturón de fuerza de gigante, anillos de
    resistencia, Brazales de defensa... En 2024 el motor original no los
    aplica en la hoja, así que se deja igual."""
    if getattr(loader, "edition", "2024") != "2014":
        return []
    changes: list[PassiveEffectChange] = []
    for slug in spec.equipment:
        item = loader.get_item(slug)
        if item is None or (item.requires_attunement and slug not in spec.attuned_items):
            continue
        for passive in item.passive_effects:
            if passive.transfer and not passive.disabled:
                changes.extend(passive.changes)
    return changes


_ITEM_ABILITY_KEY = re.compile(r"^system\.abilities\.(str|dex|con|int|wis|cha)\.value$")


def _item_ability_scores(
    scores: dict[AbilityName, int], changes: Sequence[PassiveEffectChange]
) -> dict[AbilityName, int]:
    """Características que fijan o suben los objetos: ``upgrade`` (Guanteletes
    de poder de ogro: FUE 19 si era menor), ``override`` y ``add`` (Piedra
    Ioun: +2, hasta 20)."""
    out = dict(scores)
    for change in changes:
        match = _ITEM_ABILITY_KEY.match(change.key)
        if match is None:
            continue
        try:
            value = int(str(change.value).lstrip("+"))
        except ValueError:
            continue
        name = ABILITY_NAME_BY_CODE[cast(Ability, match.group(1))]
        if change.mode == 4:
            out[name] = max(out[name], value)
        elif change.mode == 5:
            out[name] = value
        elif change.mode == 2:
            out[name] = min(20, out[name] + value) if out[name] < 20 else out[name]
    return out


def _item_ac_bonus(changes: Sequence[PassiveEffectChange]) -> int:
    """``system.attributes.ac.bonus`` de los objetos (Anillo de protección +1,
    Brazales de defensa +2)."""
    total = 0
    for change in changes:
        if change.key == "system.attributes.ac.bonus" and change.mode == 2:
            try:
                total += int(str(change.value).lstrip("+"))
            except ValueError:
                continue
    return total


_UNARMORED_BASE: Final[dict[str, int]] = {"default": 10, "mage_armor": 13}


def _item_unarmored_base_bonus(
    changes: Sequence[PassiveEffectChange], mode: AcCalcMode, body: Armor | None
) -> int:
    """Objetos que fijan la CA base sin armadura (``system.attributes.ac.armor``
    modo 5, por ejemplo la Túnica del archimago: 15 + DES). Suma lo que esa
    base supera a la actual (10 + DES, o 13 + DES con Armadura de mago)."""
    if body is not None or mode not in _UNARMORED_BASE:
        return 0
    best = 0
    for change in changes:
        if change.key == "system.attributes.ac.armor" and change.mode == 5:
            try:
                best = max(best, int(str(change.value)))
            except ValueError:
                continue
    return max(0, best - _UNARMORED_BASE[mode])


def _feat_hp_bonus(feats: Sequence[str], level: int) -> int:
    """Dotes que suben los PG máximos: Duro (``tough``), +2 por nivel."""
    return 2 * level if "tough" in feats else 0


def _feat_speed_bonus(feats: Sequence[str]) -> int:
    """Dotes que suben la velocidad: Móvil (``mobile``, PHB 2014), +10 pies."""
    return 10 if "mobile" in feats else 0


def _racial_increases_2014(
    scores: dict[AbilityName, int],
    species: Species,
    loader: AssetLoader,
    choices: ParsedChoices,
) -> dict[AbilityName, int]:
    """PHB 2014: la raza suma puntos fijos a las características (enano de las
    colinas +2 CON +1 SAB…), sin pasar de 20, más los puntos a elección
    (``species:<car>+1,<car>+1``: semielfo, humano variante, razas de
    Mordenkainen…) dentro del presupuesto de la raza (``points`` / ``cap``), en
    características que no tengan ya un fijo. Solo con un corpus 2014; en 2024
    las características suben por el trasfondo."""
    if getattr(loader, "edition", "2024") != "2014":
        if choices.species is not None:
            raise ValueError("a species: choice is a 2014 rule (race ability increases)")
        return scores
    out = dict(scores)
    points, cap, fixed_names = 0, 0, set()
    for entry in species.advancement:
        if entry.type != "AbilityScoreImprovement":
            continue
        config = entry.configuration or {}
        points += int(config.get("points") or 0)
        cap = max(cap, int(config.get("cap") or 0))
        for code, amount in (config.get("fixed") or {}).items():
            name = ABILITY_NAME_BY_CODE.get(code)
            if name is not None and amount:
                fixed_names.add(name)
                out[name] = min(20, out[name] + int(amount))
    if choices.species is not None:
        source = f"species {species.slug!r}"
        validate_increase_budget(
            choices.species,
            allowed=set(ABILITY_NAME_BY_CODE.values()) - fixed_names,
            points=points,
            cap=cap,
            source=source,
        )
        for name, amount in choices.species.items():
            out[name] = min(20, out[name] + amount)
    return out


# PHB 2014 humano variante y linaje personalizado de Tasha: una dote en el nivel 1.
_CUSTOM_LINEAGE: Final = "custom-lineage-tce"
_SPECIES_WITH_FEAT_2014: Final = frozenset({"variant-human", _CUSTOM_LINEAGE})


_ABILITY_ES: Final[dict[str, AbilityName]] = {
    "FUE": "strength",
    "DES": "dexterity",
    "CON": "constitution",
    "INT": "intelligence",
    "SAB": "wisdom",
    "CAR": "charisma",
}
_HALF_FEAT = re.compile(
    r"^\+1 ((?:FUE|DES|CON|INT|SAB|CAR)(?:(?:, | o )(?:FUE|DES|CON|INT|SAB|CAR))*)\."
)
_HALF_FEAT_ANY = re.compile(r"^\+1 a una característica")


def _half_feat_options(description: str) -> tuple[AbilityName, ...]:
    """Las características a las que una "media dote" 2014 suma +1, leídas de la
    descripción propia (``+1 FUE o DES.``; ``+1 a una característica``)."""
    if _HALF_FEAT_ANY.match(description):
        return tuple(_ABILITY_ES.values())
    match = _HALF_FEAT.match(description)
    if match is None:
        return ()
    return tuple(_ABILITY_ES[c] for c in re.split(r", | o ", match.group(1)))


def _half_feat_increases_2014(
    scores: dict[AbilityName, int],
    feats: Sequence[str],
    choices: ParsedChoices,
    loader: AssetLoader,
) -> dict[AbilityName, int]:
    """PHB 2014: las "medias dotes" (Atleta, Resiliente, Observador…) suben en 1
    una característica, hasta 20. Si la dote deja elegir, la elección va en
    ``feat-ability:<dote>:<característica>``."""
    if getattr(loader, "edition", "2024") != "2014":
        return scores
    out = dict(scores)
    for slug in feats:
        feat = loader.get_feat(slug)
        options = _half_feat_options(feat.description) if feat is not None else ()
        if not options:
            continue
        chosen = choices.feat_abilities.get(slug)
        if chosen is None and len(options) == 1:
            chosen = options[0]
        if chosen is None or chosen not in options:
            raise ValueError(
                f"feat {slug!r} gives +1 to one of {list(options)}: add a "
                f"feat-ability:{slug}:<ability> token"
            )
        out[chosen] = min(20, out[chosen] + 1)
    for slug in choices.feat_abilities:
        if slug not in feats:
            raise ValueError(f"feat-ability:{slug}: the build does not take that feat")
    return out


def _resilient_saves_2014(
    feats: Sequence[str], choices: ParsedChoices, loader: AssetLoader
) -> frozenset[Ability]:
    """Resiliente (PHB 2014): competencia en las salvaciones de la característica
    elegida (``feat-ability:resilient:<característica>``)."""
    if getattr(loader, "edition", "2024") != "2014" or "resilient" not in feats:
        return frozenset()
    chosen = choices.feat_abilities.get("resilient")
    codes = {name: code for code, name in ABILITY_NAME_BY_CODE.items()}
    return frozenset({codes[chosen]}) if chosen else frozenset()


def _feat_passive_bonus_2014(feats: Sequence[str], loader: AssetLoader) -> int:
    """Observador (PHB 2014): +5 a la Percepción pasiva."""
    if getattr(loader, "edition", "2024") != "2014":
        return 0
    return 5 if "observant" in feats else 0


def _medium_armor_master_2014(
    feats: Sequence[str],
    body: Armor | None,
    modifiers: Mapping[AbilityName, int],
    loader: AssetLoader,
) -> int:
    """Maestro en armaduras medias (PHB 2014): con armadura media suma hasta +3
    de DES en lugar de +2."""
    if getattr(loader, "edition", "2024") != "2014" or "medium-armor-master" not in feats:
        return 0
    if body is None or body.armor_category != "medium" or body.dex_bonus_max != 2:
        return 0
    return 1 if modifiers["dexterity"] >= 3 else 0


_SIZE_CODES: Final = {"small": "sm", "medium": "med"}


def _check_race_picks(species: Species, choices: ParsedChoices, loader: AssetLoader) -> None:
    """2014: el tamaño, las armas o herramientas y la visión en la oscuridad que
    se eligen tienen que ser una opción de la raza. No elegir está permitido."""
    if not choices.race_picks:
        return
    if not _is_2014(loader):
        raise ValueError("size:, weapon:, tool: and darkvision: choices are 2014 only")
    sizes = {
        s
        for entry in species.advancement
        if entry.type == "Size"
        for s in entry.configuration.get("sizes", ())
    }
    if choices.size is not None and (len(sizes) < 2 or _SIZE_CODES[choices.size] not in sizes):
        raise ValueError(f"species {species.slug!r} does not choose its size")
    if choices.darkvision is not None and species.slug != _CUSTOM_LINEAGE:
        raise ValueError(f"species {species.slug!r} does not choose darkvision")
    count, pool = 0, set[str]()
    for entry in species.advancement:
        if entry.type != "Trait":
            continue
        for choice in entry.configuration.get("choices", ()):
            if any(str(p).startswith("weapon:") for p in choice.get("pool", ())):
                count += int(choice.get("count", 1))
                pool |= {str(p) for p in choice["pool"]}
    weapons = {p.rpartition(":")[2] for p in pool if p.startswith("weapon:")}
    bad = [w for w in choices.weapons if w not in weapons]
    if choices.tools and "tool:*" not in pool:
        bad += choices.tools
    if bad:
        raise ValueError(f"species {species.slug!r} does not offer proficiency in {bad}")
    if len(choices.weapons) + len(choices.tools) > count:
        raise ValueError(f"species {species.slug!r} chooses {count} weapon or tool proficiencies")


def _species_feat_2014(species: Species, choices: ParsedChoices, loader: AssetLoader) -> list[str]:
    """La dote de raza (``species-feat:<dote>``) del humano variante o el
    linaje personalizado (PHB 2014 / Tasha)."""
    if choices.species_feat is None:
        return []
    if species.slug not in _SPECIES_WITH_FEAT_2014:
        raise ValueError(f"species {species.slug!r} grants no feat (species-feat: token)")
    if loader.get_feat(choices.species_feat) is None:
        raise ValueError(f"unknown feat: {choices.species_feat!r}")
    return [choices.species_feat]


def _asi_level_feats(
    spec: CharacterBuildSpec,
    choices: ParsedChoices,
    class_docs: Mapping[str, Class],
    used: set[tuple[str, int]],
    owned: set[str],
    loader: AssetLoader,
) -> list[str]:
    feats: list[str] = []
    for pick in choices.feats:
        _asi_slot("feat", pick.class_slug, pick.level, spec, class_docs, used)
        if pick.feat_slug == "ability-score-improvement":
            raise ValueError(
                f"feat:{pick.class_slug}:{pick.level}:ability-score-improvement: use an "
                "asi:<class>:<level>:<ability>+<n> token to take Ability Score Improvement, "
                "not a feat: token"
            )
        feat = loader.get_feat(pick.feat_slug)
        if feat is None:
            raise ValueError(f"unknown feat: {pick.feat_slug!r}")
        # The highest character level the build can have had when it reached
        # this class level: every level it took afterwards was in another class.
        taken_at = spec.level - (spec.classes[pick.class_slug] - pick.level)
        if feat.category is FeatCategory.EPIC_BOON and taken_at < _EPIC_BOON_LEVEL:
            raise ValueError(
                f"feat {feat.slug!r} is an Epic Boon and needs character level "
                f"{_EPIC_BOON_LEVEL}; feat:{pick.class_slug}:{pick.level} is taken at "
                f"character level {taken_at} at most"
            )
        for prerequisite in feat.prerequisites:
            if prerequisite.level is not None and taken_at < prerequisite.level:
                raise ValueError(
                    f"feat {feat.slug!r} needs character level {prerequisite.level}; "
                    f"feat:{pick.class_slug}:{pick.level} is taken at character level "
                    f"{taken_at} at most"
                )
            missing = sorted(set(prerequisite.feats) - owned)
            if missing:
                raise ValueError(f"feat {feat.slug!r} needs {missing}")
        feats.append(feat.slug)
    return feats


def _check_repeats(feats: Sequence[str], loader: AssetLoader) -> None:
    """SRD 5.2: "A feat can be taken only once unless its description states
    otherwise in a "Repeatable" subsection" (``Feat.repeatable``)."""
    for slug in sorted({slug for slug in feats if feats.count(slug) > 1}):
        feat = loader.get_feat(slug)
        if feat is None or not feat.repeatable:
            raise ValueError(
                f"feat {slug!r} is not repeatable; the build takes it {feats.count(slug)} times"
            )


# PHB 2014 Magic Initiate: "Your spellcasting ability for these spells
# depends on the class you chose: Charisma for bard, sorcerer, or warlock;
# Wisdom for cleric or druid; or Intelligence for wizard."
_MAGIC_INITIATE_ABILITY_2014: Final[dict[str, str]] = {
    "bard": "cha",
    "sorcerer": "cha",
    "warlock": "cha",
    "cleric": "wis",
    "druid": "wis",
    "wizard": "int",
}


def _check_magic_initiate_list(pick: MagicInitiatePick, edition: str) -> None:
    if edition == "2014":
        want = _MAGIC_INITIATE_ABILITY_2014[pick.spell_list]
        if pick.ability != want:
            raise ValueError(
                f"Magic Initiate (2014): the {pick.spell_list} list casts with {want}, "
                f"not {pick.ability}"
            )
    elif pick.spell_list not in ("cleric", "druid", "wizard"):
        raise ValueError(
            f"Magic Initiate: the spell list is cleric, druid or wizard, not {pick.spell_list!r}"
        )


def _magic_initiate_spells(
    picks: Sequence[MagicInitiatePick], feats: Sequence[str], loader: AssetLoader
) -> tuple[dict[str, SpellcastingAbility], tuple[str, ...]]:
    """SRD 5.2 Magic Initiate: "You learn two cantrips of your choice ...
    Intelligence, Wisdom, or Charisma is your spellcasting ability for this
    feat's spells"; "Choose a level 1 spell ... You can cast it once without a
    spell slot". One ``magic-initiate:`` token per Magic Initiate the build
    takes; one without a token has no spells chosen yet. Returns each chosen
    spell's ability and the level 1 spells cast without a slot. Each spell must
    be on the chosen class's list (``dnd5e_srd_data.listas_conjuros``)."""
    taken = feats.count(_MAGIC_INITIATE)
    if len(picks) > taken:
        raise ValueError(
            f"selected_choices has {len(picks)} magic-initiate: tokens but the build "
            f"takes Magic Initiate {taken} times"
        )
    abilities: dict[str, SpellcastingAbility] = {}
    edition = str(getattr(loader, "edition", "2024"))
    lists = listas_conjuros(edition)
    for pick in picks:
        _check_magic_initiate_list(pick, edition)
        on_list = lists.get(pick.spell_list)
        for slug, level in ((pick.cantrips[0], 0), (pick.cantrips[1], 0), (pick.spell, 1)):
            spell = loader.get_spell(slug)
            if spell is None:
                raise ValueError(f"unknown spell: {slug!r}")
            # Homebrew spells (hb-) are on no list: the host vouches for them.
            if on_list is not None and slug not in on_list and not slug.startswith("hb-"):
                raise ValueError(
                    f"Magic Initiate: {slug!r} is not on the {pick.spell_list} spell list"
                )
            if spell.level != level:
                want = "a cantrip" if level == 0 else "a level 1 spell"
                got = "a cantrip" if spell.level == 0 else f"a level {spell.level} spell"
                raise ValueError(f"Magic Initiate: {slug!r} is {got}, not {want}")
            abilities[slug] = pick.ability
    return abilities, tuple(pick.spell for pick in picks)


# Strixhaven: A Curriculum of Chaos, Strixhaven Initiate: the cantrips each
# college offers, and the two class spell lists its level 1 spell comes from.
_STRIXHAVEN_CANTRIPS: Final[dict[str, frozenset[str]]] = {
    "lorehold": frozenset({"light", "sacred-flame", "thaumaturgy"}),
    "prismari": frozenset({"fire-bolt", "prestidigitation", "ray-of-frost"}),
    "quandrix": frozenset({"druidcraft", "guidance", "mage-hand"}),
    "silverquill": frozenset({"sacred-flame", "thaumaturgy", "vicious-mockery"}),
    "witherbloom": frozenset({"chill-touch", "druidcraft", "spare-the-dying"}),
}
_STRIXHAVEN_LISTS: Final[dict[str, tuple[str, str]]] = {
    "lorehold": ("cleric", "wizard"),
    "prismari": ("bard", "sorcerer"),
    "quandrix": ("druid", "wizard"),
    "silverquill": ("bard", "cleric"),
    "witherbloom": ("druid", "wizard"),
}


def _strixhaven_initiate_spells(
    picks: Sequence[StrixhavenInitiatePick],
    feats: Sequence[str],
    loader: AssetLoader,
    abilities: dict[str, SpellcastingAbility],
) -> tuple[str, ...]:
    """2014 Strixhaven Initiate: two of the college's cantrips and one level 1
    spell, cast with Intelligence, Wisdom or Charisma; the level 1 spell once
    per Long Rest without a slot. Adds the spells to ``abilities`` and returns
    the slotless ones. Each token needs its college's feat in the build."""
    for pick in picks:
        feat = f"strixhaven-initiate-{pick.college}"
        if pick.college not in _STRIXHAVEN_CANTRIPS:
            raise ValueError(f"Strixhaven Initiate: unknown college {pick.college!r}")
        if feat not in feats:
            raise ValueError(f"selected_choices names {feat!r} spells but the build lacks it")
        offered = _STRIXHAVEN_CANTRIPS[pick.college]
        for slug, level in ((pick.cantrips[0], 0), (pick.cantrips[1], 0), (pick.spell, 1)):
            if level == 0 and slug not in offered:
                raise ValueError(
                    f"Strixhaven Initiate ({pick.college}): {slug!r} is not one of "
                    f"{sorted(offered)}"
                )
            spell = loader.get_spell(slug)
            if spell is None:
                raise ValueError(f"unknown spell: {slug!r}")
            if spell.level != level:
                raise ValueError(f"Strixhaven Initiate: {slug!r} is not a level {level} spell")
            if level == 1:
                listas = listas_conjuros("2014")
                a, b = _STRIXHAVEN_LISTS[pick.college]
                if slug not in listas.get(a, ()) and slug not in listas.get(b, ()):
                    raise ValueError(
                        f"Strixhaven Initiate ({pick.college}): {slug!r} is not on the "
                        f"{a} or {b} spell list"
                    )
            if slug in abilities and abilities[slug] != pick.ability:
                raise ValueError(f"{slug!r} is chosen twice with different abilities")
            abilities[slug] = pick.ability
    taken = {pick.college for pick in picks}
    if len(taken) != len(picks):
        raise ValueError("selected_choices repeats a Strixhaven Initiate college")
    return tuple(pick.spell for pick in picks)


# 2014: dotes y dones que dan conjuros fijos. Cada entrada: los trucos, los
# conjuros que se lanzan una vez por descanso largo sin espacio y la
# característica fija (None = la de ``feat-ability:<dote>:<característica>``).
_FEAT_SPELLS_2014: Final[
    dict[str, tuple[tuple[str, ...], tuple[str, ...], SpellcastingAbility | None]]
] = {
    "fey-touched": ((), ("misty-step",), None),
    "shadow-touched": ((), ("invisibility",), None),
    "telepathic": ((), ("detect-thoughts",), None),
    "telekinetic": (("mage-hand",), (), None),
    "wood-elf-magic": ((), ("longstrider", "pass-without-trace"), "wis"),
    "drow-high-magic": ((), ("levitate", "dispel-magic"), "cha"),
    "svirfneblin-magic-scag": ((), ("blindness-deafness", "blur", "disguise-self"), "int"),
    "gift-of-the-metallic-dragon": ((), ("cure-wounds",), None),
    "draconic-gift-psionic-reach": ((), ("telekinesis",), None),
}

# 2014: resistencias y sentidos que dan los dones (Fizban, Theros).
_FEAT_RESISTANCES_2014: Final[dict[str, tuple[str, ...]]] = {
    "draconic-gift-scaled-toughness": ("slashing", "piercing"),
    "draconic-gift-psionic-reach": ("psychic",),
    "supernatural-gift-anvilwrought": ("poison",),
    "supernatural-gift-inscrutable": ("psychic",),
    "supernatural-gift-nyxborn": ("necrotic", "radiant"),
}
_FEAT_BLINDSIGHT_2014: Final[dict[str, int]] = {"draconic-gift-draconic-senses": 10}


def _gifts_2014(choices: ParsedChoices, loader: AssetLoader) -> list[str]:
    """2014: los dones (``gift:<dote>``) los da el DM o la ambientación (dones
    dracónicos de Fizban, dones sobrenaturales de Theros); no ocupan una mejora
    de característica ni piden nivel."""
    if not choices.gifts:
        return []
    if getattr(loader, "edition", "2024") != "2014":
        raise ValueError("gift: tokens are 2014 only")
    for slug in choices.gifts:
        feat = loader.get_feat(slug)
        if feat is None or feat.category is not FeatCategory.EPIC_BOON:
            raise ValueError(f"gift:{slug}: not a gift")
    return list(choices.gifts)


def _feat_spells_2014(
    feats: Sequence[str],
    choices: ParsedChoices,
    loader: AssetLoader,
    abilities: dict[str, SpellcastingAbility],
) -> tuple[str, ...]:
    """Suma a ``abilities`` los conjuros fijos de las dotes 2014 tomadas y
    devuelve los que se lanzan sin espacio. Una dote cuya característica se
    elige no da conjuros hasta que la elección está en ``feat-ability:``."""
    if getattr(loader, "edition", "2024") != "2014":
        return ()
    codes = {name: code for code, name in ABILITY_NAME_BY_CODE.items()}
    slotless: list[str] = []
    for slug in dict.fromkeys(feats):
        if slug not in _FEAT_SPELLS_2014:
            continue
        cantrips, once, fixed = _FEAT_SPELLS_2014[slug]
        chosen = choices.feat_abilities.get(slug)
        ability = fixed or (codes[chosen] if chosen else None)
        if ability not in ("int", "wis", "cha"):
            continue
        for spell in (*cantrips, *once):
            if loader.get_spell(spell) is not None:
                abilities.setdefault(spell, ability)
        slotless.extend(s for s in once if loader.get_spell(s) is not None)
    return tuple(slotless)


def _subclass_spells_2014(
    subclasses: Sequence[tuple[Subclass, int]],
    picks: Sequence[str],
    class_docs: Mapping[str, Class],
    loader: AssetLoader,
    abilities: dict[str, SpellcastingAbility],
) -> None:
    """2014: los conjuros que da la subclase (de dominio, de juramento, de
    círculo, los del explorador y el hechicero de los libros) se suman a
    ``abilities`` con la característica de la clase, según los niveles en ella.
    Uno que ya dio una dote conserva la característica de la dote."""
    for sub, level in subclasses:
        cls = class_docs.get(sub.class_identifier)
        ability = cls.spellcasting.ability if cls is not None else ""
        if ability not in ("int", "wis", "cha"):
            continue
        for slug in conjuros_siempre("2014", sub.slug, level, picks):
            if loader.get_spell(slug) is not None:
                abilities.setdefault(slug, ability)


# 2014: opciones de subclase que el motor lee como ``chosen_traits``.
_PICK_TRAITS_2014: Final[dict[str, str]] = {
    "the-genie-dao": "genie:dao",
    "the-genie-djinni": "genie:djinni",
    "the-genie-efreeti": "genie:efreeti",
    "the-genie-marid": "genie:marid",
    "totem-spirit-bear": "totem:bear",
    "totem-spirit-eagle": "totem:eagle",
    "totem-spirit-elk": "totem:elk",
    "totem-spirit-tiger": "totem:tiger",
    "totem-spirit-wolf": "totem:wolf",
}


def _feat_traits_2014(
    feats: Sequence[str], loader: AssetLoader
) -> tuple[tuple[str, ...], int | None]:
    """Resistencias y visión ciega que dan los dones 2014 tomados."""
    if getattr(loader, "edition", "2024") != "2014":
        return (), None
    resist = [t for slug in feats for t in _FEAT_RESISTANCES_2014.get(slug, ())]
    blind = [_FEAT_BLINDSIGHT_2014[slug] for slug in feats if slug in _FEAT_BLINDSIGHT_2014]
    return tuple(resist), max(blind) if blind else None


def _with_blindsight(senses: CombatantSenses, feet: int | None) -> CombatantSenses:
    if feet is None or (senses.blindsight or 0) >= feet:
        return senses
    return senses.model_copy(update={"blindsight": feet})


def _with_darkvision(senses: CombatantSenses, feet: int | None) -> CombatantSenses:
    if feet is None or (senses.darkvision or 0) >= feet:
        return senses
    return senses.model_copy(update={"darkvision": feet})


# Alas que no sostienen armadura media ni pesada (Buhónido, Hada, Aarakocra:
# "no podés volar con armadura mediana o pesada").
_FLIGHT_WITHOUT_HEAVY_ARMOR: Final = frozenset({"owlin-scc", "fairy-motm", "aarakocra-motm"})


def _movement_modes(
    species: Species, passive: CombatantMovementModes, body: Armor | None
) -> CombatantMovementModes:
    """The species' own climb/swim/fly/burrow speeds folded with those its
    features and items grant (the higher wins). A species whose wings can't
    bear medium or heavy armor loses its own flight while wearing it."""
    own = species.movement
    grounded = (
        species.slug in _FLIGHT_WITHOUT_HEAVY_ARMOR
        and body is not None
        and body.armor_category in ("medium", "heavy")
    )
    modes: dict[str, int | None] = {}
    for mode in ("climb", "swim", "fly", "burrow"):
        base = None if mode == "fly" and grounded else getattr(own, mode)
        speeds = [v for v in (base, getattr(passive, mode)) if v]
        modes[mode] = max(speeds) if speeds else None
    return CombatantMovementModes(**modes)


@dataclass(frozen=True)
class _Worn:
    body: Armor | None
    body_bonus: int
    shield: Armor | None
    shield_bonus: int


_DWARVES_2014: Final = frozenset(
    {"hill-dwarf", "mountain-dwarf", "duergar-scag", "mark-of-warding-eberron"}
)


class _Wearing(TypedDict):
    body_category: str | None
    shield: bool


def _is_2014(loader: AssetLoader) -> bool:
    return getattr(loader, "edition", "2024") == "2014"


def _attuned(
    spec: CharacterBuildSpec,
    loader: AssetLoader,
    changes: Sequence[PassiveEffectChange],
    features: Sequence[str],
) -> frozenset[str]:
    attuned = spec.attuned_items
    if len(set(attuned)) != len(attuned):
        raise ValueError(f"attuned_items repeats an item: {sorted(attuned)}")
    limit = attunement_limit(changes)
    if _is_2014(loader):
        limit = sheet_2014.attunement_limit(features, limit)
    if len(attuned) > limit:
        raise ValueError(
            f"attuned_items has {len(attuned)} items; SRD 5.2 allows no more than {limit}"
        )
    for slug in attuned:
        if slug not in spec.equipment:
            raise ValueError(f"attuned item {slug!r} is not in equipment")
        item = loader.get_item(slug)
        if item is None:
            raise ValueError(f"unknown item: {slug!r}")
        if not item.requires_attunement:
            raise ValueError(f"{slug!r} does not require attunement")
    return frozenset(attuned)


def _worn(
    spec: CharacterBuildSpec,
    loader: AssetLoader,
    training: frozenset[ArmorTraining],
    changes: Sequence[PassiveEffectChange],
    features: Sequence[str] = (),
) -> _Worn:
    """Worn body armor and wielded Shield. SRD 5.2: "A creature can wear only one
    suit of armor at a time and wield only one Shield at a time"; "You gain the
    Armor Class benefit of a Shield only if you have training with it". A magic
    bonus counts once the item is attuned, when it requires attunement. PHB
    2014: el escudo suma igual sin competencia; el castigo es otro
    (``DerivedSheet.untrained_armor``)."""
    attuned = _attuned(spec, loader, changes, features)
    body: list[Armor] = []
    shields: list[Armor] = []
    for slug in spec.equipment:
        armor = loader.get_armor(slug)
        if armor is not None:
            (shields if armor.armor_category == "shield" else body).append(armor)
    if len(body) > 1:
        raise ValueError(f"equipment wears more than one suit of armor: {[a.slug for a in body]}")
    if len(shields) > 1:
        raise ValueError(f"equipment wields more than one Shield: {[a.slug for a in shields]}")

    def bonus(armor: Armor) -> int:
        active = not armor.requires_attunement or armor.slug in attuned
        return armor.magical_bonus if active else 0

    worn_body = body[0] if body else None
    shield = shields[0] if shields else None
    shield_counts = "shield" in training or _is_2014(loader)
    shield_bonus = shield.base_ac + bonus(shield) if shield and shield_counts else 0
    return _Worn(worn_body, bonus(worn_body) if worn_body else 0, shield, shield_bonus)


def _ac_mode(
    explicit: AcCalcMode | None,
    changes: Sequence[PassiveEffectChange],
    modifiers: Mapping[AbilityName, int],
    worn: _Worn,
    classes_2014: Sequence[str] | None = None,
) -> AcCalcMode:
    """``classes_2014``: las clases en orden, solo en modo 2014 (donde vale una
    única Defensa sin armadura)."""
    wearing, shielded = worn.body is not None, worn.shield is not None
    if explicit is not None:
        if not ac_mode_eligible(explicit, wearing_armor=wearing, wielding_shield=shielded):
            raise ValueError(
                f"ac_calc_mode {explicit!r} does not apply with the worn equipment "
                f"({[a.slug for a in (worn.body, worn.shield) if a]})"
            )
        return explicit
    offered: Collection[AcCalcMode] = ac_modes_from_changes(changes)
    if classes_2014 is not None:
        offered = sheet_2014.first_unarmored_defense(list(offered), classes_2014)
    eligible = sorted(
        mode
        for mode in offered
        if ac_mode_eligible(mode, wearing_armor=wearing, wielding_shield=shielded)
    )
    return max(
        eligible,
        key=lambda mode: armor_class(
            mode,
            modifiers,
            body_armor=worn.body,
            body_armor_bonus=worn.body_bonus,
            shield_bonus=worn.shield_bonus,
        ),
    )


def derive_sheet(spec: CharacterBuildSpec, *, loader: AssetLoader) -> DerivedSheet:
    """Derive the character sheet a ``CharacterBuildSpec`` describes (SRD 5.2
    Character Creation, Level Advancement and Multiclassing).

    Pure apart from ``loader`` reads; draws no dice. Raises ``ValueError`` for an
    unknown slug or a build the SRD forbids.
    """
    choices = parse_selected_choices(spec.selected_choices)
    class_docs = _class_docs(spec.classes, loader)
    species = _species(spec.species_slug, loader)
    subclasses = _subclasses(spec, class_docs, loader)
    background = _background(spec.background_slug, loader)
    level_sources: list[_LeveledSource] = [
        *((class_docs[slug], level) for slug, level in spec.classes.items()),
        *subclasses,
        (species, spec.level),
    ]
    picked_features, picked_feats = _split_picks(choices.picks, _choice_options(level_sources))
    traits = _trait_choices(choices.traits, species, level_sources)
    _check_race_picks(species, choices, loader)
    features = list(dict.fromkeys([*leveled_feature_slugs(level_sources), *picked_features]))
    if _is_2014(loader):
        features = sheet_2014.without_replaced(features, picked_features)
    item_changes = _equipped_item_changes(spec, loader)
    changes = [*_always_on_changes(features, loader), *item_changes]
    used_asi_slots: set[tuple[str, int]] = set()
    scores = _ability_scores(spec, choices, class_docs, background, used_asi_slots)
    scores = _racial_increases_2014(scores, species, loader, choices)
    origin_feats = [
        *_background_feats(background, loader),
        *_gifts_2014(choices, loader),
        *_species_feat_2014(species, choices, loader),
        *picked_feats,
    ]
    feats = [
        *origin_feats,
        *_asi_level_feats(
            spec, choices, class_docs, used_asi_slots, {*features, *origin_feats}, loader
        ),
    ]
    _check_repeats(feats, loader)
    scores = _half_feat_increases_2014(scores, feats, choices, loader)
    in_2014 = _is_2014(loader)
    if in_2014:
        scores = sheet_2014.primal_champion(scores, features)
    scores = _item_ability_scores(scores, item_changes)
    spell_abilities, slotless_casts = _magic_initiate_spells(choices.magic_initiate, feats, loader)
    slotless_casts += _strixhaven_initiate_spells(
        choices.strixhaven_initiate, feats, loader, spell_abilities
    )
    slotless_casts += _feat_spells_2014(feats, choices, loader, spell_abilities)
    if in_2014:
        _subclass_spells_2014(subclasses, picked_features, class_docs, loader, spell_abilities)
        traits += tuple(_PICK_TRAITS_2014[p] for p in picked_features if p in _PICK_TRAITS_2014)
    feat_resistances, feat_blindsight = _feat_traits_2014(feats, loader)
    modifiers = {name: ability_modifier(score) for name, score in scores.items()}
    pb = proficiency_bonus(spec.level)
    grants = proficiency_grants(
        [
            *(
                (class_docs[slug], level, "primary" if index == 0 else "secondary")
                for index, (slug, level) in enumerate(spec.classes.items())
            ),
            *((sub, sub_level, None) for sub, sub_level in subclasses),
            (species, spec.level, None),
        ]
    )
    training = grants.armor | armor_training_from_changes(changes)
    weapons = grants.weapons | weapon_proficiencies_from_changes(changes)
    if in_2014:
        training |= sheet_2014.armor_training([*features, *feats])
        weapons |= sheet_2014.weapon_proficiencies(features) | set(choices.weapons)
    worn = _worn(spec, loader, training, changes, features)
    mode = _ac_mode(
        spec.ac_calc_mode, changes, modifiers, worn, list(spec.classes) if in_2014 else None
    )
    skills, expertise = _skills(
        grants,
        background,
        choices,
        sheet_2014.skill_proficiencies(features) if in_2014 else frozenset(),
    )
    jack = has_flag(changes, "flags.dnd5e.jackOfAllTrades")
    # Disciplined Survivor (Monk 14): "Your physical and mental discipline
    # grant you proficiency in all saving throws."
    save_proficiencies = (
        frozenset(ABILITY_NAME_BY_CODE)
        if has_flag(changes, "flags.dnd5e.diamondSoul")
        else grants.saves
    )
    die_sizes = {slug: hit_die_size(str(cls.hit_die)) for slug, cls in class_docs.items()}
    walk = species.movement.walk or 30
    passive = interpret_passive_stats(
        changes=changes,
        trait_grants=species.trait_grants,
        species_senses=species.senses,
        species_base_speed=walk,
    )
    if passive.skipped_keys:
        _log.debug(
            "derive_sheet: skipped non-allowlisted passive keys",
            extra={"skipped_keys": passive.skipped_keys},
        )
    wearing: _Wearing = {
        "body_category": worn.body.armor_category.value if worn.body else None,
        "shield": worn.shield is not None,
    }
    speed_penalty = armor_speed_penalty(worn.body, scores["strength"])
    if in_2014 and species.slug in _DWARVES_2014:
        speed_penalty = 0  # PHB 2014: la armadura pesada no frena a los enanos.
    immune_damage, immune_conditions = (
        sheet_2014.poison_immunities(features) if in_2014 else ((), ())
    )
    ac = (
        armor_class(
            mode,
            modifiers,
            body_armor=worn.body,
            body_armor_bonus=worn.body_bonus,
            shield_bonus=worn.shield_bonus,
        )
        + _item_unarmored_base_bonus(item_changes, mode, worn.body)
        + _medium_armor_master_2014(feats, worn.body, modifiers, loader)
    )
    if in_2014:
        if spec.ac_calc_mode is None:
            ac = sheet_2014.natural_armor_class(
                ac,
                species=species.slug,
                feats=feats,
                dexterity=modifiers["dexterity"],
                shield_bonus=worn.shield_bonus,
                wearing_armor=worn.body is not None,
            )
        ac += sheet_2014.flat_ac_bonus(
            species=species.slug,
            feats=feats,
            equipment=spec.equipment,
            shield=worn.shield is not None,
        )
    return DerivedSheet(
        ability_scores=AbilityScores(**scores),
        ability_modifiers=modifiers,
        proficiency_bonus=pb,
        base_speed=(
            walk
            + passive.walk_speed_bonus
            - speed_penalty
            + (
                sheet_2014.walk_speed_adjustment(features, spec.classes, **wearing)
                if in_2014
                else 0
            )
            + _feat_speed_bonus(feats)
        ),
        movement_modes=_movement_modes(species, passive.movement_modes, worn.body),
        senses=_with_darkvision(
            _with_blindsight(passive.senses, feat_blindsight), choices.darkvision
        ),
        damage_resistances=tuple(
            dict.fromkeys(
                [
                    *passive.resistances,
                    *(t.removeprefix("dr:") for t in traits if t.startswith("dr:")),
                    *feat_resistances,
                ]
            )
        ),
        damage_immunities=tuple(dict.fromkeys([*passive.immunities, *immune_damage])),
        condition_immunities=tuple(
            dict.fromkeys([*passive.condition_immunities, *immune_conditions])
        ),
        save_proficiencies=save_proficiencies | _resilient_saves_2014(feats, choices, loader),
        skill_proficiencies=skills,
        skill_expertise=expertise,
        weapon_proficiencies=weapons,
        armor_training=training,
        untrained_armor=in_2014
        and sheet_2014.wears_untrained(
            training, body_slug=worn.body.slug if worn.body else None, **wearing
        ),
        passive_perception=passive_perception(
            scores["wisdom"],
            "perception" in skills,
            pb,
            expertise="perception" in expertise,
            jack_of_all_trades=jack,
        )
        + _feat_passive_bonus_2014(feats, loader),
        jack_of_all_trades=jack,
        reliable_talent=has_flag(changes, "flags.dnd5e.reliableTalent"),
        stealth_disadvantage=bool(worn.body and worn.body.stealth_disadvantage),
        extra_attack_count=extra_attack_count(features),
        features=tuple(features),
        feats=tuple(feats),
        chosen_features=tuple(dict.fromkeys(picked_features)),
        chosen_traits=traits,
        spell_abilities=spell_abilities,
        slotless_casts=tuple(dict.fromkeys(slotless_casts)),
        spell_slots=derive_multiclass_slots(
            spec.classes,
            loader=loader,
            subclass_slug=spec.subclass_slug,
            extra_subclass_slugs=spec.extra_subclass_slugs,
        ),
        pact_slots=derive_multiclass_pact_slots(spec.classes, loader=loader),
        hp_max=_hit_points(spec, die_sizes, modifiers["constitution"], changes)
        + _feat_hp_bonus(feats, spec.level),
        hit_dice=hit_dice_pool(spec.classes, die_sizes),
        ac=ac
        + defense_ac_bonus([*feats, *features], wearing_armor=worn.body is not None)
        + _item_ac_bonus(item_changes),
        ac_calc_mode=mode,
        size=choices.size,
    )


__all__ = [
    "AbilityScores",
    "CharacterBuildSpec",
    "CombatInstance",
    "DerivedSheet",
    "derive_multiclass_pact_slots",
    "derive_multiclass_slots",
    "derive_sheet",
    "derive_spell_slots",
    "make_build_spec",
]
