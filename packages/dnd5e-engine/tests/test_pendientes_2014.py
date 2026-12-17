"""Pendientes 2014: Túnica del archimago, Brazales de arquería, Fuente de
inspiración y los estilos de combate de Tasha."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine import feature_recovery_rules, recover_feature_uses
from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _get_live, start_combat
from dnd5e_engine.spatial import cell_id
from dnd5e_engine.specs import GridScene
from tests.c20_support import act, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")
BASE = {"str": 10, "dex": 14, "con": 14, "int": 16, "wis": 10, "cha": 10}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _mago(*objetos: str, **kw):
    spec = make_build_spec(
        species_slug="human",
        class_slug="wizard",
        level=5,
        ability_scores=BASE,
        equipment=objetos,
        attuned_items=objetos,
        **kw,
    )
    return derive_sheet(spec, loader=L14)


# ── Objetos ─────────────────────────────────────────────────────────────────


def test_tunica_del_archimago_ca_15_mas_des() -> None:
    assert _mago().ac == 12  # 10 + DES (15 con humano: +2)
    assert _mago("robe-of-the-archmagi").ac == 17


def test_tunica_del_archimago_suma_2_a_conjuros() -> None:
    item = L14.get_item("robe-of-the-archmagi")
    assert item is not None
    claves = {c.key: c.value for e in item.passive_effects for c in e.changes}
    assert claves["system.bonuses.spell.dc"] == "+2"
    assert claves["system.bonuses.rsak.attack"] == "+2"


def _dano(arma: str, dx: int, seed: int, **campos) -> int:
    result = asyncio.run(
        start_combat(
            session_id=f"pend-{seed}",
            party=[pc(dexterity=14, strength=14, equipment=(arma,), **campos)],
            encounter=[foe(zone_id=cell_id(dx, 0))],
            grid_scene=GridScene(width=12, height=3),
            rng_seed=seed,
        )
    )
    live = _get_live(result.handle)
    act(result.handle, "char:hero", intent_type="attack", weapon_id=arma, target_id="mon:foe")
    return sum(e.amount for e in events(live, DamageApplied))


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_brazales_de_arqueria_suman_2_con_arcos(seed: int) -> None:
    sin = _dano("shortbow", 4, seed)
    con = _dano("shortbow", 4, seed, attuned_items=("bracers-of-archery",))
    if sin:
        assert con - sin == 2
    ballesta = _dano("light-crossbow", 4, seed, attuned_items=("bracers-of-archery",))
    assert ballesta == _dano("light-crossbow", 4, seed)


# ── Fuente de inspiración ───────────────────────────────────────────────────


def test_fuente_de_inspiracion_recupera_con_descanso_corto() -> None:
    contadores = {"feature_use:bardic-inspiration": {"spent": 3}}
    sin = feature_recovery_rules(["bardic-inspiration"], L14.get_feature)
    con = feature_recovery_rules(["bardic-inspiration", "font-of-inspiration"], L14.get_feature)
    assert recover_feature_uses(contadores, "sr", sin) == {"bardic-inspiration": 3}
    assert recover_feature_uses(contadores, "sr", con) == {"bardic-inspiration": 0}
    assert recover_feature_uses(contadores, "lr", sin) == {"bardic-inspiration": 0}


# ── Estilos de combate de Tasha ─────────────────────────────────────────────


@pytest.mark.parametrize(
    ("clase", "estilo"),
    [
        ("fighter", "unarmed-fighting"),
        ("fighter", "superior-technique"),
        ("paladin", "blessed-warrior"),
        ("paladin", "interception"),
        ("ranger", "druidic-warrior"),
        ("ranger", "thrown-weapon-fighting"),
    ],
)
def test_estilos_de_tasha_en_las_listas(clase: str, estilo: str) -> None:
    doc = L14.get_class(clase)
    assert doc is not None
    pool = {p.slug for c in doc.feature_choices for p in c.pool}
    assert estilo in pool
    assert L14.get_feature(estilo) is not None


def test_combate_a_ciegas_da_vista_ciega() -> None:
    sheet = derive_sheet(
        make_build_spec(
            species_slug="human",
            class_slug="fighter",
            level=1,
            ability_scores=BASE,
            selected_choices=("blind-fighting",),
        ),
        loader=L14,
    )
    assert sheet.senses.blindsight == 10


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_armas_arrojadizas_suman_2_solo_al_lanzarlas(seed: int) -> None:
    estilo = {"fighting_style": "thrown-weapon-fighting"}
    lanzada_sin = _dano("handaxe", 3, seed)
    lanzada_con = _dano("handaxe", 3, seed, **estilo)
    if lanzada_sin:
        assert lanzada_con - lanzada_sin == 2
    assert _dano("handaxe", 1, seed, **estilo) == _dano("handaxe", 1, seed)


def test_combate_sin_armas_usa_d8() -> None:
    golpes = [
        _dano("unarmed-strike", 1, s, fighting_style="unarmed-fighting") for s in range(1, 30)
    ]
    sin = [_dano("unarmed-strike", 1, s) for s in range(1, 30)]
    assert max(golpes) > max(sin)
    assert max(golpes) <= 2 * 8 + 2  # un crítico duplica el d8


# ── Daño con tipo: Golpe divino mejorado y Favor divino ─────────────────────


def _tipos_de_dano(**campos) -> list[str]:
    handle, live = start([pc(class_slug="paladin", strength=16, **campos)], seed=4)
    if "spells_known" in campos:
        act(handle, "char:hero", intent_type="cast_spell", spell_id="divine-favor")
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
    return [e.damage_type for e in events(live, DamageApplied)]


def test_golpe_divino_mejorado_suma_radiante_desde_nivel_11() -> None:
    assert _tipos_de_dano(character_level=10) == ["slashing"]
    assert _tipos_de_dano(character_level=11) == ["slashing", "radiant"]


def test_favor_divino_suma_radiante() -> None:
    tipos = _tipos_de_dano(character_level=5, spell_slots={1: 2}, spells_known=["divine-favor"])
    assert tipos == ["slashing", "radiant"]
