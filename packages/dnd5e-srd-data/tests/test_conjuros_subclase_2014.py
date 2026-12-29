"""Conjuros que cada subclase 2014 da o suma a la lista de su clase."""

import json
import re
from importlib.resources import files

import pytest

from dnd5e_srd_data.descripciones import explicaciones_es
from dnd5e_srd_data.listas_conjuros import (
    conjuros_siempre,
    conjuros_subclase,
    lista_ampliada,
    listas_conjuros,
)
from dnd5e_srd_data.loader import BundledAssetLoader

L14 = BundledAssetLoader(edition="2014")
_TABLA = json.loads(
    files("dnd5e_srd_data").joinpath("listas_conjuros.json").read_text(encoding="utf-8")
)["2014"]["subclases"]
SUBCLASES = sorted(_TABLA)
# Nivel de conjuro que corresponde a cada nivel de clase de la tabla.
_ENTERO = {1: 1, 2: 1, 3: 2, 5: 3, 7: 4, 9: 5}
_MEDIO = {3: 1, 5: 2, 9: 3, 13: 4, 17: 5}


def _tablas(slug: str) -> list[dict[str, dict[str, list[str]]]]:
    tabla = conjuros_subclase("2014", slug)
    return [tabla, *tabla.get("variantes", {}).values()]


@pytest.mark.parametrize("slug", SUBCLASES)
def test_cada_conjuro_existe_y_es_del_nivel_que_toca(slug: str) -> None:
    sub = L14.get_subclass(slug)
    assert sub is not None and sub.class_identifier == _TABLA[slug]["clase"]
    por_nivel = _ENTERO if sub.class_identifier in ("cleric", "druid", "sorcerer") else _MEDIO
    for tabla in _tablas(slug):
        for nivel, slugs in tabla.get("siempre", {}).items():
            niveles = {getattr(L14.get_spell(s), "level", None) for s in slugs}
            assert niveles <= {0, por_nivel.get(int(nivel), 0)}, (slug, nivel)
        for nivel, slugs in tabla.get("amplia", {}).items():
            assert {getattr(L14.get_spell(s), "level", None) for s in slugs} == {int(nivel)}


@pytest.mark.parametrize("slug", SUBCLASES)
def test_la_explicacion_larga_nombra_un_renglon_por_nivel(slug: str) -> None:
    texto = explicaciones_es()["2014"]["subclasses"].get(slug)
    if texto is None:  # las cuatro del SRD: su texto en español ya trae la tabla
        assert slug in {"life-domain", "oath-of-devotion", "the-fiend", "circle-of-the-land"}
        return
    tabla = conjuros_subclase("2014", slug)
    filas = tabla.get("amplia") or tabla["siempre"]
    assert re.findall(r"• Nivel (\d+): ", texto) == sorted(filas, key=int)


def test_cobertura_de_dominios_juramentos_y_patrones() -> None:
    for clase in ("cleric", "paladin", "warlock", "artificer"):
        doc = L14.get_class(clase)
        assert doc is not None
        assert set(doc.subclass_identifiers) <= set(SUBCLASES), clase


def test_se_reciben_por_nivel_de_clase() -> None:
    assert conjuros_siempre("2014", "life-domain", 1) == ("bless", "cure-wounds")
    assert "revivify" not in conjuros_siempre("2014", "life-domain", 4)
    assert "revivify" in conjuros_siempre("2014", "life-domain", 5)
    assert conjuros_siempre("2014", "oath-of-vengeance", 2) == ()
    assert conjuros_siempre("2024", "life-domain", 20) == ()


def test_el_terreno_decide_los_conjuros_de_circulo() -> None:
    assert conjuros_siempre("2014", "circle-of-the-land", 9) == ()
    polar = conjuros_siempre("2014", "circle-of-the-land", 9, ["circle-of-the-land-arctic"])
    assert "commune-with-nature" in polar and "commune" not in polar
    subterraneo = conjuros_siempre(
        "2014", "circle-of-the-land", 3, ["circle-of-the-land-underdark"]
    )
    assert subterraneo == ("spider-climb", "web")


def test_el_patron_amplia_la_lista_pero_no_da_los_conjuros() -> None:
    assert conjuros_siempre("2014", "the-hexblade", 20) == ()
    ampliada = lista_ampliada("2014", "the-hexblade")
    assert "shield" in ampliada and "shield" not in listas_conjuros("2014")["warlock"]
    assert conjuros_siempre("2014", "the-celestial", 1) == ("light", "sacred-flame")
    assert "wish" in lista_ampliada("2014", "the-genie")
    assert "fireball" not in lista_ampliada("2014", "the-genie")
    assert "fireball" in lista_ampliada("2014", "the-genie", ["the-genie-efreeti"])


def test_elecciones_de_subclase() -> None:
    esperado = {
        "way-of-the-four-elements": (16, 4),
        "battle-master": (23, 9),
        "arcane-archer": (8, 6),
        "rune-knight": (6, 5),
        "circle-of-the-land": (8, 1),
        "the-genie": (4, 1),
    }
    for slug, (opciones, elige) in esperado.items():
        sub = L14.get_subclass(slug)
        assert sub is not None
        [eleccion] = sub.feature_choices
        assert len(eleccion.pool) == opciones
        assert sum(paso.count for paso in eleccion.schedule) == elige
        assert all(L14.get_feature(o.slug) is not None for o in eleccion.pool)
    totem = L14.get_subclass("path-of-the-totem-warrior")
    assert totem is not None
    assert [len(c.pool) for c in totem.feature_choices] == [5, 5, 5]
