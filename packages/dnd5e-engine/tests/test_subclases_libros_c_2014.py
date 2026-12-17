"""Rasgos 2014 de subclases, tanda C: Matador de colosos, Presa del matador,
Emboscador temible, Poderío del gigante y Tótem del oso."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")
ESPADA = {"intent_type": "attack", "weapon_id": "longsword", "target_id": "mon:foe"}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _golpes(hero: Any, seed: int, *, antes: dict[str, Any] | None = None, **enemigo: Any) -> int:
    handle, live = start([hero], seed=seed, encounter=[foe(**enemigo)])
    if antes:
        act(handle, "char:hero", **antes)
    act(handle, "char:hero", **ESPADA)
    return sum(e.amount for e in events(live, DamageApplied) if e.target_id == "mon:foe")


def _explorador(subclase: str, **campos: Any) -> Any:
    base = {
        "class_slug": "ranger",
        "character_level": 3,
        "subclass_slug": subclase,
        "strength": 16,
        "equipment": ("longsword",),
    }
    return pc(**(base | campos))


_BASE = pc(class_slug="ranger", character_level=3, strength=16, equipment=("longsword",))


def _hay_extra(hero: Any, **kw: Any) -> bool:
    for seed in range(10):
        base = _golpes(_BASE, seed, **{k: v for k, v in kw.items() if k != "antes"})
        if base:
            return _golpes(hero, seed, **kw) > base
    raise AssertionError("ningún golpe")


def test_matador_de_colosos_solo_contra_heridos() -> None:
    hero = _explorador("hunter", chosen_features=("colossus-slayer",))
    assert _hay_extra(hero, hp_current=400)
    assert not _hay_extra(hero)


def test_presa_del_matador() -> None:
    hero = _explorador("monster-slayer")
    presa = {
        "intent_type": "use_feature",
        "feature_id": "monster-slayer-slayers-prey",
        "target_id": "mon:foe",
    }
    assert _hay_extra(hero, antes=presa)
    assert not _hay_extra(hero)


def test_emboscador_temible_primera_ronda() -> None:
    assert _hay_extra(_explorador("gloom-stalker"))


def test_poderio_del_gigante() -> None:
    hero = pc(
        class_slug="fighter",
        character_level=3,
        subclass_slug="rune-knight",
        strength=16,
        equipment=("longsword",),
    )
    poder = {"intent_type": "use_feature", "feature_id": "rune-knight-giants-might"}
    assert _hay_extra(hero, antes=poder)


def test_totem_del_oso_resiste_todo_menos_psiquico() -> None:
    def dano(totem: str) -> int:
        hero = pc(
            class_slug="barbarian",
            character_level=3,
            subclass_slug="path-of-the-totem-warrior",
            chosen_traits=(f"totem:{totem}",),
            hp_max=100,
            hp_current=100,
        )
        handle, live = start(
            [hero], seed=1, encounter=[foe(attack_bonus=20, damage_dice="20", damage_type="fire")]
        )
        act(
            handle,
            "char:hero",
            intent_type="use_feature",
            feature_id="rage",
            activity_id="dnd5eactivity000",
        )
        act(handle, "char:hero", intent_type="pass")
        monster_turn(handle)
        return sum(e.amount for e in events(live, DamageApplied) if e.target_id == "char:hero")

    assert dano("bear") * 2 == dano("wolf")


def _monje(subclase: str, **campos: Any) -> Any:
    base = {
        "class_slug": "monk",
        "character_level": 3,
        "subclass_slug": subclase,
        "dexterity": 16,
        "wisdom": 16,
        "attack_bonus": 5,
    }
    return pc(**(base | campos))


def test_tecnica_del_borracho_destraba() -> None:
    from tests.c20_support import combatant

    handle, live = start([_monje("way-of-the-drunken-master")], seed=1)
    golpe = {"intent_type": "attack", "weapon_id": "unarmed-strike", "target_id": "mon:foe"}
    act(handle, "char:hero", **golpe)
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="flurry-of-blows",
        activity_id="dnd5eactivity000",
    )
    assert combatant(live).disengaging_this_turn


def test_toque_de_la_muerte_da_pg_temporales() -> None:
    from dnd5e_engine.events import TempHpApplied

    for seed in range(10):
        handle, live = start(
            [_monje("way-of-the-long-death")], seed=seed, encounter=[foe(hp_current=1, hp_max=1)]
        )
        act(
            handle,
            "char:hero",
            intent_type="attack",
            weapon_id="unarmed-strike",
            target_id="mon:foe",
        )
        if events(live, DamageApplied):
            assert [e.amount for e in events(live, TempHpApplied)] == [3 + 3]
            return
    raise AssertionError("ningún golpe")
