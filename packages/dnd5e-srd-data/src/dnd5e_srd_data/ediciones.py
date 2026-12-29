"""Modo edición del contenido: cambios propios sobre entradas oficiales.

Un *parche* es un dict parcial con solo los campos que se cambian. Se mezcla
sobre la entrada oficial (``aplicar_parche``) y el resultado se vuelve a
validar con el mismo esquema que usa el corpus, así una edición nunca deja una
entrada rota. Guardar el parche (y no la entrada entera) hace que la edición
sobreviva a una actualización del corpus: solo pisa lo que el usuario tocó.

Reglas de la mezcla:

* un dict dentro de otro se mezcla campo por campo;
* una lista o un valor simple reemplaza al oficial entero;
* ``None`` en el parche borra el campo (vuelve al valor por defecto del esquema).

``EditedAssetLoader`` envuelve cualquier ``AssetLoader`` y devuelve las
entradas ya editadas. El slug nunca cambia: una entrada editada sigue siendo la
misma entrada para el motor (los personajes que la usan no se rompen).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

from pydantic import BaseModel

from dnd5e_srd_data.loader import AssetLoader, Category
from dnd5e_srd_data.schema.background import Background
from dnd5e_srd_data.schema.class_ import Class, Subclass
from dnd5e_srd_data.schema.condition import Condition
from dnd5e_srd_data.schema.feat import Feat
from dnd5e_srd_data.schema.feature import Feature
from dnd5e_srd_data.schema.item import Armor, Item, MagicItem, Weapon
from dnd5e_srd_data.schema.monster import Monster
from dnd5e_srd_data.schema.species import Species
from dnd5e_srd_data.schema.spell import Spell


def parse_item(raw: dict[str, Any]) -> Item | Weapon | Armor | MagicItem:
    """Objeto según su ``item_kind`` (arma, armadura, objeto mágico u objeto)."""
    kind = raw.get("item_kind", "item")
    if kind == "weapon":
        return Weapon.model_validate(raw)
    if kind == "armor":
        return Armor.model_validate(raw)
    if kind == "magic_item":
        return MagicItem.model_validate(raw)
    return Item.model_validate(raw)


#: Categoría -> función que valida un dict crudo con el esquema del corpus.
PARSERS: Mapping[str, Callable[[dict[str, Any]], BaseModel]] = {
    "items": parse_item,
    "monsters": Monster.model_validate,
    "spells": Spell.model_validate,
    "species": Species.model_validate,
    "classes": Class.model_validate,
    "subclasses": Subclass.model_validate,
    "backgrounds": Background.model_validate,
    "feats": Feat.model_validate,
    "features": Feature.model_validate,
    "conditions": Condition.model_validate,
}

#: Categoría -> método del ``AssetLoader`` que trae una entrada.
GETTERS: Mapping[str, str] = {
    "items": "get_item",
    "monsters": "get_monster",
    "spells": "get_spell",
    "species": "get_species",
    "classes": "get_class",
    "subclasses": "get_subclass",
    "backgrounds": "get_background",
    "feats": "get_feat",
    "features": "get_feature",
    "conditions": "get_condition",
}

#: Campos que un parche no puede tocar: cambiarlos rompería la identidad de la
#: entrada (el slug) o su tipo (un arma que deja de ser arma).
CAMPOS_FIJOS: frozenset[str] = frozenset({"slug", "item_kind"})


class EdicionInvalidaError(ValueError):
    """El parche deja la entrada en un estado que el esquema no acepta."""


def aplicar_parche(original: Mapping[str, Any], parche: Mapping[str, Any]) -> dict[str, Any]:
    """Mezcla ``parche`` sobre ``original`` sin modificar ninguno de los dos."""
    resultado = dict(original)
    for clave, valor in parche.items():
        if valor is None:
            resultado.pop(clave, None)
        elif isinstance(valor, Mapping) and isinstance(resultado.get(clave), Mapping):
            resultado[clave] = aplicar_parche(resultado[clave], valor)
        else:
            resultado[clave] = valor
    return resultado


def como_dict(model: BaseModel) -> dict[str, Any]:
    """La entrada como JSON plano (el mismo formato que los archivos del corpus)."""
    loaded: dict[str, Any] = json.loads(model.model_dump_json())
    return loaded


def editar(category: str, model: BaseModel, parche: Mapping[str, Any]) -> BaseModel:
    """Entrada ``model`` con ``parche`` aplicado y validada. Lanza
    ``EdicionInvalidaError`` si el parche toca un campo fijo o rompe el esquema."""
    if category not in PARSERS:
        raise EdicionInvalidaError(f"categoría desconocida: {category!r}")
    tocados = CAMPOS_FIJOS & set(parche)
    if tocados:
        raise EdicionInvalidaError(f"no se puede editar: {', '.join(sorted(tocados))}")
    raw = aplicar_parche(como_dict(model), parche)
    try:
        return PARSERS[category](raw)
    except ValueError as exc:  # pydantic.ValidationError hereda de ValueError
        raise EdicionInvalidaError(str(exc)) from exc


def diferencias(original: Mapping[str, Any], editado: Mapping[str, Any]) -> dict[str, Any]:
    """El parche mínimo que lleva de ``original`` a ``editado`` (para guardar
    una entrada editada entera como solo lo que cambió)."""
    parche: dict[str, Any] = {}
    for clave in original.keys() - editado.keys():
        parche[clave] = None
    for clave, valor in editado.items():
        antes = original.get(clave)
        if valor == antes:
            continue
        if isinstance(valor, Mapping) and isinstance(antes, Mapping):
            parche[clave] = diferencias(antes, valor)
        else:
            parche[clave] = valor
    return parche


Parches = Mapping[str, Mapping[str, Mapping[str, Any]]]
"""``{categoría: {slug: parche}}``."""


class EditedAssetLoader:
    """``AssetLoader`` que devuelve las entradas de ``base`` con los parches
    aplicados. Las entradas sin parche salen tal cual; un parche que ya no
    valida (por ejemplo, tras actualizar el corpus) se ignora y la entrada sale
    oficial, para que nunca falte contenido."""

    def __init__(self, *, base: AssetLoader, parches: Parches) -> None:
        self._base = base
        self._parches = {cat: dict(por_slug) for cat, por_slug in parches.items()}
        self._cache: dict[tuple[str, str], BaseModel | None] = {}

    @property
    def edition(self) -> str:
        return str(getattr(self._base, "edition", "2024"))

    def _get(self, category: str, slug: str) -> Any:
        found = getattr(self._base, GETTERS[category])(slug)
        parche = self._parches.get(category, {}).get(slug)
        if found is None or not parche:
            return found
        key = (category, slug)
        if key not in self._cache:
            try:
                self._cache[key] = editar(category, found, parche)
            except EdicionInvalidaError:
                self._cache[key] = found
        return self._cache[key]

    def get_item(self, slug: str) -> Any:
        return self._get("items", slug)

    def get_weapon(self, slug: str) -> Weapon | None:
        found = self.get_item(slug)
        return found if isinstance(found, Weapon) else None

    def get_armor(self, slug: str) -> Armor | None:
        found = self.get_item(slug)
        return found if isinstance(found, Armor) else None

    def get_monster(self, slug: str) -> Any:
        return self._get("monsters", slug)

    def get_spell(self, slug: str) -> Any:
        return self._get("spells", slug)

    def get_spell_by_uuid(self, uuid: str) -> Any:
        found = self._base.get_spell_by_uuid(uuid)
        return self.get_spell(found.slug) if found is not None else None

    def get_species(self, slug: str) -> Any:
        return self._get("species", slug)

    def get_class(self, slug: str) -> Any:
        return self._get("classes", slug)

    def get_subclass(self, slug: str) -> Any:
        return self._get("subclasses", slug)

    def get_background(self, slug: str) -> Any:
        return self._get("backgrounds", slug)

    def get_feat(self, slug: str) -> Any:
        return self._get("feats", slug)

    def get_feature(self, slug: str) -> Any:
        return self._get("features", slug)

    def get_condition(self, slug: str) -> Any:
        return self._get("conditions", slug)

    def list_conditions(self) -> list[str]:
        return self._base.list_conditions()

    def get_trait(self, slug: str) -> Any:
        return self._base.get_trait(slug)

    def list_slugs(self, category: Category) -> list[str]:
        return self._base.list_slugs(category)

    def __contains__(self, key: tuple[Category, str]) -> bool:
        return key in self._base


__all__ = [
    "CAMPOS_FIJOS",
    "GETTERS",
    "PARSERS",
    "EdicionInvalidaError",
    "EditedAssetLoader",
    "Parches",
    "aplicar_parche",
    "como_dict",
    "diferencias",
    "editar",
    "parse_item",
]
