"""Listas de conjuros por clase y cuántos conoce o prepara cada una.

Los datos viven en ``listas_conjuros.json`` (los genera
``tools/listas_conjuros.py``). Por edición (``"2014"`` / ``"2024"``):

* ``listas``: clase -> slugs de los conjuros de su lista.
* ``cantidades``: clase (o subclase lanzadora 2014, como ``eldritch-knight``)
  -> ``trucos`` (20 valores, uno por nivel de la clase) y uno de:
  ``conocidos`` (20 valores), ``preparados`` (``"nivel"`` o ``"mitad"``:
  modificador de la característica + nivel o medio nivel, mínimo 1) o
  ``preparados_tabla`` (20 valores, 2024). ``lista`` dice qué lista usa
  una subclase lanzadora.
* ``subclases`` (solo 2014): subclase -> ``clase``, ``siempre`` (nivel de la
  clase -> conjuros que tiene sin contarlos en su límite), ``amplia`` (nivel de
  conjuro -> los que se suman a su lista para elegir) y ``variantes`` (rasgo
  elegido -> ``siempre``/``amplia``): el terreno del druida, el genio del brujo.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator, Mapping
from functools import cache
from importlib.resources import files
from typing import Any

#: Conjuros 2014 cargados dos veces: slug repetido -> el que se ofrece. El
#: repetido se conserva (hay personajes guardados que lo usan) y hace lo mismo,
#: pero no está en ninguna lista de clase.
DUPLICADOS_2014: dict[str, str] = {"shining-smite": "branding-smite"}

#: Lo que suma el contenido propio (modo homebrew), por edición: listas de
#: conjuros y cantidades de clases propias. Lo pone ``configurar_listas_propias``.
_PROPIAS: dict[str, dict[str, dict[str, Any]]] = {}


@cache
def _datos() -> dict[str, Any]:
    raw = files("dnd5e_srd_data").joinpath("listas_conjuros.json").read_text(encoding="utf-8")
    datos: dict[str, Any] = json.loads(raw)
    return datos


def configurar_listas_propias(
    edicion: str,
    *,
    listas: Mapping[str, Iterable[str]] | None = None,
    cantidades: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    """Reemplaza lo que el contenido propio suma a esa edición. Las listas se
    agregan a las oficiales (un conjuro propio puede ser de la lista del mago) y
    nunca les sacan nada; las cantidades solo valen para clases que el corpus
    no tiene."""
    _PROPIAS[str(edicion)] = {
        "listas": {clase: frozenset(slugs) for clase, slugs in (listas or {}).items()},
        "cantidades": {clase: dict(tabla) for clase, tabla in (cantidades or {}).items()},
    }


def listas_conjuros_oficiales(edicion: str) -> dict[str, frozenset[str]]:
    """Clase -> conjuros de su lista según los libros, sin contenido propio."""
    listas = _datos().get(str(edicion), {}).get("listas", {})
    return {clase: frozenset(slugs) for clase, slugs in listas.items()}


def listas_conjuros(edicion: str) -> dict[str, frozenset[str]]:
    """Clase -> conjuros de su lista, en esa edición, con el contenido propio."""
    out = listas_conjuros_oficiales(edicion)
    for clase, slugs in _PROPIAS.get(str(edicion), {}).get("listas", {}).items():
        out[clase] = out.get(clase, frozenset()) | slugs
    return out


def clases_del_conjuro(edicion: str, slug: str) -> tuple[str, ...]:
    """Las clases que tienen ``slug`` en su lista."""
    return tuple(sorted(c for c, s in listas_conjuros(edicion).items() if slug in s))


def conjuro_principal(edicion: str, slug: str) -> str:
    """El slug con el que se ofrece ese conjuro (el mismo si no está repetido)."""
    return DUPLICADOS_2014.get(slug, slug) if str(edicion) == "2014" else slug


def cantidades_conjuros(edicion: str) -> dict[str, dict[str, Any]]:
    """Clase o subclase lanzadora -> tabla de trucos y conjuros (ver arriba)."""
    datos: dict[str, dict[str, Any]] = _datos().get(str(edicion), {}).get("cantidades", {})
    return {**_PROPIAS.get(str(edicion), {}).get("cantidades", {}), **datos}


def conjuros_subclase(edicion: str, subclase: str) -> dict[str, Any]:
    """La tabla de conjuros de una subclase, tal como está en los datos (vacía
    si no tiene: ver arriba qué trae cada clave)."""
    tabla: dict[str, Any] = _datos().get(str(edicion), {}).get("subclases", {}).get(subclase, {})
    return tabla


def _filas_subclase(
    tabla: Mapping[str, Any], clave: str, elegidos: Iterable[str], nivel: int
) -> Iterator[str]:
    variantes = tabla.get("variantes", {})
    for origen in (tabla, *(variantes[e] for e in elegidos if e in variantes)):
        for minimo, slugs in sorted(origen.get(clave, {}).items(), key=lambda f: int(f[0])):
            if int(minimo) <= nivel:
                yield from slugs


def conjuros_siempre(
    edicion: str, subclase: str, nivel: int, elegidos: Iterable[str] = ()
) -> tuple[str, ...]:
    """Los conjuros que esa subclase da con ``nivel`` niveles en su clase: siempre
    preparados (o conocidos), sin contar en el límite. ``elegidos`` son los
    rasgos que eligió el personaje (el terreno del Círculo de la Tierra)."""
    tabla = conjuros_subclase(edicion, subclase)
    return tuple(dict.fromkeys(_filas_subclase(tabla, "siempre", tuple(elegidos), nivel)))


def lista_ampliada(edicion: str, subclase: str, elegidos: Iterable[str] = ()) -> frozenset[str]:
    """Los conjuros que esa subclase suma a la lista de su clase. No los da: se
    eligen entre los conocidos (los patrones del brujo). ``elegidos`` como
    arriba (el tipo de genio)."""
    tabla = conjuros_subclase(edicion, subclase)
    return frozenset(_filas_subclase(tabla, "amplia", tuple(elegidos), 9))


def subclases_del_conjuro(edicion: str, slug: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Las subclases que dan ``slug`` y las que lo suman a su lista."""
    dan: set[str] = set()
    amplian: set[str] = set()
    for subclase, tabla in _datos().get(str(edicion), {}).get("subclases", {}).items():
        for origen in (tabla, *tabla.get("variantes", {}).values()):
            if any(slug in slugs for slugs in origen.get("siempre", {}).values()):
                dan.add(subclase)
            if any(slug in slugs for slugs in origen.get("amplia", {}).values()):
                amplian.add(subclase)
    return tuple(sorted(dan)), tuple(sorted(amplian))


__all__ = [
    "DUPLICADOS_2014",
    "cantidades_conjuros",
    "clases_del_conjuro",
    "configurar_listas_propias",
    "conjuro_principal",
    "conjuros_siempre",
    "conjuros_subclase",
    "lista_ampliada",
    "listas_conjuros",
    "listas_conjuros_oficiales",
    "subclases_del_conjuro",
]
