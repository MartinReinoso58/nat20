"""Conjuros 2014 revisados contra los libros: listas de clase, los que
faltaban, materiales con costo y el Castigo marcador repetido."""

from __future__ import annotations

import pytest

from dnd5e_srd_data.listas_conjuros import clases_del_conjuro, conjuro_principal, listas_conjuros
from dnd5e_srd_data.loader import BundledAssetLoader

L14 = BundledAssetLoader(edition="2014")
LISTAS = listas_conjuros("2014")


@pytest.mark.parametrize(
    ("slug", "nivel", "clases"),
    [
        ("arcane-gate", 6, ("sorcerer", "warlock", "wizard")),
        ("feign-death", 3, ("bard", "cleric", "druid", "wizard")),
        ("maelstrom", 5, ("druid",)),
    ],
)
def test_conjuros_que_faltaban(slug: str, nivel: int, clases: tuple[str, ...]) -> None:
    spell = L14.get_spell(slug)
    assert spell is not None
    assert spell.level == nivel
    assert clases_del_conjuro("2014", slug) == clases


def test_correcciones_de_las_listas() -> None:
    assert "faerie-fire" in LISTAS["bard"]
    assert {"divination", "sunburst"} <= LISTAS["cleric"]
    assert "arcane-eye" not in LISTAS["cleric"]
    assert "meld-into-stone" in LISTAS["druid"]
    assert "create-food-and-water" not in LISTAS["druid"]
    assert {"gate", "weird"} <= LISTAS["warlock"]
    assert {"augury", "enhance-ability", "speak-with-dead", "divination"} <= LISTAS["wizard"]


def test_cada_conjuro_de_una_lista_existe() -> None:
    faltan = [(c, s) for c, slugs in LISTAS.items() for s in slugs if L14.get_spell(s) is None]
    assert faltan == []


def test_castigo_marcador_se_ofrece_una_sola_vez() -> None:
    assert "branding-smite" in LISTAS["paladin"]
    assert clases_del_conjuro("2014", "shining-smite") == ()
    assert conjuro_principal("2014", "shining-smite") == "branding-smite"
    assert conjuro_principal("2024", "shining-smite") == "shining-smite"
    # Los personajes guardados con el otro slug lo siguen encontrando.
    assert L14.get_spell("shining-smite") is not None


def test_materiales_con_costo() -> None:
    def material(slug: str) -> tuple[int, bool]:
        spell = L14.get_spell(slug)
        assert spell is not None
        assert spell.materials.value
        return spell.materials.cost, spell.materials.consumed

    assert material("chromatic-orb") == (50, False)
    assert material("mighty-fortress") == (500, True)
    assert material("summon-construct") == (400, False)
    assert material("snare") == (0, True)


def test_todo_conjuro_con_m_dice_su_material() -> None:
    faltan = []
    for slug in L14.list_slugs("spells"):
        spell = L14.get_spell(slug)
        assert spell is not None
        propio = spell.provenance is not None and spell.provenance.source == "homebrew"
        if propio and ("M" in spell.components) != bool(spell.materials.value):
            faltan.append(slug)
    assert faltan == []
