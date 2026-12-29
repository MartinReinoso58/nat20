"""Modo 2014: la hoja suma los conjuros que da la subclase y lee sus elecciones."""

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine import DerivedSheet, derive_sheet, make_build_spec

L14 = BundledAssetLoader(edition="2014")
STATS = {"str": 14, "dex": 12, "con": 13, "int": 10, "wis": 15, "cha": 14}


def _hoja(clase: str, sub: str, nivel: int, *elige: str) -> DerivedSheet:
    spec = make_build_spec(
        species_slug="human",
        class_slug=clase,
        level=nivel,
        subclass_slug=sub,
        ability_scores=STATS,
        selected_choices=elige,
    )
    return derive_sheet(spec, loader=L14)


@pytest.mark.parametrize(
    ("clase", "sub", "nivel", "conjuro", "caracteristica"),
    [
        ("cleric", "life-domain", 1, "cure-wounds", "wis"),
        ("cleric", "death-domain", 5, "vampiric-touch", "wis"),
        ("paladin", "oath-of-vengeance", 5, "misty-step", "cha"),
        ("druid", "circle-of-spores", 2, "chill-touch", "wis"),
        ("artificer", "artillerist", 9, "fireball", "int"),
        ("ranger", "gloom-stalker", 5, "rope-trick", "wis"),
        ("sorcerer", "clockwork-soul", 1, "alarm", "cha"),
        ("warlock", "the-celestial", 1, "sacred-flame", "cha"),
    ],
)
def test_la_subclase_da_sus_conjuros(
    clase: str, sub: str, nivel: int, conjuro: str, caracteristica: str
) -> None:
    assert _hoja(clase, sub, nivel).spell_abilities[conjuro] == caracteristica
    if nivel > 3:
        assert conjuro not in _hoja(clase, sub, nivel - 1).spell_abilities


def test_la_lista_ampliada_del_brujo_no_se_regala() -> None:
    assert _hoja("warlock", "the-fiend", 9).spell_abilities == {}


def test_el_terreno_y_el_genio_elegidos() -> None:
    assert _hoja("druid", "circle-of-the-land", 3).spell_abilities == {}
    pantano = _hoja("druid", "circle-of-the-land", 3, "circle-of-the-land-swamp")
    assert set(pantano.spell_abilities) == {"acid-arrow", "darkness"}
    genio = _hoja("warlock", "the-genie", 1, "the-genie-marid")
    assert "genie:marid" in genio.chosen_traits
    assert genio.damage_resistances == ()


def test_el_totem_elegido_llega_al_motor() -> None:
    hoja = _hoja("barbarian", "path-of-the-totem-warrior", 3, "totem-spirit-bear")
    assert hoja.chosen_traits == ("totem:bear",)
    assert "totem-spirit-bear" in hoja.chosen_features


def test_multiclase_cuenta_los_niveles_de_la_clase() -> None:
    spec = make_build_spec(
        species_slug="human",
        classes={"fighter": 5, "cleric": 1},
        subclass_slug="life-domain",
        ability_scores=STATS,
    )
    assert set(derive_sheet(spec, loader=L14).spell_abilities) == {"bless", "cure-wounds"}


def test_dominio_de_la_muerte_es_competente_con_armas_marciales() -> None:
    assert "martial_melee" in _hoja("cleric", "death-domain", 1).weapon_proficiencies
