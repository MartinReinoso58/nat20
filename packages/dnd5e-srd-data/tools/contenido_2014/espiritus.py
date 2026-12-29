"""Espíritus de las invocaciones del Caldero de Tasha (2014), cargados a mano.

Cada conjuro ``summon-*`` del Caldero sienta un espíritu cuyas cifras dependen
del nivel del espacio: CA base + nivel, PG base + un tanto por nivel sobre el
mínimo, ataques del Multiataque = mitad del nivel (redondeo hacia abajo), y su
ataque suma el nivel al daño y usa el bono de ataque de conjuros del
lanzador. Se toma UNA forma por conjuro (la indicada en ``forma``); las otras
formas quedan descritas. Solo mecánicas, con palabras propias: el texto del
libro no se copia al repositorio público.

Uso (desde packages/dnd5e-srd-data)::

    uv run python -m tools.contenido_2014.espiritus
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tools.contenido_2014.base import CANONICAL_2014, ROOT, _provenance, _review

TCE = "Caldero de Tasha para todo"
MONSTERS = CANONICAL_2014 / "monsters"
_PLANTILLA = json.loads(
    (ROOT / "src" / "dnd5e_srd_data" / "canonical" / "monsters" / "draconic-spirit.json").read_text(
        encoding="utf-8"
    )
)


@dataclass(frozen=True)
class Espiritu:
    conjuro: str  # slug del conjuro que lo invoca
    slug: str
    name: str
    forma: str  # forma elegida (las demás quedan descritas)
    tipo: str  # creature_type
    tamano: str
    ca: int  # CA base; el conjuro suma el nivel
    pg: int  # PG al nivel mínimo
    pg_formula: str  # PG extra según el nivel del espacio
    car: tuple[int, int, int, int, int, int]  # fue, des, con, int, sab, car
    mov: dict[str, int | bool]
    ataque: str  # nombre del ataque
    habilidad: str  # "str" o "dex"
    alcance: int  # pies; > 5 y a distancia si ``distancia``
    dado: tuple[int, int]  # (número, caras)
    dano: str
    distancia: bool = False
    extra: tuple[int, int, str] | None = None  # daño extra (número, caras, tipo)
    resistencias: list[str] = field(default_factory=list)
    inmunidades: list[str] = field(default_factory=list)
    estados: list[str] = field(default_factory=list)
    notas: str = ""
    libro: str = TCE


ESPIRITUS: list[Espiritu] = [
    Espiritu(
        "summon-beast",
        "bestial-spirit",
        "Bestial Spirit (Espíritu bestial)",
        "tierra",
        "beast",
        "small",
        11,
        30,
        "5 * (@item.level - 2)",
        (18, 11, 16, 4, 14, 5),
        {"walk": 30, "climb": 30},
        "Maul",
        "str",
        5,
        (1, 8),
        "piercing",
        notas="Forma de aire: 20 PG y vuelo 60; de agua: nado 30. Ventaja con aliados cerca.",
    ),
    Espiritu(
        "summon-fey",
        "fey-spirit",
        "Fey Spirit (Espíritu feérico)",
        "furioso",
        "fey",
        "small",
        12,
        30,
        "10 * (@item.level - 3)",
        (13, 16, 14, 14, 11, 16),
        {"walk": 40},
        "Shortsword",
        "dex",
        5,
        (1, 6),
        "piercing",
        extra=(1, 6, "force"),
        estados=["charmed"],
        notas="Paso feérico (acción adicional): teletransporte de 30 pies y efecto según el ánimo.",
    ),
    Espiritu(
        "summon-shadowspawn",
        "shadow-spirit",
        "Shadow Spirit (Espíritu de sombra)",
        "miedo",
        "monstrosity",
        "medium",
        11,
        35,
        "15 * (@item.level - 3)",
        (13, 16, 15, 4, 10, 16),
        {"walk": 40},
        "Chilling Rend",
        "dex",
        5,
        (1, 12),
        "cold",
        resistencias=["necrotic"],
        estados=["exhaustion", "frightened"],
        notas="Grito espantoso 1/día (salvación de Sabiduría o asustado).",
    ),
    Espiritu(
        "summon-undead",
        "undead-spirit",
        "Undead Spirit (Espíritu muerto viviente)",
        "fantasmal",
        "undead",
        "medium",
        11,
        30,
        "10 * (@item.level - 3)",
        (12, 16, 15, 4, 10, 9),
        {"walk": 30, "fly": 40, "hover": True},
        "Deathly Touch",
        "dex",
        5,
        (1, 8),
        "necrotic",
        inmunidades=["necrotic", "poison"],
        estados=["exhaustion", "frightened", "paralyzed", "poisoned"],
        notas="Al golpear, salvación de Sabiduría o asustado. Formas pútrida y "
        "esquelética descritas.",
    ),
    Espiritu(
        "summon-aberration",
        "aberrant-spirit",
        "Aberrant Spirit (Espíritu aberrante)",
        "slaad",
        "aberration",
        "medium",
        11,
        40,
        "10 * (@item.level - 4)",
        (16, 10, 15, 16, 10, 6),
        {"walk": 30},
        "Claws",
        "str",
        5,
        (1, 10),
        "slashing",
        inmunidades=["psychic"],
        notas="Slaad: regenera 5 PG al empezar su turno si está herido. Formas contemplador y "
        "cuerpo estelar descritas.",
    ),
    Espiritu(
        "summon-construct",
        "construct-spirit",
        "Construct Spirit (Espíritu constructo)",
        "piedra",
        "construct",
        "medium",
        13,
        40,
        "15 * (@item.level - 4)",
        (18, 10, 18, 14, 11, 5),
        {"walk": 30},
        "Slam",
        "str",
        5,
        (1, 8),
        "bludgeoning",
        resistencias=["poison"],
        estados=[
            "charmed",
            "exhaustion",
            "frightened",
            "incapacitated",
            "paralyzed",
            "petrified",
            "poisoned",
        ],
        notas="Formas arcilla y metal descritas (reacción de golpe / daño al tocarlo).",
    ),
    Espiritu(
        "summon-elemental",
        "elemental-spirit",
        "Elemental Spirit (Espíritu elemental)",
        "tierra",
        "elemental",
        "large",
        11,
        50,
        "10 * (@item.level - 4)",
        (18, 15, 17, 4, 10, 16),
        {"walk": 40, "burrow": 40},
        "Slam",
        "str",
        5,
        (1, 10),
        "bludgeoning",
        resistencias=["piercing", "slashing"],
        inmunidades=["poison"],
        estados=["exhaustion", "paralyzed", "petrified", "poisoned", "unconscious"],
        notas="Formas aire, fuego y agua descritas (velocidades y resistencias distintas).",
    ),
    Espiritu(
        "summon-celestial",
        "celestial-spirit",
        "Celestial Spirit (Espíritu celestial)",
        "vengador",
        "celestial",
        "large",
        11,
        40,
        "10 * (@item.level - 5)",
        (16, 14, 16, 10, 14, 16),
        {"walk": 30, "fly": 40},
        "Radiant Bow",
        "dex",
        150,
        (2, 6),
        "radiant",
        distancia=True,
        resistencias=["radiant"],
        estados=["charmed", "frightened"],
        notas="Forma defensor: +2 CA y maza radiante que da PG temporales. Toque sanador 1/día.",
    ),
    Espiritu(
        "summon-fiend",
        "fiendish-spirit",
        "Fiendish Spirit (Espíritu infernal)",
        "demonio",
        "fiend",
        "large",
        12,
        50,
        "15 * (@item.level - 6)",
        (13, 16, 15, 10, 10, 16),
        {"walk": 40, "climb": 40},
        "Bite",
        "dex",
        5,
        (1, 12),
        "necrotic",
        resistencias=["fire"],
        inmunidades=["poison"],
        estados=["poisoned"],
        notas="Demonio: estalla al morir. Formas diablo (40 PG) y yugoloth (60 PG) descritas.",
    ),
    # El tesoro de los dragones de Fizban.
    Espiritu(
        "summon-draconic-spirit",
        "draconic-spirit-ftd",
        "Espíritu dracónico (Draconic Spirit)",
        "cromático o metálico",
        "dragon",
        "large",
        14,
        50,
        "10 * (@item.level - 5)",
        (19, 14, 17, 10, 14, 14),
        {"walk": 30, "swim": 30, "fly": 60},
        "Desgarro",
        "str",
        10,
        (1, 6),
        "piercing",
        resistencias=["acid", "cold", "fire", "lightning", "poison"],
        estados=["charmed", "frightened", "poisoned"],
        notas=(
            "Visión ciega 30 pies. Compartís con él una de sus resistencias. Su Multiataque "
            "también usa el aliento: cono de 30 pies, DES contra tu CD, 2d6 de un tipo al que "
            "resista (mitad si salva). La familia gema resiste fuerza, necrótico, psíquico, "
            "radiante y trueno."
        ),
        libro="El tesoro de los dragones de Fizban",
    ),
]

POR_CONJURO: dict[str, Espiritu] = {e.conjuro: e for e in ESPIRITUS}


def _movimiento(mov: dict[str, int | bool]) -> dict[str, Any]:
    base: dict[str, Any] = {
        "burrow": None,
        "climb": None,
        "fly": None,
        "hover": False,
        "swim": None,
        "walk": None,
    }
    base.update(mov)
    return base


def _documento(e: Espiritu) -> dict[str, Any]:
    doc = copy.deepcopy(_PLANTILLA)
    multi, golpe = copy.deepcopy(doc["actions"][0]), copy.deepcopy(doc["actions"][1])
    multi["description"] = (
        f"Hace tantos ataques de {e.ataque} como la mitad del nivel del conjuro "
        "(redondeo hacia abajo).\n\n[[floor(@flags.dnd5e.summon.level / 2)]]{Ataques}"
    )
    act = golpe["activities"][0]
    act["attack"]["ability"] = e.habilidad
    act["attack"]["type"]["value"] = "ranged" if e.distancia else "melee"
    act["range"]["value"] = str(e.alcance)
    partes = act["damage"]["parts"]
    partes[0].update({"number": e.dado[0], "denomination": e.dado[1], "types": [e.dano]})
    if e.extra:
        extra = copy.deepcopy(partes[0])
        extra.update(
            {"number": e.extra[0], "denomination": e.extra[1], "types": [e.extra[2]], "bonus": ""}
        )
        partes.append(extra)
    golpe.update(
        {
            "name": e.ataque,
            "slug": e.ataque.lower().replace(" ", "-"),
            "description": (
                f"Ataque {'a distancia' if e.distancia else 'cuerpo a cuerpo'} con el bono de "
                f"ataque de conjuros del lanzador, {e.alcance} pies. Daño "
                f"{e.dado[0]}d{e.dado[1]} + modificador + nivel del conjuro ({e.dano})."
            ),
        }
    )
    fue, des, con, int_, sab, car = e.car
    doc.update(
        {
            "slug": e.slug,
            "name": e.name,
            "description": f"Forma: {e.forma}. {e.notas}".strip(),
            "ability_scores": {
                "str": fue,
                "dex": des,
                "con": con,
                "int": int_,
                "wis": sab,
                "cha": car,
            },
            "ac": e.ca,
            "hp": e.pg,
            "hp_dice": str(e.pg),
            "actions": [multi, golpe],
            "special_abilities": [],
            "alignment": "Unaligned",
            "creature_type": e.tipo,
            "creature_size": e.tamano,
            "condition_immunities": e.estados,
            "damage_resistances": e.resistencias,
            "damage_immunities": e.inmunidades,
            "languages": ["entiende los idiomas que conocés"],
            "movement": _movimiento(e.mov),
            "provenance": _provenance(e.libro),
            "review": _review(e.libro),
        }
    )
    return doc


def escribir_espiritus() -> list[Path]:
    from dnd5e_srd_data.schema.monster import Monster

    escritos: list[Path] = []
    for e in ESPIRITUS:
        path = MONSTERS / f"{e.slug}.json"
        if path.exists():
            previo = json.loads(path.read_text(encoding="utf-8"))
            if (previo.get("provenance") or {}).get("source") != "homebrew":
                raise ValueError(f"{e.slug} pisaría un monstruo del SRD")
        monster = Monster.model_validate(_documento(e))
        path.write_text(
            json.dumps(monster.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        escritos.append(path)
    return escritos


def main() -> None:
    escritos = escribir_espiritus()
    print(f"[espiritus-2014] {len(escritos)} espíritus escritos")


if __name__ == "__main__":
    main()
