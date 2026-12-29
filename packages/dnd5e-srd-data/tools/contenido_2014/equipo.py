"""Equipo no mágico 2014 que no está en el SRD 5.1: monturas, bardas, vehículos,
barcos y el juego de cartas del Manual del Jugador, y la cimitarra doble de
Eberron.

Resúmenes con palabras propias (uso personal, el repositorio es público).

Ejecutar desde ``packages/dnd5e-srd-data``::

    python -m tools.contenido_2014.equipo
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tools.contenido_2014.base import CANONICAL_2014, _provenance, _review
from tools.contenido_2014.objetos import ERLW

PHB = "Manual del Jugador (2014)"
ITEMS = CANONICAL_2014 / "items"


@dataclass
class Equipo:
    slug: str
    name: str
    precio: float
    peso: float
    descripcion: str
    libro: str = PHB
    #: Objeto del SRD del que copia las actividades (y todo, si es un arma).
    base: str | None = None
    cambios: dict[str, Any] = field(default_factory=dict)


def _montura(slug: str, name: str, precio: int, velocidad: int, carga: int) -> Equipo:
    return Equipo(
        slug,
        name,
        precio,
        0,
        f"Montura o animal de carga. Velocidad {velocidad} pies, lleva hasta {carga} lb.",
    )


MONTURAS = [
    _montura("donkey-or-mule", "Burro o mula (Donkey or Mule)", 8, 40, 420),
    _montura("camel", "Camello (Camel)", 50, 50, 480),
    _montura("elephant", "Elefante (Elephant)", 200, 40, 1320),
    _montura("draft-horse", "Caballo de tiro (Draft Horse)", 50, 40, 540),
    _montura("riding-horse", "Caballo de monta (Riding Horse)", 75, 60, 480),
    _montura("warhorse", "Caballo de guerra (Warhorse)", 400, 60, 540),
    _montura("mastiff", "Mastín (Mastiff)", 25, 40, 195),
    _montura("pony", "Poni (Pony)", 30, 40, 225),
]

VEHICULOS = [
    Equipo(slug, name, precio, peso, "Vehículo terrestre tirado por animales.")
    for slug, name, precio, peso in (
        ("cart", "Carreta (Cart)", 15, 200),
        ("wagon", "Carro (Wagon)", 35, 400),
        ("chariot", "Carro de guerra (Chariot)", 250, 100),
        ("carriage", "Carruaje (Carriage)", 100, 600),
        ("sled", "Trineo (Sled)", 20, 300),
    )
]

BARCOS = [
    Equipo(slug, name, precio, peso, f"Vehículo acuático. Avanza {millas} por hora.")
    for slug, name, precio, peso, millas in (
        ("keelboat", "Barcaza (Keelboat)", 3000, 0, "1 milla"),
        ("rowboat", "Bote de remos (Rowboat)", 50, 100, "1 milla y media"),
        ("longship", "Drakkar (Longship)", 10000, 0, "3 millas"),
        ("galley", "Galera (Galley)", 30000, 0, "4 millas"),
        ("warship", "Navío de guerra (Warship)", 25000, 0, "2 millas y media"),
        ("sailing-ship", "Velero (Sailing Ship)", 10000, 0, "2 millas"),
    )
]

#: Armadura del SRD -> nombre de su barda.
_ARMADURAS = {
    "padded-armor": "Barda acolchada (Padded Barding)",
    "leather-armor": "Barda de cuero (Leather Barding)",
    "studded-leather-armor": "Barda de cuero tachonado (Studded Leather Barding)",
    "hide-armor": "Barda de pieles (Hide Barding)",
    "chain-shirt": "Barda de camisa de malla (Chain Shirt Barding)",
    "scale-mail": "Barda de cota de escamas (Scale Mail Barding)",
    "breastplate": "Barda de coraza (Breastplate Barding)",
    "half-plate-armor": "Barda de media armadura (Half Plate Barding)",
    "ring-mail": "Barda de cota guarnecida (Ring Mail Barding)",
    "chain-mail": "Barda de cota de malla (Chain Mail Barding)",
    "splint-armor": "Barda de bandas (Splint Barding)",
    "plate-armor": "Barda de placas (Plate Barding)",
}


def _srd(slug: str) -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((ITEMS / f"{slug}.json").read_text(encoding="utf-8"))
    return doc


def _clase_de_armadura(doc: dict[str, Any]) -> str:
    base, tope = doc["base_ac"], doc["dex_bonus_max"]
    if doc["armor_category"] == "heavy":
        return f"CA {base}"
    return f"CA {base} + DES" + (f" (máximo {tope})" if tope is not None else "")


def _bardas() -> list[Equipo]:
    """Una barda cuesta cuatro veces lo que su armadura y pesa el doble. No es
    una armadura en los datos: la lleva la montura, no el personaje."""
    out = []
    for slug, name in _ARMADURAS.items():
        doc = _srd(slug)
        out.append(
            Equipo(
                f"barding-{slug}",
                name,
                doc["cost_gp"] * 4,
                doc["weight"] * 2,
                f"Armadura para una montura: {_clase_de_armadura(doc)}.",
            )
        )
    return out


OTROS = [
    Equipo(
        "stabling",
        "Estabulado por un día (Stabling)",
        0.5,
        0,
        "Establo y cuidados para un animal durante un día.",
    ),
    Equipo(
        "three-dragon-ante-set",
        "Apuesta de los tres dragones (Three-Dragon Ante Set)",
        1,
        0,
        "Juego de cartas. Herramienta de juego: con competencia sumas tu bonificador al jugar.",
        base="playing-cards-set",
    ),
    Equipo(
        "double-bladed-scimitar",
        "Cimitarra doble (Double-Bladed Scimitar)",
        100,
        6,
        "Arma marcial a dos manos, 2d4 cortante. Tras la acción de Atacar con ella, acción "
        "adicional: otro golpe cuerpo a cuerpo que hace 1d4.",
        libro=ERLW,
        base="greatsword",
        cambios={
            "damage_parts": [{"damage_type": "slashing", "dice": "2d4"}],
            "properties": ["special", "two_handed"],
        },
    ),
]


def _documento(e: Equipo) -> dict[str, Any]:
    doc = (
        _srd(e.base)
        if e.base
        else {"item_kind": "item", "activities": [], "uses": None, "passive_effects": []}
    )
    doc.update(
        {
            "slug": e.slug,
            "name": e.name,
            "description": e.descripcion,
            "rarity": "common",
            "cost_gp": e.precio,
            "weight": e.peso,
            "provenance": _provenance(e.libro),
            "review": _review(e.libro),
            **e.cambios,
        }
    )
    return doc


def main() -> None:
    from dnd5e_srd_data.schema.item import Item, Weapon

    escritos: list[Path] = []
    for e in [*MONTURAS, *VEHICULOS, *BARCOS, *_bardas(), *OTROS]:
        path = ITEMS / f"{e.slug}.json"
        if path.exists() and _srd(e.slug)["provenance"]["source"] != "homebrew":
            raise ValueError(f"{e.slug} pisaría un objeto del SRD")
        doc = _documento(e)
        modelo = (Weapon if doc["item_kind"] == "weapon" else Item).model_validate(doc)
        path.write_text(
            json.dumps(modelo.model_dump(mode="json"), indent=2, sort_keys=True), encoding="utf-8"
        )
        escritos.append(path)
    print(f"[equipo-2014] {len(escritos)} objetos escritos")


if __name__ == "__main__":
    main()
