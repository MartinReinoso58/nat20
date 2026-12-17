"""PHB 2014: rasgos de subclase con efecto en combate (Crítico mejorado del
Campeón, Superviviente, Golpe divino, Lanzamiento potente, Evocación
potenciada, Afinidad elemental, Explosión agonizante y Bendición del Oscuro)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackRolled, DamageApplied, HealingApplied, TempHpApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _crit_con_19(subclase: str | None) -> bool | None:
    for seed in range(200):
        hero = pc(
            class_slug="fighter",
            character_level=3,
            subclass_slug=subclase,
            strength=16,
            equipment=("longsword",),
        )
        handle, live = start([hero], seed=seed)
        act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
        tiradas = [e for e in events(live, AttackRolled) if e.natural == 19]
        if tiradas:
            return tiradas[0].is_crit
    return None


def test_campeon_hace_critico_con_19() -> None:
    assert _crit_con_19("champion") is True
    assert _crit_con_19(None) is False


def test_superviviente_recupera_al_empezar_el_turno() -> None:
    hero = pc(
        class_slug="fighter",
        character_level=18,
        subclass_slug="champion",
        constitution=14,
        hp_current=10,
    )
    _, live = start([hero], seed=1)
    curas = [e.amount for e in events(live, HealingApplied) if e.target_id == "char:hero"]
    assert curas == [7]


def _danos(seed: int, ataque: dict[str, Any], **campos: Any) -> list[tuple[int, str]]:
    hero = pc(**campos)
    handle, live = start([hero], seed=seed)
    antes = len(events(live, DamageApplied))
    act(handle, "char:hero", target_id="mon:foe", **ataque)
    return [(e.amount, e.damage_type) for e in events(live, DamageApplied)[antes:]]


MAZA = {"intent_type": "attack", "weapon_id": "mace"}


def test_golpe_divino_una_vez_por_turno() -> None:
    campos = {
        "class_slug": "cleric",
        "character_level": 8,
        "strength": 16,
        "wisdom": 16,
        "equipment": ("mace",),
    }
    con = _danos(4, MAZA, subclass_slug="life-domain", **campos)
    sin = _danos(4, MAZA, subclass_slug="knowledge-domain", **campos)
    assert "radiant" in [t for _, t in con]
    assert "radiant" not in [t for _, t in sin]
    hero = pc(
        subclass_slug="tempest-domain",
        **(campos | {"character_level": 13, "classes": {"cleric": 8, "fighter": 5}}),
    )
    handle, live = start([hero], seed=4)
    act(handle, "char:hero", target_id="mon:foe", **MAZA)
    act(handle, "char:hero", target_id="mon:foe", **MAZA)
    golpes = [e for e in events(live, AttackRolled) if e.is_hit]
    truenos = [e for e in events(live, DamageApplied) if e.damage_type == "thunder"]
    assert len(golpes) == 2
    assert len(truenos) == 1


def _total(seed: int, ataque: dict[str, Any], **campos: Any) -> int:
    return sum(a for a, _ in _danos(seed, ataque, **campos))


def _comparar(ataque: dict[str, Any], con: dict[str, Any], sin: dict[str, Any], **base: Any) -> int:
    for seed in range(40):
        a, b = _total(seed, ataque, **base, **sin), _total(seed, ataque, **base, **con)
        if a:
            return b - a
    raise AssertionError("ningún golpe")


def test_lanzamiento_potente_suma_sabiduria_a_los_trucos() -> None:
    base = {
        "class_slug": "cleric",
        "character_level": 8,
        "wisdom": 18,
        "spells_known": ["sacred-flame"],
    }
    llama = {"intent_type": "cast_spell", "spell_id": "sacred-flame"}
    assert (
        _comparar(
            llama, {"subclass_slug": "light-domain"}, {"subclass_slug": "life-domain"}, **base
        )
        == 4
    )


RAYO = {"intent_type": "cast_spell", "spell_id": "fire-bolt"}


def test_evocacion_potenciada_suma_inteligencia() -> None:
    base = {
        "class_slug": "wizard",
        "character_level": 10,
        "intelligence": 16,
        "spells_known": ["fire-bolt"],
    }
    con = {"subclass_slug": "school-of-evocation"}
    sin = {"subclass_slug": "school-of-abjuration"}
    assert _comparar(RAYO, con, sin, **base) == 3


def test_afinidad_elemental_solo_con_el_tipo_del_ancestro() -> None:
    base = {
        "class_slug": "sorcerer",
        "character_level": 6,
        "charisma": 18,
        "spells_known": ["fire-bolt"],
        "subclass_slug": "draconic-bloodline",
    }
    assert _comparar(RAYO, {"chosen_traits": ("dr:fire",)}, {}, **base) == 4
    assert _comparar(RAYO, {"chosen_traits": ("dr:cold",)}, {}, **base) == 0


def test_explosion_agonizante_suma_carisma() -> None:
    base = {
        "class_slug": "warlock",
        "character_level": 2,
        "charisma": 16,
        "spells_known": ["eldritch-blast"],
    }
    explosion = {"intent_type": "cast_spell", "spell_id": "eldritch-blast"}
    assert _comparar(explosion, {"chosen_features": ("agonizing-blast",)}, {}, **base) == 3


def test_bendicion_del_oscuro_da_pg_temporales() -> None:
    hero = pc(
        class_slug="warlock",
        character_level=5,
        subclass_slug="the-fiend",
        charisma=18,
        spells_known=["eldritch-blast"],
    )
    for seed in range(20):
        handle, live = start([hero], seed=seed, encounter=[foe(hp_current=1, hp_max=1)])
        act(
            handle,
            "char:hero",
            intent_type="cast_spell",
            spell_id="eldritch-blast",
            target_id="mon:foe",
        )
        if events(live, DamageApplied):
            temporales = [e.amount for e in events(live, TempHpApplied)]
            assert temporales == [9]
            return
    raise AssertionError("ningún golpe")
