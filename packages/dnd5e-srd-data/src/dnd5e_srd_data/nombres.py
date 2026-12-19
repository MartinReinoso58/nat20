"""Nombres en español de las entradas del SRD, para mostrar en la interfaz.

Los genera ``tools/nombres_es.py`` a partir de los nombres de la traducción
al español del SRD de ravanno-dnd5e-es (MIT). Son solo nombres: el motor sigue
trabajando con los slugs en inglés.

Grupos: ``spells``, ``monsters``, ``items``, ``classes``, ``subclasses``,
``species``, ``features``, ``backgrounds``, ``conditions``, ``skills``,
``abilities`` y ``damage_types``.
"""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files


@cache
def nombres_es() -> dict[str, dict[str, str]]:
    """Todo el diccionario: grupo -> slug -> nombre en español."""
    raw = files("dnd5e_srd_data").joinpath("nombres_es.json").read_text(encoding="utf-8")
    data: dict[str, dict[str, str]] = json.loads(raw)
    return data


def nombre_es(grupo: str, slug: str, default: str | None = None) -> str | None:
    """Nombre en español de ``slug`` dentro de ``grupo`` (``None`` si no hay)."""
    return nombres_es().get(grupo, {}).get(slug, default)


__all__ = ["nombre_es", "nombres_es"]
