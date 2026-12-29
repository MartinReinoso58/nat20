"""Correcciones al corpus 2014 que viene de Foundry (SRD 5.1).

Salen de comparar Nat20 con 5e-database (``tools.comparar_5e_database``) y
revisar cada diferencia contra el Manual de Monstruos, la Guía del Dungeon
Master y el Manual del Jugador. Solo se corrige cuando el libro le da la razón a
5e-database; cuando el libro coincide con Nat20 queda como está (por ejemplo
la escuela de Revivir o la rareza del Bastón de la pitón).

``python -m tools.regen_2014`` las vuelve a aplicar después de regenerar. Se
pueden aplicar solas con ``python -m tools.contenido_2014.correcciones_srd``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CANONICAL_2014 = ROOT / "src" / "dnd5e_srd_data" / "canonical_2014"


def _ataque(bono: str = "", *, car: str | None = None, dano: str | None = None) -> dict[str, Any]:
    """Cambios al primer ataque de una acción: característica (``car``),
    diferencia a impactar respecto de característica + competencia (``bono``)
    y bonificador del primer dado de daño (``dano``)."""
    ataque: dict[str, Any] = {}
    if car is not None:
        ataque["ability"] = car
    if bono:
        ataque["bonus"] = bono
    cambios: dict[str, Any] = {"attack": ataque}
    if dano is not None:
        cambios["damage"] = {"parts": {0: {"bonus": dano}}}
    return {"activities": {0: cambios}}


def _rasgo(slug: str, nombre: str, texto: str) -> dict[str, Any]:
    """Rasgo de perfil que el motor no resuelve: se muestra, con texto propio."""
    return {
        "activities": [],
        "description": texto,
        "kind": "special",
        "legendary_cost": None,
        "mechanic": None,
        "name": nombre,
        "recharge": None,
        "slug": slug,
        "uses_per_day": None,
    }


def _forma_animal(texto: str) -> dict[str, Any]:
    """Licántropos: el perfil es el de la forma humanoide, a 30 pies."""
    return {
        "movement": {"walk": 30, "climb": 0},
        "special_abilities": {
            "+": [_rasgo("velocidad-segun-la-forma", "Velocidad según la forma", texto)]
        },
    }


#: (carpeta, slug) -> cambios. Un dict anidado cambia solo esas claves. En una
#: lista, una clave entera es la posición, un texto es el ``slug`` del elemento
#: y ``"+"`` agrega los elementos cuyo ``slug`` todavía no está.
CORRECCIONES: dict[tuple[str, str], dict[str, Any]] = {
    # Manual de Monstruos 2014
    ("monsters", "will-o-wisp"): {"movement": {"walk": 0, "fly": 50, "hover": True}},
    ("monsters", "priest"): {"movement": {"walk": 25}, "skills": {"religion": 4}},
    ("monsters", "ancient-white-dragon"): {"movement": {"burrow": 40}},
    ("monsters", "young-blue-dragon"): {"movement": {"burrow": 20}},
    ("monsters", "balor"): {"condition_immunities": ["poisoned"]},
    ("monsters", "lizardfolk"): {"ac": 15},
    ("monsters", "azer"): {"ac": 17},
    ("monsters", "duergar"): {"hp_dice": "4d8 + 8"},
    ("monsters", "silver-dragon-wyrmling"): {"senses": {"darkvision": 60}},
    ("monsters", "steam-mephit"): {"senses": {"darkvision": 60}},
    ("monsters", "adult-blue-dragon"): {"saving_throws": {"wis": 7}},
    ("monsters", "adult-red-dragon"): {
        "actions": {"frightful-presence": {"activities": {0: {"save": {"dc": {"formula": "19"}}}}}}
    },
    ("monsters", "lich"): {"skills": {"arcana": 18}},
    ("monsters", "night-hag"): {
        "skills": {"deception": 7, "insight": 6, "perception": 6, "stealth": 6},
        "senses": {"passive_perception": 16},
    },
    ("monsters", "spirit-naga"): {
        "actions": {"bite": {"activities": {1: {"damage": {"parts": {0: {"denomination": 8}}}}}}}
    },
    ("monsters", "rakshasa"): {
        "special_abilities": {
            "+": [
                _rasgo(
                    "vulnerabilidad-perforante",
                    "Vulnerabilidad al daño perforante",
                    "Recibe el doble de daño perforante cuando el arma es mágica y quien la "
                    "empuña es una criatura de alineamiento bueno.",
                )
            ]
        }
    },
    # La piel pétrea que lleva activa le da la resistencia física (solo contra
    # ataques no mágicos); la de los conjuros no depende del tipo de daño.
    ("monsters", "archmage"): {
        "damage_resistances": ["bludgeoning", "piercing", "slashing"],
        "special_abilities": {
            "+": [
                _rasgo(
                    "resistencia-a-conjuros",
                    "Resistencia al daño de conjuros",
                    "Recibe la mitad del daño de cualquier conjuro. Mientras mantiene activa su "
                    "piel pétrea, también recibe la mitad del daño contundente, cortante y "
                    "perforante de los ataques no mágicos.",
                )
            ]
        },
    },
    ("monsters", "werewolf"): _forma_animal(
        "Camina 30 pies en forma humanoide y en forma híbrida, y 40 pies en forma de lobo."
    ),
    ("monsters", "weretiger"): _forma_animal(
        "Camina 30 pies en forma humanoide y en forma híbrida, y 40 pies en forma de tigre."
    ),
    ("monsters", "wereboar"): _forma_animal(
        "Camina 30 pies en forma humanoide y en forma híbrida, y 40 pies en forma de jabalí."
    ),
    ("monsters", "werebear"): _forma_animal(
        "Camina 30 pies en forma humanoide. En forma de oso o híbrida camina 40 pies y trepa 30."
    ),
    # Ataques sutiles que el corpus traía sin característica (el motor usaba
    # Fuerza): van con Destreza. ``_ataque`` con un número lleva el ataque al
    # valor impreso cuando no sale de característica más competencia.
    ("monsters", "skeleton"): {"actions": {"shortsword": _ataque(car="dex")}},
    ("monsters", "scout"): {"actions": {"shortsword": _ataque(car="dex")}},
    ("monsters", "spider"): {"actions": {"bite": _ataque(car="dex")}},
    ("monsters", "raven"): {"actions": {"beak": _ataque(car="dex")}},
    ("monsters", "hawk"): {"actions": {"talons": _ataque(car="dex")}},
    ("monsters", "flying-snake"): {"actions": {"bite": _ataque(car="dex")}},
    ("monsters", "vulture"): {"actions": {"beak": _ataque(car="dex")}},
    ("monsters", "ghoul"): {
        "actions": {"bite": _ataque("-2", car="dex"), "claws": _ataque(car="dex")}
    },
    ("monsters", "cockatrice"): {"actions": {"bite": _ataque(car="dex")}},
    ("monsters", "couatl"): {
        "actions": {"bite": _ataque("1", car="dex"), "constrict": _ataque("1", car="str")}
    },
    ("monsters", "succubus-incubus"): {
        "actions": {
            "claw-fiend-form-only": _ataque(car="dex"),
            "draining-kiss": {"activities": {0: {"damage": {"parts": {0: {"bonus": "5"}}}}}},
        }
    },
    ("monsters", "noble"): {"actions": {"rapier": _ataque(car="dex")}},
    ("monsters", "mage"): {"actions": {"dagger": _ataque(car="dex")}},
    ("monsters", "assassin"): {
        "actions": {"shortsword": _ataque(car="dex"), "light-crossbow": _ataque(car="dex")}
    },
    ("monsters", "satyr"): {"actions": {"shortsword": _ataque(car="dex")}},
    ("monsters", "mule"): {"actions": {"hooves": _ataque("-2")}},
    ("monsters", "quasit"): {"actions": {"claw-bite-in-beast-form": _ataque("-1")}},
    ("monsters", "purple-worm"): {
        "actions": {"bite": _ataque("-5"), "tail-stinger": _ataque("-5")}
    },
    ("monsters", "lemure"): {"actions": {"fist": _ataque("1")}},
    ("monsters", "iron-golem"): {"actions": {"slam": _ataque("1"), "sword": _ataque("1")}},
    ("monsters", "clay-golem"): {"actions": {"slam": _ataque("-1")}},
    ("monsters", "chain-devil"): {"actions": {"chain": _ataque("1")}},
    ("monsters", "brown-bear"): {"actions": {"bite": _ataque("-1"), "claws": _ataque("-1")}},
    ("monsters", "black-bear"): {"actions": {"bite": _ataque("-1"), "claws": _ataque("-1")}},
    ("monsters", "half-red-dragon-veteran"): {
        "actions": {
            "longsword": _ataque("-1"),
            "shortsword": _ataque("-1"),
            "heavy-crossbow": _ataque("-1"),
        },
        "skills": {"athletics": 5, "perception": 2},
        "senses": {"passive_perception": 12},
    },
    ("monsters", "bearded-devil"): {"actions": {"beard": _ataque(dano="@mod - 1")}},
    # Características y CD que el corpus dejaba a cargo de una aptitud mágica
    # que el perfil no tiene.
    ("monsters", "druid"): {
        "actions": {"quarterstaff": {"activities": {1: {"attack": {"ability": "wis"}}}}}
    },
    ("monsters", "specter"): {
        "movement": {"walk": 0, "fly": 50, "hover": True},
        "actions": {"life-drain": {"activities": {1: {"save": {"dc": {"calculation": ""}}}}}},
    },
    ("monsters", "sprite"): {
        "actions": {"shortbow": {"activities": {1: {"save": {"dc": {"calculation": ""}}}}}}
    },
    # Guía del Dungeon Master 2014
    ("items", "mirror-of-life-trapping"): {"rarity": "very_rare"},
    ("items", "periapt-of-wound-closure"): {"rarity": "uncommon"},
    ("items", "rod-of-absorption"): {"rarity": "very_rare"},
    ("items", "staff-of-healing"): {"rarity": "rare"},
    # Manual del Jugador 2014: Proyectil mágico crea tres dardos (uno más por
    # cada nivel de espacio por encima del 1) y Rayo abrasador tres rayos (uno
    # más por cada nivel por encima del 2). El corpus traía un solo dardo y
    # los rayos fijos en tres. ``{0: ...}`` cambia la primera actividad.
    ("spells", "magic-missile"): {
        "activities": {0: {"target": {"affects": {"count": "2 + @item.level"}}}}
    },
    ("spells", "scorching-ray"): {
        "activities": {0: {"target": {"affects": {"count": "1 + @item.level"}}}}
    },
}


def _merge_lista(lista: list[Any], cambios: dict[Any, Any]) -> bool:
    changed = False
    for clave, valor in cambios.items():
        if clave == "+":
            presentes = {item["slug"] for item in lista}
            nuevos = [item for item in valor if item["slug"] not in presentes]
            lista.extend(nuevos)
            changed |= bool(nuevos)
        elif isinstance(clave, str):
            changed |= _merge(next(item for item in lista if item["slug"] == clave), valor)
        else:
            changed |= _merge(lista[clave], valor)
    return changed


def _merge(target: dict[str, Any], changes: dict[str, Any]) -> bool:
    changed = False
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            changed |= _merge(target[key], value)
        elif isinstance(value, dict) and isinstance(target.get(key), list):
            changed |= _merge_lista(target[key], value)
        elif target.get(key) != value:
            target[key] = value
            changed = True
    return changed


def aplicar(canonical: Path = CANONICAL_2014) -> list[str]:
    """Aplica las correcciones; devuelve los slugs que cambiaron."""
    cambiados: list[str] = []
    for (carpeta, slug), cambios in CORRECCIONES.items():
        path = canonical / carpeta / f"{slug}.json"
        if not path.is_file():
            raise FileNotFoundError(path)
        blob = json.loads(path.read_text(encoding="utf-8"))
        if _merge(blob, cambios):
            path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")
            cambiados.append(slug)
    return cambiados


if __name__ == "__main__":
    print("corregidos:", ", ".join(aplicar()) or "nada")
