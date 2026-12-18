"""Conjuros 2014 de los libros que antes estaban solo descritos."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import DamageApplied, TempHpApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")
ESPADA = {"intent_type": "attack", "weapon_id": "longsword", "target_id": "mon:foe"}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _paladin(conjuro: str, **campos: Any) -> Any:
    base = {
        "class_slug": "paladin",
        "character_level": 17,
        "strength": 16,
        "charisma": 16,
        "spell_slots": {1: 4, 2: 3, 3: 3, 4: 3, 5: 2},
        "spells_known": [conjuro],
        "equipment": ("longsword",),
        "hp_max": 100,
        "hp_current": 100,
    }
    return pc(**(base | campos))


def _tipos_tras(conjuro: str, seed: int = 3, **lanzar: Any) -> list[str]:
    for s in range(seed, seed + 20):
        handle, live = start([_paladin(conjuro)], seed=s)
        act(handle, "char:hero", intent_type="cast_spell", spell_id=conjuro, **lanzar)
        if live.current_actor_id != "char:hero":
            act(handle, "mon:foe", intent_type="pass")
        antes = len(events(live, DamageApplied))
        act(handle, "char:hero", **ESPADA)
        tipos = [e.damage_type for e in events(live, DamageApplied)[antes:]]
        if tipos:
            return tipos
    raise AssertionError("ningún golpe")


@pytest.mark.parametrize(
    ("conjuro", "tipo"),
    [("holy-weapon", "radiant"), ("zephyr-strike", "force"), ("ensnaring-strike", "piercing")],
)
def test_conjuros_que_suman_dano_al_arma(conjuro: str, tipo: str) -> None:
    assert tipo in _tipos_tras(conjuro)


def test_armadura_de_agathys_da_pg_temporales() -> None:
    hero = pc(
        class_slug="warlock",
        character_level=3,
        charisma=16,
        spell_slots={2: 2},
        spells_known=["armor-of-agathys"],
    )
    handle, live = start([hero], seed=1)
    act(
        handle,
        "char:hero",
        intent_type="cast_spell",
        spell_id="armor-of-agathys",
        target_id="char:hero",
        slot_level=2,
    )
    assert [e.amount for e in events(live, TempHpApplied)] == [10]


def test_custodia_de_cuchillas_resiste_armas() -> None:
    def dano(custodia: bool) -> int:
        hero = pc(
            class_slug="wizard",
            character_level=1,
            spells_known=["blade-ward"],
            hp_max=100,
            hp_current=100,
        )
        handle, live = start(
            [hero],
            seed=1,
            encounter=[foe(attack_bonus=20, damage_dice="20", damage_type="slashing")],
        )
        if custodia:
            act(
                handle,
                "char:hero",
                intent_type="cast_spell",
                spell_id="blade-ward",
                target_id="char:hero",
            )
        else:
            act(handle, "char:hero", intent_type="pass")
        monster_turn(handle)
        return sum(e.amount for e in events(live, DamageApplied) if e.target_id == "char:hero")

    assert dano(True) * 2 == dano(False)


def test_investidura_de_llama_da_inmunidad_al_fuego() -> None:
    def fuego(investidura: bool, seed: int) -> int:
        hero = pc(
            class_slug="wizard",
            character_level=11,
            spell_slots={6: 1},
            spells_known=["investiture-of-flame"],
            hp_max=200,
            hp_current=200,
            ac=1,
        )
        handle, live = start(
            [hero],
            seed=seed,
            encounter=[foe(monster_template_slug="fire-elemental", hp_current=500, hp_max=500)],
        )
        if investidura:
            act(
                handle,
                "char:hero",
                intent_type="cast_spell",
                spell_id="investiture-of-flame",
                target_id="char:hero",
            )
        else:
            act(handle, "char:hero", intent_type="pass")
        monster_turn(handle)
        return sum(
            e.amount
            for e in events(live, DamageApplied)
            if e.target_id == "char:hero" and e.damage_type == "fire"
        )

    assert sum(fuego(False, s) for s in range(1, 6)) > 0
    assert sum(fuego(True, s) for s in range(1, 6)) == 0


def test_muro_de_luz_ciega_y_hoja_del_desastre_ataca() -> None:
    muro = L14.get_spell("wall-of-light")
    assert muro is not None
    assert any("blinded" in e.statuses for e in muro.passive_effects)
    hoja = L14.get_spell("blade-of-disaster")
    assert hoja is not None
    [ataque] = hoja.activities
    assert ataque.kind == "attack"
    assert ataque.attack.critical.threshold == 18  # type: ignore[union-attr]
