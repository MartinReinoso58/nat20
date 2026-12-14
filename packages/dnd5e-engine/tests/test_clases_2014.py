"""Las 12 clases 2014 (SRD 5.1) en el motor: se arman en todos los niveles,
entran en combate y sus rasgos clave que el motor resuelve funcionan."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.scale import resolve_scale_value
from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import CastFailed, DashTaken, HealingApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _own_attacks_per_action
from tests.c20_support import act, combatant, events, pc, start

L14 = BundledAssetLoader(edition="2014")
CLASES = sorted(L14.list_slugs("classes"))
BASE = {"str": 14, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 14}


@pytest.fixture(autouse=True)
def _edicion_2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def test_estan_las_doce_clases_del_manual() -> None:
    assert CLASES == [
        "barbarian",
        "bard",
        "cleric",
        "druid",
        "fighter",
        "monk",
        "paladin",
        "ranger",
        "rogue",
        "sorcerer",
        "warlock",
        "wizard",
    ]


@pytest.mark.parametrize("clase", CLASES)
@pytest.mark.parametrize("nivel", [1, 3, 5, 11, 20])
def test_cada_clase_se_arma_y_entra_en_combate(clase: str, nivel: int) -> None:
    sheet = derive_sheet(
        make_build_spec(species_slug="human", class_slug=clase, level=nivel, ability_scores=BASE),
        loader=L14,
    )
    assert sheet.hp_max > 0
    _, live = start([pc(class_slug=clase, character_level=nivel)], seed=1)
    assert combatant(live).class_slug == clase


@pytest.mark.parametrize("clase", CLASES)
def test_cada_rasgo_concedido_existe_en_el_corpus_2014(clase: str) -> None:
    for grant in L14.get_class(clase).granted_features:
        assert L14.get_feature(grant.slug) is not None, grant.slug


@pytest.mark.parametrize(
    ("clase", "nivel", "ataques"),
    [
        ("fighter", 4, 1),
        ("fighter", 5, 2),
        ("fighter", 11, 3),
        ("fighter", 20, 4),
        ("barbarian", 5, 2),
        ("paladin", 5, 2),
        ("ranger", 5, 2),
        ("monk", 5, 2),
        ("rogue", 20, 1),
        ("wizard", 20, 1),
    ],
)
def test_ataque_adicional_2014(clase: str, nivel: int, ataques: int) -> None:
    _, live = start([pc(class_slug=clase, character_level=nivel)], seed=1)
    assert _own_attacks_per_action(combatant(live)) == ataques


@pytest.mark.parametrize(
    ("clase", "escala", "nivel", "valor"),
    [
        ("barbarian", "rage-damage", 1, 2),
        ("barbarian", "rage-damage", 9, 3),
        ("barbarian", "rage-damage", 16, 4),
        ("rogue", "sneak-attack", 1, "1d6"),
        ("rogue", "sneak-attack", 19, "10d6"),
        ("bard", "inspiration", 1, "d6"),
        ("bard", "inspiration", 15, "d12"),
    ],
)
def test_escalas_2014(clase: str, escala: str, nivel: int, valor: Any) -> None:
    assert resolve_scale_value(clase, escala, level=nivel, loader=L14) == valor


def _usar(handle, **intent: Any) -> None:
    act(handle, "char:hero", intent_type="use_feature", **intent)


def _gastado(live, slug: str) -> int:
    return (
        live.custom_counters_by_entity.get("char:hero", {})
        .get(f"feature_use:{slug}", {})
        .get("spent", 0)
    )


def test_furia_2014() -> None:
    handle, live = start([pc(class_slug="barbarian", character_level=1)], seed=1)
    _usar(handle, feature_id="rage", activity_id="dnd5eactivity000")
    assert events(live, CastFailed) == []
    assert _gastado(live, "rage") == 1


def test_tomar_aliento_2014_cura_1d10_mas_nivel_una_vez_por_descanso_corto() -> None:
    handle, live = start(
        [pc(class_slug="fighter", character_level=3, hp_current=5, hp_max=40)], seed=1
    )
    _usar(handle, feature_id="second-wind", activity_id="zumaUC11cpntqme1")
    [heal] = events(live, HealingApplied)
    assert 1 + 3 <= heal.amount <= 10 + 3
    assert L14.get_feature("second-wind").uses.max == "1"


def test_oleada_de_accion_2014() -> None:
    handle, live = start([pc(class_slug="fighter", character_level=2)], seed=1)
    _usar(handle, feature_id="action-surge", activity_id="jtpVG47zPBUI0CZ5")
    assert events(live, CastFailed) == []
    assert combatant(live).extra_actions_remaining == 1


def test_imposicion_de_manos_2014() -> None:
    handle, live = start(
        [pc(class_slug="paladin", character_level=4, hp_current=5, hp_max=40)], seed=1
    )
    _usar(
        handle,
        feature_id="lay-on-hands",
        activity_id="gXZh9aGHcywV9huC",
        target_id="char:hero",
        pool_points=7,
    )
    assert [e.amount for e in events(live, HealingApplied)] == [7]


def test_accion_astuta_2014_correr_como_accion_adicional() -> None:
    handle, live = start([pc(class_slug="rogue", character_level=2)], seed=1)
    act(handle, "char:hero", intent_type="dash", use_bonus_action=True)
    [dash] = events(live, DashTaken)
    assert dash.budget_consumed == "bonus_action"


def test_inspiracion_de_bardo_2014() -> None:
    ally = pc("char:ally", initiative=10)
    handle, live = start([pc(class_slug="bard", character_level=1, charisma=16), ally], seed=1)
    _usar(
        handle,
        feature_id="bardic-inspiration",
        activity_id="dnd5eactivity000",
        target_id="char:ally",
    )
    assert events(live, CastFailed) == []
    assert any(e.id == "effect:inspired" for e in live.active_effects.get("char:ally", []))


# ── Golpe divino 2014 ───────────────────────────────────────────────────────


def _paladin(nivel: int = 5, **kwargs: Any):
    from tests.c20_support import foe

    encounter = [foe(**kwargs)] if kwargs else None
    return start(
        [
            pc(
                class_slug="paladin",
                character_level=nivel,
                strength=16,
                attack_bonus=20,
                spell_slots={1: 4, 2: 2},
            )
        ],
        seed=3,
        encounter=encounter,
    )


def _espadazo(handle) -> None:
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")


def _smite(handle, slot: int) -> None:
    _usar(
        handle,
        feature_id="divine-smite",
        activity_id="dnd5eactivity000",
        target_id="mon:foe",
        slot_level=slot,
    )


def _radiante(live) -> list[int]:
    from dnd5e_engine.events import DamageApplied

    return [e.amount for e in events(live, DamageApplied) if e.damage_type == "radiant"]


def test_golpe_divino_sin_impactar_se_rechaza() -> None:
    handle, live = _paladin()
    _smite(handle, 1)
    assert [e.reason for e in events(live, CastFailed)] == ["target_invalid"]
    assert live.spell_slots_by_entity["char:hero"][1] == 4


@pytest.mark.parametrize(("slot", "dados"), [(1, 2), (2, 3)])
def test_golpe_divino_2d8_mas_1d8_por_nivel(slot: int, dados: int) -> None:
    handle, live = _paladin()
    _espadazo(handle)
    _smite(handle, slot)
    assert events(live, CastFailed) == []
    [dano] = _radiante(live)
    assert dados <= dano <= 8 * dados
    # un solo golpe divino por impacto
    _smite(handle, 1)
    assert [e.reason for e in events(live, CastFailed)] == ["target_invalid"]


def test_golpe_divino_gasta_el_espacio() -> None:
    handle, live = _paladin()
    _espadazo(handle)
    _smite(handle, 2)
    assert live.spell_slots_by_entity["char:hero"] == {1: 4, 2: 1}


def test_golpe_divino_sin_espacio_se_rechaza() -> None:
    handle, live = _paladin()
    _espadazo(handle)
    _smite(handle, 3)
    assert [e.reason for e in events(live, CastFailed)] == ["no_slot"]


def test_golpe_divino_suma_1d8_contra_muertos_vivientes() -> None:
    maximos = []
    for creature_type in ("humanoid", "undead"):
        handle, live = _paladin(creature_type=creature_type)
        _espadazo(handle)
        _smite(handle, 1)
        maximos.append(_radiante(live))
    assert all(len(r) == 1 for r in maximos)
    assert 3 <= maximos[1][0] <= 24


@pytest.mark.parametrize(
    ("slot", "tipo", "nivel_de_dados"),
    [
        (1, "humanoid", 1),
        (3, "humanoid", 3),
        (4, "humanoid", 4),
        (5, "humanoid", 4),
        (5, "fiend", 5),
    ],
)
def test_tope_de_5d8_y_extra_contra_infernales(slot: int, tipo: str, nivel_de_dados: int) -> None:
    """Base 2d8 + 1d8 por nivel sobre el 1.º: nivel 4 o más da 5d8; contra
    infernales o muertos vivientes, uno más."""
    from dnd5e_engine import PlayerIntent
    from dnd5e_engine.orchestrator import _divine_smite_dice_level

    _, live = _paladin(creature_type=tipo)
    intent = PlayerIntent(
        intent_type="use_feature",
        feature_id="divine-smite",
        activity_id="dnd5eactivity000",
        target_id="mon:foe",
        slot_level=slot,
    )
    assert _divine_smite_dice_level(live, intent) == nivel_de_dados
