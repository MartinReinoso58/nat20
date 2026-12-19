"""Character-sheet derivation for the bridge: a build-spec + loader → a
combat-ready ``PartyMemberSpec``.

A thin wrapper over the engine: ``build_party_member`` derives HP, AC, speed,
proficiencies and spell slots through ``dnd5e_engine.derive_sheet``. The bridge
only checks the requested spell list and supplies the combat identity (name,
id, start cell, initiative: ``None`` lets ``start_combat`` roll it).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dnd5e_engine import CombatInstance, build_party_member

if TYPE_CHECKING:
    from dnd5e_engine import CharacterBuildSpec, PartyMemberSpec
    from dnd5e_srd_data.loader import AssetLoader

    from nat20_bridge.models import AjustesPersonaje


def derive_sheet(
    spec: CharacterBuildSpec,
    *,
    name: str,
    entity_id: str,
    loader: AssetLoader,
    hp_current: int | None = None,
    spells_known: list[str] | None = None,
    zone_id: str = "0,0",
    initiative: int | None = 0,
    ajustes: AjustesPersonaje | None = None,
) -> PartyMemberSpec:
    known = list(spells_known or [])
    for slug in known:
        if loader.get_spell(slug) is None:
            raise ValueError(f"unknown spell: {slug!r}")
    instance = CombatInstance(
        entity_id=entity_id,
        name=name,
        hp_current=hp_current,
        initiative=initiative,
        zone_id=zone_id,
        spells_known=tuple(known),
    )
    member = build_party_member(spec, instance, loader=loader)
    return aplicar_ajustes(member, ajustes, hp_current=hp_current)


def aplicar_ajustes(
    member: PartyMemberSpec,
    ajustes: AjustesPersonaje | None,
    *,
    hp_current: int | None = None,
) -> PartyMemberSpec:
    """Pisa en la hoja calculada los valores puestos a mano (modo edición)."""
    if ajustes is None or ajustes.vacio():
        return member
    update: dict[str, object] = {}
    if ajustes.hp_max is not None:
        update["hp_max"] = ajustes.hp_max
        # Sin PG actuales pedidos, el personaje arranca con la vida llena.
        update["hp_current"] = (
            ajustes.hp_max if hp_current is None else min(hp_current, ajustes.hp_max)
        )
    if ajustes.ac is not None:
        update["ac"] = ajustes.ac
    if ajustes.base_speed is not None:
        update["base_speed"] = ajustes.base_speed
    for campo in (
        "damage_resistances",
        "damage_immunities",
        "damage_vulnerabilities",
        "condition_immunities",
    ):
        extra = getattr(ajustes, campo)
        if extra:
            actuales = list(getattr(member, campo))
            update[campo] = actuales + [x for x in extra if x not in actuales]
    return member.model_copy(update=update)


__all__ = ["aplicar_ajustes", "derive_sheet"]
