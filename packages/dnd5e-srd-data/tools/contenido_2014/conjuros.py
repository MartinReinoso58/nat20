# ruff: noqa: E501  (descripciones largas en datos)
"""Conjuros 2014 que no están en el SRD 5.1: Manual del Jugador, Guía de
Xanathar para todo y Caldero de Tasha para todo (más los trucos de la Costa de
la Espada que Tasha reimprime).

Las descripciones resumen la mecánica con palabras propias (uso personal, el
repositorio es público). Lo que el motor resuelve solo es el ataque de conjuro,
la salvación con daño (y estado) y la curación; el resto queda descrito.

Ejecutar desde ``packages/dnd5e-srd-data``::

    python -m tools.contenido_2014.conjuros
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tools.contenido_2014.base import CANONICAL_2014, ROOT, _provenance, _review
from tools.contenido_2014.espiritus import POR_CONJURO
from tools.contenido_2014.materiales import MATERIALES

PHB = "Manual del Jugador (2014)"
XGE = "Guía de Xanathar para todo"
TCE = "Caldero de Tasha para todo"

SPELLS = CANONICAL_2014 / "spells"

_ESCUELAS = {
    "abj": "abj",
    "conj": "con",
    "div": "div",
    "ench": "enc",
    "evo": "evo",
    "ill": "ill",
    "necro": "nec",
    "trans": "trs",
}


@dataclass
class A:
    """Ataque de conjuro: ``m`` cuerpo a cuerpo o ``r`` a distancia. ``extra``
    suma dados de otro tamaño, cada uno con los que crece por nivel."""

    tipo: str
    dados: str
    dano: str
    por_nivel: int = 0
    extra: list[tuple[str, str, int]] = field(default_factory=list)


@dataclass
class S:
    """Salvación: daño (``dados`` vacío si no hay) y estado si falla."""

    car: str
    dados: str = ""
    dano: str = ""
    al_salvar: str = "half"
    area: tuple[str, int] | None = None
    por_nivel: int = 0
    estado: str | None = None
    extra: list[tuple[str, str]] = field(default_factory=list)
    #: Dado que reemplaza al normal si al objetivo ya le faltan PG.
    dado_herido: int | None = None
    #: Lo que suma cada nivel del espacio si es otro dado (3d8 y +1d6).
    dado_por_nivel: str = ""


@dataclass
class H:
    dados: str
    por_nivel: int = 1


@dataclass
class Conjuro:
    slug: str
    name: str
    libro: str
    nivel: int
    escuela: str
    lanzamiento: str  # a, b, r, 1m, 10m, 1h
    alcance: int | str  # pies, "self", "touch", "sight", "unlimited"
    componentes: str
    duracion: str  # i, 1r, 1m, 10m, 1h, 8h, 24h, 7d, u
    descripcion: str
    mecanica: A | S | H | None = None
    concentracion: bool = False
    ritual: bool = False


def _plantilla(slug: str) -> dict[str, Any]:
    return json.loads((SPELLS / f"{slug}.json").read_text(encoding="utf-8"))


_BASE = _plantilla("fire-bolt")
_ATAQUE = _plantilla("fire-bolt")["activities"][0]
_SALVACION = _plantilla("fireball")["activities"][0]
_CURA = _plantilla("cure-wounds")["activities"][0]
_UTIL = _plantilla("shield-of-faith")["activities"][0]

_UNIDADES = {"r": "round", "m": "minute", "h": "hour", "d": "day"}


def _duracion(d: str) -> dict[str, Any]:
    if d == "i":
        return {"units": "inst", "value": None}
    if d == "u":
        return {"units": "disp", "value": None}
    return {"units": _UNIDADES[d[-1]], "value": int(d[:-1])}


def _lanzamiento(c: str) -> tuple[dict[str, Any], str]:
    tipo = {"a": "action", "b": "bonus", "r": "reaction"}.get(c)
    if tipo:
        return {"condition": "", "unit": tipo, "value": 1}, tipo
    unidad = {"m": "minute", "h": "hour"}[c[-1]]
    return {"condition": "", "unit": unidad, "value": int(c[:-1])}, unidad


def _alcance(a: int | str) -> dict[str, Any]:
    if isinstance(a, int):
        return {"special": None, "units": "ft", "value": a}
    if a.endswith("mi"):  # millas
        return {"special": None, "units": "mi", "value": int(a[:-2])}
    return {
        "special": None,
        "units": {"sight": "spec", "unlimited": "any"}.get(a, a),
        "value": None,
    }


def _parte(dados: str, tipo: str, nivel: int, por_nivel: int) -> dict[str, Any]:
    n, d = dados.split("d")
    if nivel == 0:
        scaling = {"formula": "", "mode": "whole", "number": 1}
    elif por_nivel:
        scaling = {"formula": "", "mode": "whole", "number": por_nivel}
    else:
        scaling = {"formula": "", "mode": "", "number": None}
    return {
        "bonus": "",
        "custom": {"enabled": False, "formula": ""},
        "denomination": int(d),
        "number": int(n),
        "scaling": scaling,
        "types": [tipo],
    }


def _id(texto: str) -> str:
    return hashlib.sha1(texto.encode()).hexdigest()[:16]


def _actividad(c: Conjuro, activacion: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    m = c.mecanica
    efectos: list[dict[str, Any]] = []
    if isinstance(m, A):
        act = copy.deepcopy(_ATAQUE)
        act["attack"]["type"]["value"] = "melee" if m.tipo == "m" else "ranged"
        act["damage"]["parts"] = [
            _parte(m.dados, m.dano, c.nivel, m.por_nivel),
            *(_parte(d, t, c.nivel, n) for d, t, n in m.extra),
        ]
    elif isinstance(m, S):
        act = copy.deepcopy(_SALVACION)
        act["save"]["ability"] = [m.car]
        partes = [_parte(m.dados, m.dano, c.nivel, m.por_nivel)] if m.dados else []
        partes += [_parte(d, t, c.nivel, m.por_nivel) for d, t in m.extra]
        if m.dado_por_nivel:
            partes[0]["scaling"] = {"formula": m.dado_por_nivel, "mode": "whole", "number": None}
        act["damage"] = {"on_save": m.al_salvar, "parts": partes}
        if m.dado_herido:
            act["flags"] = {"nat20": {"dado_herido": m.dado_herido}}
        plantilla = act["target"]["template"]
        if m.area:
            plantilla.update({"type": m.area[0], "size": str(m.area[1]), "units": "ft"})
            act["target"]["affects"] = {"choice": False, "count": "", "special": "", "type": ""}
        else:
            plantilla.update({"type": "", "size": "", "units": ""})
            act["target"]["affects"] = {
                "choice": False,
                "count": "1",
                "special": "",
                "type": "creature",
            }
        if m.estado:
            eid = _id(f"{c.slug}-estado")
            act["effects"] = [
                {"id": eid, "level": {"max": None, "min": None}, "on_save": False, "riders": None}
            ]
            efectos.append(
                {
                    "changes": [],
                    "description": "",
                    "disabled": True,
                    "duration": None,
                    "id": eid,
                    "name": c.name,
                    "statuses": [m.estado],
                    "transfer": False,
                }
            )
    elif isinstance(m, H):
        act = copy.deepcopy(_CURA)
        n, d = m.dados.split("d")
        act["healing"].update(
            {
                "denomination": int(d),
                "number": int(n),
                "scaling": {"formula": "", "mode": "whole", "number": m.por_nivel},
            }
        )
    else:
        act = copy.deepcopy(_UTIL)
        act["effects"] = []
    act["activation"] = {
        "condition": "",
        "override": False,
        "reaction_conditions": [],
        "type": activacion,
        "value": None,
    }
    act["id"] = "dnd5eactivity000"
    act["name"] = "Cast"
    return act, efectos


def _materiales(c: Conjuro) -> dict[str, Any]:
    if ("M" in c.componentes) != (c.slug in MATERIALES):
        raise ValueError(f"{c.slug}: el componente M y materiales.py no coinciden")
    m = MATERIALES.get(c.slug)
    if m is None:
        return {"consumed": False, "cost": 0, "supply": 0, "value": ""}
    return {"consumed": m.se_consume, "cost": m.po, "supply": 0, "value": m.texto}


def _documento(c: Conjuro) -> dict[str, Any]:
    doc = copy.deepcopy(_BASE)
    tiempo, activacion = _lanzamiento(c.lanzamiento)
    act, efectos = _actividad(c, activacion)
    doc.update(
        {
            "slug": c.slug,
            "name": c.name,
            "description": c.descripcion,
            "level": c.nivel,
            "school": _ESCUELAS[c.escuela],
            "casting_time": tiempo,
            "range": _alcance(c.alcance),
            "components": sorted(set(c.componentes)),
            "concentration": c.concentracion,
            "ritual": c.ritual,
            "duration": _duracion(c.duracion),
            "activities": [act],
            "passive_effects": efectos,
            "foundry_uuid": "",
            "materials": _materiales(c),
            "provenance": _provenance(c.libro),
            "review": _review(c.libro),
        }
    )
    return doc


# Conjuros que marcan a un objetivo y suman daño a tus golpes: se arman con la
# misma forma que Marca del cazador (SRD), cambiando el tipo de daño.
_MARCAS = {"hex": ("Hex", "necrotic")}


def _marca(doc: dict[str, Any]) -> dict[str, Any]:
    if doc["slug"] not in _MARCAS:
        return doc
    nombre, tipo = _MARCAS[doc["slug"]]
    marca = _plantilla("hunters-mark")
    activities = copy.deepcopy(marca["activities"])
    efectos = copy.deepcopy(marca["passive_effects"])
    efectos[0].update({"name": nombre, "description": doc["description"]})
    for part in activities[0]["damage"]["parts"]:
        part["types"] = [tipo]
    activities[0]["activation"]["condition"] = "Al golpear al objetivo marcado."
    activities[1]["activation"]["type"] = "bonus"
    doc["activities"] = activities
    doc["passive_effects"] = efectos
    return doc


# Conjuros que te dan un efecto propio mientras duran: claves de Foundry que
# el motor ya aplica (resistencias, bonos al ataque y daño con tipo) y su
# duración en segundos. Solo mecánicas, resumidas.
_DR = "system.traits.dr.value"
_DI = "system.traits.di.value"
_MEJORAS: dict[str, tuple[list[tuple[str, str]], int]] = {
    "blade-ward": ([(_DR, "bludgeoning"), (_DR, "piercing"), (_DR, "slashing")], 6),
    "elemental-weapon": (
        [
            ("system.bonuses.mwak.attack", "1"),
            ("system.bonuses.rwak.attack", "1"),
            ("system.bonuses.mwak.damage", "1d4[fire]"),
            ("system.bonuses.rwak.damage", "1d4[fire]"),
        ],
        3600,
    ),
    "holy-weapon": (
        [
            ("system.bonuses.mwak.damage", "2d8[radiant]"),
            ("system.bonuses.rwak.damage", "2d8[radiant]"),
        ],
        3600,
    ),
    "spirit-shroud": (
        [
            ("system.bonuses.mwak.damage", "1d8[radiant]"),
            ("system.bonuses.rwak.damage", "1d8[radiant]"),
            ("system.bonuses.msak.damage", "1d8[radiant]"),
            ("system.bonuses.rsak.damage", "1d8[radiant]"),
        ],
        60,
    ),
    "crusaders-mantle": (
        [
            ("system.bonuses.mwak.damage", "1d4[radiant]"),
            ("system.bonuses.rwak.damage", "1d4[radiant]"),
        ],
        60,
    ),
    "intellect-fortress": ([(_DR, "psychic")], 3600),
    "investiture-of-stone": (
        [(_DR, "bludgeoning"), (_DR, "piercing"), (_DR, "slashing")],
        600,
    ),
    "shadow-of-moil": ([(_DR, "radiant")], 60),
    "investiture-of-flame": ([(_DI, "fire"), (_DR, "cold")], 600),
    "investiture-of-ice": ([(_DI, "cold"), (_DR, "fire")], 600),
}


def _mejora(doc: dict[str, Any]) -> dict[str, Any]:
    """Convierte un conjuro de la tabla ``_MEJORAS`` en un efecto sobre el
    lanzador; Armadura de Agathys da 5 PG temporales por nivel del espacio."""
    if doc["slug"] == "armor-of-agathys":
        act = copy.deepcopy(_plantilla("false-life")["activities"][0])
        act["healing"].update({"bonus": "4", "denomination": 1, "number": 1, "types": ["temphp"]})
        act["healing"]["scaling"] = {"formula": "5", "mode": "whole", "number": None}
        act["activation"] = doc["activities"][0]["activation"]
        act["target"]["affects"] = {"choice": False, "count": "", "special": "", "type": "self"}
        doc["activities"] = [act]
        return doc
    if doc["slug"] not in _MEJORAS:
        return doc
    cambios, segundos = _MEJORAS[doc["slug"]]
    eid = _id(f"{doc['slug']}-mejora")
    act = doc["activities"][0]
    act["effects"] = [
        {"id": eid, "level": {"max": None, "min": None}, "on_save": None, "riders": None}
    ]
    act["target"]["affects"] = {"choice": False, "count": "", "special": "", "type": "self"}
    doc["passive_effects"] = [
        {
            "changes": [{"key": k, "mode": 2, "priority": None, "value": v} for k, v in cambios],
            "description": doc["description"],
            "disabled": True,
            "duration": {"seconds": segundos},
            "id": eid,
            "name": doc["name"],
            "statuses": [],
            "transfer": False,
        }
    ]
    return doc


# Invocaciones del Caldero de Tasha: la actividad ``summon`` de Invocar dragón
# (SRD 5.2) con las cifras de cada espíritu (CA + nivel, PG por nivel extra,
# daño + nivel). El espíritu sale de ``espiritus.py``.
_INVOCAR = json.loads(
    (ROOT / "src" / "dnd5e_srd_data" / "canonical" / "spells" / "summon-dragon.json").read_text(
        encoding="utf-8"
    )
)["activities"][0]


_TIPOS_DE_DANO = [
    "acid",
    "bludgeoning",
    "cold",
    "fire",
    "force",
    "lightning",
    "necrotic",
    "piercing",
    "poison",
    "radiant",
    "slashing",
    "thunder",
]


def _fingir_muerte(doc: dict[str, Any]) -> dict[str, Any]:
    """El tocado queda cegado e incapacitado y resiste todo menos lo psíquico
    (la velocidad 0 la pone el motor)."""
    if doc["slug"] != "feign-death":
        return doc
    eid = _id("feign-death-estado")
    doc["activities"][0]["effects"] = [
        {"id": eid, "level": {"max": None, "min": None}, "on_save": None, "riders": None}
    ]
    doc["passive_effects"] = [
        {
            "changes": [
                {"key": _DR, "mode": 2, "priority": None, "value": t} for t in _TIPOS_DE_DANO
            ],
            "description": doc["description"],
            "disabled": True,
            "duration": {"seconds": 3600},
            "id": eid,
            "name": doc["name"],
            "statuses": ["blinded", "incapacitated"],
            "transfer": False,
        }
    ]
    return doc


def _hoja_del_desastre(doc: dict[str, Any]) -> dict[str, Any]:
    if doc["slug"] == "blade-of-disaster":
        doc["activities"][0]["attack"]["critical"]["threshold"] = 18
    return doc


def _invocacion(doc: dict[str, Any]) -> dict[str, Any]:
    espiritu = POR_CONJURO.get(doc["slug"])
    if espiritu is None:
        return doc
    act = copy.deepcopy(_INVOCAR)
    act["id"] = _id(f"{doc['slug']}-invocar")
    act["bonuses"].update({"ac": "@item.level", "hp": espiritu.pg_formula})
    act["profiles"][0].update({"id": _id(espiritu.slug), "uuid": "", "name": espiritu.name})
    act["activation"] = doc["activities"][0]["activation"]
    doc["activities"] = [act]
    return doc


def C(  # noqa: N802  (atajo corto para la tabla de datos)
    slug: str,
    name: str,
    libro: str,
    nivel: int,
    escuela: str,
    lanz: str,
    alc: int | str,
    comp: str,
    dur: str,
    desc: str,
    mec: A | S | H | None = None,
    *,
    conc: bool = False,
    ritual: bool = False,
) -> Conjuro:
    return Conjuro(slug, name, libro, nivel, escuela, lanz, alc, comp, dur, desc, mec, conc, ritual)


# --------------------------------------------------------------------------
# Manual del Jugador (2014), fuera del SRD 5.1
# --------------------------------------------------------------------------
_P = PHB
_PHB: list[Conjuro] = [
    C(
        "blade-ward",
        "Blade Ward (Custodia de cuchillas)",
        _P,
        0,
        "abj",
        "a",
        "self",
        "VS",
        "1r",
        "Hasta tu siguiente turno, resistencia al daño contundente, perforante y cortante de ataques con armas.",
    ),
    C(
        "friends",
        "Friends (Amistad)",
        _P,
        0,
        "ench",
        "a",
        "self",
        "SM",
        "1m",
        "Ventaja en pruebas de Carisma contra una criatura no hostil; al terminar se da cuenta.",
        conc=True,
    ),
    C(
        "thorn-whip",
        "Thorn Whip (Látigo de espinas)",
        _P,
        0,
        "trans",
        "a",
        30,
        "VSM",
        "i",
        "Ataque de conjuro cuerpo a cuerpo a 30 pies: 1d6 perforante y acercas al objetivo 10 pies si es Grande o menor.",
        A("m", "1d6", "piercing"),
    ),
    C(
        "armor-of-agathys",
        "Armor of Agathys (Armadura de Agathys)",
        _P,
        1,
        "abj",
        "a",
        "self",
        "VSM",
        "1h",
        "Ganas 5 PG temporales por nivel del espacio; mientras los tengas, quien te golpee cuerpo a cuerpo recibe 5 de frío por nivel.",
    ),
    C(
        "arms-of-hadar",
        "Arms of Hadar (Brazos de Hadar)",
        _P,
        1,
        "conj",
        "a",
        "self",
        "VS",
        "i",
        "Tentáculos a 10 pies de ti: salvación de Fuerza, 2d6 necrótico (mitad si salva) y sin reacciones hasta su turno.",
        S("str", "2d6", "necrotic", "half", ("sphere", 10), 1),
    ),
    C(
        "chromatic-orb",
        "Chromatic Orb (Orbe cromático)",
        _P,
        1,
        "evo",
        "a",
        90,
        "VSM",
        "i",
        "Ataque de conjuro a distancia: 3d8 de ácido, frío, fuego, rayo, veneno o trueno (eliges; por defecto ácido). +1d8 por nivel.",
        A("r", "3d8", "acid", 1),
    ),
    C(
        "compelled-duel",
        "Compelled Duel (Duelo obligado)",
        _P,
        1,
        "ench",
        "b",
        30,
        "V",
        "1m",
        "Salvación de Sabiduría o el objetivo tiene desventaja al atacar a otros y no puede alejarse de ti.",
        S("wis"),
        conc=True,
    ),
    C(
        "dissonant-whispers",
        "Dissonant Whispers (Susurros disonantes)",
        _P,
        1,
        "ench",
        "a",
        60,
        "V",
        "i",
        "Salvación de Sabiduría: 3d6 psíquico y usa su reacción para alejarse de ti; mitad si salva. +1d6 por nivel.",
        S("wis", "3d6", "psychic", "half", None, 1),
    ),
    C(
        "ensnaring-strike",
        "Ensnaring Strike (Golpe atrapador)",
        _P,
        1,
        "conj",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto con arma: salvación de Fuerza o queda apresado por espinas y sufre 1d6 perforante por turno.",
        conc=True,
    ),
    C(
        "hail-of-thorns",
        "Hail of Thorns (Lluvia de espinas)",
        _P,
        1,
        "conj",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto a distancia estalla: salvación de Destreza a 5 pies, 1d10 perforante (mitad si salva).",
        conc=True,
    ),
    C(
        "hex",
        "Hex (Maleficio)",
        _P,
        1,
        "ench",
        "b",
        90,
        "VSM",
        "1h",
        "Tus impactos al objetivo hacen 1d6 necrótico extra y tiene desventaja en las pruebas de una característica. Puedes pasarlo a otro si muere.",
        conc=True,
    ),
    C(
        "ray-of-sickness",
        "Ray of Sickness (Rayo de enfermedad)",
        _P,
        1,
        "necro",
        "a",
        60,
        "VS",
        "i",
        "Ataque de conjuro a distancia: 2d8 veneno y salvación de Constitución o envenenado hasta tu siguiente turno. +1d8 por nivel.",
        A("r", "2d8", "poison", 1),
    ),
    C(
        "searing-smite",
        "Searing Smite (Golpe abrasador)",
        _P,
        1,
        "evo",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto con arma hace 1d6 fuego extra y prende al objetivo (1d6 por turno hasta que salve Constitución).",
        conc=True,
    ),
    C(
        "thunderous-smite",
        "Thunderous Smite (Golpe atronador)",
        _P,
        1,
        "evo",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto hace 2d6 trueno extra; salvación de Fuerza o es empujado 10 pies y queda derribado.",
        conc=True,
    ),
    C(
        "witch-bolt",
        "Witch Bolt (Rayo de bruja)",
        _P,
        1,
        "evo",
        "a",
        30,
        "VSM",
        "1m",
        "Ataque de conjuro a distancia: 1d12 rayo; mientras dure, cada turno puedes repetir el daño como acción. +1d12 por nivel.",
        A("r", "1d12", "lightning", 1),
        conc=True,
    ),
    C(
        "wrathful-smite",
        "Wrathful Smite (Golpe iracundo)",
        _P,
        1,
        "evo",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto hace 1d6 psíquico extra; salvación de Sabiduría o queda asustado.",
        conc=True,
    ),
    C(
        "beast-sense",
        "Beast Sense (Sentido de bestia)",
        _P,
        2,
        "div",
        "a",
        "touch",
        "S",
        "1h",
        "Ves y oyes a través de una bestia voluntaria.",
        conc=True,
        ritual=True,
    ),
    C(
        "branding-smite",
        "Branding Smite (Golpe marcador)",
        _P,
        2,
        "evo",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto hace 2d6 radiante extra y el objetivo brilla: no puede ser invisible.",
        conc=True,
    ),
    C(
        "cloud-of-daggers",
        "Cloud of Daggers (Nube de dagas)",
        _P,
        2,
        "conj",
        "a",
        60,
        "VSM",
        "1m",
        "Cubo de 5 pies de dagas: 4d4 cortante a quien entre o empiece su turno ahí. +2d4 por nivel.",
        conc=True,
    ),
    C(
        "cordon-of-arrows",
        "Cordon of Arrows (Cordón de flechas)",
        _P,
        2,
        "trans",
        "a",
        5,
        "VSM",
        "8h",
        "Cuatro flechas vigilan 30 pies: cada una ataca a un enemigo que entre (1d6 perforante, salvación de Destreza para evitarlo).",
    ),
    C(
        "crown-of-madness",
        "Crown of Madness (Corona de locura)",
        _P,
        2,
        "ench",
        "a",
        120,
        "VS",
        "1m",
        "Salvación de Sabiduría o queda hechizado y ataca a quien elijas en su turno.",
        S("wis", estado="charmed"),
        conc=True,
    ),
    C(
        "phantasmal-force",
        "Phantasmal Force (Fuerza fantasmal)",
        _P,
        2,
        "ill",
        "a",
        60,
        "VSM",
        "1m",
        "Salvación de Inteligencia o el objetivo ve una ilusión real para él; puede hacerle 1d6 psíquico por turno.",
        S("int", "1d6", "psychic", "none"),
        conc=True,
    ),
    C(
        "aura-of-vitality",
        "Aura of Vitality (Aura de vitalidad)",
        _P,
        3,
        "evo",
        "a",
        "self",
        "V",
        "1m",
        "Aura de 30 pies: cada turno, como acción adicional, curas 2d6 a una criatura dentro.",
        conc=True,
    ),
    C(
        "blinding-smite",
        "Blinding Smite (Golpe cegador)",
        _P,
        3,
        "evo",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto hace 3d8 radiante extra; salvación de Constitución o queda cegado.",
        conc=True,
    ),
    C(
        "conjure-barrage",
        "Conjure Barrage (Conjurar andanada)",
        _P,
        3,
        "conj",
        "a",
        "self",
        "VSM",
        "i",
        "Cono de 60 pies de armas: salvación de Destreza, 3d8 del tipo del arma (mitad si salva).",
        S("dex", "3d8", "piercing", "half", ("cone", 60)),
    ),
    C(
        "crusaders-mantle",
        "Crusader's Mantle (Manto del cruzado)",
        _P,
        3,
        "evo",
        "a",
        "self",
        "V",
        "1m",
        "Tú y tus aliados a 30 pies hacen 1d4 radiante extra con sus armas.",
        conc=True,
    ),
    C(
        "elemental-weapon",
        "Elemental Weapon (Arma elemental)",
        _P,
        3,
        "trans",
        "a",
        "touch",
        "VS",
        "1h",
        "El arma se vuelve +1 y hace 1d4 extra de un tipo elemental. Mejora con espacios más altos.",
        conc=True,
    ),
    C(
        "hunger-of-hadar",
        "Hunger of Hadar (Hambre de Hadar)",
        _P,
        3,
        "conj",
        "a",
        150,
        "VSM",
        "1m",
        "Esfera de 20 pies de oscuridad: 2d6 frío al empezar el turno dentro y 2d6 ácido al terminarlo (salvación de Destreza).",
        conc=True,
    ),
    C(
        "feign-death",
        "Feign Death (Fingir muerte)",
        _P,
        3,
        "necro",
        "a",
        "touch",
        "VSM",
        "1h",
        "Una criatura voluntaria parece muerta: cegada, incapacitada, velocidad 0 y resistencia a todo el daño menos al psíquico; venenos y enfermedades quedan en pausa.",
        ritual=True,
    ),
    C(
        "lightning-arrow",
        "Lightning Arrow (Flecha relampagueante)",
        _P,
        3,
        "trans",
        "b",
        "self",
        "VS",
        "1m",
        "Tu siguiente ataque a distancia hace 4d8 rayo y estalla 2d8 rayo a 10 pies (salvación de Destreza).",
        conc=True,
    ),
    C(
        "aura-of-life",
        "Aura of Life (Aura de vida)",
        _P,
        4,
        "abj",
        "a",
        "self",
        "V",
        "10m",
        "Aura de 30 pies: resistencia a necrótico, PG máximos no se reducen y los aliados a 0 PG recuperan 1.",
        conc=True,
    ),
    C(
        "aura-of-purity",
        "Aura of Purity (Aura de pureza)",
        _P,
        4,
        "abj",
        "a",
        "self",
        "V",
        "10m",
        "Aura de 30 pies: resistencia a veneno, no enfermarse y ventaja contra varios estados.",
        conc=True,
    ),
    C(
        "grasping-vine",
        "Grasping Vine (Enredadera aferradora)",
        _P,
        4,
        "conj",
        "b",
        30,
        "VS",
        "1m",
        "Una enredadera tira de una criatura 20 pies hacia ella (salvación de Destreza).",
        conc=True,
    ),
    C(
        "staggering-smite",
        "Staggering Smite (Golpe tambaleante)",
        _P,
        4,
        "evo",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto hace 4d6 psíquico extra; salvación de Sabiduría o desventaja y sin reacciones.",
        conc=True,
    ),
    C(
        "banishing-smite",
        "Banishing Smite (Golpe desterrador)",
        _P,
        5,
        "abj",
        "b",
        "self",
        "V",
        "1m",
        "Tu siguiente impacto hace 5d10 fuerza extra; si queda con 50 PG o menos, es desterrado.",
        conc=True,
    ),
    C(
        "circle-of-power",
        "Circle of Power (Círculo de poder)",
        _P,
        5,
        "abj",
        "a",
        "self",
        "V",
        "10m",
        "Aura de 30 pies: aliados con ventaja contra conjuros y sin daño si salvan para la mitad.",
        conc=True,
    ),
    C(
        "conjure-volley",
        "Conjure Volley (Conjurar descarga)",
        _P,
        5,
        "conj",
        "a",
        150,
        "VSM",
        "i",
        "Cilindro de 40 pies: salvación de Destreza, 8d8 del tipo del arma (mitad si salva).",
        S("dex", "8d8", "piercing", "half", ("cylinder", 40)),
    ),
    C(
        "destructive-wave",
        "Destructive Wave (Onda destructiva)",
        _P,
        5,
        "evo",
        "a",
        "self",
        "V",
        "i",
        "A 30 pies: salvación de Constitución, 5d6 trueno y 5d6 radiante o necrótico, y derribado; mitad si salva.",
        S("con", "5d6", "thunder", "half", ("sphere", 30), extra=[("5d6", "radiant")]),
    ),
    C(
        "swift-quiver",
        "Swift Quiver (Carcaj veloz)",
        _P,
        5,
        "trans",
        "b",
        "touch",
        "VSM",
        "1m",
        "Munición infinita y dos ataques extra con arco o ballesta como acción adicional cada turno.",
        conc=True,
    ),
    C(
        "telepathy",
        "Telepathy (Telepatía)",
        _P,
        8,
        "evo",
        "a",
        "unlimited",
        "VSM",
        "24h",
        "Enlace telepático con una criatura conocida en el mismo plano.",
    ),
    C(
        "arcane-gate",
        "Arcane Gate (Puerta arcana)",
        _P,
        6,
        "conj",
        "a",
        500,
        "VS",
        "10m",
        "Abres dos portales enlazados de 10 pies de diámetro, uno a 10 pies o menos de ti y otro a 500 pies o menos: lo que entra en uno sale por el otro.",
        conc=True,
    ),
    C(
        "tsunami",
        "Tsunami (Tsunami)",
        _P,
        8,
        "conj",
        "1m",
        "sight",
        "VS",
        "6r",
        "Muro de agua que avanza: salvación de Fuerza, 6d10 contundente (mitad si salva), menguando cada turno.",
        conc=True,
    ),
    C(
        "power-word-heal",
        "Power Word Heal (Palabra de poder curar)",
        _P,
        9,
        "evo",
        "a",
        "touch",
        "VS",
        "i",
        "La criatura recupera todos sus PG y se le quitan hechizado, asustado, paralizado y aturdido.",
    ),
]

# --------------------------------------------------------------------------
# Guía de Xanathar para todo
# --------------------------------------------------------------------------
_X = XGE
_XGE: list[Conjuro] = [
    C(
        "control-flames",
        "Control Flames (Controlar llamas)",
        _X,
        0,
        "trans",
        "a",
        60,
        "S",
        "1h",
        "Manipulas un fuego no mágico: lo extiendes, lo apagas, cambias su color o creas formas.",
    ),
    C(
        "create-bonfire",
        "Create Bonfire (Crear hoguera)",
        _X,
        0,
        "conj",
        "a",
        60,
        "VS",
        "1m",
        "Hoguera de 5 pies: salvación de Destreza o 1d8 fuego.",
        S("dex", "1d8", "fire", "none"),
        conc=True,
    ),
    C(
        "frostbite",
        "Frostbite (Congelación)",
        _X,
        0,
        "evo",
        "a",
        60,
        "VS",
        "i",
        "Salvación de Constitución o 1d6 frío y desventaja en su siguiente ataque con arma.",
        S("con", "1d6", "cold", "none"),
    ),
    C(
        "gust",
        "Gust (Ráfaga)",
        _X,
        0,
        "trans",
        "a",
        30,
        "VS",
        "i",
        "Empujas 5 pies a una criatura Mediana o menor (salvación de Fuerza) o mueves un objeto liviano.",
    ),
    C(
        "infestation",
        "Infestation (Infestación)",
        _X,
        0,
        "conj",
        "a",
        30,
        "VSM",
        "i",
        "Salvación de Constitución o 1d6 veneno y se mueve 5 pies al azar.",
        S("con", "1d6", "poison", "none"),
    ),
    C(
        "magic-stone",
        "Magic Stone (Piedra mágica)",
        _X,
        0,
        "trans",
        "b",
        "touch",
        "VS",
        "1m",
        "Hasta tres piedras para lanzar o con honda: ataque de conjuro, 1d6 + tu modificador contundente.",
    ),
    C(
        "mold-earth",
        "Mold Earth (Moldear tierra)",
        _X,
        0,
        "trans",
        "a",
        30,
        "S",
        "i",
        "Excavas, cambias la forma o vuelves difícil un cubo de tierra de 5 pies.",
    ),
    C(
        "primal-savagery",
        "Primal Savagery (Salvajismo primigenio)",
        _X,
        0,
        "trans",
        "a",
        "self",
        "S",
        "i",
        "Ataque de conjuro cuerpo a cuerpo con garras: 1d10 ácido.",
        A("m", "1d10", "acid"),
    ),
    C(
        "shape-water",
        "Shape Water (Moldear agua)",
        _X,
        0,
        "trans",
        "a",
        30,
        "S",
        "i",
        "Mueves, congelas o das forma a un cubo de agua de 5 pies.",
    ),
    C(
        "thunderclap",
        "Thunderclap (Estruendo)",
        _X,
        0,
        "evo",
        "a",
        "self",
        "S",
        "i",
        "Todos a 5 pies salvan Constitución o 1d6 trueno.",
        S("con", "1d6", "thunder", "none", ("sphere", 5)),
    ),
    C(
        "toll-the-dead",
        "Toll the Dead (Doblar por los muertos)",
        _X,
        0,
        "necro",
        "a",
        60,
        "VS",
        "i",
        "Salvación de Sabiduría o 1d8 necrótico (1d12 si ya estaba herido).",
        S("wis", "1d8", "necrotic", "none", dado_herido=12),
    ),
    C(
        "word-of-radiance",
        "Word of Radiance (Palabra radiante)",
        _X,
        0,
        "evo",
        "a",
        "self",
        "VM",
        "i",
        "Criaturas que elijas a 5 pies salvan Constitución o 1d6 radiante.",
        S("con", "1d6", "radiant", "none", ("sphere", 5)),
    ),
    C(
        "absorb-elements",
        "Absorb Elements (Absorber elementos)",
        _X,
        1,
        "abj",
        "r",
        "self",
        "S",
        "1r",
        "Al recibir daño elemental: resistencia a ese tipo hasta tu turno y tu siguiente golpe cuerpo a cuerpo hace 1d6 extra de ese tipo.",
    ),
    C(
        "beast-bond",
        "Beast Bond (Vínculo bestial)",
        _X,
        1,
        "div",
        "a",
        "touch",
        "VSM",
        "10m",
        "Vínculo telepático con una bestia amistosa; tiene ventaja al atacar a quien esté a 5 pies de ti.",
        conc=True,
    ),
    C(
        "catapult",
        "Catapult (Catapulta)",
        _X,
        1,
        "trans",
        "a",
        60,
        "S",
        "i",
        "Lanzas un objeto: salvación de Destreza o 3d8 contundente. +1d8 por nivel.",
        S("dex", "3d8", "bludgeoning", "none", None, 1),
    ),
    C(
        "cause-fear",
        "Cause Fear (Causar miedo)",
        _X,
        1,
        "necro",
        "a",
        60,
        "V",
        "1m",
        "Salvación de Sabiduría o queda asustado de ti.",
        S("wis", estado="frightened"),
        conc=True,
    ),
    C(
        "ceremony",
        "Ceremony (Ceremonia)",
        _X,
        1,
        "abj",
        "1h",
        "touch",
        "VSM",
        "i",
        "Rito religioso: bendición, boda, consagración, investidura u otros efectos menores.",
        ritual=True,
    ),
    C(
        "chaos-bolt",
        "Chaos Bolt (Proyectil caótico)",
        _X,
        1,
        "evo",
        "a",
        120,
        "VS",
        "i",
        "Ataque de conjuro a distancia: 2d8 + 1d6 de un tipo al azar; si los d8 coinciden, salta a otro objetivo.",
        A("r", "2d8", "fire", extra=[("1d6", "fire", 1)]),
    ),
    C(
        "earth-tremor",
        "Earth Tremor (Temblor de tierra)",
        _X,
        1,
        "evo",
        "a",
        "self",
        "VS",
        "i",
        "A 10 pies: salvación de Destreza o 1d6 contundente y derribado; el suelo queda difícil. +1d6 por nivel.",
        S("dex", "1d6", "bludgeoning", "none", ("sphere", 10), 1, "prone"),
    ),
    C(
        "ice-knife",
        "Ice Knife (Cuchillo de hielo)",
        _X,
        1,
        "conj",
        "a",
        60,
        "SM",
        "i",
        "Ataque de conjuro: 1d10 perforante; luego estalla: salvación de Destreza a 5 pies o 2d6 frío.",
        A("r", "1d10", "piercing"),
    ),
    C(
        "snare",
        "Snare (Trampa)",
        _X,
        1,
        "abj",
        "1m",
        "touch",
        "SM",
        "8h",
        "Trampa mágica: quien la pise salva Destreza o queda colgando apresado.",
    ),
    C(
        "zephyr-strike",
        "Zephyr Strike (Golpe de céfiro)",
        _X,
        1,
        "trans",
        "b",
        "self",
        "V",
        "1m",
        "Tu movimiento no provoca ataques de oportunidad; un ataque con ventaja que hace 1d8 fuerza extra y +30 pies.",
        conc=True,
    ),
    C(
        "aganazzars-scorcher",
        "Aganazzar's Scorcher (Abrasador de Aganazzar)",
        _X,
        2,
        "evo",
        "a",
        30,
        "VSM",
        "i",
        "Línea de fuego de 30 pies: salvación de Destreza, 3d8 fuego (mitad si salva). +1d8 por nivel.",
        S("dex", "3d8", "fire", "half", ("line", 30), 1),
    ),
    C(
        "dragons-breath",
        "Dragon's Breath (Aliento de dragón)",
        _X,
        2,
        "trans",
        "b",
        "touch",
        "VSM",
        "1m",
        "La criatura puede exhalar un cono de 15 pies: salvación de Destreza, 3d6 del tipo elegido.",
        conc=True,
    ),
    C(
        "dust-devil",
        "Dust Devil (Remolino de polvo)",
        _X,
        2,
        "conj",
        "a",
        60,
        "VSM",
        "1m",
        "Remolino que golpea a quien esté a 5 pies: salvación de Fuerza, 1d8 contundente y empujado.",
        conc=True,
    ),
    C(
        "earthbind",
        "Earthbind (Atadura terrestre)",
        _X,
        2,
        "trans",
        "a",
        300,
        "V",
        "1m",
        "Salvación de Fuerza o su velocidad volando es 0 y desciende.",
        S("str"),
        conc=True,
    ),
    C(
        "healing-spirit",
        "Healing Spirit (Espíritu sanador)",
        _X,
        2,
        "conj",
        "b",
        60,
        "VS",
        "1m",
        "Espíritu en un cubo de 5 pies: quien entre o empiece ahí cura 1d6 (limitado por usos).",
        conc=True,
    ),
    C(
        "maximilians-earthen-grasp",
        "Maximilian's Earthen Grasp (Puño terroso de Maximilian)",
        _X,
        2,
        "trans",
        "a",
        30,
        "VSM",
        "1m",
        "Mano de tierra: salvación de Fuerza o 2d6 contundente y apresado.",
        S("str", "2d6", "bludgeoning", "none", estado="restrained"),
        conc=True,
    ),
    C(
        "mind-spike",
        "Mind Spike (Punzada mental)",
        _X,
        2,
        "div",
        "a",
        60,
        "S",
        "1h",
        "Salvación de Sabiduría: 3d8 psíquico (mitad si salva) y sabes dónde está. +1d6 por nivel.",
        S("wis", "3d8", "psychic", "half", dado_por_nivel="1d6"),
        conc=True,
    ),
    C(
        "pyrotechnics",
        "Pyrotechnics (Pirotecnia)",
        _X,
        2,
        "trans",
        "a",
        60,
        "VS",
        "i",
        "Un fuego estalla en fuegos artificiales (ceguera) o en humo espeso.",
    ),
    C(
        "shadow-blade",
        "Shadow Blade (Hoja de sombra)",
        _X,
        2,
        "ill",
        "b",
        "self",
        "VS",
        "1m",
        "Espada de sombras: 2d8 psíquico, ligera, sutil y arrojadiza; ventaja en penumbra.",
        conc=True,
    ),
    C(
        "skywrite",
        "Skywrite (Escritura celeste)",
        _X,
        2,
        "trans",
        "a",
        "sight",
        "VS",
        "1h",
        "Escribes hasta diez palabras en las nubes.",
        conc=True,
        ritual=True,
    ),
    C(
        "snillocs-snowball-swarm",
        "Snilloc's Snowball Swarm (Enjambre de bolas de nieve de Snilloc)",
        _X,
        2,
        "evo",
        "a",
        90,
        "VSM",
        "i",
        "Esfera de 5 pies: salvación de Destreza, 3d6 frío (mitad si salva). +1d6 por nivel.",
        S("dex", "3d6", "cold", "half", ("sphere", 5), 1),
    ),
    C(
        "warding-wind",
        "Warding Wind (Viento protector)",
        _X,
        2,
        "evo",
        "a",
        "self",
        "V",
        "10m",
        "Viento de 10 pies: ensordecidos, terreno difícil y desventaja a los ataques a distancia.",
        conc=True,
    ),
    C(
        "catnap",
        "Catnap (Siesta)",
        _X,
        3,
        "ench",
        "a",
        30,
        "SM",
        "10m",
        "Hasta tres criaturas duermen 10 minutos y ganan un descanso corto.",
    ),
    C(
        "enemies-abound",
        "Enemies Abound (Enemigos por doquier)",
        _X,
        3,
        "ench",
        "a",
        120,
        "VS",
        "1m",
        "Salvación de Inteligencia o ve a todos como enemigos y ataca al azar.",
        S("int"),
        conc=True,
    ),
    C(
        "erupting-earth",
        "Erupting Earth (Erupción de tierra)",
        _X,
        3,
        "trans",
        "a",
        120,
        "VSM",
        "i",
        "Cubo de 20 pies: salvación de Destreza, 3d12 contundente (mitad si salva). +1d12 por nivel.",
        S("dex", "3d12", "bludgeoning", "half", ("cube", 20), 1),
    ),
    C(
        "flame-arrows",
        "Flame Arrows (Flechas flamígeras)",
        _X,
        3,
        "trans",
        "a",
        "touch",
        "VS",
        "1h",
        "Doce piezas de munición hacen 1d6 fuego extra.",
        conc=True,
    ),
    C(
        "life-transference",
        "Life Transference (Transferencia de vida)",
        _X,
        3,
        "necro",
        "a",
        30,
        "VS",
        "i",
        "Recibes 4d8 necrótico y una criatura cura el doble.",
    ),
    C(
        "melfs-minute-meteors",
        "Melf's Minute Meteors (Meteoritos diminutos de Melf)",
        _X,
        3,
        "evo",
        "a",
        "self",
        "VSM",
        "10m",
        "Seis meteoritos: como acción adicional lanzas uno o dos, cada uno 2d6 fuego en 5 pies (salvación de Destreza).",
        conc=True,
    ),
    C(
        "summon-lesser-demons",
        "Summon Lesser Demons (Invocar demonios menores)",
        _X,
        3,
        "conj",
        "a",
        60,
        "VSM",
        "1h",
        "Aparecen demonios menores hostiles a todos.",
        conc=True,
    ),
    C(
        "thunder-step",
        "Thunder Step (Paso atronador)",
        _X,
        3,
        "conj",
        "a",
        90,
        "V",
        "i",
        "Te teletransportas; a 10 pies de donde estabas: salvación de Constitución, 3d10 trueno (mitad si salva).",
        S("con", "3d10", "thunder", "half", ("sphere", 10), 1),
    ),
    C(
        "tidal-wave",
        "Tidal Wave (Maremoto)",
        _X,
        3,
        "conj",
        "a",
        120,
        "VSM",
        "i",
        "Ola: salvación de Destreza, 4d8 contundente y derribado; mitad si salva.",
        S("dex", "4d8", "bludgeoning", "half", ("line", 30)),
    ),
    C(
        "tiny-servant",
        "Tiny Servant (Sirviente diminuto)",
        _X,
        3,
        "trans",
        "1m",
        "touch",
        "VS",
        "8h",
        "Un objeto pequeño cobra vida y te obedece.",
    ),
    C(
        "wall-of-sand",
        "Wall of Sand (Muro de arena)",
        _X,
        3,
        "evo",
        "a",
        90,
        "VSM",
        "10m",
        "Muro de arena que ciega y ralentiza.",
        conc=True,
    ),
    C(
        "wall-of-water",
        "Wall of Water (Muro de agua)",
        _X,
        3,
        "evo",
        "a",
        60,
        "VSM",
        "10m",
        "Muro de agua: terreno difícil, desventaja a ataques a distancia y resistencia al fuego.",
        conc=True,
    ),
    C(
        "charm-monster",
        "Charm Monster (Hechizar monstruo)",
        _X,
        4,
        "ench",
        "a",
        30,
        "VS",
        "1h",
        "Salvación de Sabiduría (ventaja si luchas con él) o queda hechizado.",
        S("wis", estado="charmed"),
    ),
    C(
        "elemental-bane",
        "Elemental Bane (Perdición elemental)",
        _X,
        4,
        "trans",
        "a",
        90,
        "VS",
        "1m",
        "Salvación de Constitución o pierde la resistencia a un tipo y recibe 2d6 extra una vez por turno.",
        S("con"),
        conc=True,
    ),
    C(
        "find-greater-steed",
        "Find Greater Steed (Encontrar corcel superior)",
        _X,
        4,
        "conj",
        "10m",
        30,
        "VS",
        "i",
        "Invocas un corcel poderoso (grifo, pegaso, peryton, tigre dientes de sable…).",
    ),
    C(
        "guardian-of-nature",
        "Guardian of Nature (Guardián de la naturaleza)",
        _X,
        4,
        "trans",
        "b",
        "self",
        "V",
        "1m",
        "Bestia primigenia (ventaja con Fuerza, +1d6 fuerza) o gran árbol (PG temporales, ventaja con Destreza y Sabiduría).",
        conc=True,
    ),
    C(
        "shadow-of-moil",
        "Shadow of Moil (Sombra de Moil)",
        _X,
        4,
        "necro",
        "a",
        "self",
        "VSM",
        "1m",
        "Sombras: resistencia a radiante y quien te golpee recibe 2d8 necrótico.",
        conc=True,
    ),
    C(
        "sickening-radiance",
        "Sickening Radiance (Radiación nauseabunda)",
        _X,
        4,
        "evo",
        "a",
        120,
        "VS",
        "10m",
        "Esfera de 30 pies: salvación de Constitución o 4d10 radiante y un nivel de agotamiento.",
        S("con", "4d10", "radiant", "none", ("sphere", 30)),
        conc=True,
    ),
    C(
        "storm-sphere",
        "Storm Sphere (Esfera de tormenta)",
        _X,
        4,
        "evo",
        "a",
        150,
        "VS",
        "1m",
        "Esfera de 20 pies: salvación de Fuerza o 2d6 contundente; además lanzas rayos 4d6.",
        S("str", "2d6", "bludgeoning", "none", ("sphere", 20), 1),
        conc=True,
    ),
    C(
        "summon-greater-demon",
        "Summon Greater Demon (Invocar demonio mayor)",
        _X,
        4,
        "conj",
        "a",
        60,
        "VSM",
        "1h",
        "Invocas un demonio que obedece mientras no salve Carisma.",
        conc=True,
    ),
    C(
        "vitriolic-sphere",
        "Vitriolic Sphere (Esfera vitriólica)",
        _X,
        4,
        "evo",
        "a",
        150,
        "VSM",
        "i",
        "Esfera de 20 pies: salvación de Destreza, 10d4 ácido y 5d4 más al final de su turno; mitad si salva. +2d4 por nivel.",
        S("dex", "10d4", "acid", "half", ("sphere", 20), 2),
    ),
    C(
        "watery-sphere",
        "Watery Sphere (Esfera acuosa)",
        _X,
        4,
        "conj",
        "a",
        90,
        "VSM",
        "1m",
        "Esfera de agua que atrapa criaturas (salvación de Fuerza) y la mueves.",
        conc=True,
    ),
    C(
        "control-winds",
        "Control Winds (Controlar vientos)",
        _X,
        5,
        "trans",
        "a",
        300,
        "VS",
        "1h",
        "Controlas el viento en un cubo de 100 pies: ráfagas, corriente ascendente o descendente.",
        conc=True,
    ),
    C(
        "danse-macabre",
        "Danse Macabre (Danza macabra)",
        _X,
        5,
        "necro",
        "a",
        60,
        "VS",
        "1h",
        "Hasta cinco cadáveres se vuelven esqueletos o zombis bajo tu control.",
        conc=True,
    ),
    C(
        "dawn",
        "Dawn (Amanecer)",
        _X,
        5,
        "evo",
        "a",
        60,
        "VSM",
        "1m",
        "Cilindro de luz de 30 pies: salvación de Constitución, 4d10 radiante (mitad si salva).",
        S("con", "4d10", "radiant", "half", ("cylinder", 30)),
        conc=True,
    ),
    C(
        "enervation",
        "Enervation (Enervación)",
        _X,
        5,
        "necro",
        "a",
        60,
        "VS",
        "1m",
        "Salvación de Destreza: 4d8 necrótico y te curas la mitad; mitad si salva (2d8). +1d8 por nivel.",
        S("dex", "4d8", "necrotic", "half", None, 1),
        conc=True,
    ),
    C(
        "far-step",
        "Far Step (Paso lejano)",
        _X,
        5,
        "conj",
        "b",
        "self",
        "V",
        "1m",
        "Te teletransportas 60 pies; cada turno, como acción adicional, otra vez.",
        conc=True,
    ),
    C(
        "holy-weapon",
        "Holy Weapon (Arma sagrada)",
        _X,
        5,
        "evo",
        "b",
        "touch",
        "VS",
        "1h",
        "El arma hace 2d8 radiante extra; al terminar estalla y ciega.",
        conc=True,
    ),
    C(
        "immolation",
        "Immolation (Inmolación)",
        _X,
        5,
        "evo",
        "a",
        90,
        "V",
        "1m",
        "Salvación de Destreza: 8d6 fuego (mitad si salva) y sigue ardiendo 4d6 por turno.",
        S("dex", "8d6", "fire", "half"),
        conc=True,
    ),
    C(
        "infernal-calling",
        "Infernal Calling (Llamada infernal)",
        _X,
        5,
        "conj",
        "1m",
        90,
        "VSM",
        "1h",
        "Invocas un diablo que puede no obedecerte.",
        conc=True,
    ),
    C(
        "negative-energy-flood",
        "Negative Energy Flood (Torrente de energía negativa)",
        _X,
        5,
        "necro",
        "a",
        60,
        "VM",
        "i",
        "Salvación de Constitución, 5d12 necrótico (mitad si salva); si muere, se levanta como zombi. Cura a no muertos.",
        S("con", "5d12", "necrotic", "half"),
    ),
    C(
        "skill-empowerment",
        "Skill Empowerment (Potenciar habilidad)",
        _X,
        5,
        "trans",
        "a",
        "touch",
        "VS",
        "1h",
        "Una criatura tiene pericia en una habilidad.",
        conc=True,
    ),
    C(
        "steel-wind-strike",
        "Steel Wind Strike (Golpe de viento de acero)",
        _X,
        5,
        "conj",
        "a",
        30,
        "SM",
        "i",
        "Hasta cinco ataques de conjuro cuerpo a cuerpo, 6d10 fuerza cada uno, y te teletransportas.",
        A("m", "6d10", "force"),
    ),
    C(
        "synaptic-static",
        "Synaptic Static (Estática sináptica)",
        _X,
        5,
        "ench",
        "a",
        120,
        "VS",
        "i",
        "Esfera de 20 pies: salvación de Inteligencia, 8d6 psíquico (mitad si salva) y resta 1d6 a sus tiradas.",
        S("int", "8d6", "psychic", "half", ("sphere", 20)),
    ),
    C(
        "transmute-rock",
        "Transmute Rock (Transmutar roca)",
        _X,
        5,
        "trans",
        "a",
        120,
        "VSM",
        "u",
        "Conviertes roca en barro o barro en roca.",
    ),
    C(
        "maelstrom",
        "Maelstrom (Vorágine)",
        _X,
        5,
        "evo",
        "a",
        120,
        "VSM",
        "1m",
        "Remolino de 30 pies de radio y terreno difícil: quien empieza ahí su turno salva Fuerza o recibe 6d6 contundente y es arrastrado 10 pies hacia el centro.",
        S("str", "6d6", "bludgeoning", "none", ("cylinder", 30)),
        conc=True,
    ),
    C(
        "wall-of-light",
        "Wall of Light (Muro de luz)",
        _X,
        5,
        "evo",
        "a",
        120,
        "VSM",
        "10m",
        "Muro de luz: salvación de Constitución, 4d8 radiante y cegado; mitad si salva.",
        S("con", "4d8", "radiant", "half", ("line", 60), 1, estado="blinded"),
        conc=True,
    ),
    C(
        "wrath-of-nature",
        "Wrath of Nature (Ira de la naturaleza)",
        _X,
        5,
        "evo",
        "a",
        120,
        "VS",
        "1m",
        "La naturaleza ataca en un cubo de 60 pies: árboles, raíces, rocas.",
        conc=True,
    ),
    C(
        "bones-of-the-earth",
        "Bones of the Earth (Huesos de la tierra)",
        _X,
        6,
        "trans",
        "a",
        120,
        "VS",
        "i",
        "Seis pilares de piedra; pueden apresar contra el techo y hacer 6d6 contundente.",
    ),
    C(
        "create-homunculus",
        "Create Homunculus (Crear homúnculo)",
        _X,
        6,
        "trans",
        "1h",
        "touch",
        "VSM",
        "i",
        "Creas un homúnculo leal.",
    ),
    C(
        "druid-grove",
        "Druid Grove (Bosquecillo druídico)",
        _X,
        6,
        "abj",
        "10m",
        "touch",
        "VSM",
        "24h",
        "Proteges una zona natural con niebla, enredaderas y guardianes.",
    ),
    C(
        "investiture-of-flame",
        "Investiture of Flame (Investidura de llama)",
        _X,
        6,
        "trans",
        "a",
        "self",
        "VS",
        "10m",
        "Inmunidad al fuego, quemas a quien te toque y una línea de fuego de 4d8.",
        conc=True,
    ),
    C(
        "investiture-of-ice",
        "Investiture of Ice (Investidura de hielo)",
        _X,
        6,
        "trans",
        "a",
        "self",
        "VS",
        "10m",
        "Inmunidad al frío, hielo bajo tus pies y un cono de 4d6 frío.",
        conc=True,
    ),
    C(
        "investiture-of-stone",
        "Investiture of Stone (Investidura de piedra)",
        _X,
        6,
        "trans",
        "a",
        "self",
        "VS",
        "10m",
        "Resistencia a armas no mágicas, temblor que derriba y atraviesas la tierra.",
        conc=True,
    ),
    C(
        "investiture-of-wind",
        "Investiture of Wind (Investidura de viento)",
        _X,
        6,
        "trans",
        "a",
        "self",
        "VS",
        "10m",
        "Vuelo 60 pies, desventaja a ataques a distancia contra ti y un cubo de viento 2d10.",
        conc=True,
    ),
    C(
        "mental-prison",
        "Mental Prison (Prisión mental)",
        _X,
        6,
        "ill",
        "a",
        60,
        "S",
        "1m",
        "Salvación de Inteligencia: 5d10 psíquico (mitad si salva) y queda encerrado en una ilusión.",
        S("int", "5d10", "psychic", "half"),
        conc=True,
    ),
    C(
        "primordial-ward",
        "Primordial Ward (Custodia primordial)",
        _X,
        6,
        "abj",
        "a",
        "self",
        "VS",
        "1m",
        "Resistencia a ácido, frío, fuego, rayo y trueno; puedes cambiarla por inmunidad una vez.",
        conc=True,
    ),
    C(
        "scatter",
        "Scatter (Dispersar)",
        _X,
        6,
        "conj",
        "a",
        30,
        "V",
        "i",
        "Teletransportas hasta cinco criaturas (salvación de Sabiduría para las no voluntarias).",
    ),
    C(
        "soul-cage",
        "Soul Cage (Jaula de almas)",
        _X,
        6,
        "necro",
        "r",
        60,
        "VSM",
        "8h",
        "Atrapas el alma de un humanoide que muere y la usas para curarte, preguntar o ganar ventaja.",
    ),
    C(
        "tensers-transformation",
        "Tenser's Transformation (Transformación de Tenser)",
        _X,
        6,
        "trans",
        "a",
        "self",
        "VSM",
        "10m",
        "Ganas PG temporales, competencias, dos ataques y 2d12 fuerza extra con armas; no puedes lanzar conjuros.",
        conc=True,
    ),
    C(
        "crown-of-stars",
        "Crown of Stars (Corona de estrellas)",
        _X,
        7,
        "evo",
        "a",
        "self",
        "VS",
        "1h",
        "Siete motas de luz: como acción adicional lanzas una, ataque de conjuro 4d12 radiante.",
    ),
    C(
        "power-word-pain",
        "Power Word Pain (Palabra de poder dolor)",
        _X,
        7,
        "ench",
        "a",
        60,
        "V",
        "i",
        "Una criatura con 100 PG o menos queda dolorida: velocidad 10, desventaja y le cuesta lanzar.",
    ),
    C(
        "temple-of-the-gods",
        "Temple of the Gods (Templo de los dioses)",
        _X,
        7,
        "conj",
        "1h",
        120,
        "VSM",
        "24h",
        "Creas un templo que repele a ciertas criaturas y mejora la curación.",
    ),
    C(
        "whirlwind",
        "Whirlwind (Torbellino)",
        _X,
        7,
        "evo",
        "a",
        300,
        "VM",
        "1m",
        "Torbellino de 10 pies: salvación de Destreza, 10d6 contundente (mitad si salva) y puede atrapar.",
        S("dex", "10d6", "bludgeoning", "half", ("cylinder", 10)),
        conc=True,
    ),
    C(
        "abi-dalzims-horrid-wilting",
        "Abi-Dalzim's Horrid Wilting (Marchitamiento horrible de Abi-Dalzim)",
        _X,
        8,
        "necro",
        "a",
        150,
        "VSM",
        "i",
        "Cubo de 30 pies: salvación de Constitución, 12d8 necrótico (mitad si salva).",
        S("con", "12d8", "necrotic", "half", ("cube", 30)),
    ),
    C(
        "illusory-dragon",
        "Illusory Dragon (Dragón ilusorio)",
        _X,
        8,
        "ill",
        "a",
        120,
        "S",
        "1m",
        "Un dragón ilusorio asusta y exhala 7d6 de un tipo (salvación de Inteligencia).",
        conc=True,
    ),
    C(
        "maddening-darkness",
        "Maddening Darkness (Oscuridad enloquecedora)",
        _X,
        8,
        "evo",
        "a",
        150,
        "VM",
        "10m",
        "Esfera de oscuridad de 60 pies: salvación de Sabiduría, 8d8 psíquico (mitad si salva).",
        S("wis", "8d8", "psychic", "half", ("sphere", 60)),
        conc=True,
    ),
    C(
        "mighty-fortress",
        "Mighty Fortress (Fortaleza poderosa)",
        _X,
        8,
        "conj",
        "1m",
        "1mi",
        "VSM",
        "i",
        "Levantas una fortaleza de piedra con sirvientes, que se deshace a los siete días.",
    ),
    C(
        "invulnerability",
        "Invulnerability (Invulnerabilidad)",
        _X,
        9,
        "abj",
        "a",
        "self",
        "VSM",
        "10m",
        "Inmunidad a todo daño.",
        conc=True,
    ),
    C(
        "mass-polymorph",
        "Mass Polymorph (Polimorfar en masa)",
        _X,
        9,
        "trans",
        "a",
        120,
        "VSM",
        "1h",
        "Hasta diez criaturas se transforman en bestias (salvación de Sabiduría las no voluntarias).",
        conc=True,
    ),
    C(
        "psychic-scream",
        "Psychic Scream (Grito psíquico)",
        _X,
        9,
        "ench",
        "a",
        90,
        "S",
        "i",
        "Hasta diez criaturas: salvación de Inteligencia, 14d6 psíquico y aturdidas; mitad si salvan.",
        S("int", "14d6", "psychic", "half", estado="stunned"),
    ),
]

# --------------------------------------------------------------------------
# Caldero de Tasha para todo
# --------------------------------------------------------------------------
_T = TCE
_TCE: list[Conjuro] = [
    C(
        "booming-blade",
        "Booming Blade (Filo atronador)",
        _T,
        0,
        "evo",
        "a",
        "self",
        "SM",
        "1r",
        "Atacas con tu arma; si impactas, el objetivo queda envuelto: si se mueve, 1d8 trueno. Sube con el nivel.",
    ),
    C(
        "green-flame-blade",
        "Green-Flame Blade (Filo de llama verde)",
        _T,
        0,
        "evo",
        "a",
        "self",
        "SM",
        "i",
        "Atacas con tu arma; si impactas, el fuego salta a otra criatura a 5 pies (tu modificador de fuego). Sube con el nivel.",
    ),
    C(
        "lightning-lure",
        "Lightning Lure (Atracción relampagueante)",
        _T,
        0,
        "evo",
        "a",
        "self",
        "V",
        "i",
        "A 15 pies: salvación de Fuerza o te lo acercas 10 pies y, si queda a 5 pies, 1d8 rayo.",
        S("str", "1d8", "lightning", "none"),
    ),
    C(
        "mind-sliver",
        "Mind Sliver (Astilla mental)",
        _T,
        0,
        "ench",
        "a",
        60,
        "V",
        "1r",
        "Salvación de Inteligencia o 1d6 psíquico y resta 1d4 a su siguiente salvación.",
        S("int", "1d6", "psychic", "none"),
    ),
    C(
        "sword-burst",
        "Sword Burst (Estallido de espadas)",
        _T,
        0,
        "conj",
        "a",
        "self",
        "V",
        "i",
        "Todos a 5 pies salvan Destreza o 1d6 fuerza.",
        S("dex", "1d6", "force", "none", ("sphere", 5)),
    ),
    C(
        "tashas-caustic-brew",
        "Tasha's Caustic Brew (Brebaje cáustico de Tasha)",
        _T,
        1,
        "evo",
        "a",
        "self",
        "VSM",
        "1m",
        "Línea de 30 pies: salvación de Destreza o 2d4 ácido al empezar cada turno hasta limpiarse. +2d4 por nivel.",
        S("dex", "2d4", "acid", "none", ("line", 30), 2),
        conc=True,
    ),
    C(
        "tashas-mind-whip",
        "Tasha's Mind Whip (Látigo mental de Tasha)",
        _T,
        2,
        "ench",
        "a",
        90,
        "V",
        "1r",
        "Salvación de Inteligencia: 3d6 psíquico y en su turno solo puede moverse, actuar o usar acción adicional; mitad si salva.",
        S("int", "3d6", "psychic", "half"),
    ),
    C(
        "summon-beast",
        "Summon Beast (Invocar bestia)",
        _T,
        2,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu bestial (aire, tierra o agua) que actúa en tu turno.",
        conc=True,
    ),
    C(
        "intellect-fortress",
        "Intellect Fortress (Fortaleza intelectual)",
        _T,
        3,
        "abj",
        "a",
        30,
        "V",
        "1h",
        "Resistencia a psíquico y ventaja en salvaciones de Inteligencia, Sabiduría y Carisma.",
        conc=True,
    ),
    C(
        "spirit-shroud",
        "Spirit Shroud (Sudario espiritual)",
        _T,
        3,
        "necro",
        "b",
        "self",
        "VS",
        "1m",
        "Tus impactos a 10 pies hacen 1d8 radiante, necrótico o frío extra y el objetivo no se cura.",
        conc=True,
    ),
    C(
        "summon-fey",
        "Summon Fey (Invocar feérico)",
        _T,
        3,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu feérico (furioso, alegre o engañoso).",
        conc=True,
    ),
    C(
        "summon-shadowspawn",
        "Summon Shadowspawn (Invocar engendro de las sombras)",
        _T,
        3,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu de sombra (furia, desesperación o miedo).",
        conc=True,
    ),
    C(
        "summon-undead",
        "Summon Undead (Invocar muerto viviente)",
        _T,
        3,
        "necro",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu no muerto (fantasmal, pútrido o esquelético).",
        conc=True,
    ),
    C(
        "summon-aberration",
        "Summon Aberration (Invocar aberración)",
        _T,
        4,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu aberrante (contemplador, slaad o primigenio).",
        conc=True,
    ),
    C(
        "summon-construct",
        "Summon Construct (Invocar constructo)",
        _T,
        4,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu de constructo (arcilla, metal o piedra).",
        conc=True,
    ),
    C(
        "summon-elemental",
        "Summon Elemental (Invocar elemental)",
        _T,
        4,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu elemental (aire, tierra, fuego o agua).",
        conc=True,
    ),
    C(
        "summon-celestial",
        "Summon Celestial (Invocar celestial)",
        _T,
        5,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu celestial (vengador o defensor).",
        conc=True,
    ),
    C(
        "summon-fiend",
        "Summon Fiend (Invocar infernal)",
        _T,
        6,
        "conj",
        "a",
        90,
        "VSM",
        "1h",
        "Invocas un espíritu infernal (demonio, diablo o yugoloth).",
        conc=True,
    ),
    C(
        "tashas-otherworldly-guise",
        "Tasha's Otherworldly Guise (Aspecto sobrenatural de Tasha)",
        _T,
        6,
        "trans",
        "b",
        "self",
        "VSM",
        "1m",
        "Inmunidades, vuelo 40 pies, +2 a la CA y dos ataques mágicos con tu característica de conjuro.",
        conc=True,
    ),
    C(
        "dream-of-the-blue-veil",
        "Dream of the Blue Veil (Sueño del velo azul)",
        _T,
        7,
        "conj",
        "10m",
        20,
        "VSM",
        "6h",
        "Tú y hasta ocho criaturas viajan en sueños a otro mundo del Plano Material.",
    ),
    C(
        "blade-of-disaster",
        "Blade of Disaster (Hoja del desastre)",
        _T,
        9,
        "conj",
        "b",
        60,
        "VS",
        "1m",
        "Una grieta con forma de hoja ataca dos veces por turno: 4d12 fuerza, crítico con 18-20.",
        A("m", "4d12", "force"),
        conc=True,
    ),
]

TODOS: list[Conjuro] = [*_PHB, *_XGE, *_TCE]


def escribir_conjuros(conjuros: list[Conjuro]) -> list[Path]:
    from dnd5e_srd_data.schema.spell import Spell

    vistos: set[str] = set()
    escritos: list[Path] = []
    for c in conjuros:
        if c.slug in vistos:
            raise ValueError(f"conjuro repetido: {c.slug}")
        vistos.add(c.slug)
        path = SPELLS / f"{c.slug}.json"
        if path.exists():
            previo = json.loads(path.read_text(encoding="utf-8"))
            if (previo.get("provenance") or {}).get("source") != "homebrew":
                raise ValueError(f"{c.slug} pisaría un conjuro del SRD")
        spell = Spell.model_validate(
            _fingir_muerte(_hoja_del_desastre(_invocacion(_mejora(_marca(_documento(c))))))
        )
        path.write_text(
            json.dumps(spell.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        escritos.append(path)
    return escritos


def main() -> None:
    escritos = escribir_conjuros(TODOS)
    print(f"[conjuros-2014] {len(escritos)} conjuros escritos")


if __name__ == "__main__":
    main()
