"""Efectos especiales de objetos 2014: daño extra según el tipo de criatura,
ataques alternativos, crítico de Afilada y efectos pasivos de la hoja."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")
BASE = {"str": 15, "dex": 14, "con": 14, "int": 10, "wis": 10, "cha": 8}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _tipos(arma: str, plantilla: str | None = None, actividad: str | None = None) -> list[str]:
    enemigo = (
        [foe(monster_template_slug=plantilla, hp_current=500, hp_max=500, ac=1)]
        if plantilla
        else None
    )
    handle, live = start(
        [pc(strength=10, equipment=(arma,), attuned_items=(arma,))], seed=10, encounter=enemigo
    )
    act(
        handle,
        "char:hero",
        intent_type="attack",
        weapon_id=arma,
        target_id="mon:foe",
        activity_id=actividad,
    )
    return [str(e.damage_type) for e in events(live, DamageApplied)]


@pytest.mark.parametrize(
    ("arma", "contra", "a_favor", "extra"),
    [
        ("dragon-slayer-longsword", "orc", "young-red-dragon", "slashing"),
        ("giant-slayer-longsword", "orc", "hill-giant", "slashing"),
        ("holy-avenger-longsword", "orc", "imp", "radiant"),
        ("mace-of-disruption", "orc", "zombie", "radiant"),
    ],
)
def test_dano_extra_segun_el_tipo_de_criatura(
    arma: str, contra: str, a_favor: str, extra: str
) -> None:
    assert len(_tipos(arma, contra)) == 1
    tipos = _tipos(arma, a_favor)
    assert len(tipos) == 2
    assert tipos[1] == extra


def test_lengua_de_fuego_un_solo_ataque_y_encendida_a_pedido() -> None:
    assert _tipos("flame-tongue-longsword") == ["slashing"]
    item = L14.get_item("flame-tongue-longsword")
    assert item is not None
    encendida = next(a.id for a in item.activities if a.name == "Attack (Flaming)")
    assert _tipos("flame-tongue-longsword", actividad=encendida) == ["slashing", "fire"]


def test_baston_de_poder_solo_si_se_gasta_la_carga() -> None:
    assert len(_tipos("staff-of-power")) == 1


def test_afilada_va_al_critico() -> None:
    item = L14.get_item("longsword-of-sharpness")
    assert item is not None
    ataque = next(a for a in item.activities if a.kind == "attack")
    # Guía del DM 2014: 14 fijo (el SRD imprime 4d6).
    assert ataque.damage.critical.bonus == "14"
    assert len(item.activities) == 1


def _hoja(objeto: str):
    item = L14.get_item(objeto)
    assert item is not None
    sint = (objeto,) if item.requires_attunement else ()
    spec = make_build_spec(
        species_slug="human",
        class_slug="wizard",
        level=5,
        ability_scores=BASE,
        equipment=(objeto,),
        attuned_items=sint,
    )
    return derive_sheet(spec, loader=L14)


def test_efectos_pasivos_en_la_hoja() -> None:
    assert _hoja("ring-of-cold-resistance").damage_resistances == ("cold",)
    assert _hoja("belt-of-dwarvenkind").senses.darkvision == 60
    assert _hoja("ring-of-swimming").movement_modes.swim == 40
    assert {"longbow", "shortbow"} <= _hoja("bracers-of-archery").weapon_proficiencies
