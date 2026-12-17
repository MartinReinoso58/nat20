"""PHB 2014: Resistencia implacable (semiorco) y Furia incansable (bárbaro 11)
dejan al personaje con 1 PG en vez de caer a 0."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import DamageApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _golpeado(seed: int = 1, **campos):
    """El enemigo (+20 al ataque, 1d4+2) golpea al héroe que tiene 1 PG."""
    base = {"hp_current": 1, "hp_max": 30}
    handle, live = start(
        [pc(**(base | campos))],
        seed=seed,
        encounter=[foe(attack_bonus=20, damage_dice="1d4+2")],
    )
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    return live


def test_semiorco_queda_con_1_pg_una_vez() -> None:
    live = _golpeado(species_slug="half-orc")
    assert combatant(live).hp_current == 1
    contadores = live.custom_counters_by_entity["char:hero"]
    assert contadores["feature_use:relentless-endurance"] == {"spent": 1}


def test_semiorco_que_ya_la_uso_cae() -> None:
    live = _golpeado(
        species_slug="half-orc",
        custom_counters={"feature_use:relentless-endurance": {"spent": 1}},
    )
    assert combatant(live).hp_current == 0


def test_humano_cae_a_0() -> None:
    assert combatant(_golpeado(species_slug="human")).hp_current == 0


def test_dano_masivo_no_se_resiste() -> None:
    live = _golpeado(species_slug="half-orc", hp_max=2)  # 1 PG; el daño (3 a 6) deja sobra ≥ 2
    assert combatant(live).hp_current == 0


def test_en_2024_no_hay_resistencia_implacable_2014() -> None:
    set_lib_loader_for_tests(L24)
    assert combatant(_golpeado(species_slug="half-orc")).hp_current == 0


def _barbaro_en_furia(seed: int, **campos):
    hero = pc(class_slug="barbarian", character_level=11, constitution=20, hp_current=1, **campos)
    handle, live = start([hero], seed=seed, encounter=[foe(attack_bonus=20, damage_dice="1d4+2")])
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="rage",
        activity_id="dnd5eactivity000",
    )
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    return live


def test_furia_incansable_tira_salvacion_cd_10() -> None:
    resultados = []
    for seed in range(1, 8):
        live = _barbaro_en_furia(seed)
        [salvacion] = [e for e in events(live, SaveRolled) if e.dc == 10]
        assert salvacion.ability == "con"
        resultados.append((salvacion.succeeded, combatant(live).hp_current))
    assert all((hp == 1) == ok for ok, hp in resultados)
    assert any(ok for ok, _ in resultados)


def test_furia_incansable_sube_la_cd() -> None:
    live = _barbaro_en_furia(1, custom_counters={"feature_use:relentless-rage": {"spent": 2}})
    assert next(e.dc for e in events(live, SaveRolled) if e.ability == "con") == 20


def _golpe(con_furia: bool, seed: int) -> int:
    hero = pc(class_slug="barbarian", character_level=3, strength=16, equipment=("greataxe",))
    handle, live = start([hero], seed=seed)
    if con_furia:
        act(
            handle,
            "char:hero",
            intent_type="use_feature",
            feature_id="rage",
            activity_id="dnd5eactivity000",
        )
    act(handle, "char:hero", intent_type="attack", weapon_id="greataxe", target_id="mon:foe")
    return sum(e.amount for e in events(live, DamageApplied))


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_la_furia_2014_suma_su_dano(seed: int) -> None:
    sin, con = _golpe(False, seed), _golpe(True, seed)
    if sin:
        assert con - sin == 2
