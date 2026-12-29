"""Objetos 2014 corregidos contra los libros: canalizadores, efectos pasivos
que faltaban, armas mágicas, equipo de las tablas y la cimitarra doble."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader
from dnd5e_srd_data.schema.item import Weapon

from dnd5e_engine.build_spec import DerivedSheet, derive_sheet, make_build_spec
from dnd5e_engine.events import AttackRolled, DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")
BASE = {"str": 15, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 8}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _hoja(clase: str, *equipo: str, sintonia: bool = True) -> DerivedSheet:
    spec = make_build_spec(
        species_slug="human",
        class_slug=clase,
        level=5,
        ability_scores=BASE,
        equipment=equipo,
        attuned_items=equipo if sintonia else (),
    )
    return derive_sheet(spec, loader=L14)


@pytest.mark.parametrize(
    "foco", ["crystal", "orb", "rod", "sprig-of-mistletoe", "totem", "wand", "yew-wand"]
)
def test_un_canalizador_no_es_armadura(foco: str) -> None:
    solo = _hoja("monk", sintonia=False).ac
    assert _hoja("monk", foco, sintonia=False).ac == solo
    vestido = _hoja("druid", "leather-armor", sintonia=False).ac
    assert _hoja("druid", "leather-armor", foco, sintonia=False).ac == vestido


def test_efectos_pasivos_que_faltaban() -> None:
    assert _hoja("fighter", "headband-of-intellect").ability_scores.intelligence == 19
    assert _hoja("fighter", "frost-brand-longsword").damage_resistances == ("fire",)
    assert _hoja("fighter", "brooch-of-shielding").damage_resistances == ("force",)
    assert _hoja("fighter", "efreeti-chain-chain-mail").damage_immunities == ("fire",)
    assert _hoja("fighter", "ring-of-fire-elemental-command").damage_resistances == ("fire",)
    assert set(_hoja("fighter", "sapphire-buckler").damage_resistances) == {"psychic", "thunder"}
    assert _hoja("fighter", "lifewell-tattoo").damage_resistances == ("necrotic",)
    viva = _hoja("fighter", "living-armor")
    assert set(viva.damage_resistances) == {"necrotic", "psychic", "poison"}
    periapto = _hoja("fighter", "periapt-of-proof-against-poison", sintonia=False)
    assert periapto.damage_immunities == ("poison",)
    assert "poisoned" in periapto.condition_immunities


def test_sin_sintonia_no_hay_efecto() -> None:
    assert (
        _hoja("fighter", "headband-of-intellect", sintonia=False).ability_scores.intelligence == 11
    )


def test_el_martillo_no_da_fuerza_con_solo_la_sintonia() -> None:
    assert _hoja("fighter", "hammer-of-thunderbolts").ability_scores.strength == 16


@pytest.mark.parametrize(
    ("slug", "dado", "tipo"),
    [
        ("vicious-mace", "1d6", "bludgeoning"),
        ("vicious-blowgun", "1", "piercing"),
        ("staff-of-fire", "1d6", "bludgeoning"),
        ("staff-of-the-python", "1d6", "bludgeoning"),
        ("dancing-rapier", "1d8", "piercing"),
        ("double-bladed-scimitar", "2d4", "slashing"),
    ],
)
def test_dano_base(slug: str, dado: str, tipo: str) -> None:
    arma = L14.get_item(slug)
    assert isinstance(arma, Weapon)
    assert [(p.dice, str(p.damage_type)) for p in arma.damage_parts] == [(dado, tipo)]


def test_se_puede_golpear_con_un_baston_magico() -> None:
    handle, live = start(
        [pc(strength=16, equipment=("staff-of-fire",), attuned_items=("staff-of-fire",))],
        seed=10,
        encounter=[foe(ac=1)],
    )
    act(handle, "char:hero", intent_type="attack", weapon_id="staff-of-fire", target_id="mon:foe")
    assert [str(e.damage_type) for e in events(live, DamageApplied)] == ["bludgeoning"]


def test_precios_y_pesos() -> None:
    def fila(slug: str) -> tuple[float | None, float]:
        item = L14.get_item(slug)
        assert item is not None
        return item.cost_gp, item.weight

    assert fila("hooded-lantern")[0] == 5
    assert fila("lamp")[1] == 1
    assert fila("crossbow-bolt")[0] == 0.05
    assert fila("potion-of-healing")[1] == 0.5
    assert fila("barding-chain-mail") == (300, 110)
    assert fila("warhorse")[0] == 400
    assert fila("galley")[0] == 30000


def test_cimitarra_doble_golpe_adicional_de_1d4() -> None:
    danios = []
    for semilla in range(40):
        handle, live = start(
            [pc(strength=10, equipment=("double-bladed-scimitar",))],
            seed=semilla,
            encounter=[foe(ac=1, hp_current=500, hp_max=500)],
        )
        for extra in ({}, {"use_bonus_action": True}):
            act(
                handle,
                "char:hero",
                intent_type="attack",
                weapon_id="double-bladed-scimitar",
                target_id="mon:foe",
                **extra,
            )
        tiradas = events(live, AttackRolled)
        assert len(tiradas) == 2
        golpes = events(live, DamageApplied)
        if len(golpes) == 2 and not any(t.is_crit for t in tiradas):
            danios.append((golpes[0].amount, golpes[1].amount))
    assert max(a for a, _ in danios) > 4
    assert {b for _, b in danios} == {1, 2, 3, 4}
