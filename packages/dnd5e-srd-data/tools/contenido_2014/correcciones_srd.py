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
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CANONICAL_2014 = ROOT / "src" / "dnd5e_srd_data" / "canonical_2014"

#: Quita la clave del documento.
QUITAR = object()

_EFECTOS_LIBRES = {"description": "", "disabled": False, "duration": None, "statuses": []}


def _efecto(ident: str, nombre: str, *cambios: tuple[str, int, str]) -> dict[str, Any]:
    """Efecto pasivo mientras se lleva puesto (y sintonizado, si lo pide)."""
    return {
        "passive_effects": [
            {
                **_EFECTOS_LIBRES,
                "id": ident,
                "name": nombre,
                "transfer": True,
                "changes": [
                    {"key": clave, "mode": modo, "priority": None, "value": valor}
                    for clave, modo, valor in cambios
                ],
            }
        ]
    }


def _texto(de: str, a: str) -> Callable[[str], str]:
    return lambda actual: actual.replace(de, a)


def _extra_con_20(viejo: str, nuevo: str) -> dict[str, Any]:
    """Guía del DM: el daño extra con un 20 es una cantidad fija, no dados."""
    return {
        "description": _texto(f"an extra {viejo} ", f"an extra {nuevo} "),
        "activities": {"attack": {"damage": {"critical": {"bonus": nuevo}}}},
    }


def _bases(patron: str) -> list[str]:
    return sorted(p.stem for p in (CANONICAL_2014 / "items").glob(f"{patron}.json"))


_RD, _ID, _IC = "system.traits.dr.value", "system.traits.di.value", "system.traits.ci.value"
_SALVACIONES = "system.bonuses.abilities.save"

#: Un canalizador es equipo de aventurero; Foundry lo guarda como armadura.
_CANALIZADOR = {
    "item_kind": "item",
    **dict.fromkeys(
        (
            "armor_category",
            "base_ac",
            "dex_bonus_max",
            "stealth_disadvantage",
            "strength_min",
            "magical_bonus",
            "magical",
        ),
        QUITAR,
    ),
}

#: Bastones mágicos: también son un bastón (1d6 contundente, versátil 1d8).
_BASTON = {
    "damage_parts": [{"damage_type": "bludgeoning", "dice": "1d6"}],
    "versatile_damage": {"damage_type": "bludgeoning", "dice": "1d8"},
    "properties": ["versatile"],
    "activities": {"attack": {"range": {"units": "ft", "value": "5"}}},
}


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


def _conjuros_de_circulo(actual: str) -> str:
    """Manual del Jugador: el Ártico da Comunión con la naturaleza (no Comunión)
    y falta el octavo terreno, la Infraoscuridad."""
    texto = actual.replace("Commune, Cone of Cold", "Commune with Nature, Cone of Cold")
    texto = texto.replace("mountain, or swamp", "mountain, swamp, or Underdark")
    if "\n\nUnderdark\n\n" in texto:
        return texto
    filas = (
        ("3rd", "Spider Climb, Web"),
        ("5th", "Gaseous Form, Stinking Cloud"),
        ("7th", "Greater Invisibility, Stone Shape"),
        ("9th", "Cloudkill, Insect Plague"),
    )
    tabla = "\n\n".join(f"{nivel}\n\n{conjuros}" for nivel, conjuros in filas)
    return f"{texto}\n\nUnderdark\n\nDruid Level\n\nCircle Spells\n\n{tabla}"


#: (carpeta, slug) -> cambios. Un dict anidado cambia solo esas claves. En una
#: lista, una clave entera es la posición, un texto es el ``slug`` (o el
#: ``kind``, en las actividades) del elemento y ``"+"`` agrega los elementos
#: cuyo ``slug`` todavía no está.
CORRECCIONES: dict[tuple[str, str], dict[str, Any]] = {
    # Manual del Jugador 2014. Las actividades de Imposición de manos y de
    # Inspiración de bardo se copian de 2024: aquí van las diferencias.
    ("features", "lay-on-hands"): {
        "activities": {i: {"activation": {"type": "action"}} for i in (0, 1)}
    },
    ("features", "bardic-inspiration"): {
        "activities": {0: {"duration": {"units": "minute", "value": "10"}}},
        "passive_effects": {
            0: {
                "duration": {"seconds": 600},
                "description": (
                    "<p>Tienes un dado de Inspiración de bardo. Una sola vez, en los próximos "
                    "10 minutos, puedes tirarlo y sumarlo a una prueba de característica, una "
                    "tirada de ataque o una salvación.</p>"
                ),
            }
        },
    },
    ("features", "circle-spells"): {"description": _conjuros_de_circulo},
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
    ("items", "staff-of-healing"): {"rarity": "rare", **_BASTON},
    **{
        ("items", f"staff-of-{s}"): _BASTON
        for s in ("fire", "frost", "swarming-insects", "the-python")
    },
    ("items", "arrow-catching-shield"): {"requires_attunement": True},
    **{("items", s): _extra_con_20("2d6", "7") for s in _bases("vicious-*")},
    **{("items", s): _extra_con_20("3d6", "10") for s in _bases("*-of-life-stealing")},
    **{("items", s): _extra_con_20("4d6", "14") for s in _bases("*sword-of-sharpness")},
    ("items", "scimitar-of-sharpness"): _extra_con_20("4d6", "14"),
    ("items", "vicious-mace"): {
        **_extra_con_20("2d6", "7"),
        "damage_parts": [{"damage_type": "bludgeoning", "dice": "1d6"}],
    },
    ("items", "vicious-blowgun"): {
        **_extra_con_20("2d6", "7"),
        "damage_parts": [{"damage_type": "piercing", "dice": "1"}],
    },
    ("items", "dancing-rapier"): {"damage_parts": {0: {"damage_type": "piercing"}}},
    ("items", "dwarven-thrower"): {"properties": ["thrown", "versatile"]},
    # Exige llevar un cinturón de fuerza de gigante (FUE 21 o más) y los
    # guanteletes de ogro. Con solo la sintonía no da nada, y la hoja no puede
    # comprobar los otros dos objetos: el +4 queda descrito, sin aplicarse solo.
    ("items", "hammer-of-thunderbolts"): {
        "passive_effects": {0: {"disabled": True}},
        "attunement_constraint": (
            "llevando puestos un cinturón de fuerza de gigante y los guanteletes de poder de ogro"
        ),
    },
    # Efectos que el texto promete y el corpus no traía en datos.
    ("items", "headband-of-intellect"): _efecto(
        "nat20diademaintl", "Headband of Intellect", ("system.abilities.int.value", 4, "19")
    ),
    **{
        ("items", s): _efecto("nat20marcaescarc", "Frost Brand", (_RD, 2, "fire"))
        for s in _bases("frost-brand-*")
    },
    ("items", "brooch-of-shielding"): _efecto(
        "nat20brochescudo", "Brooch of Shielding", (_RD, 2, "force")
    ),
    ("items", "periapt-of-proof-against-poison"): _efecto(
        "nat20periaptoven",
        "Periapt of Proof against Poison",
        (_ID, 2, "poison"),
        (_IC, 2, "poisoned"),
    ),
    **{
        ("items", s): _efecto("nat20espadasuert", "Luck Blade", (_SALVACIONES, 2, "+1"))
        for s in _bases("luck-blade-*")
    },
    ("items", "robe-of-stars"): _efecto(
        "nat20tunicaestre", "Robe of Stars", (_SALVACIONES, 2, "+1")
    ),
    ("items", "ring-of-fire-elemental-command"): _efecto(
        "nat20anillofuego", "Ring of Fire Elemental Command", (_RD, 2, "fire")
    ),
    # Manual del Jugador 2014
    **{
        ("items", s): _CANALIZADOR
        for s in ("crystal", "orb", "rod", "sprig-of-mistletoe", "totem", "wand", "yew-wand")
    },
    ("items", "hooded-lantern"): {"cost_gp": 5.0},
    ("items", "lamp"): {"weight": 1.0},
    ("items", "crossbow-bolt"): {"cost_gp": 0.05},
    ("items", "potion-of-healing"): {"weight": 0.5},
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
    # Duraciones que el corpus dejó sin número.
    ("spells", "magic-circle"): {"duration": {"value": 1}},
    ("spells", "animal-messenger"): {"duration": {"value": 24}},
    # Castigo marcador del SRD (con el nombre de 2024): acción adicional que
    # prepara el próximo golpe. El daño lo suma el motor al golpear, igual que
    # con ``branding-smite``; la actividad no puede dañar al lanzador.
    ("spells", "shining-smite"): {
        "activities": {0: {"activation": {"type": "bonus"}, "damage": {"parts": []}}}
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
            changed |= _merge(
                next(x for x in lista if clave in (x.get("slug"), x.get("kind"))), valor
            )
        else:
            changed |= _merge(lista[clave], valor)
    return changed


def _merge(target: dict[str, Any], changes: dict[str, Any]) -> bool:
    changed = False
    for key, value in changes.items():
        if value is QUITAR:
            changed |= key in target
            target.pop(key, None)
            continue
        if callable(value):
            value = value(target[key])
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
