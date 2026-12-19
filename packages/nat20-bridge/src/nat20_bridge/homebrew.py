"""HomebrewStore — validated, persisted homebrew content overlay (modo homebrew).

Homebrew entries are stored as raw dicts on disk (keyed by slug), re-parsed
through the same Pydantic schema models the canonical dataset uses, and
exposed as a :class:`~dnd5e_srd_data.loader.MemoryAssetLoader` so they can be
layered under :class:`~dnd5e_srd_data.loader.OverlayAssetLoader`.

Every homebrew slug is forced to carry an ``hb-`` prefix. Since no canonical
SRD slug starts with ``hb-``, this guarantees homebrew content can never
collide with (and therefore never shadow) canonical content.

Contenido propio (modo homebrew): además del dict crudo, cada entrada guarda

* ``activo`` — si el motor la usa (se puede apagar sin borrarla);
* ``edicion`` — ``"2014"``, ``"2024"`` o ``"ambas"``: en qué modo de reglas
  aparece (una subclase pensada para 2014 no se mezcla con 2024);
* ``creado_desde`` — el slug oficial del que se copió, si se creó así.

La forma fácil de crear contenido es ``crear_desde``: copia una entrada oficial
(una raza, un conjuro, un monstruo...) con nombre nuevo y solo los cambios
pedidos, sin tener que escribir el esquema entero a mano.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from dnd5e_srd_data.ediciones import PARSERS, EdicionInvalidaError, aplicar_parche, como_dict
from dnd5e_srd_data.loader import AssetLoader, Category, MemoryAssetLoader
from pydantic import BaseModel, ValidationError

from nat20_bridge.models import slugify

logger = logging.getLogger(__name__)

_HB_PREFIX = "hb-"

EdicionHomebrew = Literal["2014", "2024", "ambas"]
EDICIONES_HOMEBREW: tuple[str, ...] = ("2014", "2024", "ambas")

#: Categorías que admite el contenido propio.
HOMEBREW_CATEGORIES: tuple[str, ...] = (
    "items",
    "monsters",
    "spells",
    "species",
    "classes",
    "subclasses",
    "backgrounds",
    "feats",
    "features",
)

_PARSERS: dict[str, Any] = {cat: PARSERS[cat] for cat in HOMEBREW_CATEGORIES}

_GETTERS: dict[str, str] = {
    "items": "get_item",
    "monsters": "get_monster",
    "spells": "get_spell",
    "species": "get_species",
    "classes": "get_class",
    "subclasses": "get_subclass",
    "backgrounds": "get_background",
    "feats": "get_feat",
    "features": "get_feature",
}


class HomebrewValidationError(Exception):
    """Raised when a homebrew entry fails schema validation."""


class HomebrewNotFoundError(KeyError):
    """No hay una entrada propia (u oficial, al copiar) con ese slug."""


def _normalize_slug(raw: Mapping[str, Any]) -> str:
    slug = str(raw.get("slug", ""))
    if not slug.startswith(_HB_PREFIX):
        slug = f"{_HB_PREFIX}{slug}"
    return slug


def _check_edicion(edicion: str) -> EdicionHomebrew:
    if edicion not in EDICIONES_HOMEBREW:
        raise HomebrewValidationError(
            f"edicion debe ser una de {EDICIONES_HOMEBREW}, no {edicion!r}"
        )
    return edicion  # type: ignore[return-value]


def _provenance_propia(original: Mapping[str, Any] | None) -> dict[str, Any]:
    """Procedencia de una entrada creada por el usuario."""
    previa = dict(original or {})
    return {
        "source": "homebrew",
        "source_url": "nat20:contenido-propio",
        "ingest_date": datetime.now(UTC).date().isoformat(),
        "ingest_version": "contenido-propio",
        "srd_version": previa.get("srd_version") or ["5.2"],
        "license_tag": previa.get("license_tag", "CC-BY-4.0"),
    }


class HomebrewStore:
    """Validated, disk-persisted homebrew content store."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._entries: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.is_file():
            return
        try:
            raw_file = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to read homebrew store %s: %s", self._path, exc)
            return
        if not isinstance(raw_file, dict):
            logger.warning("Homebrew store %s is malformed (not an object)", self._path)
            return
        for slug, entry in raw_file.items():
            try:
                category = entry["category"]
                raw = entry["raw"]
                parser = _PARSERS[category]
                parser(raw)
                edicion = _check_edicion(str(entry.get("edicion", "ambas")))
            except (KeyError, ValidationError, TypeError, HomebrewValidationError) as exc:
                logger.warning("Dropping invalid homebrew entry %r: %s", slug, exc)
                continue
            self._entries[slug] = {
                "category": category,
                "raw": raw,
                "activo": bool(entry.get("activo", True)),
                "edicion": edicion,
                "creado_desde": entry.get("creado_desde"),
            }

    def _persist(self) -> None:
        tmp_path = self._path.with_suffix(".tmp")
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(json.dumps(self._entries, indent=2), encoding="utf-8")
        os.replace(tmp_path, self._path)

    def _validate(self, category: str, raw: dict[str, Any]) -> dict[str, Any]:
        try:
            model = _PARSERS[category](raw)
        except ValidationError as exc:
            raise HomebrewValidationError(str(exc)) from exc
        if isinstance(model, BaseModel):
            raw = json.loads(model.model_dump_json())
        return raw

    def add(
        self,
        category: Category,
        raw: dict[str, Any],
        *,
        edicion: str = "ambas",
        activo: bool = True,
        creado_desde: str | None = None,
    ) -> str:
        if category not in _PARSERS:
            raise HomebrewValidationError(f"categoría desconocida: {category!r}")
        slug = _normalize_slug(raw)
        if slug == _HB_PREFIX:
            raise HomebrewValidationError("falta el slug (o el nombre) de la entrada")
        raw = self._validate(category, {**raw, "slug": slug})
        self._entries[slug] = {
            "category": category,
            "raw": raw,
            "activo": activo,
            "edicion": _check_edicion(edicion),
            "creado_desde": creado_desde,
        }
        self._persist()
        return slug

    def crear_desde(
        self,
        category: Category,
        slug_origen: str,
        *,
        loader: AssetLoader,
        nombre: str,
        cambios: Mapping[str, Any] | None = None,
        edicion: str = "ambas",
        slug: str | None = None,
    ) -> str:
        """Copia la entrada ``slug_origen`` (oficial o propia) con ``nombre``
        nuevo y ``cambios`` aplicados encima, y la guarda como contenido propio."""
        if category not in _GETTERS:
            raise HomebrewValidationError(f"categoría desconocida: {category!r}")
        origen = getattr(loader, _GETTERS[category])(slug_origen)
        if origen is None:
            raise HomebrewNotFoundError(slug_origen)
        nuevo_slug = slug or slugify(nombre)
        if not nuevo_slug:
            raise HomebrewValidationError(f"el nombre {nombre!r} no sirve para armar un slug")
        raw = como_dict(origen)
        raw = aplicar_parche(raw, dict(cambios or {}))
        raw["slug"] = nuevo_slug
        raw["name"] = nombre
        raw["provenance"] = _provenance_propia(raw.get("provenance"))
        raw.pop("foundry_uuid", None)
        return self.add(category, raw, edicion=edicion, creado_desde=slug_origen)

    def update(self, slug: str, cambios: Mapping[str, Any]) -> str:
        """Aplica ``cambios`` (un parche: solo los campos que cambian) a una
        entrada propia. El slug y la categoría no cambian."""
        entry = self._get_entry(slug)
        cambios = {k: v for k, v in cambios.items() if k != "slug"}
        raw = aplicar_parche(entry["raw"], cambios)
        raw["slug"] = slug
        entry["raw"] = self._validate(entry["category"], raw)
        self._persist()
        return slug

    def set_meta(
        self, slug: str, *, activo: bool | None = None, edicion: str | None = None
    ) -> dict[str, Any]:
        """Prende/apaga una entrada o cambia en qué edición aparece."""
        entry = self._get_entry(slug)
        if activo is not None:
            entry["activo"] = activo
        if edicion is not None:
            entry["edicion"] = _check_edicion(edicion)
        self._persist()
        return self.resumen(slug)

    def _get_entry(self, slug: str) -> dict[str, Any]:
        entry = self._entries.get(slug)
        if entry is None:
            raise HomebrewNotFoundError(slug)
        return entry

    def get(self, slug: str) -> dict[str, Any] | None:
        entry = self._entries.get(slug)
        return dict(entry) if entry is not None else None

    def resumen(self, slug: str) -> dict[str, Any]:
        entry = self._get_entry(slug)
        return {
            "slug": slug,
            "category": entry["category"],
            "name": entry["raw"].get("name", slug),
            "activo": entry["activo"],
            "edicion": entry["edicion"],
            "creado_desde": entry["creado_desde"],
        }

    def remove(self, slug: str) -> bool:
        if slug not in self._entries:
            return False
        del self._entries[slug]
        self._persist()
        return True

    def entries(self) -> dict[str, dict[str, Any]]:
        return dict(self._entries)

    def visible(self, slug: str, edition: str | None) -> bool:
        """Si el motor ve esta entrada: activa y de la edición en juego."""
        entry = self._entries.get(slug)
        if entry is None or not entry["activo"]:
            return False
        return edition is None or entry["edicion"] in ("ambas", edition)

    def as_memory_loader(self, edition: str | None = None) -> MemoryAssetLoader:
        """Las entradas activas como loader. Con ``edition`` (``"2014"`` o
        ``"2024"``) solo las de esa edición o de ``"ambas"``."""
        grouped: dict[str, list[Any]] = {category: [] for category in _PARSERS}
        for slug, entry in self._entries.items():
            if not self.visible(slug, edition):
                continue
            category = entry["category"]
            grouped[category].append(_PARSERS[category](entry["raw"]))
        return MemoryAssetLoader(
            items=grouped["items"],
            monsters=grouped["monsters"],
            spells=grouped["spells"],
            species=grouped["species"],
            classes=grouped["classes"],
            subclasses=grouped["subclasses"],
            backgrounds=grouped["backgrounds"],
            feats=grouped["feats"],
            features=grouped["features"],
        )


__all__ = [
    "EDICIONES_HOMEBREW",
    "HOMEBREW_CATEGORIES",
    "EdicionInvalidaError",
    "HomebrewNotFoundError",
    "HomebrewStore",
    "HomebrewValidationError",
]
