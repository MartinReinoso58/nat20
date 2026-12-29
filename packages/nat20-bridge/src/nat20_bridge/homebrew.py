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
* ``creado_desde`` — el slug oficial del que se copió, si se creó así;
* ``extra`` — lo que el esquema del corpus no guarda en la entrada: de qué
  clases es un conjuro (``clases``) y cuántos conjuros conoce o prepara una
  clase lanzadora propia (``conjuros``, ver ``dnd5e_srd_data.listas_conjuros``);
* ``paquete`` — el nombre del archivo compartido del que vino, si se importó.

La forma fácil de crear contenido es ``crear_desde``: copia una entrada oficial
(una raza, un conjuro, un monstruo...) con nombre nuevo y solo los cambios
pedidos, sin tener que escribir el esquema entero a mano.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from dnd5e_srd_data.ediciones import PARSERS, EdicionInvalidaError, aplicar_parche, como_dict
from dnd5e_srd_data.listas_conjuros import (
    cantidades_conjuros,
    clases_del_conjuro,
    listas_conjuros_oficiales,
)
from dnd5e_srd_data.loader import AssetLoader, Category, MemoryAssetLoader
from pydantic import BaseModel, ConfigDict, Field, ValidationError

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


_Veinte = Annotated[list[Annotated[int, Field(ge=0, le=99)]], Field(min_length=20, max_length=20)]


class CantidadesConjuros(BaseModel):
    """Cuántos conjuros tiene una clase propia, nivel por nivel."""

    model_config = ConfigDict(extra="forbid")

    trucos: _Veinte
    conocidos: _Veinte | None = None
    preparados: Literal["nivel", "mitad"] | None = None
    preparados_tabla: _Veinte | None = None
    #: De qué clase usa la lista. Sin esto, la suya: los conjuros que la nombran.
    lista: str | None = None


class ExtraEntrada(BaseModel):
    """Lo que acompaña a una entrada propia y no entra en el esquema del corpus."""

    model_config = ConfigDict(extra="forbid")

    clases: list[str] = Field(default_factory=list)
    conjuros: CantidadesConjuros | None = None


def validar_extra(extra: Mapping[str, Any] | None) -> dict[str, Any]:
    try:
        return ExtraEntrada.model_validate(dict(extra or {})).model_dump(
            exclude_none=True, exclude_defaults=True
        )
    except ValidationError as exc:
        raise HomebrewValidationError(str(exc)) from exc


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
                extra = validar_extra(entry.get("extra"))
            except (KeyError, ValidationError, TypeError, HomebrewValidationError) as exc:
                logger.warning("Dropping invalid homebrew entry %r: %s", slug, exc)
                continue
            self._entries[slug] = {
                "category": category,
                "raw": raw,
                "activo": bool(entry.get("activo", True)),
                "edicion": edicion,
                "creado_desde": entry.get("creado_desde"),
                "extra": extra,
                "paquete": entry.get("paquete"),
            }

    def _persist(self) -> None:
        tmp_path = self._path.with_suffix(".tmp")
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(json.dumps(self._entries, indent=2), encoding="utf-8")
        os.replace(tmp_path, self._path)

    def validar(self, category: str, raw: dict[str, Any]) -> dict[str, Any]:
        """La entrada pasada por el esquema del corpus, lista para guardar."""
        if category not in _PARSERS:
            raise HomebrewValidationError(f"categoría desconocida: {category!r}")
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
        extra: Mapping[str, Any] | None = None,
    ) -> str:
        if category not in _PARSERS:
            raise HomebrewValidationError(f"categoría desconocida: {category!r}")
        slug = _normalize_slug(raw)
        if slug == _HB_PREFIX:
            raise HomebrewValidationError("falta el slug (o el nombre) de la entrada")
        raw = self.validar(category, {**raw, "slug": slug})
        self._entries[slug] = {
            "category": category,
            "raw": raw,
            "activo": activo,
            "edicion": _check_edicion(edicion),
            "creado_desde": creado_desde,
            "extra": validar_extra(extra),
            "paquete": None,
        }
        self._persist()
        return slug

    def importar(self, entradas: Iterable[Mapping[str, Any]], *, paquete: str) -> list[str]:
        """Guarda de una sola vez entradas ya revisadas (ver ``paquete.py``).
        Se validan todas antes de tocar nada: o entran todas o ninguna. Lo que
        había queda copiado al lado, por si se pisó algo sin querer."""
        nuevas: dict[str, dict[str, Any]] = {}
        for e in entradas:
            raw = self.validar(e["category"], dict(e["raw"]))
            if not raw["slug"].startswith(_HB_PREFIX):
                raise HomebrewValidationError(f"el slug {raw['slug']!r} no empieza con hb-")
            nuevas[raw["slug"]] = {
                "category": e["category"],
                "raw": raw,
                "activo": True,
                "edicion": _check_edicion(e["edicion"]),
                "creado_desde": e.get("creado_desde"),
                "extra": validar_extra(e.get("extra")),
                "paquete": paquete,
            }
        if self._path.is_file():
            shutil.copyfile(self._path, self._path.with_suffix(".antes-de-importar.json"))
        self._entries.update(nuevas)
        self._persist()
        return list(nuevas)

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
        return self.add(
            category,
            raw,
            edicion=edicion,
            creado_desde=slug_origen,
            extra=self._extra_de(category, slug_origen, str(getattr(loader, "edition", "2024"))),
        )

    def _extra_de(self, category: str, slug: str, edicion: str) -> dict[str, Any]:
        """Lo que una copia hereda de ``slug`` y no está en la entrada: las
        clases de un conjuro, o la lista y las cantidades de una clase."""
        propia = self._entries.get(slug)
        if propia is not None:
            return dict(propia["extra"])
        if category == "spells":
            return {"clases": list(clases_del_conjuro(edicion, slug))}
        if category in ("classes", "subclasses"):
            tabla = cantidades_conjuros(edicion).get(slug)
            if tabla is not None:
                return {"conjuros": {"lista": slug, **tabla}}
        return {}

    def update(self, slug: str, cambios: Mapping[str, Any]) -> str:
        """Aplica ``cambios`` (un parche: solo los campos que cambian) a una
        entrada propia. El slug y la categoría no cambian."""
        entry = self._get_entry(slug)
        cambios = {k: v for k, v in cambios.items() if k != "slug"}
        raw = aplicar_parche(entry["raw"], cambios)
        raw["slug"] = slug
        entry["raw"] = self.validar(entry["category"], raw)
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
            "paquete": entry["paquete"],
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
        return armar_loader(
            (entry["category"], entry["raw"])
            for slug, entry in self._entries.items()
            if self.visible(slug, edition)
        )

    def conjuros_propios(self, edition: str) -> dict[str, dict[str, Any]]:
        """``listas`` y ``cantidades`` que suman las entradas en uso, para
        ``configurar_listas_propias``."""
        listas: dict[str, set[str]] = {}
        cantidades: dict[str, dict[str, Any]] = {}
        usadas = [e for slug, e in self._entries.items() if self.visible(slug, edition)]
        for entry in usadas:
            if entry["category"] == "spells":
                for clase in entry["extra"].get("clases", ()):
                    listas.setdefault(clase, set()).add(entry["raw"]["slug"])
        oficiales = listas_conjuros_oficiales(edition)
        for entry in usadas:
            tabla = entry["extra"].get("conjuros")
            if tabla is None:
                continue
            slug = entry["raw"]["slug"]
            # Una clase puede usar la lista de otra y además tener conjuros
            # suyos: su lista es la suma de las dos.
            prestada = tabla.get("lista") or slug
            suma = set(oficiales.get(prestada, ())) | listas.get(prestada, set())
            listas[slug] = listas.get(slug, set()) | suma
            cantidades[slug] = {**tabla, "lista": slug}
        return {"listas": listas, "cantidades": cantidades}


def armar_loader(entradas: Iterable[tuple[str, dict[str, Any]]]) -> MemoryAssetLoader:
    """Un loader en memoria con esas entradas ``(categoría, dict crudo)``."""
    grouped: dict[str, list[Any]] = {category: [] for category in _PARSERS}
    for category, raw in entradas:
        grouped[category].append(_PARSERS[category](raw))
    return MemoryAssetLoader(**grouped)


__all__ = [
    "EDICIONES_HOMEBREW",
    "HOMEBREW_CATEGORIES",
    "EdicionInvalidaError",
    "HomebrewNotFoundError",
    "HomebrewStore",
    "HomebrewValidationError",
    "armar_loader",
    "validar_extra",
]
