"""Lista de los objetos del modo 2014 y qué bonificador aplica el motor solo al
equiparlos. Escribe ``docs/objetos-2014.md``.

Ejecutar desde la raíz del repo: ``python packages/dnd5e-engine/scripts/objetos_2014.py``.
"""

from __future__ import annotations

from pathlib import Path

from dnd5e_srd_data.loader import BundledAssetLoader
from dnd5e_srd_data.schema.item import Armor, MagicItem, Weapon

L14 = BundledAssetLoader(edition="2014")
OUT = Path(__file__).resolve().parents[3] / "docs" / "objetos-2014.md"

_RAREZA = {
    "common": "común",
    "uncommon": "poco común",
    "rare": "rara",
    "veryRare": "muy rara",
    "very_rare": "muy rara",
    "legendary": "legendaria",
    "artifact": "artefacto",
}
_CAR = {"str": "FUE", "dex": "DES", "con": "CON", "int": "INT", "wis": "SAB", "cha": "CAR"}
_CLAVES = {
    "system.attributes.ac.bonus": "CA",
    "system.bonuses.abilities.save": "salvaciones",
    "system.bonuses.abilities.check": "pruebas",
    "system.bonuses.msak.attack": "ataque de conjuro",
    "system.bonuses.rsak.attack": "ataque de conjuro",
    "system.bonuses.spell.dc": "CD de conjuros",
    "system.traits.dr.value": "resistencia",
    "system.traits.di.value": "inmunidad",
    "system.traits.ci.value": "inmunidad al estado",
    "system.attributes.senses.darkvision": "visión en la oscuridad",
}


def _efectos(item) -> str:
    partes: list[str] = []
    bonus = getattr(item, "magical_bonus", 0) or 0
    if isinstance(item, Weapon) and bonus:
        partes.append(f"+{bonus} ataque y daño")
    if isinstance(item, Armor) and bonus:
        partes.append(f"+{bonus} CA")
    for passive in item.passive_effects:
        if not passive.transfer or passive.disabled:
            continue
        for ch in passive.changes:
            if ch.key.startswith("system.abilities.") and ch.key.endswith(".value"):
                car = _CAR[ch.key.split(".")[2]]
                partes.append(
                    f"{car} +{str(ch.value).lstrip('+')}" if ch.mode == 2 else f"{car} {ch.value}"
                )
            elif ch.key in _CLAVES:
                partes.append(f"{_CLAVES[ch.key]} {ch.value}")
            elif ch.key.startswith("system.attributes.movement."):
                partes.append(f"velocidad {ch.key.rsplit('.', 1)[1]}")
    texto = ", ".join(dict.fromkeys(partes))
    return texto or "—"


def _libro(item) -> str:
    url = item.provenance.source_url or ""
    return url.removeprefix("libro:") if url.startswith("libro:") else "SRD 5.1"


def _fila(item) -> str:
    rareza = _RAREZA.get(str(getattr(item, "rarity", "") or ""), "")
    sinton = "sí" if item.requires_attunement else ""
    return (
        f"| `{item.slug}` | {item.name} | {_libro(item)} | {rareza} | {sinton} | {_efectos(item)} |"
    )


def main() -> None:
    items = [L14.get_item(s) for s in L14.list_slugs("items")]
    items = [i for i in items if i is not None]
    grupos = {
        "Armas": [i for i in items if isinstance(i, Weapon)],
        "Armaduras y escudos": [i for i in items if isinstance(i, Armor)],
        "Objetos mágicos": [i for i in items if isinstance(i, MagicItem)],
        "Equipo, herramientas y otros": [
            i for i in items if not isinstance(i, Weapon | Armor | MagicItem)
        ],
    }
    lineas = [
        "# Objetos del modo 2014",
        "",
        "Generado por `packages/dnd5e-engine/scripts/objetos_2014.py`. Son los objetos",
        "del SRD 5.1 más los de la Guía del DM, Xanathar, Tasha, Eberron, Fizban,",
        "Theros y Strixhaven que no están en el SRD (columna Libro; descripciones",
        "resumidas, no el texto del libro).",
        "",
        "Para equipar uno, poné su identificador (columna de la izquierda) en",
        "`equipment`; si pide sintonía, también en `attuned_items`. Lo que figura en",
        "**Se aplica solo** se suma a la hoja o al combate sin hacer nada más.",
        "",
        f"Total: {len(items)} objetos.",
    ]
    for titulo, grupo in grupos.items():
        lineas += [
            "",
            f"## {titulo} ({len(grupo)})",
            "",
            "| Identificador | Nombre | Libro | Rareza | Sintonía | Se aplica solo |",
            "|---|---|---|---|---|---|",
            *(_fila(i) for i in sorted(grupo, key=lambda i: i.slug)),
        ]
    OUT.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"{OUT}: {len(items)} objetos")


if __name__ == "__main__":
    main()
