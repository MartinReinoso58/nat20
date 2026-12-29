"""Compara el corpus 2014 de Nat20 con 5e-database (5e-bits, MIT).

5e-database (https://github.com/5e-bits/5e-database) guarda el SRD 5.1 en
JSON. Este script no copia nada de ahí: lee los dos lados y escribe un informe
con las diferencias de mecánicas (VD, PG, CA, características, nivel y escuela
de conjuros, daño y costo de armas, etc.), para revisar a mano cuál está bien.

Uso, desde ``packages/dnd5e-srd-data``:

    git clone --depth 1 https://github.com/5e-bits/5e-database.git /tmp/5e-database
    python -m tools.comparar_5e_database /tmp/5e-database > informe.md

Solo compara entradas del SRD (``provenance.source == "foundry"``); el
contenido propio de los libros no está en 5e-database.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable
from fractions import Fraction
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CANONICAL_2014 = ROOT / "src" / "dnd5e_srd_data" / "canonical_2014"

_SCHOOLS = {
    "abjuration": "abj",
    "conjuration": "con",
    "divination": "div",
    "enchantment": "enc",
    "evocation": "evo",
    "illusion": "ill",
    "necromancy": "nec",
    "transmutation": "trs",
}
_ABILITIES = {
    "strength": "str",
    "dexterity": "dex",
    "constitution": "con",
    "intelligence": "int",
    "wisdom": "wis",
    "charisma": "cha",
}


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _load_nat20(category: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for path in sorted((CANONICAL_2014 / category).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        out[data.get("slug", path.stem)] = data
    return out


def _match(
    theirs: dict[str, Any], ours: dict[str, dict[str, Any]], by_name: dict[str, str]
) -> dict[str, Any] | None:
    hit = ours.get(theirs["index"])
    if hit is None:
        key = _norm(theirs["name"])
        # "Crossbow, hand" -> "hand-crossbow"
        if "," in theirs["name"]:
            head, _, tail = theirs["name"].partition(",")
            key2 = _norm(f"{tail} {head}")
            slug = by_name.get(key) or by_name.get(key2)
        else:
            slug = by_name.get(key)
        if slug is None:
            # "Deep Gnome (Svirfneblin)" -> "deep-gnome".
            base = theirs["name"].split("(")[0]
            slug = by_name.get(_norm(base))
        hit = ours.get(slug) if slug else None
    return hit


def _variants(theirs: dict[str, Any], ours: dict[str, dict[str, Any]]) -> list[str]:
    """Objetos con variantes (Flame Tongue, Weapon +1...) están en Nat20 como
    una entrada por variante: busca slugs que empiecen igual."""
    key = _norm(re.sub(r",?\s*\+1, \+2, or \+3", "", theirs["name"]))
    if key.endswith("-armor") or key.endswith("-weapon") or key.endswith("-ammunition"):
        key = key.rsplit("-", 1)[0]
    first, last = key.split("-")[0], key.split("-")[-1]
    return [
        slug
        for slug in ours
        if slug.startswith(key)
        or slug.endswith(key)
        or (slug.startswith(first + "-") and slug.endswith(last))
    ]


def _feet(text: str | None) -> int | None:
    if not text:
        return None
    m = re.match(r"(\d+)\s*(feet|foot|ft)", text)
    if m:
        return int(m.group(1))
    m = re.match(r"(\d+)\s*mile", text)
    return int(m.group(1)) * 5280 if m else None


def _diff(rows: list[str], slug: str, field: str, ours: object, theirs: object) -> None:
    if ours != theirs:
        rows.append(f"| `{slug}` | {field} | {ours!r} | {theirs!r} |")


def _compare_spells(db: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    ours = _load_nat20("spells")
    by_name = {_norm(v["name"]): k for k, v in ours.items()}
    rows: list[str] = []
    missing: list[str] = []
    for spell in db:
        mine = _match(spell, ours, by_name)
        if mine is None:
            missing.append(spell["name"])
            continue
        slug = mine["slug"]
        _diff(rows, slug, "nivel", mine.get("level"), spell["level"])
        _diff(rows, slug, "escuela", mine.get("school"), _SCHOOLS[spell["school"]["index"]])
        _diff(rows, slug, "concentración", bool(mine.get("concentration")), spell["concentration"])
        _diff(rows, slug, "ritual", bool(mine.get("ritual")), spell["ritual"])
        _diff(
            rows,
            slug,
            "componentes",
            sorted(mine.get("components") or []),
            sorted(spell["components"]),
        )
        rng = mine.get("range") or {}
        if rng.get("units") == "ft" and _feet(spell["range"]) is not None:
            _diff(rows, slug, "alcance (pies)", rng.get("value"), _feet(spell["range"]))
    return rows, missing


def _ac(monster: dict[str, Any]) -> int | None:
    acs = monster.get("armor_class") or []
    return acs[0]["value"] if acs else None


def _names(items: Iterable[Any]) -> list[str]:
    out = []
    for item in items:
        name = item["index"] if isinstance(item, dict) else str(item)
        out.append(name.lower())
    return sorted(out)


def _compare_monsters(db: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    ours = _load_nat20("monsters")
    by_name = {_norm(v["name"]): k for k, v in ours.items()}
    rows: list[str] = []
    missing: list[str] = []
    for mon in db:
        if mon["name"].endswith(" Form"):
            # Formas de licántropos y vampiros: en Nat20 son una sola entrada.
            continue
        mine = _match(mon, ours, by_name)
        if mine is None:
            missing.append(mon["name"])
            continue
        slug = mine["slug"]
        _diff(
            rows,
            slug,
            "VD",
            Fraction(mine["cr"]).limit_denominator(8),
            Fraction(mon["challenge_rating"]).limit_denominator(8),
        )
        _diff(rows, slug, "PG", mine.get("hp"), mon["hit_points"])
        _diff(
            rows,
            slug,
            "dados de golpe",
            re.split(r"[+-]", mine.get("hp_dice") or "")[0].strip(),
            mon["hit_dice"],
        )
        _diff(rows, slug, "CA", mine.get("ac"), _ac(mon))
        for long, short in _ABILITIES.items():
            _diff(
                rows, slug, short.upper(), (mine.get("ability_scores") or {}).get(short), mon[long]
            )
        _diff(rows, slug, "tamaño", mine.get("creature_size"), mon["size"].lower())
        their_type = mon["type"].lower()
        if their_type.startswith("swarm"):
            their_type = their_type.split()[-1].rstrip("s")
        _diff(
            rows, slug, "tipo", (mine.get("creature_type") or "").lower(), their_type.split(" ")[0]
        )
        _diff(
            rows,
            slug,
            "bono de competencia",
            mine.get("proficiency_bonus"),
            mon["proficiency_bonus"],
        )
        movement = mine.get("movement") or {}
        for kind in ("walk", "fly", "swim", "climb", "burrow"):
            _diff(
                rows,
                slug,
                f"velocidad ({kind})",
                movement.get(kind) or 0,
                _feet(mon["speed"].get(kind)) or 0,
            )
        _diff(rows, slug, "flotar", bool(movement.get("hover")), bool(mon["speed"].get("hover")))
        _diff(
            rows,
            slug,
            "inmunidad a estados",
            # 5e-database repite "blinded" donde va "deafened": no se compara ensordecido.
            sorted(
                {
                    n
                    for n in _names(mine.get("condition_immunities") or [])
                    if n not in ("deafened", "grappled")
                }
            ),
            sorted(
                {
                    n
                    for n in _names(mon.get("condition_immunities") or [])
                    if n not in ("deafened", "grappled")
                }
            ),
        )
    return rows, missing


def _cost_gp(cost: dict[str, Any] | None) -> float | None:
    if not cost:
        return None
    factor = {"cp": 0.01, "sp": 0.1, "ep": 0.5, "gp": 1, "pp": 10}[cost["unit"]]
    return round(cost["quantity"] * factor, 2)


def _compare_equipment(db: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    ours = _load_nat20("items")
    by_name = {_norm(v["name"]): k for k, v in ours.items()}
    rows: list[str] = []
    missing: list[str] = []
    for eq in db:
        category = eq["equipment_category"]["index"]
        if category not in ("weapon", "armor"):
            continue
        mine = _match(eq, ours, by_name)
        if mine is None:
            missing.append(eq["name"])
            continue
        slug = mine["slug"]
        if mine.get("cost_gp") is not None:
            _diff(
                rows, slug, "costo (po)", round(float(mine["cost_gp"]), 2), _cost_gp(eq.get("cost"))
            )
        if eq.get("weight") is not None and mine.get("weight") is not None:
            _diff(rows, slug, "peso", float(mine["weight"]), float(eq["weight"]))
        if category == "weapon":
            dmg = eq.get("damage")
            parts = mine.get("damage_parts") or []
            if dmg and parts:
                _diff(rows, slug, "daño", parts[0].get("dice"), dmg["damage_dice"])
                _diff(
                    rows,
                    slug,
                    "tipo de daño",
                    parts[0].get("damage_type"),
                    dmg["damage_type"]["index"],
                )
            two = eq.get("two_handed_damage")
            if two:
                vers = (mine.get("versatile_damage") or {}).get("dice")
                _diff(rows, slug, "versátil", vers, two["damage_dice"])
            props = sorted(p["index"] for p in eq.get("properties", []) if p["index"] != "monk")
            mine_props = sorted(
                p.replace("_", "-")
                for p in (mine.get("properties") or [])
                if p.replace("_", "-") in _WEAPON_PROPS
            )
            _diff(rows, slug, "propiedades", mine_props, props)
        else:
            ac = eq.get("armor_class") or {}
            if mine.get("item_kind") == "armor":
                _diff(rows, slug, "CA base", mine.get("base_ac"), ac.get("base"))
                _diff(
                    rows,
                    slug,
                    "fuerza mínima",
                    mine.get("strength_min") or 0,
                    eq.get("str_minimum") or 0,
                )
                _diff(
                    rows,
                    slug,
                    "desventaja en sigilo",
                    bool(mine.get("stealth_disadvantage")),
                    bool(eq.get("stealth_disadvantage")),
                )
    return rows, missing


_WEAPON_PROPS = {
    "ammunition",
    "finesse",
    "heavy",
    "light",
    "loading",
    "reach",
    "special",
    "thrown",
    "two-handed",
    "versatile",
}


def _compare_magic_items(db: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    ours = _load_nat20("items")
    by_name = {_norm(v["name"]): k for k, v in ours.items()}
    rows: list[str] = []
    missing: list[str] = []
    for item in db:
        if item.get("variant") is True:
            continue
        mine = _match(item, ours, by_name)
        if mine is None:
            if not _variants(item, ours):
                missing.append(item["name"])
            continue
        rarity = (item.get("rarity") or {}).get("name", "").lower().replace(" ", "")
        if rarity and rarity != "varies":
            _diff(
                rows,
                mine["slug"],
                "rareza",
                (mine.get("rarity") or "").replace("_", "").replace(" ", ""),
                rarity,
            )
    return rows, missing


def _section(title: str, rows: list[str], missing: list[str]) -> list[str]:
    out = [f"## {title}", ""]
    out.append(f"- Diferencias: {len(rows)}")
    out.append(f"- En 5e-database pero no en Nat20: {len(missing)}")
    out.append("")
    if rows:
        out += ["| Entrada | Campo | Nat20 | 5e-database |", "|---|---|---|---|", *rows, ""]
    if missing:
        out += ["Faltan en Nat20: " + ", ".join(sorted(missing)), ""]
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    base = Path(argv[1]) / "src" / "2014" / "en"

    def load(name: str) -> list[dict[str, Any]]:
        return json.loads((base / f"5e-SRD-{name}.json").read_text(encoding="utf-8"))

    lines = ["# Comparación del corpus 2014 con 5e-database", ""]
    lines += _section("Conjuros", *_compare_spells(load("Spells")))
    lines += _section("Monstruos", *_compare_monsters(load("Monsters")))
    lines += _section("Armas y armaduras", *_compare_equipment(load("Equipment")))
    lines += _section("Objetos mágicos", *_compare_magic_items(load("Magic-Items")))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
