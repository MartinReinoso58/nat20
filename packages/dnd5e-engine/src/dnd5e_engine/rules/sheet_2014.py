"""Reglas de la hoja de personaje del modo 2014 que los datos no expresan.

Tablas y cuentas puras que ``build_spec.derive_sheet`` aplica solo con el
cargador en edición 2014: competencias con armadura y armas que dan subclases y
dotes, movimiento de monje y bárbaro, Campeón primigenio, Pureza de cuerpo y el
límite de sintonización del artífice, y la CA y la iniciativa que dan algunas
razas y dotes.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Final

from dnd5e_engine.rules.character import AcCalcMode, ArmorTraining
from dnd5e_engine.rules.skills import Skill

# Competencia con armaduras por rasgo o dote.
_ARMOR_TRAINING: Final[dict[str, tuple[ArmorTraining, ...]]] = {
    "armorer-tools-of-the-trade": ("heavy",),
    "bladesinging-training-in-war-and-song": ("light",),
    "college-of-swords-bonus-proficiencies": ("medium",),
    "college-of-valor-bonus-proficiencies": ("medium", "shield"),
    "forge-domain-bonus-proficiencies": ("heavy",),
    "nature-domain-bonus-proficiency": ("heavy",),
    "order-domain-bonus-proficiencies": ("heavy",),
    "tempest-domain-bonus-proficiencies": ("heavy",),
    "the-hexblade-hex-warrior": ("medium", "shield"),
    "twilight-domain-bonus-proficiencies": ("heavy",),
    "war-domain-bonus-proficiencies": ("heavy",),
    "lightly-armored": ("light",),
    "moderately-armored": ("medium", "shield"),
    "heavily-armored": ("heavy",),
}

_MARTIAL: Final = ("martial_melee", "martial_ranged")

# Competencia con armas por rasgo.
_WEAPON_PROFICIENCIES: Final[dict[str, tuple[str, ...]]] = {
    "battle-smith-battle-ready": _MARTIAL,
    "college-of-swords-bonus-proficiencies": ("scimitar",),
    "college-of-valor-bonus-proficiencies": _MARTIAL,
    "death-domain-bonus-proficiency": _MARTIAL,
    "tempest-domain-bonus-proficiencies": _MARTIAL,
    "the-hexblade-hex-warrior": _MARTIAL,
    "twilight-domain-bonus-proficiencies": _MARTIAL,
    "war-domain-bonus-proficiencies": _MARTIAL,
}

# Competencia con habilidades por rasgo o invocación.
_SKILL_PROFICIENCIES: Final[dict[str, tuple[Skill, ...]]] = {
    "beguiling-influence": ("deception", "persuasion"),
}

# Rasgos opcionales de Tasha que ocupan el lugar de otro: quien lo elige pierde
# los rasgos cuyo nombre interno termina así.
_REPLACED_BY_OPTIONAL: Final[dict[str, tuple[str, ...]]] = {
    "blessed-strikes-tce": ("divine-strike", "potent-spellcasting"),
    "deft-explorer-tce": ("natural-explorer",),
    "favored-foe-tce": ("favored-enemy",),
    "natures-veil-tce": ("hide-in-plain-sight",),
    "primal-awareness-tce": ("primeval-awareness",),
}

# Quien la lleva cuenta como competente aunque no lo sea (Cota élfica).
_ALWAYS_PROFICIENT_ARMOR: Final = frozenset({"elven-chain"})

# Movimiento sin armadura: (nivel de monje, pies).
_UNARMORED_MOVEMENT: Final = ((18, 30), (14, 25), (10, 20), (6, 15), (2, 10))

# Objetos sintonizados que permite cada rasgo del artífice.
_ATTUNEMENT: Final[dict[str, int]] = {
    "artificer-magic-item-adept": 4,
    "artificer-magic-item-savant": 5,
    "artificer-magic-item-master": 6,
}

_UNARMORED_MODE_CLASS: Final[dict[AcCalcMode, str]] = {
    "unarmored_barbarian": "barbarian",
    "unarmored_monk": "monk",
}


# Armadura natural: raza -> (CA base, suma la Destreza, puede usar armadura).
_NATURAL_ARMOR: Final[dict[str, tuple[int, bool, bool]]] = {
    "lizardfolk-motm": (13, True, True),
    "lizardfolk-volo": (13, True, True),
    "tortle-motm": (17, False, False),
}
_DOUBLE_SCIMITAR: Final = "double-bladed-scimitar"


def natural_armor_class(
    computed: int,
    *,
    species: str,
    feats: Collection[str],
    dexterity: int,
    shield_bonus: int,
    wearing_armor: bool,
) -> int:
    """La CA con la armadura natural de la raza o con Piel de dragón, si supera
    a ``computed`` (la de lo que lleva puesto o de otro rasgo). El tortuga no
    puede llevar armadura: la que lleve puesta no le cuenta."""
    options = [computed]
    if species in _NATURAL_ARMOR:
        base, adds_dexterity, armor_allowed = _NATURAL_ARMOR[species]
        natural = base + (dexterity if adds_dexterity else 0) + shield_bonus
        if wearing_armor and not armor_allowed:
            return natural
        options.append(natural)
    if "dragon-hide" in feats and not wearing_armor:
        options.append(13 + dexterity + shield_bonus)
    return max(options)


def flat_ac_bonus(
    *, species: str, feats: Collection[str], equipment: Collection[str], shield: bool
) -> int:
    """+1 de Protección integrada (forjado) y +1 de Hoja revivida con una
    cimitarra doble a dos manos (sin escudo)."""
    total = 1 if species == "warforged-eberron" else 0
    if REVENANT_BLADE in feats and _DOUBLE_SCIMITAR in equipment and not shield:
        total += 1
    return total


REVENANT_BLADE: Final = "revenant-blade-eberron"


def finesse_for(weapon_slug: str, feats: Collection[str]) -> bool:
    """Hoja revivida: la cimitarra doble cuenta como sutil."""
    return weapon_slug == _DOUBLE_SCIMITAR and REVENANT_BLADE in feats


def species_initiative_bonus(species: str | None, proficiency: int) -> int:
    """Gatillo de liebre (liebrén): suma el bonificador por competencia."""
    return proficiency if species == "harengon-motm" else 0


def armor_training(sources: Collection[str]) -> frozenset[ArmorTraining]:
    return frozenset(a for s in sources for a in _ARMOR_TRAINING.get(s, ()))


def weapon_proficiencies(sources: Collection[str]) -> frozenset[str]:
    return frozenset(w for s in sources for w in _WEAPON_PROFICIENCIES.get(s, ()))


def skill_proficiencies(sources: Collection[str]) -> frozenset[Skill]:
    return frozenset(k for s in sources for k in _SKILL_PROFICIENCIES.get(s, ()))


def without_replaced(features: Sequence[str], picked: Collection[str]) -> list[str]:
    """``features`` sin los que reemplazan los rasgos opcionales elegidos."""
    gone = tuple(end for slug in picked for end in _REPLACED_BY_OPTIONAL.get(slug, ()))
    return [f for f in features if not (gone and f.endswith(gone))]


def wears_untrained(
    training: Collection[ArmorTraining],
    *,
    body_slug: str | None,
    body_category: str | None,
    shield: bool,
) -> bool:
    """Lleva una armadura o un escudo con los que no es competente."""
    body = (
        body_category is not None
        and body_category not in training
        and body_slug not in _ALWAYS_PROFICIENT_ARMOR
    )
    return body or (shield and "shield" not in training)


def walk_speed_adjustment(
    features: Collection[str],
    classes: Mapping[str, int],
    *,
    body_category: str | None,
    shield: bool,
) -> int:
    """Lo que hay que sumar a la velocidad que dan los efectos pasivos: el
    Movimiento sin armadura del monje (cuya escala no se resuelve allí) y, con
    armadura pesada, quitar el Movimiento rápido del bárbaro, ya sumado."""
    total = 0
    if "unarmored-movement" in features and body_category is None and not shield:
        level = classes.get("monk", 0)
        total += next((ft for minimum, ft in _UNARMORED_MOVEMENT if level >= minimum), 0)
    if "fast-movement" in features and body_category == "heavy":
        total -= 10
    return total


def attunement_limit(features: Collection[str], base: int) -> int:
    return max([base, *(n for slug, n in _ATTUNEMENT.items() if slug in features)])


def primal_champion[K: str](scores: Mapping[K, int], features: Collection[str]) -> dict[K, int]:
    """Campeón primigenio: +4 a Fuerza y Constitución, con máximo 24."""
    if "primal-champion" not in features:
        return dict(scores)
    return {
        name: max(value, min(24, value + 4)) if name in ("strength", "constitution") else value
        for name, value in scores.items()
    }


def poison_immunities(features: Collection[str]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(daño, estados) a los que hace inmune Pureza de cuerpo."""
    return (("poison",), ("poisoned",)) if "purity-of-body" in features else ((), ())


def first_unarmored_defense(modes: Sequence[AcCalcMode], classes: Sequence[str]) -> set[AcCalcMode]:
    """Quien ya tiene Defensa sin armadura no la gana de otra clase: queda solo
    la de la primera clase que la dio, según el orden de ``classes``."""
    rivals = [m for m in modes if m in _UNARMORED_MODE_CLASS]
    if len(rivals) < 2:
        return set(modes)
    order = list(classes)
    keep = min(rivals, key=lambda m: order.index(_UNARMORED_MODE_CLASS[m]))
    return {m for m in modes if m not in _UNARMORED_MODE_CLASS or m == keep}
