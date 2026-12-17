"""Rasgos 2014 de subclases de los libros con efecto automático en combate."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import (
    AttackRolled,
    DamageApplied,
    HealingApplied,
    TempHpApplied,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


ESPADA = {"intent_type": "attack", "weapon_id": "longsword", "target_id": "mon:foe"}


def _heroe(clase: str, subclase: str, nivel: int = 3, **campos: Any) -> Any:
    base = {
        "class_slug": clase,
        "character_level": nivel,
        "subclass_slug": subclase,
        "strength": 16,
        "charisma": 16,
        "wisdom": 16,
        "equipment": ("longsword",),
    }
    return pc(**(base | campos))


def _tipos(hero: Any, seed: int = 4) -> list[str]:
    handle, live = start([hero], seed=seed)
    act(handle, "char:hero", **ESPADA)
    return [e.damage_type for e in events(live, DamageApplied)]


@pytest.mark.parametrize(
    ("clase", "subclase", "tipo", "campos"),
    [
        ("ranger", "fey-wanderer", "psychic", {}),
        ("ranger", "swarmkeeper", "piercing", {"equipment": ("longsword",)}),
        ("warlock", "the-genie", "thunder", {"chosen_traits": ("genie:djinni",)}),
    ],
)
def test_dano_extra_una_vez_por_turno(clase: str, subclase: str, tipo: str, campos: Any) -> None:
    for seed in range(10):
        tipos = _tipos(_heroe(clase, subclase, **campos), seed)
        if tipos:
            assert tipo in tipos
            return
    raise AssertionError("ningún golpe")


def test_furia_divina_solo_en_furia() -> None:
    hero = _heroe("barbarian", "path-of-the-zealot")
    handle, live = start([hero], seed=4)
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="rage",
        activity_id="dnd5eactivity000",
    )
    act(handle, "char:hero", **ESPADA)
    assert "radiant" in [e.damage_type for e in events(live, DamageApplied)]
    assert "radiant" not in _tipos(_heroe("barbarian", "path-of-the-zealot"))


def test_alma_radiante_suma_carisma_al_fuego() -> None:
    def total(subclase: str) -> int:
        hero = _heroe("warlock", subclase, nivel=6, spells_known=["fire-bolt"])
        handle, live = start([hero], seed=2)
        act(
            handle, "char:hero", intent_type="cast_spell", spell_id="fire-bolt", target_id="mon:foe"
        )
        return sum(e.amount for e in events(live, DamageApplied))

    assert total("the-celestial") - total("the-fiend") == 3


def test_asesinar_da_ventaja_contra_quien_no_actuo() -> None:
    hero = _heroe("rogue", "assassin", dexterity=16)
    handle, live = start([hero], seed=1)
    act(handle, "char:hero", **ESPADA)
    assert events(live, AttackRolled)[0].advantage == "advantage"


def test_audacia_desenfadada_furtivo_a_solas() -> None:
    def dano(subclase: str) -> int:
        hero = _heroe("rogue", subclase, dexterity=16, equipment=("rapier",))
        handle, live = start([hero], seed=3)
        act(handle, "char:hero", intent_type="attack", weapon_id="rapier", target_id="mon:foe")
        return sum(e.amount for e in events(live, DamageApplied))

    assert dano("swashbuckler") > dano("thief")


def test_maldicion_del_hexblade() -> None:
    hero = _heroe("warlock", "the-hexblade", nivel=5)
    handle, live = start([hero], seed=4, encounter=[foe(hp_current=3, hp_max=3)])
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="the-hexblade-hexblades-curse",
        target_id="mon:foe",
    )
    assert combatant(live).bonus_action_available is False
    act(handle, "char:hero", **ESPADA)
    golpes = [e for e in events(live, AttackRolled) if e.is_hit]
    if golpes:
        assert [e.amount for e in events(live, HealingApplied)] == []  # a tope de PG
    hero2 = _heroe("warlock", "the-hexblade", nivel=5, hp_current=10)
    handle, live = start([hero2], seed=4, encounter=[foe(hp_current=3, hp_max=3)])
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="the-hexblade-hexblades-curse",
        target_id="mon:foe",
    )
    act(handle, "char:hero", **ESPADA)
    if any(e.is_hit for e in events(live, AttackRolled)):
        assert [e.amount for e in events(live, HealingApplied)] == [5 + 3]


def test_espiritu_de_lucha() -> None:
    hero = _heroe("fighter", "samurai")
    handle, live = start([hero], seed=1)
    act(handle, "char:hero", intent_type="use_feature", feature_id="samurai-fighting-spirit")
    assert [e.amount for e in events(live, TempHpApplied)] == [5]
    act(handle, "char:hero", **ESPADA)
    assert events(live, AttackRolled)[-1].advantage == "advantage"


def test_sacerdote_de_guerra_ataque_adicional() -> None:
    hero = _heroe("cleric", "war-domain", nivel=1)
    handle, live = start([hero], seed=1)
    act(handle, "char:hero", **ESPADA)
    act(handle, "char:hero", use_bonus_action=True, **ESPADA)
    propios = [e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]
    assert len(propios) == 2
    gastado = live.custom_counters_by_entity["char:hero"]["feature_use:war-domain-war-priest"]
    assert gastado["spent"] == 1
