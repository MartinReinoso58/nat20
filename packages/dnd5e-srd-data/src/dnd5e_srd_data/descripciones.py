"""Descripciones en español de las entradas del SRD, para mostrar en la
interfaz.

Las genera ``tools/descripciones_es.py``: las de 2014 salen del SRD 5.1 en
español (Wizards of the Coast, CC-BY-4.0) a través de la traducción para
Foundry VTT de ravanno-dnd5e-es (MIT); las de 2024, de la traducción del
SRD 5.2.1 de translate-dnd5e-sdr2-es (CC-BY-4.0). Solo cubren lo que viene del
SRD: lo agregado a mano ya está en castellano. El texto conserva el marcado
de Foundry, igual que las descripciones en inglés.

Grupos: ``spells``, ``monsters``, ``items``, ``classes``, ``subclasses``,
``species``, ``features``, ``backgrounds``, ``feats``, ``conditions`` y
``monster_actions`` y ``monster_action_names`` (estas por nombre en inglés normalizado, y en 2024
``"<slug del monstruo>|<nombre>"``).
"""

from __future__ import annotations

import json
import re
from functools import cache
from importlib.resources import files


@cache
def descripciones_es() -> dict[str, dict[str, dict[str, str]]]:
    """Todo: edición -> grupo -> slug -> descripción en español."""
    raw = files("dnd5e_srd_data").joinpath("descripciones_es.json").read_text(encoding="utf-8")
    data: dict[str, dict[str, dict[str, str]]] = json.loads(raw)
    return data


def descripcion_es(edicion: str, grupo: str, slug: str) -> str | None:
    """La descripción en español de ``slug`` (``None`` si no hay)."""
    return descripciones_es().get(edicion, {}).get(grupo, {}).get(slug)


@cache
def explicaciones_es() -> dict[str, dict[str, dict[str, str]]]:
    """Explicaciones largas del contenido de los libros, escritas para Nat20 con
    palabras propias: edición -> grupo -> slug -> texto. Se mantienen a mano; el
    dato canónico conserva su resumen corto."""
    raw = files("dnd5e_srd_data").joinpath("explicaciones_es.json").read_text(encoding="utf-8")
    data: dict[str, dict[str, dict[str, str]]] = json.loads(raw)
    return data


def explicacion_es(edicion: str, grupo: str, slug: str) -> str | None:
    """La explicación larga de ``slug`` (``None`` si no hay)."""
    return explicaciones_es().get(edicion, {}).get(grupo, {}).get(slug)


def accion_es(edicion: str, monstruo: str, nombre: str) -> str | None:
    """La descripción en español de una acción o rasgo de monstruo."""
    clave = re.sub(r"[^a-z0-9]+", " ", nombre.lower()).strip()
    grupo = descripciones_es().get(edicion, {}).get("monster_actions", {})
    return grupo.get(f"{monstruo}|{clave}") or grupo.get(clave)


def nombre_accion_es(edicion: str, monstruo: str, nombre: str) -> str | None:
    """El nombre en español de una acción o rasgo de monstruo."""
    clave = re.sub(r"[^a-z0-9]+", " ", nombre.lower()).strip()
    grupo = descripciones_es().get(edicion, {}).get("monster_action_names", {})
    return grupo.get(f"{monstruo}|{clave}") or grupo.get(clave)


__all__ = [
    "accion_es",
    "descripcion_es",
    "descripciones_es",
    "explicacion_es",
    "explicaciones_es",
    "nombre_accion_es",
]
