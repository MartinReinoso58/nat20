"""Traducciones propias de Nat20: lo que las traducciones del SRD no cubren.

Complementa a ``nombres_es.json`` y ``descripciones_es.json`` (que se generan
con las herramientas de ``tools/``) con una tabla mantenida a mano,
``textos_es.json``:

- ``nombres``: edición -> grupo -> slug -> nombre. Tiene prioridad: corrige
  erratas y da el nombre en español de lo cargado desde los libros.
- ``acciones``: nombre en inglés (normalizado) de una acción de monstruo -> nombre.
- ``terminos``: referencias de reglas (``&Reference[prone]``) -> palabra.
- ``textos``: texto en inglés exacto -> texto en español (componentes
  materiales, sintonía, idiomas, acciones de monstruos 2014, estados 2024...).
- ``correcciones``: restos en inglés dentro de las descripciones ya traducidas.

Como ``textos`` se busca por el texto exacto, lo que alguien edita o escribe
se muestra tal cual. Son solo para mostrar: el motor sigue con los slugs y los
datos en inglés, y los personajes guardados no cambian. Los textos largos son
traducción propia del SRD 5.1 y 5.2.1 (CC-BY-4.0); de los libros solo hay
nombres.
"""

from __future__ import annotations

import json
import re
from functools import cache
from importlib.resources import files
from typing import Any

from dnd5e_srd_data.descripciones import descripciones_es
from dnd5e_srd_data.nombres import nombres_es


@cache
def _tabla() -> dict[str, Any]:
    raw = files("dnd5e_srd_data").joinpath("textos_es.json").read_text(encoding="utf-8")
    data: dict[str, Any] = json.loads(raw)
    return data


def _norm(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", texto.lower()).strip()


def nombre_propio(edicion: str, grupo: str, slug: str) -> str | None:
    """El nombre corregido o agregado a mano (``None`` si no hay)."""
    valor: str | None = _tabla()["nombres"].get(edicion, {}).get(grupo, {}).get(slug)
    return valor


def accion_propia(nombre: str, monstruo: str = "") -> str | None:
    """El nombre en español de una acción de monstruo que el SRD no trae. Con
    ``monstruo`` solo mira el que es propio de esa criatura (``slug|nombre``)."""
    clave = f"{monstruo}|{_norm(nombre)}" if monstruo else _norm(nombre)
    valor: str | None = _tabla()["acciones"].get(clave)
    return valor


def texto_es(texto: str | None) -> str:
    """``texto`` en español si es uno de los conocidos; si no, tal cual."""
    if not texto:
        return ""
    valor: str = _tabla()["textos"].get(texto, texto)
    return valor


def corregir(texto: str) -> str:
    """Cambia los restos en inglés de una descripción ya traducida."""
    for de, a in _tabla()["correcciones"].items():
        texto = texto.replace(de, a)
    return texto


def termino_es(referencia: str) -> str | None:
    """La palabra en español de una referencia de reglas (``DimLight``)."""
    valor: str | None = _tabla()["terminos"].get(re.sub(r"[^a-z]+", "", referencia.lower()))
    return valor


@cache
def _etiquetas(edicion: str) -> dict[str, str]:
    """Nombre en inglés normalizado -> español: conjuros, objetos y acciones."""
    fuentes: list[dict[str, str]] = []
    for grupo in ("items", "spells"):
        fuentes.append(nombres_es().get(grupo, {}))
        if edicion == "2024":
            fuentes.append(descripciones_es().get("2024", {}).get(f"{grupo}_names", {}))
        fuentes.append(_tabla()["nombres"].get(edicion, {}).get(grupo, {}))
    acciones = descripciones_es().get(edicion, {}).get("monster_action_names", {})
    fuentes.append({k.split("|")[-1]: v for k, v in acciones.items()})
    fuentes.append(_tabla()["acciones"])
    return {_norm(k): v for fuente in fuentes for k, v in fuente.items()}


def etiqueta_es(edicion: str, etiqueta: str) -> str:
    """Un nombre suelto dentro de un texto (``mage hand``, ``Bite``) en español."""
    es = _etiquetas(edicion).get(_norm(etiqueta))
    if es is None:
        return termino_es(etiqueta) or etiqueta
    return es if etiqueta[:1].isupper() else es[:1].lower() + es[1:]


__all__ = [
    "accion_propia",
    "corregir",
    "etiqueta_es",
    "nombre_propio",
    "termino_es",
    "texto_es",
]
