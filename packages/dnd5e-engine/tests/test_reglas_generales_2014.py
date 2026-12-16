"""Reglas generales del PHB 2014 en modo 2014 (agotamiento, descanso largo,
maestría, agarre, sorpresa, conjuros como acción adicional), y que el modo
2024 siga como antes."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import CastFailed, CheckRolled, SaveRolled, SpellCast, TurnStarted
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.rest import HitDicePool, resolve_long_rest
from dnd5e_engine.rules.conditions import (
    active_condition_names,
    conditions_grant_advantage_on_attack,
    conditions_grant_disadvantage_on_ability_checks,
    d20_test_penalty,
    project_passive_save_modifiers,
    project_speed,
)
from dnd5e_engine.types.conditions import ActiveCondition
from tests.c20_support import act, combatant, events, foe, monster_turn, pc, start, wizard

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()


@pytest.fixture
def e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


@pytest.fixture
def e2024() -> Iterator[None]:
    set_lib_loader_for_tests(L24)
    yield
    set_lib_loader_for_tests(None)


def _agotado(nivel: int) -> list[ActiveCondition]:
    return [
        ActiveCondition(
            condition="exhaustion",
            source_entity_id="implied:scenario",
            scope="combat",
            exhaustion_level=nivel,
        )
    ]


# ── Agotamiento ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("nivel", "pruebas", "ataques", "salvaciones", "velocidad"),
    [
        (0, False, False, False, 30),
        (1, True, False, False, 30),
        (2, True, False, False, 15),
        (3, True, True, True, 15),
        (4, True, True, True, 15),
        (5, True, True, True, 0),
    ],
)
def test_agotamiento_2014(e2014, nivel, pruebas, ataques, salvaciones, velocidad) -> None:
    conds = _agotado(nivel) if nivel else []
    names = active_condition_names(conds)
    assert d20_test_penalty(conds) == 0
    assert conditions_grant_disadvantage_on_ability_checks(names) is pruebas
    assert conditions_grant_advantage_on_attack(names, [])[1] is ataques
    assert ("WIS" in project_passive_save_modifiers(names)["passive_save_dis"]) is salvaciones
    assert project_speed(30, names, nivel) == velocidad


def test_agotamiento_2024_sin_cambios(e2024) -> None:
    conds = _agotado(3)
    names = active_condition_names(conds)
    assert d20_test_penalty(conds) == -6
    assert not conditions_grant_disadvantage_on_ability_checks(names)
    assert project_speed(30, names, 3) == 15


def test_aturdido_no_se_mueve_en_2014(e2014) -> None:
    assert project_speed(30, ["stunned"], 0) == 0


def test_aturdido_2024_conserva_velocidad(e2024) -> None:
    assert project_speed(30, ["stunned"], 0) == 30


# ── Descanso largo ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(("restantes", "total", "esperado"), [(0, 8, 4), (0, 1, 1), (3, 5, 5)])
def test_descanso_largo_2014_recupera_la_mitad(e2014, restantes, total, esperado) -> None:
    pool = HitDicePool(hit_die_size=8, dice_remaining=restantes, dice_total=total)
    out = resolve_long_rest(pool, 1, 20)
    assert out.hp_current == 20
    assert out.pool.dice_remaining == esperado


def test_descanso_largo_2024_recupera_todos(e2024) -> None:
    pool = HitDicePool(hit_die_size=8, dice_remaining=0, dice_total=8)
    assert resolve_long_rest(pool, 1, 20).pool.dice_remaining == 8


# ── Maestría de armas ───────────────────────────────────────────────────────


def test_sin_maestria_en_2014() -> None:
    assert L24.get_weapon("longsword").mastery is not None
    assert L14.get_weapon("longsword").mastery is None


# ── Agarre y empujón ────────────────────────────────────────────────────────


def test_agarre_2014_es_prueba_enfrentada(e2014) -> None:
    handle, live = start([pc(strength=18)], seed=5)
    act(handle, "char:hero", intent_type="grapple", target_id="mon:foe")
    checks = events(live, CheckRolled)
    assert [c.actor_id for c in checks] == ["char:hero", "mon:foe"]
    assert checks[0].skill == "athletics"
    assert not events(live, SaveRolled)


def test_agarre_2024_es_salvacion(e2024) -> None:
    handle, live = start([pc(strength=18)], seed=5)
    act(handle, "char:hero", intent_type="grapple", target_id="mon:foe")
    assert events(live, SaveRolled)
    assert not events(live, CheckRolled)


def test_agarrado_2014_sin_desventaja_contra_otros(e2014) -> None:
    _, dis = conditions_grant_advantage_on_attack(["grappled"], [], grappler_id="a", target_id="b")
    assert not dis


# ── Sorpresa ────────────────────────────────────────────────────────────────


def test_sorprendido_2014_no_actua_en_su_primer_turno(e2014) -> None:
    _, live = start([pc(is_surprised=True)], seed=2, encounter=[foe()])
    hero = combatant(live)
    assert "incapacitated" in active_condition_names(hero.conditions)


def test_sorprendido_2024_solo_desventaja_en_iniciativa(e2024) -> None:
    _, live = start([pc(is_surprised=True)], seed=2, encounter=[foe()])
    assert "incapacitated" not in active_condition_names(combatant(live).conditions)


# ── Conjuro como acción adicional ───────────────────────────────────────────


def _clerigo():
    return wizard(
        initiative=25,
        class_slug="cleric",
        wisdom=18,
        spells_known=["healing-word", "sacred-flame", "guiding-bolt"],
        spell_slots={1: 4},
    )


def test_tras_conjuro_adicional_solo_truco_2014(e2014) -> None:
    handle, live = start([_clerigo()], seed=4)
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id="healing-word",
        target_id="char:wiz",
        slot_level=1,
    )
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id="guiding-bolt",
        target_id="mon:foe",
        slot_level=1,
    )
    fails = events(live, CastFailed)
    assert [f.spell_id for f in fails] == ["guiding-bolt"]
    assert fails[0].reason == "no_action_economy"
    act(handle, "char:wiz", intent_type="cast_spell", spell_id="sacred-flame", target_id="mon:foe")
    assert [e.spell_id for e in events(live, SpellCast)] == ["healing-word", "sacred-flame"]


def test_tras_conjuro_adicional_2024_sin_esa_regla(e2024) -> None:
    handle, live = start([_clerigo()], seed=4)
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id="healing-word",
        target_id="char:wiz",
        slot_level=1,
    )
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id="guiding-bolt",
        target_id="mon:foe",
        slot_level=1,
    )
    assert not [f for f in events(live, CastFailed) if f.spell_id == "guiding-bolt"]


def test_la_regla_se_resetea_en_el_turno_siguiente(e2014) -> None:
    handle, live = start([_clerigo()], seed=4)
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id="healing-word",
        target_id="char:wiz",
        slot_level=1,
    )
    act(handle, "char:wiz", intent_type="pass")
    monster_turn(handle)
    assert events(live, TurnStarted)[-1].actor_id == "char:wiz"
    assert not combatant(live, "char:wiz").bonus_spell_cast_this_turn
