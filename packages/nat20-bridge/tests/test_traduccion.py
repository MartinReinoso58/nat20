"""Todo lo que muestra la interfaz tiene que estar en español, en las dos reglas."""

import re
import typing
from pathlib import Path
from typing import Any

import pytest
from dnd5e_engine.events import CombatEvent
from dnd5e_srd_data.descripciones import descripciones_es
from dnd5e_srd_data.loader import BundledAssetLoader
from fastapi.testclient import TestClient

from nat20_bridge import narrar_es
from nat20_bridge.app import create_app
from nat20_bridge.errores_es import MOTIVOS, error_es
from nat20_bridge.fichas import (
    EDICION,
    en_espanol,
    ficha_especie,
    limpiar,
    nombre,
    nombre_libre,
)
from nat20_bridge.state import BridgeState

# Palabras inglesas que no existen en español: dos en el mismo texto ya es
# una frase sin traducir.
_INGLES = re.compile(
    r"\b(?:the|and|with|of|you|your|its|is|are|can|it|that|this|when|which|from|"
    r"creature|target|saving|throw|damage|spell|while|must|each|turn|feet|within)\b",
    re.IGNORECASE,
)
_MARCADO = re.compile(r"\[\[|\]\]|@\w+\[|&Reference|</?\w+>|\{\w+\}")
_CLAVES_INTERNAS = {"slug", "id", "clase", "tipo", "valor", "slug_origen"}


def _textos(valor: Any, clave: str = "") -> typing.Iterator[str]:
    if isinstance(valor, dict):
        for k, v in valor.items():
            yield from _textos(v, str(k))
    elif isinstance(valor, list):
        for v in valor:
            yield from _textos(v, clave)
    elif isinstance(valor, str) and clave not in _CLAVES_INTERNAS:
        yield valor


def _problemas(cuerpo: Any) -> list[str]:
    malos = []
    for texto in _textos(cuerpo):
        if len(set(m.lower() for m in _INGLES.findall(texto))) >= 2 or _MARCADO.search(texto):
            malos.append(texto[:160])
    return malos


@pytest.fixture(params=["2014", "2024"])
def cliente(request: pytest.FixtureRequest, tmp_path: Path) -> tuple[str, TestClient]:
    state = BridgeState(homebrew_path=tmp_path / "homebrew.json", default_edition=request.param)
    return request.param, TestClient(create_app(state))


_GRUPOS = {
    "especie": "species",
    "clase": "classes",
    "subclase": "subclasses",
    "trasfondo": "backgrounds",
    "dote": "feats",
    "conjuro": "spells",
    "objeto": "items",
    "monstruo": "monsters",
    "estado": "conditions",
}


@pytest.mark.parametrize("tipo", sorted(_GRUPOS))
def test_todas_las_fichas_en_espanol(cliente: tuple[str, TestClient], tipo: str) -> None:
    edicion, c = cliente
    slugs = BundledAssetLoader(edition=edicion).list_slugs(_GRUPOS[tipo])  # type: ignore[arg-type]
    malos = []
    for slug in slugs:
        r = c.get(f"/v1/interfaz/ficha/{tipo}/{slug}")
        assert r.status_code == 200, slug
        malos += [(slug, t) for t in _problemas(r.json())]
    assert slugs
    assert malos == []


def test_catalogo_y_compendio_en_espanol(cliente: tuple[str, TestClient]) -> None:
    _, c = cliente
    for ruta in ("/v1/interfaz/catalogo", "/v1/interfaz/compendio", "/v1/laboratorio/monstruos"):
        assert _problemas(c.get(ruta).json()) == []


def test_los_nombres_no_mezclan_idiomas(cliente: tuple[str, TestClient]) -> None:
    """Nada de «Soldier (Soldado)»: solo el nombre en español."""
    _, c = cliente
    cat = c.get("/v1/interfaz/catalogo").json()
    nombres = {(g, f["slug"]): f["nombre"] for g in ("trasfondos", "dotes") for f in cat[g]}
    assert nombres["trasfondos", "soldier"] == "Soldado"
    originales = re.compile(
        r"\((?:Soldier|Sage|Acolyte|Criminal)\)|\b(?:Fighting|Mark of|Gift of)\b"
    )
    assert [n for n in nombres.values() if originales.search(n)] == []


def test_las_ediciones_del_usuario_se_respetan() -> None:
    assert nombre("backgrounds", "soldier", "Mercenario") == "Mercenario"
    assert limpiar("Una nota mía sobre the dragon.") == "Una nota mía sobre the dragon."


def test_las_explicaciones_largas_llegan_enteras() -> None:
    from dnd5e_srd_data.descripciones import explicaciones_es

    loader = BundledAssetLoader(edition="2014")
    for slug, texto in explicaciones_es()["2014"]["species"].items():
        ficha = ficha_especie(loader, slug)
        assert ficha is not None
        assert ficha["descripcion"].split() == texto.split()


def test_sin_notas_de_foundry() -> None:
    textos = descripciones_es()
    malos = [
        f"{edicion}/{grupo}/{slug}"
        for edicion, grupos in textos.items()
        for grupo, entradas in grupos.items()
        for slug, texto in entradas.items()
        if re.search(r"fo?undry|arrastrar tus? elecci", limpiar(texto, 99999), re.I)
    ]
    assert not malos


def test_una_raza_editada_no_muestra_la_explicacion() -> None:
    loader = BundledAssetLoader(edition="2014")
    assert en_espanol(loader, "species", "goblin-volo", "Mi goblin.") == "Mi goblin."


def _tipos_de_evento(tipo: Any) -> typing.Iterator[str]:
    for arg in typing.get_args(tipo):
        if hasattr(arg, "model_fields"):
            yield arg.model_fields["type"].default
        elif typing.get_args(arg):
            yield from _tipos_de_evento(arg)


def test_cada_evento_del_motor_tiene_frase() -> None:
    tipos = set(_tipos_de_evento(CombatEvent))
    assert len(tipos) > 20
    assert tipos - set(narrar_es._FRASES) - narrar_es._SILENCIO == set()


@pytest.mark.parametrize(
    ("mensaje", "espanol"),
    [
        ("unknown species: 'x'", "No existe la raza «x» en estas reglas."),
        (
            "subclass 'champion' needs fighter level 3; the build has 2",
            "La subclase «Campeón» necesita nivel 3 de Guerrero (tiene 2).",
        ),
        ("something the engine must say", "Esa combinación no la permiten las reglas elegidas."),
        ("mandá 'cambios' o 'entrada' (uno solo)", "mandá 'cambios' o 'entrada' (uno solo)"),
    ],
)
def test_rechazos_en_espanol(mensaje: str, espanol: str) -> None:
    assert error_es(ValueError(mensaje)) == espanol


def test_motivos_sin_ingles() -> None:
    assert _problemas(MOTIVOS) == []


def test_efectos_sueltos() -> None:
    ficha = EDICION.set("2014")
    try:
        assert nombre_libre("Hexblade's Curse") == "Maldición del filo maléfico"
        assert nombre_libre("effect:hold-person") == "Inmovilizar persona"
        assert nombre_libre("Algo que escribió alguien") == "Algo que escribió alguien"
    finally:
        EDICION.reset(ficha)
