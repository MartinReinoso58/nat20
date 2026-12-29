"""Revisión general del modo 2014: espacios de conjuro (tablas de clase,
multiclase y lanzadores de un tercio) y datos de razas y subclases corregidos."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_multiclass_slots, derive_sheet, make_build_spec
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import (
    _resolve_caster_spellcasting_ability,
    _spellcasting_abilities_of,
)

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader(edition="2024")
BASE = {"str": 15, "dex": 14, "con": 14, "int": 14, "wis": 10, "cha": 8}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


@pytest.mark.parametrize(
    ("clases", "espacios"),
    [
        ({"paladin": 1}, {}),
        ({"ranger": 1}, {}),
        ({"paladin": 2}, {1: 2}),
        ({"paladin": 5}, {1: 4, 2: 2}),
        ({"artificer": 1}, {1: 2}),
        ({"paladin": 3, "wizard": 1}, {1: 3}),
        ({"paladin": 2, "wizard": 3}, {1: 4, 2: 3}),
        ({"wizard": 5}, {1: 4, 2: 3, 3: 2}),
        ({"fighter": 5}, {}),
    ],
)
def test_espacios_2014(clases: dict[str, int], espacios: dict[int, int]) -> None:
    assert derive_multiclass_slots(clases, loader=L14) == espacios


def test_multiclase_2024_sin_cambios() -> None:
    assert derive_multiclass_slots({"paladin": 3, "wizard": 1}, loader=L24) == {1: 4, 2: 2}


@pytest.mark.parametrize(
    ("clase", "subclase", "nivel", "espacios"),
    [
        ("fighter", "eldritch-knight", 3, {1: 2}),
        ("fighter", "eldritch-knight", 4, {1: 3}),
        ("fighter", "eldritch-knight", 7, {1: 4, 2: 2}),
        ("fighter", "eldritch-knight", 13, {1: 4, 2: 3, 3: 2}),
        ("fighter", "eldritch-knight", 19, {1: 4, 2: 3, 3: 3, 4: 1}),
        ("rogue", "arcane-trickster", 3, {1: 2}),
        ("rogue", "arcane-trickster", 10, {1: 4, 2: 3}),
        ("fighter", "champion", 7, {}),
    ],
)
def test_lanzadores_de_un_tercio(
    clase: str, subclase: str, nivel: int, espacios: dict[int, int]
) -> None:
    assert derive_multiclass_slots({clase: nivel}, loader=L14, subclass_slug=subclase) == espacios


def test_caballero_arcano_multiclase() -> None:
    # 6 de guerrero (un tercio: 2) + 1 de mago = nivel de lanzador 3.
    espacios = derive_multiclass_slots(
        {"fighter": 6, "wizard": 1}, loader=L14, subclass_slug="eldritch-knight"
    )
    assert espacios == {1: 4, 2: 2}


def test_hoja_del_caballero_arcano() -> None:
    spec = make_build_spec(
        species_slug="human",
        class_slug="fighter",
        level=7,
        ability_scores=BASE,
        subclass_slug="eldritch-knight",
    )
    assert derive_sheet(spec, loader=L14).spell_slots == {1: 4, 2: 2}


def _caster(subclase: str) -> SimpleNamespace:
    return SimpleNamespace(
        class_slug="fighter",
        subclass_slug=subclase,
        extra_subclass_slugs=(),
        classes={"fighter": 7},
        level=7,
        spell_abilities={},
    )


def test_caracteristica_de_lanzamiento_de_la_subclase() -> None:
    ek: Any = _caster("eldritch-knight")
    assert _resolve_caster_spellcasting_ability(ek) == "int"
    assert "int" in _spellcasting_abilities_of(ek)
    campeon: Any = _caster("champion")
    assert _resolve_caster_spellcasting_ability(campeon) is None


def test_datos_corregidos() -> None:
    forjado = L14.get_species("warforged-eberron")
    assert forjado is not None
    tiefling = L14.get_species("tiefling-winged-scag")
    assert tiefling is not None
    assert "fly" in tiefling.model_dump_json()
    arquero = L14.get_subclass("arcane-archer")
    assert arquero is not None
    assert any(g.level == 18 for g in arquero.granted_features)
