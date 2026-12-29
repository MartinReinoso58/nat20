"""PHB, SCAG y TCE 2014: alcances y duraciones de opciones de subclase de
clérigo, paladín y monje."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackRolled, CastFailed, HealingApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _effective_speed, _LiveCombat, _open_hand_2014
from dnd5e_engine.spatial import cell_id
from tests.c20_support import act, combatant, events, foe, monster_turn, pc, start

HERO, FOE = "char:hero", "mon:foe"


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(BundledAssetLoader(edition="2014"))
    yield
    set_lib_loader_for_tests(None)


def _pj(clase: str, subclase: str, nivel: int, **campos: Any) -> Any:
    base = {"wisdom": 18, "charisma": 18, "strength": 16, "dexterity": 16, "attack_bonus": 5}
    return pc(
        **(base | {"class_slug": clase, "subclass_slug": subclase, "character_level": nivel}),
        **campos,
    )


def _usar(handle: Any, rasgo: str, **intent: Any) -> None:
    act(handle, HERO, intent_type="use_feature", feature_id=rasgo, **intent)


def _estados(live: _LiveCombat, who: str = FOE) -> set[str]:
    return {c.condition for c in combatant(live, who).conditions}


def test_abjuracion_arcana_una_criatura_y_destierro_por_vd() -> None:
    vistos = set()
    for seed in range(12):
        handle, live = start(
            [_pj("cleric", "arcana-domain", 8)],
            seed=seed,
            encounter=[
                foe(monster_template_slug="imp", creature_type="fiend"),  # VD 1
                foe(
                    entity_id="mon:b",
                    monster_template_slug="imp",
                    creature_type="fiend",
                    zone_id=cell_id(2, 0),
                ),
            ],
        )
        _usar(handle, "arcana-domain-arcane-abjuration", target_id="mon:b")
        [salva] = events(live, SaveRolled)
        assert salva.target_id == "mon:b"
        assert ("incapacitated" in _estados(live, "mon:b")) == (not salva.succeeded)
        vistos.add(salva.succeeded)
    assert vistos == {True, False}


def test_abjurar_enemigo_desventaja_y_media_velocidad() -> None:
    vistos = set()
    for seed in range(40):
        handle, live = start(
            [_pj("paladin", "oath-of-vengeance", 5)],
            seed=seed,
            encounter=[foe(monster_template_slug="zombie", creature_type="undead", base_speed=30)],
        )
        _usar(handle, "oath-of-vengeance-abjure-enemy", target_id=FOE)
        [salva] = events(live, SaveRolled)
        assert salva.advantage == "disadvantage"
        assert _effective_speed(combatant(live, FOE), live) == (15 if salva.succeeded else 0)
        vistos.add(salva.succeeded)
    assert vistos == {True, False}


@pytest.mark.parametrize(
    ("clase", "subclase", "nivel", "rasgo"),
    [
        ("paladin", "oath-of-vengeance", 3, "oath-of-vengeance-vow-of-enmity"),
        ("paladin", "oath-of-the-ancients", 3, "oath-of-the-ancients-natures-wrath"),
        ("monk", "way-of-the-long-death", 17, "touch-of-the-long-death"),
    ],
)
def test_fuera_de_alcance_no_gasta_nada(clase: str, subclase: str, nivel: int, rasgo: str) -> None:
    lejos = [foe(zone_id=cell_id(5, 0))]
    handle, live = start([_pj(clase, subclase, nivel)], seed=1, encounter=lejos)
    _usar(handle, rasgo, target_id=FOE)
    assert [e.reason for e in events(live, CastFailed)] == ["out_of_range"]
    assert combatant(live).action_available
    assert combatant(live).bonus_action_available
    assert not live.custom_counters_by_entity.get(HERO)


def test_paso_de_sombra_solo_el_primer_ataque_cuerpo_a_cuerpo() -> None:
    handle, live = start(
        [_pj("monk", "way-of-shadow", 6)], seed=4, encounter=[foe(hp_current=200, hp_max=200)]
    )
    _usar(handle, "shadow-step")
    for _ in range(2):
        act(handle, HERO, intent_type="attack", weapon_id="unarmed-strike", target_id=FOE)
    assert [e.advantage for e in events(live, AttackRolled)] == ["advantage", "normal"]


def test_mano_abierta_sin_reacciones_hasta_el_proximo_turno_del_monje() -> None:
    handle, live = start([_pj("monk", "way-of-the-open-hand", 6)], seed=1)
    _open_hand_2014(live, combatant(live), combatant(live, FOE), "open-hand-reactions")
    act(handle, HERO, intent_type="pass")
    monster_turn(handle)
    assert not combatant(live, FOE).reaction_available
    act(handle, HERO, intent_type="pass")
    assert combatant(live, FOE).reaction_available


def _ki(live: _LiveCombat) -> int:
    return sum(
        int(v.get("spent", 0))
        for k, v in live.custom_counters_by_entity.get(HERO, {}).items()
        if k == "feature_use:ki"
    )


@pytest.mark.parametrize(("nivel", "ki_extra"), [(11, 0), (10, 1)])
def test_misericordia_11_no_paga_ki_dentro_de_la_rafaga(nivel: int, ki_extra: int) -> None:
    handle, live = start(
        [_pj("monk", "way-of-mercy", nivel, hp_current=5, hp_max=60)],
        seed=4,
        encounter=[foe(hp_current=200, hp_max=200)],
    )
    golpe = {"intent_type": "attack", "weapon_id": "unarmed-strike", "target_id": FOE}
    for _ in range(2):
        act(handle, HERO, **golpe)
    act(
        handle,
        HERO,
        intent_type="use_feature",
        feature_id="flurry-of-blows",
        activity_id="dnd5eactivity000",
    )
    antes = _ki(live)
    if nivel == 11:
        _usar(handle, "hand-of-healing", target_id=HERO)
        assert events(live, HealingApplied)
        assert combatant(live).flurry_strikes_remaining == 1
    act(handle, HERO, **golpe)
    _usar(handle, "hand-of-harm", target_id=FOE)
    assert _ki(live) - antes == ki_extra
