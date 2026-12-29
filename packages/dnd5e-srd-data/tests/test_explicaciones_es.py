"""Las explicaciones largas del contenido de los libros (texto propio)."""

import json
import re
from pathlib import Path

import pytest

import dnd5e_srd_data
from dnd5e_srd_data.descripciones import explicaciones_es

DATOS = Path(dnd5e_srd_data.__file__).parent
CARPETA = {"2014": DATOS / "canonical_2014", "2024": DATOS / "canonical"}


def _doc(edicion: str, grupo: str, slug: str) -> dict[str, object]:
    doc: dict[str, object] = json.loads(
        (CARPETA[edicion] / grupo / f"{slug}.json").read_text(encoding="utf-8")
    )
    return doc


def _propio(doc: dict[str, object]) -> bool:
    provenance = doc["provenance"]
    assert isinstance(provenance, dict)
    return provenance["source"] == "homebrew"


ENTRADAS = [
    (edicion, grupo, slug, texto)
    for edicion, grupos in explicaciones_es().items()
    for grupo, textos in grupos.items()
    for slug, texto in textos.items()
]


def test_cada_explicacion_es_de_algo_que_existe() -> None:
    for edicion, grupo, slug, _ in ENTRADAS:
        assert (CARPETA[edicion] / grupo / f"{slug}.json").exists(), (grupo, slug)


def test_las_razas_de_los_libros_y_sus_rasgos_tienen_explicacion() -> None:
    textos = explicaciones_es()["2014"]
    faltan = []
    for archivo in sorted((CARPETA["2014"] / "species").glob("*.json")):
        doc = _doc("2014", "species", archivo.stem)
        if not _propio(doc):
            continue
        if len(textos["species"].get(archivo.stem, "")) < 300:
            faltan.append(archivo.stem)
        rasgos = doc["granted_features"]
        assert isinstance(rasgos, list)
        for rasgo in rasgos:
            slug = rasgo["slug"]
            if _propio(_doc("2014", "features", slug)) and slug not in textos["features"]:
                faltan.append(slug)
    assert faltan == []


@pytest.mark.parametrize(
    "grupo", ["features", "feats", "backgrounds", "subclasses", "spells", "items"]
)
def test_todo_lo_de_los_libros_2014_tiene_explicacion(grupo: str) -> None:
    textos = explicaciones_es()["2014"][grupo]
    slugs = [a.stem for a in sorted((CARPETA["2014"] / grupo).glob("*.json"))]
    faltan = [s for s in slugs if s not in textos and _propio(_doc("2014", grupo, s))]
    assert faltan == []


@pytest.mark.parametrize(
    "patron", [r"  ", r" \n", r"\n{3,}", r"—", r"\bvos\b", r"desc\.", r"\bBC\b"]
)
def test_escritura_cuidada(patron: str) -> None:
    assert [slug for _, _, slug, t in ENTRADAS if re.search(patron, t) or t != t.strip()] == []


def test_los_dados_del_resumen_estan_en_la_explicacion() -> None:
    """Si el dato dice 2d6, la explicación no puede decir otra cosa."""
    dados = re.compile(r"\d+d\d+")
    for edicion, grupo, slug, texto in ENTRADAS:
        if grupo == "classes":  # el SRD va detrás, entero
            continue
        corto = str(_doc(edicion, grupo, slug)["description"])
        assert set(dados.findall(corto)) <= set(dados.findall(texto)), slug
