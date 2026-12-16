"""Objetos 2014 (SRD 5.1): armas y armaduras +1/+2/+3 y objetos mágicos cuyos
bonificadores se aplican solos al equiparlos."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import AttackRolled, DamageApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, hold_person, pc, start, wizard

L14 = BundledAssetLoader(edition="2014")
BASE = {"str": 15, "dex": 14, "con": 14, "int": 10, "wis": 10, "cha": 8}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _sheet(equipment: tuple[str, ...], attuned: tuple[str, ...] = ()):
    spec = make_build_spec(
        species_slug="human",
        class_slug="fighter",
        level=5,
        ability_scores=BASE,
        equipment=equipment,
        attuned_items=attuned,
    )
    return derive_sheet(spec, loader=L14)


def test_lista_2014() -> None:
    slugs = L14.list_slugs("items")
    assert len(slugs) >= 800
    assert {"longsword-2", "plate-armor-3", "shield-1", "unarmed-strike"} <= set(slugs)
    assert "weapon-1-2-or-3" not in slugs  # genérico de 2024


@pytest.mark.parametrize(
    ("equipo", "sintonizados", "ca"),
    [
        (("plate-armor",), (), 18),
        (("plate-armor-1",), (), 19),
        (("plate-armor", "shield-2"), (), 22),
        (("plate-armor", "ring-of-protection"), ("ring-of-protection",), 19),
        (("plate-armor", "ring-of-protection"), (), 18),  # sin sintonía no cuenta
        (("bracers-of-defense",), ("bracers-of-defense",), 14),
    ],
)
def test_ca_con_objetos(equipo, sintonizados, ca) -> None:
    assert _sheet(equipo, sintonizados).ac == ca


@pytest.mark.parametrize(
    ("objeto", "fuerza"),
    [("gauntlets-of-ogre-power", 19), ("belt-of-hill-giant-strength", 21)],
)
def test_objetos_que_fijan_la_fuerza(objeto: str, fuerza: int) -> None:
    assert _sheet((objeto,), (objeto,)).ability_scores.strength == fuerza
    assert _sheet((objeto,)).ability_scores.strength == 16


def test_espada_mas_2_suma_al_ataque_y_al_danio() -> None:
    def golpe(arma: str):
        handle, live = start([pc(strength=10)], seed=10)
        act(handle, "char:hero", intent_type="attack", weapon_id=arma, target_id="mon:foe")
        return events(live, AttackRolled)[0], [e.amount for e in events(live, DamageApplied)]

    base_ataque, base_danio = golpe("longsword")
    mas2_ataque, mas2_danio = golpe("longsword-2")
    assert mas2_ataque.roll_total - base_ataque.roll_total == 2
    assert mas2_danio[0] - base_danio[0] == 2


def test_anillo_de_proteccion_suma_a_las_salvaciones() -> None:
    totales = []
    for equipo in [(), ("ring-of-protection",)]:
        handle, live = start(
            [pc(equipment=equipo, attuned_items=equipo), wizard(initiative=25)], seed=1
        )
        hold_person(handle, "char:hero")
        totales.append(events(live, SaveRolled)[0].roll_total)
    assert totales[1] - totales[0] == 1
