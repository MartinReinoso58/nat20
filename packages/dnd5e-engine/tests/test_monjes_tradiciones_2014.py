"""Acciones de las tradiciones monásticas de los libros (2014): Larga muerte,
Alma del sol, Misericordia, Yo astral, Kensei y Sombra."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import (
    AttackRolled,
    CastFailed,
    ConditionApplied,
    DamageApplied,
    EffectApplied,
    HealingApplied,
    SaveRolled,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _monje(subclase: str, nivel: int = 3, **campos: Any) -> Any:
    base = {
        "class_slug": "monk",
        "character_level": nivel,
        "subclass_slug": subclase,
        "dexterity": 16,
        "wisdom": 16,
        "attack_bonus": 5,
    }
    return pc(**(base | campos))


def _usar(handle: Any, rasgo: str, **extra: Any) -> None:
    act(handle, "char:hero", intent_type="use_feature", feature_id=rasgo, **extra)


def _dano(live: Any, tipo: str) -> int:
    return sum(
        e.amount
        for e in events(live, DamageApplied)
        if e.target_id == "mon:foe" and e.damage_type == tipo
    )


def test_hora_de_la_cosecha_asusta() -> None:
    handle, live = start([_monje("way-of-the-long-death", 6)], seed=2)
    _usar(handle, "hour-of-reaping")
    [salva] = events(live, SaveRolled)
    assert (salva.ability, salva.dc) == ("wis", 8 + 3 + 3)
    if not salva.succeeded:
        assert ConditionApplied(target_id="mon:foe", condition="frightened") in live.event_log


def test_hora_de_la_cosecha_exige_nivel_6() -> None:
    handle, live = start([_monje("way-of-the-long-death", 5)], seed=2)
    with contextlib.suppress(Exception):  # el rasgo todavía no está concedido
        _usar(handle, "hour-of-reaping")
    assert not events(live, SaveRolled)


def test_toque_de_la_larga_muerte_gasta_el_ki_pedido() -> None:
    handle, live = start([_monje("way-of-the-long-death", 17)], seed=4)
    _usar(handle, "touch-of-the-long-death", target_id="mon:foe", pool_points=3)
    assert 3 <= _dano(live, "necrotic") <= 60
    from dnd5e_engine.orchestrator import _feature_use_spent

    assert _feature_use_spent(live, "char:hero", "ki") == 3


def test_rayo_de_sol_ataca_dos_veces_desde_nivel_5() -> None:
    handle, live = start([_monje("way-of-the-sun-soul", 5)], seed=1)
    _usar(handle, "radiant-sun-bolt", target_id="mon:foe")
    assert len(events(live, AttackRolled)) == 2
    assert _dano(live, "radiant") >= 2


def test_estallido_solar_con_ki_extra() -> None:
    handle, live = start([_monje("way-of-the-sun-soul", 11)], seed=3)
    _usar(handle, "searing-sunburst", target_id="mon:foe", pool_points=2)
    [salva] = events(live, SaveRolled)
    if not salva.succeeded:
        assert 6 <= _dano(live, "radiant") <= 36


def test_mano_sanadora_cura_a_un_aliado() -> None:
    aliado = pc("char:ally", hp_current=5, hp_max=30, zone_id="0,1")
    handle, live = start([_monje("way-of-mercy"), aliado], seed=1)
    _usar(handle, "hand-of-healing", target_id="char:ally")
    [cura] = events(live, HealingApplied)
    assert cura.target_id == "char:ally"
    assert 4 <= cura.amount <= 7  # 1d4 + SAB 3


def test_mano_danina_tras_atacar_una_vez_por_turno() -> None:
    handle, live = start([_monje("way-of-mercy")], seed=1)
    _usar(handle, "hand-of-harm", target_id="mon:foe")
    assert events(live, CastFailed)[-1].reason == "no_action_economy"
    act(handle, "char:hero", intent_type="attack", weapon_id="unarmed-strike", target_id="mon:foe")
    antes = _dano(live, "necrotic")
    _usar(handle, "hand-of-harm", target_id="mon:foe")
    assert 4 <= _dano(live, "necrotic") - antes <= 7
    _usar(handle, "hand-of-harm", target_id="mon:foe")
    assert events(live, CastFailed)[-1].reason == "no_action_economy"


def test_brazos_del_yo_astral_dano_de_fuerza() -> None:
    handle, live = start([_monje("way-of-the-astral-self")], seed=5)
    _usar(handle, "arms-of-the-astral-self")
    [salva] = events(live, SaveRolled)
    assert salva.ability == "dex"
    if not salva.succeeded:
        assert 2 <= _dano(live, "force") <= 8


def test_afilar_la_hoja_suma_al_ataque_y_al_dano() -> None:
    handle, live = start([_monje("way-of-the-kensei", 11)], seed=1)
    _usar(handle, "sharpen-the-blade", pool_points=3)
    [efecto] = [e.effect for e in events(live, EffectApplied)]
    assert {c.value for c in efecto.changes} == {"3"}
    assert len(efecto.changes) == 4


def test_paso_de_sombra_da_ventaja() -> None:
    handle, live = start([_monje("way-of-shadow", 6)], seed=1)
    _usar(handle, "shadow-step")
    act(handle, "char:hero", intent_type="attack", weapon_id="unarmed-strike", target_id="mon:foe")
    assert events(live, AttackRolled)[0].advantage == "advantage"
