"""PHB 2014: maniobras del Maestro de batalla y Frenesí del Berserker."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackRolled, CombatantMoved, DamageApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _guerrero(subclase: str | None = "battle-master", nivel: int = 3, **campos: Any) -> Any:
    base = {
        "class_slug": "fighter",
        "character_level": nivel,
        "subclass_slug": subclase,
        "strength": 16,
        "equipment": ("longsword",),
    }
    return pc(**(base | campos))


def _gastados(live: Any) -> int:
    return (
        live.custom_counters_by_entity.get("char:hero", {})
        .get("feature_use:superiority-dice", {})
        .get("spent", 0)
    )


def _atacar(handle: Any, **extra: Any) -> None:
    act(
        handle,
        "char:hero",
        intent_type="attack",
        weapon_id="longsword",
        target_id="mon:foe",
        **extra,
    )


def _total(subclase: str | None, maniobra: str, seed: int) -> tuple[int, Any]:
    handle, live = start([_guerrero(subclase)], seed=seed)
    _atacar(handle, maneuver=maniobra)
    return sum(e.amount for e in events(live, DamageApplied)), live


def test_maniobra_suma_el_dado_y_lo_gasta() -> None:
    for seed in range(20):
        con, live = _total("battle-master", "trip", seed)
        sin, _ = _total(None, "trip", seed)
        if sin:
            assert 1 <= con - sin <= 8
            assert _gastados(live) == 1
            [save] = events(live, SaveRolled)
            assert (save.ability, save.dc) == ("str", 8 + 2 + 3)
            return
    raise AssertionError("ningún golpe")


def test_empujon_aleja_15_pies() -> None:
    for seed in range(20):
        _, live = _total("battle-master", "pushing", seed)
        saves = events(live, SaveRolled)
        if saves and not saves[0].succeeded:
            assert events(live, CombatantMoved)
            return
    raise AssertionError("siempre salvó")


def test_sin_dados_no_hay_maniobra() -> None:
    handle, live = start([_guerrero()], seed=1)
    live.custom_counters_by_entity.setdefault("char:hero", {})["feature_use:superiority-dice"] = {
        "spent": 4
    }
    _atacar(handle, maneuver="trip")
    assert events(live, SaveRolled) == []


def test_ataque_preciso_suma_al_ataque_si_falla() -> None:
    for seed in range(60):
        hero = _guerrero()
        handle, live = start([hero], seed=seed, encounter=[foe(ac=16)])
        _atacar(handle, maneuver="precision")
        [tirada] = events(live, AttackRolled)
        base = tirada.natural + 5 if tirada.natural else 0
        if tirada.natural not in (None, 1, 20) and base < 16:
            assert _gastados(live) == 1
            assert tirada.roll_total > base
            return
    raise AssertionError("ningún fallo")


def test_frenesi_ataque_adicional_en_furia() -> None:
    hero = pc(
        class_slug="barbarian",
        character_level=3,
        subclass_slug="path-of-the-berserker",
        strength=16,
        equipment=("greataxe",),
    )
    handle, live = start([hero], seed=2)
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="rage",
        activity_id="dnd5eactivity000",
    )
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    golpe = {"intent_type": "attack", "weapon_id": "greataxe", "target_id": "mon:foe"}
    act(handle, "char:hero", **golpe)
    act(handle, "char:hero", use_bonus_action=True, **golpe)
    assert len([e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]) == 2
    assert not combatant(live).bonus_action_available


def test_frenesi_deja_agotamiento_al_terminar_la_furia() -> None:
    from dnd5e_engine.orchestrator import _end_rage

    hero = pc(
        class_slug="barbarian",
        character_level=3,
        subclass_slug="path-of-the-berserker",
        strength=16,
        equipment=("greataxe",),
    )
    handle, live = start([hero], seed=2)
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="rage",
        activity_id="dnd5eactivity000",
    )
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    golpe = {"intent_type": "attack", "weapon_id": "greataxe", "target_id": "mon:foe"}
    act(handle, "char:hero", **golpe)
    act(handle, "char:hero", use_bonus_action=True, **golpe)
    _end_rage(live, "char:hero", "remove_ieffect")
    niveles = [
        c.exhaustion_level for c in combatant(live).conditions if c.condition == "exhaustion"
    ]
    assert niveles == [1]


def test_experto_en_ballestas_ataque_adicional() -> None:
    hero = pc(
        feats=("crossbow-expert",),
        dexterity=16,
        strength=14,
        equipment=("shortsword", "hand-crossbow"),
    )
    handle, live = start([hero], seed=1)
    act(handle, "char:hero", intent_type="attack", weapon_id="shortsword", target_id="mon:foe")
    act(
        handle,
        "char:hero",
        intent_type="attack",
        weapon_id="hand-crossbow",
        target_id="mon:foe",
        use_bonus_action=True,
    )
    propios = [e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]
    assert len(propios) == 2
    assert not combatant(live).bonus_action_available
