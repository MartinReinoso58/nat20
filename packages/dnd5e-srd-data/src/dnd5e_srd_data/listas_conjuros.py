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
"""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files
from typing import Any


@cache
def _datos() -> dict[str, Any]:
    raw = files("dnd5e_srd_data").joinpath("listas_conjuros.json").read_text(encoding="utf-8")
    datos: dict[str, Any] = json.loads(raw)
    return datos


def listas_conjuros(edicion: str) -> dict[str, frozenset[str]]:
    """Clase -> conjuros de su lista, en esa edición."""
    listas = _datos().get(str(edicion), {}).get("listas", {})
    return {clase: frozenset(slugs) for clase, slugs in listas.items()}


def clases_del_conjuro(edicion: str, slug: str) -> tuple[str, ...]:
    """Las clases que tienen ``slug`` en su lista."""
    return tuple(sorted(c for c, s in listas_conjuros(edicion).items() if slug in s))


def cantidades_conjuros(edicion: str) -> dict[str, dict[str, Any]]:
    """Clase o subclase lanzadora -> tabla de trucos y conjuros (ver arriba)."""
    datos: dict[str, dict[str, Any]] = _datos().get(str(edicion), {}).get("cantidades", {})
    return datos


__all__ = ["cantidades_conjuros", "clases_del_conjuro", "listas_conjuros"]
