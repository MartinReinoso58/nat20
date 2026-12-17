"""DMG 2014: objetos con cargas o efectos especiales (Bastón de curación,
Bastón del poder, Espada vorpal, Espada afilada, Capa de desplazamiento)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackRolled, DamageApplied, Death, HealingApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _actividad(item: str, nombre: str) -> str:
    objeto = L14.get_item(item)
    assert objeto is not None
    return next(a.id for a in objeto.activities if nombre.lower() in (a.name or "").lower())


def test_baston_de_curacion_cura_con_la_caracteristica_del_usuario() -> None:
    hero = pc(
        class_slug="cleric",
        character_level=5,
        wisdom=18,
        hp_current=5,
        equipment=("staff-of-healing",),
        attuned_items=("staff-of-healing",),
    )
    handle, live = start([hero], seed=1)
    act(
        handle,
        "char:hero",
        intent_type="use_item",
        item_id="staff-of-healing",
        activity_id="AcACbFOCPB59VKfz",  # curar heridas
        target_id="char:hero",
    )
    [cura] = events(live, HealingApplied)
    assert cura.amount >= 1 + 4


def test_golpe_vengativo_usa_las_cargas_que_quedan() -> None:
    hero = pc(
        class_slug="wizard",
        character_level=10,
        intelligence=18,
        equipment=("staff-of-power",),
        attuned_items=("staff-of-power",),
    )
    handle, live = start([hero], seed=1)
    act(
        handle,
        "char:hero",
        intent_type="use_item",
        item_id="staff-of-power",
        activity_id=_actividad("staff-of-power", "retributive"),
        target_id="mon:foe",
    )
    [dano] = [e for e in events(live, DamageApplied) if e.target_id == "mon:foe"]
    assert dano.amount in (16 * 20, 16 * 20 // 2)


def _veinte(arma: str, **enemigo: object) -> tuple[list[DamageApplied], object]:
    for seed in range(400):
        hero = pc(strength=16, equipment=(arma,), attuned_items=(arma,))
        handle, live = start([hero], seed=seed, encounter=[foe(**enemigo)])
        act(handle, "char:hero", intent_type="attack", weapon_id=arma, target_id="mon:foe")
        if any(e.natural == 20 for e in events(live, AttackRolled)):
            return events(live, DamageApplied), live
    raise AssertionError("ningún 20")


def test_espada_vorpal_decapita_con_un_20() -> None:
    _, live = _veinte("vorpal-longsword", hp_current=200, hp_max=200)
    assert [d.target_id for d in events(live, Death)] == ["mon:foe"]


def test_espada_vorpal_contra_un_cieno_suma_6d8() -> None:
    danos, live = _veinte("vorpal-longsword", hp_current=200, hp_max=200, creature_type="ooze")
    assert events(live, Death) == []
    assert sum(d.amount for d in danos if d.damage_type == "slashing") >= 12 + 2


def test_espada_afilada_suma_4d6_con_un_20() -> None:
    danos, _ = _veinte("longsword-of-sharpness", hp_current=200, hp_max=200)
    assert sum(d.amount for d in danos if d.damage_type == "slashing") >= 8 + 2 + 2


def _ventaja_del_enemigo(capa: bool) -> str:
    hero = pc(
        equipment=("cloak-of-displacement",) if capa else (),
        attuned_items=("cloak-of-displacement",) if capa else (),
        hp_max=100,
        hp_current=100,
    )
    handle, live = start([hero], seed=1, encounter=[foe(attack_bonus=5, damage_dice="1d6")])
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    return events(live, AttackRolled)[0].advantage


def test_capa_de_desplazamiento_da_desventaja() -> None:
    assert _ventaja_del_enemigo(True) == "disadvantage"
    assert _ventaja_del_enemigo(False) == "normal"
