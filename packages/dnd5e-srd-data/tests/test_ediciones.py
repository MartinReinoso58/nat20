"""Modo edición: parches sobre entradas oficiales."""

import pytest

from dnd5e_srd_data.ediciones import (
    EdicionInvalidaError,
    EditedAssetLoader,
    aplicar_parche,
    como_dict,
    diferencias,
    editar,
)
from dnd5e_srd_data.loader import BundledAssetLoader, MemoryAssetLoader, OverlayAssetLoader

BASE = BundledAssetLoader()


def test_aplicar_parche_mezcla_dicts_y_reemplaza_listas() -> None:
    original = {"a": 1, "b": {"x": 1, "y": 2}, "c": [1, 2], "d": "borrar"}
    parche = {"a": 5, "b": {"y": 9}, "c": [7], "d": None}
    assert aplicar_parche(original, parche) == {"a": 5, "b": {"x": 1, "y": 9}, "c": [7]}
    assert original["b"] == {"x": 1, "y": 2}  # no se modifica el original


def test_diferencias_es_la_inversa_de_aplicar() -> None:
    original = como_dict(BASE.get_monster("goblin-warrior"))
    editado = aplicar_parche(original, {"hp": 99, "ability_scores": {"str": 18}})
    parche = diferencias(original, editado)
    assert parche == {"hp": 99, "ability_scores": {"str": 18}}
    assert aplicar_parche(original, parche) == editado


def test_editar_valida_contra_el_esquema() -> None:
    goblin = BASE.get_monster("goblin-warrior")
    assert editar("monsters", goblin, {"hp": 30}).hp == 30
    with pytest.raises(EdicionInvalidaError):
        editar("monsters", goblin, {"hp": "muchos"})
    with pytest.raises(EdicionInvalidaError):
        editar("monsters", goblin, {"slug": "otro"})


def test_loader_editado_pisa_solo_lo_parchado() -> None:
    loader = EditedAssetLoader(base=BASE, parches={"monsters": {"goblin-warrior": {"hp": 42}}})
    assert loader.get_monster("goblin-warrior").hp == 42
    assert loader.get_monster("goblin-warrior").slug == "goblin-warrior"
    assert loader.get_monster("orc") == BASE.get_monster("orc")
    assert loader.list_slugs("monsters") == BASE.list_slugs("monsters")


def test_parche_roto_no_hace_desaparecer_la_entrada() -> None:
    loader = EditedAssetLoader(base=BASE, parches={"monsters": {"goblin-warrior": {"hp": "x"}}})
    assert loader.get_monster("goblin-warrior") == BASE.get_monster("goblin-warrior")


def test_arma_editada_sigue_siendo_arma() -> None:
    loader = EditedAssetLoader(
        base=BASE, parches={"items": {"longsword": {"name": "Espada larga de la mesa"}}}
    )
    assert loader.get_weapon("longsword").name == "Espada larga de la mesa"


def test_edicion_2014_se_conserva_en_las_capas() -> None:
    base = BundledAssetLoader(edition="2014")
    editado = EditedAssetLoader(base=base, parches={})
    assert editado.edition == "2014"
    assert OverlayAssetLoader(base=editado, overlay=MemoryAssetLoader()).edition == "2014"
    assert (
        OverlayAssetLoader(base=MemoryAssetLoader(), overlay=MemoryAssetLoader()).edition == "2024"
    )
