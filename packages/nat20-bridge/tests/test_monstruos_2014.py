"""El puente arma los monstruos de 2014 con los números de su perfil."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_srd_data.loader import BundledAssetLoader

from nat20_bridge.acciones_mapa import acciones_de_monstruo
from nat20_bridge.routes_combat import _build_encounter_specs
from nat20_bridge.state import BridgeState

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader(edition="2024")


@pytest.fixture(autouse=True)
def _limpiar() -> Iterator[None]:
    yield
    set_lib_loader_for_tests(None)


@pytest.mark.parametrize(
    ("loader", "slug", "bono"), [(L14, "ogre", None), (L24, "goblin-warrior", 0)]
)
def test_bonificador_segun_la_edicion(
    tmp_path: Path, loader: BundledAssetLoader, slug: str, bono: int | None
) -> None:
    set_lib_loader_for_tests(loader)
    state = BridgeState(homebrew_path=tmp_path / "homebrew.json")
    state.loader = loader
    specs, _ = _build_encounter_specs(state, [slug])
    assert specs[0].attack_bonus == bono


@pytest.mark.parametrize(
    ("slug", "accion", "bono", "danio"),
    [
        ("ogre", "greatclub", 6, "2d8+4"),
        ("glabrezu", "fist", 9, "2d4+2"),
        ("bearded-devil", "beard", 5, "1d8+2"),
        ("specter", "life-drain", 4, "3d6"),
        ("bat", "bite", 0, "1"),
    ],
)
def test_panel_del_mapa(slug: str, accion: str, bono: int, danio: str) -> None:
    fila = next(a for a in acciones_de_monstruo(slug, L14) if a["id"] == f"monstruo:{accion}")
    assert (fila["bono"], fila["danio"]) == (bono, danio)
