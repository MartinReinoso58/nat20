"""PHB 2014: opciones de Canalizar divinidad de las subclases (dominios y
juramentos)."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import (
    AttackRolled,
    CastFailed,
    DamageApplied,
    HealingApplied,
    SaveRolled,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _heroe(clase: str, subclase: str, nivel: int = 5, **campos: Any) -> Any:
    base = {
        "class_slug": clase,
        "character_level": nivel,
        "subclass_slug": subclase,
        "wisdom": 18,
        "charisma": 18,
        "strength": 16,
    }
    return pc(**(base | campos))


def _usar(handle: Any, rasgo: str, **intent: Any) -> None:
    act(handle, "char:hero", intent_type="use_feature", feature_id=rasgo, **intent)


def _gastado(live: Any, pool: str) -> int:
    return (
        live.custom_counters_by_entity.get("char:hero", {})
        .get(f"feature_use:{pool}", {})
        .get("spent", 0)
    )


def _estados(live: Any, entity_id: str = "mon:foe") -> set[str]:
    return {c.condition for c in combatant(live, entity_id).conditions}


def test_resplandor_del_alba_dana_a_los_enemigos() -> None:
    handle, live = start([_heroe("cleric", "light-domain")], seed=3)
    _usar(handle, "light-domain-radiance-of-the-dawn")
    assert events(live, CastFailed) == []
    assert _gastado(live, "channel-divinity-cleric") == 1
    [save] = events(live, SaveRolled)
    assert save.ability == "con"
    [dano] = events(live, DamageApplied)
    assert dano.damage_type == "radiant"
    assert dano.amount >= (7 // 2 if save.succeeded else 2 + 5)


def test_otra_subclase_no_puede_usarla() -> None:
    handle, live = start([_heroe("cleric", "life-domain")], seed=3)
    with contextlib.suppress(Exception):
        _usar(handle, "light-domain-radiance-of-the-dawn")
    assert _gastado(live, "channel-divinity-cleric") == 0
    assert events(live, DamageApplied) == []


def test_expulsar_lo_impio_afecta_infernales() -> None:
    for seed in range(20):
        handle, live = start(
            [_heroe("paladin", "oath-of-devotion")],
            seed=seed,
            encounter=[foe(creature_type="fiend")],
        )
        _usar(handle, "channel-divinity-turn-the-unholy")
        [save] = events(live, SaveRolled)
        assert save.dc == 8 + 3 + 4
        if not save.succeeded:
            assert "frightened" in _estados(live)
            return
    raise AssertionError("siempre salvó")


def test_arma_sagrada_suma_carisma_al_ataque() -> None:
    def total(arma: bool) -> int:
        hero = _heroe("paladin", "oath-of-devotion", equipment=("longsword",))
        handle, live = start([hero], seed=5)
        if arma:
            _usar(handle, "channel-divinity-sacred-weapon")
            act(handle, "mon:foe", intent_type="pass")
        act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
        return events(live, AttackRolled)[-1].roll_total

    assert total(True) - total(False) == 4


def test_voto_de_enemistad_da_ventaja_y_es_accion_adicional() -> None:
    hero = _heroe("paladin", "oath-of-vengeance", equipment=("longsword",))
    handle, live = start([hero], seed=5)
    _usar(handle, "oath-of-vengeance-vow-of-enmity", target_id="mon:foe")
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
    assert events(live, AttackRolled)[-1].advantage == "advantage"


@pytest.mark.parametrize(
    ("subclase", "opcion"),
    [
        ("oath-of-conquest", "oath-of-conquest-conquering-presence"),
        ("oathbreaker", "oathbreaker-dreadful-aspect"),
    ],
)
def test_presencia_conquistadora_y_aspecto_aterrador_asustan(subclase: str, opcion: str) -> None:
    for seed in range(20):
        handle, live = start([_heroe("paladin", subclase)], seed=seed)
        _usar(handle, opcion)
        [save] = events(live, SaveRolled)
        if not save.succeeded:
            assert "frightened" in _estados(live)
            return
    raise AssertionError("siempre salvó")


def test_recuperar_la_ventaja_cura_aliados_heridos() -> None:
    herido = pc("char:ally", hp_current=5, initiative=10, zone_id="1,1")
    hero = _heroe("paladin", "oath-of-the-crown")
    h, live = start([hero, herido], seed=1)
    _usar(h, "oath-of-the-crown-turn-the-tide")
    curas = [e for e in events(live, HealingApplied) if e.target_id == "char:ally"]
    assert len(curas) == 1
    assert 5 <= curas[0].amount <= 10


def test_manto_de_sombras_invisible() -> None:
    handle, live = start([_heroe("cleric", "trickery-domain", nivel=6)], seed=1)
    _usar(handle, "trickery-domain-cloak-of-shadows")
    assert "invisible" in _estados(live, "char:hero")
