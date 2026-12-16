"""Agotamiento al entrar al combate: nivel 4 (PG máximos a la mitad en 2014),
nivel 5 (velocidad 0) y nivel 6 (muerte: no se acepta)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader
from pydantic import ValidationError

from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _effective_speed
from dnd5e_engine.rules.conditions import exhaustion_level_of
from tests.c20_support import combatant, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()


@pytest.fixture
def e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


@pytest.mark.parametrize(("nivel", "pg"), [(0, (30, 30)), (3, (30, 30)), (4, (15, 15))])
def test_agotamiento_4_reduce_los_pg_maximos_en_2014(e2014, nivel: int, pg) -> None:
    _, live = start([pc(exhaustion_level=nivel)], seed=1)
    heroe = combatant(live)
    assert (heroe.hp_max, heroe.hp_current) == pg
    assert exhaustion_level_of(heroe.conditions) == nivel


def test_agotamiento_4_respeta_pg_actuales_bajos(e2014) -> None:
    _, live = start([pc(exhaustion_level=4, hp_current=9)], seed=1)
    assert (combatant(live).hp_max, combatant(live).hp_current) == (15, 9)


def test_agotamiento_5_deja_la_velocidad_en_0(e2014) -> None:
    _, live = start([pc(exhaustion_level=5)], seed=1)
    assert _effective_speed(combatant(live), live) == 0


def test_en_2024_el_agotamiento_no_toca_los_pg() -> None:
    set_lib_loader_for_tests(L24)
    try:
        _, live = start([pc(exhaustion_level=4)], seed=1)
    finally:
        set_lib_loader_for_tests(None)
    assert combatant(live).hp_max == 30


def test_agotamiento_6_es_la_muerte() -> None:
    with pytest.raises(ValidationError):
        pc(exhaustion_level=6)
