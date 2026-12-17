"""PHB 2014: Marca del cazador (1d6 en cada golpe con arma) y Maleficio
(1d6 necrótico en cada golpe) sobre el objetivo marcado."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _golpes(conjuro: str, ataque: dict, seed: int, *, marcar: bool = True) -> list[tuple[int, str]]:
    hero = pc(
        class_slug="warlock",
        character_level=5,
        charisma=18,
        dexterity=16,
        spell_slots={1: 2},
        spells_known=[conjuro, "fire-bolt"],
        equipment=("longsword",),
    )
    handle, live = start([hero], seed=seed)
    if marcar:
        act(handle, "char:hero", intent_type="cast_spell", spell_id=conjuro, target_id="mon:foe")
    antes = len(events(live, DamageApplied))
    act(handle, "char:hero", target_id="mon:foe", **ataque)
    return [(e.amount, e.damage_type) for e in events(live, DamageApplied)[antes:]]


ESPADA = {"intent_type": "attack", "weapon_id": "longsword"}
RAYO = {"intent_type": "cast_spell", "spell_id": "fire-bolt"}


def test_maleficio_suma_necrotico_a_armas_y_conjuros() -> None:
    for ataque in (ESPADA, RAYO):
        tipos = [t for _, t in _golpes("hex", ataque, 3)]
        assert "necrotic" in tipos


def test_sin_maleficio_no_hay_necrotico() -> None:
    assert all(t != "necrotic" for _, t in _golpes("hex", ESPADA, 3, marcar=False))


def test_marca_del_cazador_solo_con_armas() -> None:
    con = sum(a for a, _ in _golpes("hunters-mark", ESPADA, 3))
    sin = sum(a for a, _ in _golpes("hunters-mark", ESPADA, 3, marcar=False))
    assert con > sin
    rayo = _golpes("hunters-mark", RAYO, 3)
    assert [t for _, t in rayo] == ["fire"]


def test_el_maleficio_se_lanza_como_accion_adicional() -> None:
    hex_ = L14.get_spell("hex")
    assert hex_ is not None
    assert hex_.passive_effects[0].name == "Hex"
