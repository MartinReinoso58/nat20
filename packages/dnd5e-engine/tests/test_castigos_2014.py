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
        spell_slots={1: 4, 2: 3, 3: 2, 4: 1},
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


def test_golpe_abrasador_hace_arder_al_objetivo() -> None:
    quemado = False
    for seed in range(1, 10):
        handle, live = _paladin("searing-smite", seed=seed, ac=40)
        if not _golpe(handle, live):
            continue
        assert any(e.flags.get("burning_2014") == 8 + 4 + 3 for e in live.active_effects["mon:foe"])
        act(handle, "char:hero", intent_type="pass")
        [salva] = [e for e in events(live, SaveRolled) if e.target_id == "mon:foe"]
        assert salva.ability == "con"
        fuego = [
            e
            for e in events(live, DamageApplied)
            if e.target_id == "mon:foe" and e.damage_type == "fire"
        ]
        if not salva.succeeded:
            assert len(fuego) == 2  # el del golpe y el del turno
            quemado = True
        else:
            assert not any("burning_2014" in e.flags for e in live.active_effects["mon:foe"])
    assert quemado


def test_golpe_tambaleante_da_desventaja() -> None:
    for seed in range(1, 10):
        handle, live = _paladin("staggering-smite", seed=seed, ac=40)
        if not _golpe(handle, live):
            continue
        [salva] = [e for e in events(live, SaveRolled) if e.target_id == "mon:foe"]
        efecto = [e for e in live.active_effects.get("mon:foe", []) if e.name == "staggering-smite"]
        assert bool(efecto) == (not salva.succeeded)
        if efecto:
            assert not combatant(live, "mon:foe").reaction_available
            return
    raise AssertionError("nunca falló la salvación")


def test_golpe_desterrador_solo_con_50_pg_o_menos() -> None:
    from tests.c20_support import foe

    def desterrado(pg: int) -> bool | None:
        hero = pc(
            class_slug="paladin",
            character_level=9,
            strength=16,
            charisma=16,
            spell_slots={5: 1},
            spells_known=["banishing-smite"],
            equipment=("longsword",),
        )
        handle, live = start([hero], seed=2, encounter=[foe(hp_current=pg, hp_max=pg)])
        act(handle, "char:hero", intent_type="cast_spell", spell_id="banishing-smite")
        if not _golpe(handle, live):
            return None
        return any(e.condition == "incapacitated" for e in events(live, ConditionApplied))

    assert desterrado(500) is False
    assert desterrado(70) is True
