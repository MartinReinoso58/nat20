"""PHB 2014 castigos de paladín: el conjuro prepara daño extra para el
próximo golpe con arma y se cierra al usarse."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import ConditionApplied, DamageApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _paladin(conjuro: str, seed: int = 2, slot: int | None = None, **campos):
    hero = pc(
        class_slug="paladin",
        character_level=9,
        strength=16,
        charisma=16,
        spell_slots={1: 4, 2: 3, 3: 2},
        spells_known=[conjuro],
        equipment=("longsword",),
        **campos,
    )
    handle, live = start([hero], seed=seed)
    act(handle, "char:hero", intent_type="cast_spell", spell_id=conjuro, slot_level=slot)
    return handle, live


def _golpe(handle, live) -> list[tuple[int, str]]:
    antes = len(events(live, DamageApplied))
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
    return [(e.amount, e.damage_type) for e in events(live, DamageApplied)[antes:]]


def test_golpe_abrasador_suma_fuego_una_vez() -> None:
    handle, live = _paladin("searing-smite")
    assert any(e.id == "effect:smite:searing-smite" for e in live.active_effects["char:hero"])
    assert [t for _, t in _golpe(handle, live)] == ["slashing", "fire"]
    assert not any(e.id.startswith("effect:smite:") for e in live.active_effects["char:hero"])


def test_golpe_marcador_escala_con_el_espacio() -> None:
    _, live = _paladin("branding-smite", slot=3)
    flags = next(e.flags for e in live.active_effects["char:hero"] if e.id.startswith("effect:"))
    assert flags["smite_2014"] == "3d6"


def test_golpe_atronador_puede_derribar() -> None:
    derribados = 0
    for seed in range(1, 10):
        handle, live = _paladin("thunderous-smite", seed=seed)
        tipos = [t for _, t in _golpe(handle, live)]
        assert "thunder" in tipos
        [salvacion] = [e for e in events(live, SaveRolled) if e.target_id == "mon:foe"]
        assert salvacion.ability == "str"
        assert salvacion.dc == 8 + 4 + 3
        caido = any(e.condition == "prone" for e in events(live, ConditionApplied))
        assert caido == (not salvacion.succeeded)
        derribados += caido
    assert derribados
    assert combatant(live).hp_current > 0


def test_golpe_cegador_ciega_y_repite_la_salvacion() -> None:
    cegados = 0
    for seed in range(1, 12):
        handle, live = _paladin("blinding-smite", seed=seed, ac=40)  # sin perder concentración
        if not _golpe(handle, live):
            continue
        [salvacion] = [e for e in events(live, SaveRolled) if e.target_id == "mon:foe"]
        assert salvacion.ability == "con"
        estados = {c.condition for c in combatant(live, "mon:foe").conditions}
        assert ("blinded" in estados) == (not salvacion.succeeded)
        if "blinded" in estados:
            cegados += 1
            act(handle, "char:hero", intent_type="pass")
            monster_turn(handle)
            repetidas = [e for e in events(live, SaveRolled) if e.target_id == "mon:foe"]
            assert len(repetidas) == 2
            sigue = "blinded" in {c.condition for c in combatant(live, "mon:foe").conditions}
            assert sigue == (not repetidas[1].succeeded)
    assert cegados


def test_golpe_atronador_empuja() -> None:
    for seed in range(1, 10):
        handle, live = _paladin("thunderous-smite", seed=seed)
        _golpe(handle, live)
        [salvacion] = [e for e in events(live, SaveRolled) if e.target_id == "mon:foe"]
        if not salvacion.succeeded:
            assert live.actor_zone["mon:foe"] != "1,0"
            return
    pytest.fail("ninguna salvación fallida")
