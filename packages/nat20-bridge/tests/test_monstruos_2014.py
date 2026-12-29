"""El puente arma los monstruos de 2014 con los números de su perfil."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_srd_data.loader import BundledAssetLoader

from nat20_bridge.acciones_mapa import acciones_de_monstruo
from nat20_bridge.compendio import ficha_monstruo
from nat20_bridge.fichas import EDICION
from nat20_bridge.routes_combat import _build_encounter_specs
from nat20_bridge.state import BridgeState

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader(edition="2024")


@pytest.fixture(autouse=True)
def _limpiar() -> Iterator[None]:
    yield
    set_lib_loader_for_tests(None)


@pytest.mark.parametrize(("loader", "slug"), [(L14, "ogre"), (L24, "goblin-warrior")])
def test_los_monstruos_usan_su_perfil(
    tmp_path: Path, loader: BundledAssetLoader, slug: str
) -> None:
    set_lib_loader_for_tests(loader)
    state = BridgeState(homebrew_path=tmp_path / "homebrew.json")
    state.loader = loader
    specs, _ = _build_encounter_specs(state, [slug])
    assert specs[0].attack_bonus is None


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


@pytest.mark.parametrize(
    ("slug", "accion", "bono", "danio"),
    [
        ("death-knight", "longsword", 11, "1d8+5+4d8"),
        ("githyanki-knight", "silver-greatsword", 9, "2d6+6+3d6"),
        ("carrion-crawler", "tentacles", 8, "1d4+2"),
        ("flameskull", "fire-ray", 5, "3d6"),
        ("piercer", "drop", 3, "1d6"),
        ("faerie-dragon", "bite", 7, "1"),
    ],
)
def test_criaturas_del_manual_con_sus_numeros(
    slug: str, accion: str, bono: int, danio: str
) -> None:
    a = next(x for x in acciones_de_monstruo(slug, L14) if x["id"] == f"monstruo:{accion}")
    assert (a["bono"], a["danio"]) == (bono, danio)


def test_criaturas_del_manual_en_espanol() -> None:
    EDICION.set("2014")
    chacal = ficha_monstruo(L14, "jackalwere")
    assert chacal is not None and chacal["nombre"] == "Hombre chacal"
    rasgos = next(s for s in chacal["secciones"] if s["titulo"] == "Rasgos")["filas"]
    # Su Cambiaformas es el suyo, no el texto general de otra criatura.
    assert "chacal" in next(r for r in rasgos if r["nombre"] == "Cambiaformas")["descripcion"]
    dao = ficha_monstruo(L14, "dao")
    assert dao is not None
    acciones = next(s for s in dao["secciones"] if s["titulo"] == "Acciones")["filas"]
    assert "Maza a dos manos" in [a["nombre"] for a in acciones]
