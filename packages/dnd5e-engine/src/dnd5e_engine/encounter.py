"""Dificultad de encuentros (2014 y 2024).

Dice qué tan difícil es un combate para un grupo, con el método de cada edición:

- **2014**: umbrales de PX por nivel (fácil, medio, difícil, mortal) y un
  multiplicador según cuántos monstruos hay, ajustado por el tamaño del grupo.
  Es el método que usa Kobold Fight Club / Kobold+ Fight Club (MIT).
- **2024**: presupuesto de PX por personaje (bajo, moderado, alto), sin
  multiplicador por cantidad de monstruos.

No tira dados ni toca el combate: solo cuenta PX. Los monstruos se pasan por
slug (se busca su VD en el corpus activo) o directamente por su VD.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from fractions import Fraction

from dnd5e_engine.lib_loader import current_edition, get_lib_loader

#: PX que da un monstruo según su valor de desafío (igual en 2014 y 2024).
XP_BY_CR: dict[Fraction, int] = {
    Fraction(0): 10,
    Fraction(1, 8): 25,
    Fraction(1, 4): 50,
    Fraction(1, 2): 100,
    Fraction(1): 200,
    Fraction(2): 450,
    Fraction(3): 700,
    Fraction(4): 1100,
    Fraction(5): 1800,
    Fraction(6): 2300,
    Fraction(7): 2900,
    Fraction(8): 3900,
    Fraction(9): 5000,
    Fraction(10): 5900,
    Fraction(11): 7200,
    Fraction(12): 8400,
    Fraction(13): 10000,
    Fraction(14): 11500,
    Fraction(15): 13000,
    Fraction(16): 15000,
    Fraction(17): 18000,
    Fraction(18): 20000,
    Fraction(19): 22000,
    Fraction(20): 25000,
    Fraction(21): 33000,
    Fraction(22): 41000,
    Fraction(23): 50000,
    Fraction(24): 62000,
    Fraction(25): 75000,
    Fraction(26): 90000,
    Fraction(27): 105000,
    Fraction(28): 120000,
    Fraction(29): 135000,
    Fraction(30): 155000,
}

#: 2014: umbrales por personaje (fácil, medio, difícil, mortal) según nivel.
THRESHOLDS_2014: dict[int, tuple[int, int, int, int]] = {
    1: (25, 50, 75, 100),
    2: (50, 100, 150, 200),
    3: (75, 150, 225, 400),
    4: (125, 250, 375, 500),
    5: (250, 500, 750, 1100),
    6: (300, 600, 900, 1400),
    7: (350, 750, 1100, 1700),
    8: (450, 900, 1400, 2100),
    9: (550, 1100, 1600, 2400),
    10: (600, 1200, 1900, 2800),
    11: (800, 1600, 2400, 3600),
    12: (1000, 2000, 3000, 4500),
    13: (1100, 2200, 3400, 5100),
    14: (1250, 2500, 3800, 5700),
    15: (1400, 2800, 4300, 6400),
    16: (1600, 3200, 4800, 7200),
    17: (2000, 3900, 5900, 8800),
    18: (2100, 4200, 6300, 9500),
    19: (2400, 4900, 7300, 10900),
    20: (2800, 5700, 8500, 12700),
}

#: 2024: presupuesto por personaje (bajo, moderado, alto) según nivel.
BUDGET_2024: dict[int, tuple[int, int, int]] = {
    1: (50, 75, 100),
    2: (100, 150, 200),
    3: (150, 225, 400),
    4: (250, 375, 500),
    5: (500, 750, 1100),
    6: (600, 1000, 1400),
    7: (750, 1300, 1700),
    8: (1000, 1700, 2100),
    9: (1300, 2000, 2600),
    10: (1600, 2300, 3100),
    11: (1900, 2900, 4100),
    12: (2200, 3700, 4700),
    13: (2600, 4200, 5400),
    14: (2900, 4900, 6200),
    15: (3300, 5400, 7800),
    16: (3800, 6100, 9800),
    17: (4500, 7200, 11700),
    18: (5000, 8700, 14200),
    19: (5500, 10700, 17200),
    20: (6400, 13200, 22000),
}

#: 2014: escalones del multiplicador por cantidad de monstruos. Los extremos
#: (0.5 y 5) solo se alcanzan al correr un escalón por el tamaño del grupo.
_MULTIPLIER_STEPS: tuple[float, ...] = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)

LABELS_ES: dict[str, str] = {
    "trivial": "trivial",
    "easy": "fácil",
    "medium": "medio",
    "hard": "difícil",
    "deadly": "mortal",
    "low": "bajo",
    "moderate": "moderado",
    "high": "alto",
    "beyond-high": "por encima de alto",
}


@dataclass(frozen=True)
class EncounterDifficulty:
    """Resultado de :func:`evaluate_encounter`.

    ``difficulty`` es la clave en inglés (``"easy"``, ``"deadly"``, ``"moderate"``...)
    y ``difficulty_es`` la etiqueta en español. ``thresholds`` es el total del
    grupo para cada escalón de la edición, de menor a mayor.
    """

    edition: str
    difficulty: str
    difficulty_es: str
    total_xp: int
    adjusted_xp: int
    multiplier: float
    monster_count: int
    party_size: int
    thresholds: dict[str, int] = field(default_factory=dict)
    xp_per_character: int = 0


def _parse_cr(value: object) -> Fraction:
    if isinstance(value, Fraction):
        cr = value
    elif isinstance(value, (int, float)):
        cr = Fraction(value).limit_denominator(8)
    elif isinstance(value, str):
        cr = Fraction(value.strip()).limit_denominator(8)
    else:
        raise TypeError(f"valor de desafío inválido: {value!r}")
    if cr not in XP_BY_CR:
        raise ValueError(f"valor de desafío fuera de tabla: {value!r}")
    return cr


def xp_for_cr(cr: object) -> int:
    """PX de un monstruo según su VD (acepta ``0.25``, ``"1/4"`` o ``Fraction``)."""
    return XP_BY_CR[_parse_cr(cr)]


def _monster_cr(entry: object) -> Fraction:
    """Un slug se busca en el corpus activo; cualquier otra cosa es un VD."""
    if isinstance(entry, str):
        try:
            return _parse_cr(entry)
        except (ValueError, ZeroDivisionError):
            pass
        monster = get_lib_loader().get_monster(entry)
        if monster is None:
            raise KeyError(f"monstruo desconocido: {entry!r}")
        return _parse_cr(monster.cr)
    return _parse_cr(entry)


def encounter_multiplier_2014(monster_count: int, party_size: int) -> float:
    """Multiplicador 2014 por cantidad de monstruos, corrido un escalón hacia
    arriba con menos de 3 personajes y hacia abajo con 6 o más."""
    if monster_count <= 0:
        return 0.0
    if monster_count == 1:
        index = 1
    elif monster_count == 2:
        index = 2
    elif monster_count <= 6:
        index = 3
    elif monster_count <= 10:
        index = 4
    elif monster_count <= 14:
        index = 5
    else:
        index = 6
    if party_size < 3:
        index += 1
    elif party_size >= 6:
        index -= 1
    return _MULTIPLIER_STEPS[index]


def _check_levels(party_levels: Sequence[int]) -> None:
    if not party_levels:
        raise ValueError("el grupo necesita al menos un personaje")
    for level in party_levels:
        if not isinstance(level, int) or not 1 <= level <= 20:
            raise ValueError(f"nivel de personaje inválido: {level!r}")


def evaluate_encounter(
    party_levels: Sequence[int],
    monsters: Iterable[object],
    *,
    edition: str | None = None,
) -> EncounterDifficulty:
    """Calcula la dificultad de un encuentro.

    ``party_levels``: el nivel de cada personaje, por ejemplo ``[3, 3, 4, 5]``.
    ``monsters``: un elemento por monstruo, como slug (``"goblin"``) o VD
    (``0.25``, ``"1/4"``). Para varios iguales, repetirlo.
    ``edition``: ``"2014"`` o ``"2024"``; por defecto, la edición activa.
    """
    _check_levels(party_levels)
    edition = edition or current_edition()
    if edition not in ("2014", "2024"):
        raise ValueError(f"edición desconocida: {edition!r}")
    crs = [_monster_cr(m) for m in monsters]
    total = sum(XP_BY_CR[cr] for cr in crs)
    party_size = len(party_levels)

    if edition == "2014":
        multiplier = encounter_multiplier_2014(len(crs), party_size)
        adjusted = int(total * multiplier)
        names: tuple[str, ...] = ("easy", "medium", "hard", "deadly")
        sums = [sum(THRESHOLDS_2014[lv][i] for lv in party_levels) for i in range(4)]
        difficulty = "trivial"
        for name, limit in zip(names, sums, strict=True):
            if adjusted >= limit:
                difficulty = name
    else:
        multiplier = 1.0
        adjusted = total
        names = ("low", "moderate", "high")
        sums = [sum(BUDGET_2024[lv][i] for lv in party_levels) for i in range(3)]
        # En 2024 el presupuesto es un techo: un encuentro "bajo" gasta hasta
        # el presupuesto bajo, "moderado" hasta el moderado, etc.
        if adjusted <= sums[0]:
            difficulty = "low"
        elif adjusted <= sums[1]:
            difficulty = "moderate"
        elif adjusted <= sums[2]:
            difficulty = "high"
        else:
            difficulty = "beyond-high"

    return EncounterDifficulty(
        edition=edition,
        difficulty=difficulty,
        difficulty_es=LABELS_ES[difficulty],
        total_xp=total,
        adjusted_xp=adjusted,
        multiplier=multiplier,
        monster_count=len(crs),
        party_size=party_size,
        thresholds=dict(zip(names, sums, strict=True)),
        xp_per_character=total // party_size,
    )


__all__ = [
    "BUDGET_2024",
    "LABELS_ES",
    "THRESHOLDS_2014",
    "XP_BY_CR",
    "EncounterDifficulty",
    "encounter_multiplier_2014",
    "evaluate_encounter",
    "xp_for_cr",
]
