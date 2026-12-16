"""PHB 2014: agarrar y empujar reemplazan uno de los ataques de la acción de
Atacar; con Ataque extra el turno sigue con el ataque que queda."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()
GUERRERO_5 = {"class_slug": "fighter", "character_level": 5, "strength": 18}


@pytest.fixture
def e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _turno_actual(live) -> str:
    return live.initiative[live.current_turn_index].entity_id


@pytest.mark.parametrize("maniobra", ["grapple", "shove"])
def test_con_ataque_extra_agarrar_deja_un_ataque(e2014, maniobra: str) -> None:
    handle, live = start([pc(**GUERRERO_5)], seed=1)
    act(handle, "char:hero", intent_type=maniobra, target_id="mon:foe")
    assert _turno_actual(live) == "char:hero"
    assert combatant(live).attacks_remaining == 1
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
    assert [e.attacker_id for e in events(live, AttackRolled)] == ["char:hero"]
    assert combatant(live).attacks_remaining == 0


def test_atacar_y_despues_agarrar(e2014) -> None:
    handle, live = start([pc(**GUERRERO_5)], seed=1)
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
    act(handle, "char:hero", intent_type="grapple", target_id="mon:foe")
    assert combatant(live).attacks_remaining == 0
    assert "grappled" in {c.condition for c in combatant(live, "mon:foe").conditions}


def test_con_un_solo_ataque_agarrar_termina_el_turno(e2014) -> None:
    handle, live = start([pc(strength=18)], seed=1)
    act(handle, "char:hero", intent_type="grapple", target_id="mon:foe")
    assert _turno_actual(live) != "char:hero"


def test_en_2024_agarrar_sigue_siendo_la_accion_completa() -> None:
    set_lib_loader_for_tests(L24)
    try:
        handle, live = start([pc(**GUERRERO_5)], seed=1)
        act(handle, "char:hero", intent_type="grapple", target_id="mon:foe")
    finally:
        set_lib_loader_for_tests(None)
    assert _turno_actual(live) != "char:hero"
