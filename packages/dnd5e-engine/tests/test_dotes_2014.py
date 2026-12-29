"""Trasfondos, dotes, estilos de combate y elecciones de raza 2014."""

from __future__ import annotations

import random
from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader
from dnd5e_srd_data.schema.common import DamagePart

from dnd5e_engine.activities.dice import roll_damage_part
from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import AttackRolled, DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()
BASE = {"str": 15, "dex": 14, "con": 14, "int": 10, "wis": 10, "cha": 8}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _sheet(**kw):
    args = {"species_slug": "human", "class_slug": "fighter", "level": 4, "ability_scores": BASE}
    return derive_sheet(make_build_spec(**(args | kw)), loader=L14)


# ── Trasfondos y dotes en el corpus ─────────────────────────────────────────


def test_trasfondos_2014_sin_dote_ni_caracteristicas() -> None:
    sheet = _sheet(background_slug="soldier")
    assert sheet.feats == ()
    assert {"athletics", "intimidation"} <= sheet.skill_proficiencies
    # 26 de Manual, Costa de la Espada y Eberron + 5 de Strixhaven + Atleta (Theros).
    assert len(L14.list_slugs("backgrounds")) == 26 + 5 + 1
    assert L24.get_background("folk-hero") is None


def test_un_trasfondo_2014_no_acepta_subir_caracteristicas() -> None:
    with pytest.raises(ValueError):
        _sheet(background_slug="soldier", selected_choices=("background:str+2,con+1",))


def test_dotes_2014() -> None:
    # 73 + Hoja revivida y Magia svirfneblin + Strixhaven (6) + Fizban (3 dotes y 8 dones) + Theros (9 dones).
    assert len(L14.list_slugs("feats")) == 73 + 2 + 6 + 3 + 8 + 9
    assert L14.get_feat("great-weapon-master") is not None
    assert L14.get_feat("boon-of-fate") is None  # dote épica de 2024


@pytest.mark.parametrize(
    ("dote", "campo", "esperado"),
    [("tough", "hp_max", 8), ("mobile", "base_speed", 10)],
)
def test_dotes_que_cambian_la_hoja(dote: str, campo: str, esperado: int) -> None:
    sin = _sheet()
    con = _sheet(selected_choices=(f"feat:fighter:4:{dote}",))
    assert getattr(con, campo) - getattr(sin, campo) == esperado


# ── Raza: +1 a elección y dote del humano variante ──────────────────────────


def test_semielfo_suma_dos_mas_uno_a_eleccion() -> None:
    sheet = _sheet(species_slug="half-elf", selected_choices=("species:str+1,con+1",))
    assert sheet.ability_scores.strength == 16
    assert sheet.ability_scores.constitution == 15
    assert sheet.ability_scores.charisma == 10


@pytest.mark.parametrize(
    "token", ["species:str+2", "species:cha+1,str+1", "species:str+1,con+1,dex+1"]
)
def test_semielfo_respeta_el_presupuesto(token: str) -> None:
    with pytest.raises(ValueError):
        _sheet(species_slug="half-elf", selected_choices=(token,))


def test_humano_variante_con_dote() -> None:
    sheet = _sheet(
        species_slug="variant-human",
        level=1,
        selected_choices=("species:str+1,dex+1", "species-feat:alert"),
    )
    assert sheet.ability_scores.strength == 16
    assert sheet.feats == ("alert",)


def test_solo_el_humano_variante_tiene_dote_de_raza() -> None:
    with pytest.raises(ValueError):
        _sheet(selected_choices=("species-feat:alert",))


# ── Estilos de combate ──────────────────────────────────────────────────────


def test_el_estilo_elegido_llega_al_combate() -> None:
    sheet = _sheet(selected_choices=("archery",))
    assert "archery" in sheet.chosen_features
    _, live = start([pc(chosen_features=sheet.chosen_features)], seed=1)
    assert combatant(live).fighting_styles == ("archery",)


def test_combate_con_armas_grandes_2014_repite_1_y_2() -> None:
    parte = DamagePart(dice="2d6", damage_type="slashing")
    rng = random.Random(5)
    tiradas = [roll_damage_part(parte, rng, die_floor=-3) for _ in range(400)]
    # Repetir puede volver a dar 1 o 2: el mínimo sigue siendo 2 (no 6).
    assert min(tiradas) < 6
    assert sum(tiradas) / len(tiradas) > 7.5  # promedio sin el estilo: 7


def _ataque(**intent) -> tuple[list[AttackRolled], list[int]]:
    handle, live = start(
        [
            pc(
                attack_bonus=5,
                strength=10,
                feats=intent.pop("feats", ()),
                fighting_style=intent.pop("style", None),
            )
        ],
        seed=10,
    )
    act(handle, "char:hero", intent_type="attack", target_id="mon:foe", **intent)
    return events(live, AttackRolled), [e.amount for e in events(live, DamageApplied)]


def test_combate_con_un_arma_suma_2() -> None:
    _, sin = _ataque(weapon_id="longsword")
    _, con = _ataque(weapon_id="longsword", style="dueling")
    assert con[0] - sin[0] == 2
    _, dos_manos = _ataque(weapon_id="longsword", style="dueling", two_handed=True)
    _, dos_manos_sin = _ataque(weapon_id="longsword", two_handed=True)
    assert dos_manos == dos_manos_sin


def test_maestro_de_armas_grandes_menos_5_mas_10() -> None:
    normal, d_normal = _ataque(weapon_id="greatsword", feats=("great-weapon-master",))
    fuerte, d_fuerte = _ataque(
        weapon_id="greatsword", feats=("great-weapon-master",), power_attack=True
    )
    assert normal[0].roll_total - fuerte[0].roll_total == 5
    if fuerte[0].is_hit and normal[0].is_hit:
        assert d_fuerte[0] - d_normal[0] == 10


def test_sin_la_dote_power_attack_no_hace_nada() -> None:
    normal, _ = _ataque(weapon_id="greatsword")
    fuerte, _ = _ataque(weapon_id="greatsword", power_attack=True)
    assert normal[0].roll_total == fuerte[0].roll_total


def test_alerta_2014_suma_5_y_evita_la_sorpresa() -> None:
    _, sin = start([pc(initiative=None, dexterity=10)], seed=8)
    _, con = start([pc(initiative=None, dexterity=10, feats=("alert",), is_surprised=True)], seed=8)
    assert combatant(con).initiative - combatant(sin).initiative == 5
    assert "incapacitated" not in [c.condition for c in combatant(con).conditions]
