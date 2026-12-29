"""Razas 2014: las 9 del SRD 5.1 y las subrazas del Manual del Jugador."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import combatant, pc, start

L14 = BundledAssetLoader(edition="2014")

RAZAS = {
    # slug: (velocidad, visión en la oscuridad)
    "dragonborn": (30, None),
    "half-elf": (30, 60),
    "half-orc": (30, 60),
    "high-elf": (30, 60),
    "hill-dwarf": (25, 60),
    "human": (30, None),
    "lightfoot-halfling": (25, None),
    "rock-gnome": (25, 60),
    "tiefling": (30, 60),
    "mountain-dwarf": (25, 60),
    "wood-elf": (35, 60),
    "dark-elf": (30, 120),
    "stout-halfling": (25, None),
    "forest-gnome": (25, 60),
    "variant-human": (30, None),
}


@pytest.fixture(autouse=True)
def _edicion_2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def test_el_corpus_2014_tiene_las_razas_del_srd_y_del_manual() -> None:
    assert set(RAZAS) <= set(L14.list_slugs("species"))


SUPLEMENTOS = sorted(set(L14.list_slugs("species")) - set(RAZAS))


def test_estan_las_razas_de_los_suplementos() -> None:
    # 66 (+ el aarakocra de Mordenkainen) + las 12 marcas de dragón de Eberron,
    # los 15 dracónidos de Fizban, el
    # buhónido de Strixhaven, las 5 razas de Theros y los 3 trasgoides y el orco
    # de Eberron.
    assert len(SUPLEMENTOS) == 67 + 12 + 15 + 1 + 5 + 4
    # Las versiones de Volo y de Mordenkainen quedan separadas.
    for raza in ("goliath", "kenku", "tabaxi", "triton", "firbolg", "orc", "goblin", "kobold"):
        assert f"{raza}-volo" in SUPLEMENTOS
        assert f"{raza}-motm" in SUPLEMENTOS


@pytest.mark.parametrize("slug", SUPLEMENTOS)
def test_cada_raza_de_suplemento_arma_su_hoja(slug: str) -> None:
    species = L14.get_species(slug)
    for grant in species.granted_features:
        assert L14.get_feature(grant.slug) is not None, grant.slug
    sheet = _hoja(slug)
    assert sheet.base_speed == species.movement.walk


def test_las_razas_2024_no_aparecen_en_2014() -> None:
    for slug in ("goliath", "orc", "elf-drow", "dwarf"):
        assert L14.get_species(slug) is None


@pytest.mark.parametrize("slug", sorted(RAZAS))
def test_cada_raza_tiene_su_velocidad_y_vision(slug: str) -> None:
    walk, darkvision = RAZAS[slug]
    species = L14.get_species(slug)
    assert species is not None
    assert species.movement.walk == walk
    assert species.senses.darkvision == darkvision
    for grant in species.granted_features:
        found = (
            L14.get_spell(grant.slug) if grant.ref_type == "spell" else L14.get_feature(grant.slug)
        )
        assert found is not None, grant.slug


BASE = {"str": 10, "dex": 10, "con": 10, "int": 10, "wis": 10, "cha": 10}


def _hoja(slug: str):
    return derive_sheet(
        make_build_spec(species_slug=slug, class_slug="fighter", level=1, ability_scores=BASE),
        loader=L14,
    )


@pytest.mark.parametrize("slug", sorted(RAZAS))
def test_cada_raza_arma_su_hoja_y_entra_en_combate(slug: str) -> None:
    sheet = _hoja(slug)
    assert sheet.base_speed == RAZAS[slug][0]
    assert sheet.senses.darkvision == RAZAS[slug][1]
    _, live = start(
        [pc(class_slug="fighter", species_slug=slug, base_speed=sheet.base_speed)], seed=1
    )
    assert combatant(live).movement_remaining == RAZAS[slug][0]


@pytest.mark.parametrize(
    ("slug", "esperado"),
    [
        ("hill-dwarf", {"constitution": 12, "wisdom": 11}),
        ("mountain-dwarf", {"constitution": 12, "strength": 12}),
        ("dark-elf", {"dexterity": 12, "charisma": 11}),
        (
            "human",
            dict.fromkeys(
                ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"), 11
            ),
        ),
    ],
)
def test_la_raza_suma_sus_caracteristicas_en_2014(slug: str, esperado: dict[str, int]) -> None:
    scores = _hoja(slug).ability_scores.model_dump()
    for ability, value in esperado.items():
        assert scores[ability] == value


def test_en_2024_la_especie_no_suma_caracteristicas() -> None:
    sheet = derive_sheet(
        make_build_spec(species_slug="dwarf", class_slug="fighter", level=1, ability_scores=BASE),
        loader=BundledAssetLoader(),
    )
    assert sheet.ability_scores.constitution == 10


def test_marcas_de_dragon_de_eberron() -> None:
    marcas = [s for s in SUPLEMENTOS if s.startswith("mark-of-")]
    assert len(marcas) == 12
    assert _hoja("mark-of-passage-eberron").base_speed == 35
    tormenta = _hoja("mark-of-storm-eberron")
    assert "lightning" in tormenta.model_dump_json()
    assert tormenta.ability_scores.charisma == 12
    sanacion = L14.get_species("mark-of-healing-eberron")
    assert {g.slug for g in sanacion.granted_features} >= {"lucky", "brave"}
