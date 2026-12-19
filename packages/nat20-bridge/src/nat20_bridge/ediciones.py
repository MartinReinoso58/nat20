"""Modo edición y modos activos: lo que el usuario cambió del contenido oficial.

* ``EdicionesStore`` guarda, por edición de reglas (2014 o 2024), los parches
  sobre entradas oficiales (``ediciones.json``). Un parche es solo lo que se
  cambió; ver :mod:`dnd5e_srd_data.ediciones`. Cada edición se puede apagar sin
  borrarla, y borrarla devuelve la entrada a como está en el libro.
* ``ModosStore`` guarda qué está prendido (``modos.json``): la edición de
  reglas en juego, el modo homebrew (contenido propio) y el modo edición
  (cambios a lo oficial y ajustes a mano de personajes).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from dnd5e_srd_data.ediciones import GETTERS, PARSERS, EdicionInvalidaError, editar
from dnd5e_srd_data.loader import AssetLoader

logger = logging.getLogger(__name__)

EDICIONES_REGLAS: tuple[str, ...] = ("2014", "2024")

#: Categorías oficiales que se pueden editar.
CATEGORIAS_EDITABLES: tuple[str, ...] = tuple(PARSERS)


class EdicionNoEncontradaError(KeyError):
    """No hay entrada oficial (o edición guardada) con ese slug."""


def _write_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("No se pudo leer %s: %s", path, exc)
        return None


class EdicionesStore:
    """Parches sobre contenido oficial, por edición de reglas y categoría."""

    def __init__(self, path: Path) -> None:
        self._path = path
        # {edicion: {categoria: {slug: {"parche": {...}, "activo": bool, "nota": str}}}}
        self._data: dict[str, dict[str, dict[str, dict[str, Any]]]] = {
            ed: {} for ed in EDICIONES_REGLAS
        }
        raw = _read_json(path)
        if isinstance(raw, dict):
            for ed, por_cat in raw.items():
                if ed not in EDICIONES_REGLAS or not isinstance(por_cat, dict):
                    continue
                for cat, por_slug in por_cat.items():
                    if cat not in CATEGORIAS_EDITABLES or not isinstance(por_slug, dict):
                        continue
                    for slug, entry in por_slug.items():
                        if isinstance(entry, dict) and isinstance(entry.get("parche"), dict):
                            self._data[ed].setdefault(cat, {})[slug] = {
                                "parche": entry["parche"],
                                "activo": bool(entry.get("activo", True)),
                                "nota": str(entry.get("nota", "")),
                            }

    def _persist(self) -> None:
        _write_json(self._path, self._data)

    @staticmethod
    def _check(edicion: str, category: str) -> None:
        if edicion not in EDICIONES_REGLAS:
            raise EdicionInvalidaError(f"edición de reglas desconocida: {edicion!r}")
        if category not in CATEGORIAS_EDITABLES:
            raise EdicionInvalidaError(f"categoría que no se puede editar: {category!r}")

    def guardar(
        self,
        edicion: str,
        category: str,
        slug: str,
        cambios: Mapping[str, Any],
        *,
        loader_oficial: AssetLoader,
        nota: str | None = None,
        reemplazar: bool = False,
    ) -> dict[str, Any]:
        """Guarda ``cambios`` sobre la entrada oficial ``slug``. Por defecto se
        suman a los que ya había; con ``reemplazar`` los reemplazan. Valida
        el resultado contra el esquema antes de guardar."""
        self._check(edicion, category)
        oficial = getattr(loader_oficial, GETTERS[category])(slug)
        if oficial is None:
            raise EdicionNoEncontradaError(slug)
        previa = self._data[edicion].get(category, {}).get(slug)
        parche: dict[str, Any] = {} if reemplazar or previa is None else dict(previa["parche"])
        parche = _juntar_parches(parche, cambios)
        editar(category, oficial, parche)  # lanza EdicionInvalidaError si no valida
        entry = {
            "parche": parche,
            "activo": True if previa is None else previa["activo"],
            "nota": nota if nota is not None else ("" if previa is None else previa["nota"]),
        }
        self._data[edicion].setdefault(category, {})[slug] = entry
        self._persist()
        return {"edicion": edicion, "category": category, "slug": slug, **entry}

    def set_activo(self, edicion: str, category: str, slug: str, activo: bool) -> dict[str, Any]:
        self._check(edicion, category)
        entry = self._data[edicion].get(category, {}).get(slug)
        if entry is None:
            raise EdicionNoEncontradaError(slug)
        entry["activo"] = activo
        self._persist()
        return {"edicion": edicion, "category": category, "slug": slug, **entry}

    def quitar(self, edicion: str, category: str, slug: str) -> bool:
        """Borra la edición: la entrada vuelve a ser la oficial."""
        self._check(edicion, category)
        por_slug = self._data[edicion].get(category, {})
        if slug not in por_slug:
            return False
        del por_slug[slug]
        self._persist()
        return True

    def get(self, edicion: str, category: str, slug: str) -> dict[str, Any] | None:
        self._check(edicion, category)
        entry = self._data[edicion].get(category, {}).get(slug)
        return dict(entry) if entry is not None else None

    def listar(self, edicion: str | None = None) -> list[dict[str, Any]]:
        filas = []
        for ed, por_cat in self._data.items():
            if edicion is not None and ed != edicion:
                continue
            for cat, por_slug in por_cat.items():
                for slug, entry in por_slug.items():
                    filas.append({"edicion": ed, "category": cat, "slug": slug, **entry})
        return sorted(filas, key=lambda f: (f["edicion"], f["category"], f["slug"]))

    def parches_activos(self, edicion: str) -> dict[str, dict[str, dict[str, Any]]]:
        """``{categoría: {slug: parche}}`` de las ediciones prendidas."""
        return {
            cat: {slug: e["parche"] for slug, e in por_slug.items() if e["activo"]}
            for cat, por_slug in self._data.get(edicion, {}).items()
        }


def _juntar_parches(base: Mapping[str, Any], extra: Mapping[str, Any]) -> dict[str, Any]:
    """Suma dos parches: ``extra`` gana. A diferencia de ``aplicar_parche``, un
    ``None`` se conserva (en un parche significa "borrar este campo")."""
    out = dict(base)
    for k, v in extra.items():
        if isinstance(v, Mapping) and isinstance(out.get(k), Mapping):
            out[k] = _juntar_parches(out[k], v)
        else:
            out[k] = v
    return out


@dataclass
class Modos:
    """Qué está prendido. ``edicion``: reglas 2014 o 2024. ``homebrew``: el
    motor usa el contenido propio. ``edicion_contenido``: el motor usa los
    cambios a lo oficial y los ajustes a mano de los personajes."""

    edicion: str = "2024"
    homebrew: bool = True
    edicion_contenido: bool = True


class ModosStore:
    def __init__(self, path: Path, *, edicion_por_defecto: str = "2024") -> None:
        self._path = path
        raw = _read_json(path)
        modos = Modos(edicion=edicion_por_defecto)
        if isinstance(raw, dict):
            if raw.get("edicion") in EDICIONES_REGLAS:
                modos.edicion = raw["edicion"]
            if isinstance(raw.get("homebrew"), bool):
                modos.homebrew = raw["homebrew"]
            if isinstance(raw.get("edicion_contenido"), bool):
                modos.edicion_contenido = raw["edicion_contenido"]
        self.modos = modos

    def cambiar(
        self,
        *,
        edicion: str | None = None,
        homebrew: bool | None = None,
        edicion_contenido: bool | None = None,
    ) -> Modos:
        if edicion is not None:
            if edicion not in EDICIONES_REGLAS:
                raise EdicionInvalidaError(f"edición de reglas desconocida: {edicion!r}")
            self.modos.edicion = edicion
        if homebrew is not None:
            self.modos.homebrew = homebrew
        if edicion_contenido is not None:
            self.modos.edicion_contenido = edicion_contenido
        _write_json(self._path, asdict(self.modos))
        return self.modos


__all__ = [
    "CATEGORIAS_EDITABLES",
    "EDICIONES_REGLAS",
    "EdicionNoEncontradaError",
    "EdicionesStore",
    "Modos",
    "ModosStore",
]
