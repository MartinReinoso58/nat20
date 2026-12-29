"""Defensas físicas de los monstruos en modo 2014.

El corpus guarda "contundente, cortante y perforante" sin decir si la defensa
es solo contra ataques no mágicos. En los perfiles de 2014 lo es casi siempre;
este módulo guarda las excepciones y qué materiales de arma superan cada una.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final, TypedDict

from dnd5e_srd_data.schema.item import Weapon

PHYSICAL_TYPES: Final[frozenset[str]] = frozenset({"bludgeoning", "piercing", "slashing"})

SILVERED: Final = "silvered"
ADAMANTINE: Final = "adamantine"

# Perfiles cuyas defensas físicas también caen ante armas plateadas.
_SILVERED_SLUGS: Final[frozenset[str]] = frozenset(
    {
        "barbed-devil",
        "bearded-devil",
        "bone-devil",
        "chain-devil",
        "erinyes",
        "horned-devil",
        "ice-devil",
        "imp",
        "jackalwere",
        "night-hag",
        "pit-fiend",
        "spined-devil",
        "werebear",
        "wereboar",
        "wererat",
        "weretiger",
        "werewolf",
        "wight",
        "wraith",
    }
)
# Y ante armas de adamantina.
_ADAMANTINE_SLUGS: Final[frozenset[str]] = frozenset(
    {
        "clay-golem",
        "flesh-golem",
        "gargoyle",
        "helmed-horror",
        "iron-golem",
        "stone-golem",
        "xorn",
    }
)


class PhysicalDefenses(TypedDict):
    physical_resistances_nonmagical_only: bool
    physical_immunities_nonmagical_only: bool
    physical_defense_materials: tuple[str, ...]


def physical_defenses_2014(
    slug: str, creature_type: str | None, immunities: Sequence[str]
) -> PhysicalDefenses:
    """Cómo leer las defensas físicas de ``slug`` en 2014.

    * Resistencia: solo contra ataques no mágicos, salvo enjambres, plantas y
      espíritus invocados, que la tienen siempre.
    * Inmunidad: solo contra ataques no mágicos cuando cubre los tres tipos; la
      de un solo tipo (los cienos frente a lo cortante) es incondicional.
    """
    # El semiliche resiste además las armas mágicas: su inmunidad ya cubre el resto.
    always = (
        slug == "demilich"
        or slug.startswith("swarm-of-")
        or slug.endswith("-spirit")
        or creature_type == "plant"
    )
    materials: tuple[str, ...] = ()
    if slug in _SILVERED_SLUGS:
        materials = (SILVERED,)
    elif slug in _ADAMANTINE_SLUGS:
        materials = (ADAMANTINE,)
    return PhysicalDefenses(
        physical_resistances_nonmagical_only=not always,
        physical_immunities_nonmagical_only=set(immunities) >= PHYSICAL_TYPES,
        physical_defense_materials=materials,
    )


def weapon_material(weapon: Weapon | None) -> str | None:
    """El material especial del arma: por ahora sale de su slug
    (``silvered-…``, ``adamantine-…``), porque el esquema no tiene un campo."""
    if weapon is None:
        return None
    words = weapon.slug.split("-")
    return next((m for m in (SILVERED, ADAMANTINE) if m in words), None)


__all__ = [
    "ADAMANTINE",
    "PHYSICAL_TYPES",
    "SILVERED",
    "PhysicalDefenses",
    "physical_defenses_2014",
    "weapon_material",
]
