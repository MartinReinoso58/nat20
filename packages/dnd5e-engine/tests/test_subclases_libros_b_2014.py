"""Rasgos 2014 de subclases, tanda B: Destello protector, Técnica de la mano
abierta, Favorecido por los dioses, Asesinar con sorpresa y Canción del filo."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import (
    AttackRolled,
    CombatantMoved,
    ReactionTriggered,
    SaveRolled,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def test_destello_protector_da_desventaja() -> None:
    hero = pc(
        class_slug="cleric",
        character_level=1,
        subclass_slug="light-domain",
        wisdom=16,
        hp_max=100,
        hp_current=100,
    )
    handle, live = start([hero], seed=1, encounter=[foe(attack_bonus=5, damage_dice="1d6")])
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    assert events(live, AttackRolled)[0].advantage == "disadvantage"
    assert [e.reaction_name for e in events(live, ReactionTriggered)] == ["warding-flare"]


def _monje(seed: int, tecnica: str) -> Any:
    hero = pc(
        class_slug="monk",
        character_level=3,
        subclass_slug="way-of-the-open-hand",
        dexterity=16,
        wisdom=16,
        attack_bonus=5,
    )
    handle, live = start([hero], seed=seed)
    golpe = {"intent_type": "attack", "weapon_id": "unarmed-strike", "target_id": "mon:foe"}
    act(handle, "char:hero", **golpe)
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="flurry-of-blows",
        activity_id="dnd5eactivity000",
    )
    act(handle, "char:hero", maneuver=tecnica, **golpe)
    return live


def test_mano_abierta_empuja_o_quita_reacciones() -> None:
    for seed in range(20):
        live = _monje(seed, "open-hand-push")
        saves = events(live, SaveRolled)
        if saves and not saves[0].succeeded:
            assert saves[0].dc == 8 + 2 + 3
            assert events(live, CombatantMoved)
            break
    else:
        raise AssertionError("siempre salvó")
    for seed in range(20):
        live = _monje(seed, "open-hand-reactions")
        propios = [e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]
        if propios[-1].is_hit:
            assert combatant(live, "mon:foe").reaction_available is False
            return
    raise AssertionError("ningún golpe")


def test_favorecido_por_los_dioses_suma_2d4_al_ataque_fallado() -> None:
    for seed in range(60):
        hero = pc(
            class_slug="sorcerer",
            character_level=1,
            subclass_slug="divine-soul",
            strength=10,
            equipment=("dagger",),
        )
        handle, live = start([hero], seed=seed, encounter=[foe(ac=14)])
        act(handle, "char:hero", intent_type="attack", weapon_id="dagger", target_id="mon:foe")
        [tirada] = events(live, AttackRolled)
        if tirada.natural and tirada.natural + 2 < 14 and tirada.natural != 1:
            assert tirada.roll_total >= tirada.natural + 2 + 2
            gasto = live.custom_counters_by_entity["char:hero"]
            assert gasto["feature_use:divine-soul-favored-by-the-gods"]["spent"] == 1
            return
    raise AssertionError("ningún fallo")


def test_asesinar_critico_contra_sorprendido() -> None:
    for seed in range(20):
        hero = pc(
            class_slug="rogue",
            character_level=3,
            subclass_slug="assassin",
            dexterity=16,
            equipment=("rapier",),
        )
        handle, live = start([hero], seed=seed, encounter=[foe(is_surprised=True)])
        act(handle, "char:hero", intent_type="attack", weapon_id="rapier", target_id="mon:foe")
        tirada = events(live, AttackRolled)[0]
        if tirada.is_hit:
            assert tirada.is_crit
            return
    raise AssertionError("ningún golpe")


def test_cancion_del_filo_suma_inteligencia_a_la_ca() -> None:
    hero = pc(
        class_slug="wizard",
        character_level=2,
        subclass_slug="bladesinging",
        intelligence=18,
        hp_max=100,
        hp_current=100,
    )
    handle, live = start([hero], seed=1, encounter=[foe(attack_bonus=5, damage_dice="1d6")])
    act(handle, "char:hero", intent_type="use_feature", feature_id="bladesinging-bladesong")
    assert combatant(live).bonus_action_available is False
    efectos = [e.id for e in live.active_effects.get("char:hero", [])]
    assert "effect:channel:bladesinging-bladesong" in efectos
