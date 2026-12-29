"""Genera ``dnd5e_srd_data/listas_conjuros.json``: qué conjuros tiene cada clase
y cuántos trucos y conjuros conoce o prepara por nivel, en 2014 y 2024.

* Conjuros del SRD (5.1 y 5.2) y cantidades por nivel: de
  `5e-database <https://github.com/5e-bits/5e-database>`_ (MIT), que guarda el
  SRD en JSON.
* Conjuros 2014 fuera del SRD (Manual del Jugador, Xanathar, Tasha, Costa de
  la Espada, Fizban, Strixhaven), la lista ampliada de Tasha y la del
  artífice: cargadas a mano desde los libros (solo a qué clase pertenece cada
  conjuro, un dato de juego).
* Conjuros que da cada subclase 2014: ``contenido_2014/conjuros_subclase.py``.

Ejecutar desde ``packages/dnd5e-srd-data``::

    git clone --depth 1 https://github.com/5e-bits/5e-database.git /tmp/5e-database
    uv run python -m tools.listas_conjuros /tmp/5e-database

Para sumar o sacar un conjuro de las tablas de acá sin bajar 5e-database::

    uv run python -m tools.listas_conjuros --ajustar
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from tools.contenido_2014.conjuros_subclase import CONJUROS_SUBCLASE_2014

SALIDA = Path(__file__).resolve().parents[1] / "src" / "dnd5e_srd_data" / "listas_conjuros.json"

# 5e-database usa algunos slugs distintos de los del corpus.
_ALIAS_2014 = {"feeblemind": "befuddlement"}

_INVESTIDURAS = [
    "investiture-of-flame",
    "investiture-of-ice",
    "investiture-of-stone",
    "investiture-of-wind",
]

# Conjuros 2014 que no están en el SRD 5.1, por clase.
FUERA_DEL_SRD_2014: dict[str, list[str]] = {
    "bard": [
        "blade-ward",
        "friends",
        "thunderclap",
        "dissonant-whispers",
        "earth-tremor",
        "silvery-barbs",
        "cloud-of-daggers",
        "crown-of-madness",
        "phantasmal-force",
        "pyrotechnics",
        "skywrite",
        "warding-wind",
        "borrowed-knowledge",
        "kinetic-jaunt",
        "nathairs-mischief",
        "catnap",
        "enemies-abound",
        "intellect-fortress",
        "charm-monster",
        "raulothims-psychic-lance",
        "skill-empowerment",
        "synaptic-static",
        "dream-of-the-blue-veil",
        "befuddlement",
        "mass-polymorph",
        "power-word-heal",
        "psychic-scream",
        "feign-death",
    ],
    "cleric": [
        "toll-the-dead",
        "word-of-radiance",
        "ceremony",
        "borrowed-knowledge",
        "aura-of-vitality",
        "life-transference",
        "spirit-shroud",
        "aura-of-life",
        "aura-of-purity",
        "dawn",
        "holy-weapon",
        "summon-celestial",
        "temple-of-the-gods",
        "power-word-heal",
        "feign-death",
    ],
    "druid": [
        "control-flames",
        "create-bonfire",
        "frostbite",
        "gust",
        "infestation",
        "magic-stone",
        "mold-earth",
        "primal-savagery",
        "shape-water",
        "thorn-whip",
        "thunderclap",
        "absorb-elements",
        "beast-bond",
        "earth-tremor",
        "ice-knife",
        "snare",
        "beast-sense",
        "dust-devil",
        "earthbind",
        "healing-spirit",
        "skywrite",
        "summon-beast",
        "warding-wind",
        "wither-and-bloom",
        "aura-of-vitality",
        "elemental-weapon",
        "erupting-earth",
        "flame-arrows",
        "summon-fey",
        "tidal-wave",
        "wall-of-water",
        "charm-monster",
        "elemental-bane",
        "grasping-vine",
        "guardian-of-nature",
        "summon-elemental",
        "watery-sphere",
        "control-winds",
        "summon-draconic-spirit",
        "transmute-rock",
        "wrath-of-nature",
        "bones-of-the-earth",
        "druid-grove",
        "primordial-ward",
        *_INVESTIDURAS,
        "draconic-transformation",
        "whirlwind",
        "befuddlement",
        "tsunami",
        "feign-death",
        "maelstrom",
    ],
    "paladin": [
        "ceremony",
        "compelled-duel",
        "searing-smite",
        "thunderous-smite",
        "wrathful-smite",
        "aura-of-vitality",
        "blinding-smite",
        "crusaders-mantle",
        "elemental-weapon",
        "spirit-shroud",
        "aura-of-life",
        "aura-of-purity",
        "find-greater-steed",
        "staggering-smite",
        "banishing-smite",
        "circle-of-power",
        "destructive-wave",
        "holy-weapon",
        "summon-celestial",
    ],
    "ranger": [
        "absorb-elements",
        "beast-bond",
        "ensnaring-strike",
        "hail-of-thorns",
        "searing-smite",
        "snare",
        "zephyr-strike",
        "beast-sense",
        "cordon-of-arrows",
        "healing-spirit",
        "summon-beast",
        "ashardalons-stride",
        "conjure-barrage",
        "elemental-weapon",
        "flame-arrows",
        "lightning-arrow",
        "summon-fey",
        "grasping-vine",
        "guardian-of-nature",
        "summon-elemental",
        "conjure-volley",
        "steel-wind-strike",
        "swift-quiver",
        "wrath-of-nature",
    ],
    "sorcerer": [
        "blade-ward",
        "booming-blade",
        "control-flames",
        "create-bonfire",
        "friends",
        "frostbite",
        "green-flame-blade",
        "gust",
        "infestation",
        "lightning-lure",
        "mind-sliver",
        "mold-earth",
        "shape-water",
        "sword-burst",
        "thunderclap",
        "absorb-elements",
        "catapult",
        "chaos-bolt",
        "chromatic-orb",
        "earth-tremor",
        "ice-knife",
        "ray-of-sickness",
        "silvery-barbs",
        "tashas-caustic-brew",
        "witch-bolt",
        "aganazzars-scorcher",
        "cloud-of-daggers",
        "crown-of-madness",
        "dragons-breath",
        "dust-devil",
        "earthbind",
        "kinetic-jaunt",
        "maximilians-earthen-grasp",
        "mind-spike",
        "nathairs-mischief",
        "phantasmal-force",
        "pyrotechnics",
        "rimes-binding-ice",
        "shadow-blade",
        "snillocs-snowball-swarm",
        "tashas-mind-whip",
        "vortex-warp",
        "warding-wind",
        "wither-and-bloom",
        "ashardalons-stride",
        "catnap",
        "enemies-abound",
        "erupting-earth",
        "flame-arrows",
        "intellect-fortress",
        "melfs-minute-meteors",
        "thunder-step",
        "tidal-wave",
        "wall-of-water",
        "charm-monster",
        "raulothims-psychic-lance",
        "sickening-radiance",
        "storm-sphere",
        "vitriolic-sphere",
        "watery-sphere",
        "control-winds",
        "enervation",
        "far-step",
        "immolation",
        "skill-empowerment",
        "summon-draconic-spirit",
        "synaptic-static",
        "wall-of-light",
        "fizbans-platinum-shield",
        "mental-prison",
        "scatter",
        "tashas-otherworldly-guise",
        *_INVESTIDURAS,
        "crown-of-stars",
        "draconic-transformation",
        "dream-of-the-blue-veil",
        "power-word-pain",
        "whirlwind",
        "abi-dalzims-horrid-wilting",
        "blade-of-disaster",
        "mass-polymorph",
        "psychic-scream",
        "arcane-gate",
    ],
    "warlock": [
        "blade-ward",
        "booming-blade",
        "create-bonfire",
        "friends",
        "frostbite",
        "green-flame-blade",
        "infestation",
        "lightning-lure",
        "magic-stone",
        "mind-sliver",
        "sword-burst",
        "thunderclap",
        "toll-the-dead",
        "armor-of-agathys",
        "arms-of-hadar",
        "cause-fear",
        "hex",
        "witch-bolt",
        "borrowed-knowledge",
        "cloud-of-daggers",
        "crown-of-madness",
        "earthbind",
        "mind-spike",
        "shadow-blade",
        "enemies-abound",
        "hunger-of-hadar",
        "intellect-fortress",
        "spirit-shroud",
        "summon-fey",
        "summon-lesser-demons",
        "summon-shadowspawn",
        "summon-undead",
        "thunder-step",
        "charm-monster",
        "elemental-bane",
        "raulothims-psychic-lance",
        "shadow-of-moil",
        "sickening-radiance",
        "summon-aberration",
        "summon-greater-demon",
        "danse-macabre",
        "enervation",
        "far-step",
        "infernal-calling",
        "negative-energy-flood",
        "synaptic-static",
        "wall-of-light",
        "mental-prison",
        "scatter",
        "soul-cage",
        "summon-fiend",
        "tashas-otherworldly-guise",
        *_INVESTIDURAS,
        "crown-of-stars",
        "dream-of-the-blue-veil",
        "power-word-pain",
        "befuddlement",
        "maddening-darkness",
        "blade-of-disaster",
        "psychic-scream",
        "arcane-gate",
    ],
    "wizard": [
        "blade-ward",
        "booming-blade",
        "control-flames",
        "create-bonfire",
        "friends",
        "frostbite",
        "green-flame-blade",
        "gust",
        "infestation",
        "lightning-lure",
        "mind-sliver",
        "mold-earth",
        "shape-water",
        "sword-burst",
        "thunderclap",
        "toll-the-dead",
        "absorb-elements",
        "catapult",
        "cause-fear",
        "chromatic-orb",
        "earth-tremor",
        "ice-knife",
        "ray-of-sickness",
        "silvery-barbs",
        "snare",
        "tashas-caustic-brew",
        "witch-bolt",
        "aganazzars-scorcher",
        "borrowed-knowledge",
        "cloud-of-daggers",
        "crown-of-madness",
        "dragons-breath",
        "dust-devil",
        "earthbind",
        "kinetic-jaunt",
        "maximilians-earthen-grasp",
        "mind-spike",
        "nathairs-mischief",
        "phantasmal-force",
        "pyrotechnics",
        "rimes-binding-ice",
        "shadow-blade",
        "skywrite",
        "snillocs-snowball-swarm",
        "tashas-mind-whip",
        "vortex-warp",
        "warding-wind",
        "wither-and-bloom",
        "ashardalons-stride",
        "catnap",
        "enemies-abound",
        "erupting-earth",
        "flame-arrows",
        "intellect-fortress",
        "life-transference",
        "melfs-minute-meteors",
        "spirit-shroud",
        "summon-fey",
        "summon-lesser-demons",
        "summon-shadowspawn",
        "summon-undead",
        "thunder-step",
        "tidal-wave",
        "tiny-servant",
        "wall-of-sand",
        "wall-of-water",
        "charm-monster",
        "elemental-bane",
        "raulothims-psychic-lance",
        "sickening-radiance",
        "storm-sphere",
        "summon-aberration",
        "summon-construct",
        "summon-elemental",
        "summon-greater-demon",
        "vitriolic-sphere",
        "watery-sphere",
        "control-winds",
        "danse-macabre",
        "dawn",
        "enervation",
        "far-step",
        "immolation",
        "infernal-calling",
        "negative-energy-flood",
        "skill-empowerment",
        "steel-wind-strike",
        "summon-draconic-spirit",
        "synaptic-static",
        "transmute-rock",
        "wall-of-light",
        "create-homunculus",
        "fizbans-platinum-shield",
        "mental-prison",
        "scatter",
        "soul-cage",
        "summon-fiend",
        "tashas-otherworldly-guise",
        "tensers-transformation",
        *_INVESTIDURAS,
        "crown-of-stars",
        "draconic-transformation",
        "dream-of-the-blue-veil",
        "power-word-pain",
        "whirlwind",
        "abi-dalzims-horrid-wilting",
        "illusory-dragon",
        "maddening-darkness",
        "mighty-fortress",
        "telepathy",
        "blade-of-disaster",
        "invulnerability",
        "mass-polymorph",
        "psychic-scream",
        "arcane-gate",
        "feign-death",
    ],
}

# Caldero de Tasha, "listas de conjuros ampliadas": conjuros del SRD que Tasha
# suma a cada clase (rasgo opcional; Nat20 lo da por usado, como D&D Beyond).
AMPLIADA_TASHA_2014: dict[str, list[str]] = {
    "bard": [
        "color-spray",
        "command",
        "aid",
        "enlarge-reduce",
        "mirror-image",
        "mass-healing-word",
        "slow",
        "phantasmal-killer",
        "telepathic-bond",
        "heroes-feast",
        "prismatic-spray",
        "antipathy-sympathy",
        "prismatic-wall",
    ],
    "cleric": ["sunbeam", "sunburst"],
    "druid": [
        "protection-from-evil-and-good",
        "augury",
        "continual-flame",
        "enlarge-reduce",
        "revivify",
        "divination",
        "fire-shield",
        "cone-of-cold",
        "flesh-to-stone",
        "symbol",
        "incendiary-cloud",
        "foresight",
    ],
    "paladin": ["gentle-repose", "prayer-of-healing", "warding-bond"],
    "ranger": [
        "entangle",
        "aid",
        "enhance-ability",
        "gust-of-wind",
        "magic-weapon",
        "meld-into-stone",
        "revivify",
        "dominate-beast",
        "greater-restoration",
    ],
    "sorcerer": [
        "grease",
        "flame-blade",
        "flaming-sphere",
        "magic-weapon",
        "vampiric-touch",
        "fire-shield",
        "arcane-hand",
        "flesh-to-stone",
        "freezing-sphere",
        "demiplane",
    ],
    "warlock": [
        "mislead",
        "planar-binding",
        "scrying",
        "teleportation-circle",
        "gate",
        "weird",
    ],
    "wizard": ["augury", "enhance-ability", "speak-with-dead", "divination"],
}

# Lo que 5e-database trae distinto de las listas del Manual del Jugador 2014.
AGREGAR_SRD_2014: dict[str, list[str]] = {
    "bard": ["faerie-fire"],
    "cleric": ["divination"],
    "druid": ["meld-into-stone"],
    # El Castigo marcador del SRD (shining-smite) y el del Manual son el mismo
    # conjuro: en la lista queda uno (ver ``DUPLICADOS_2014``).
    "paladin": ["branding-smite"],
}
QUITAR_SRD_2014: dict[str, list[str]] = {
    "cleric": ["arcane-eye"],
    "druid": ["create-food-and-water"],
    "paladin": ["shining-smite"],
}

# Caldero de Tasha: la lista completa del artífice.
ARTIFICE_2014: list[str] = [
    "acid-splash",
    "booming-blade",
    "create-bonfire",
    "dancing-lights",
    "fire-bolt",
    "frostbite",
    "green-flame-blade",
    "guidance",
    "light",
    "lightning-lure",
    "mage-hand",
    "magic-stone",
    "mending",
    "message",
    "poison-spray",
    "prestidigitation",
    "ray-of-frost",
    "resistance",
    "shocking-grasp",
    "spare-the-dying",
    "sword-burst",
    "thorn-whip",
    "thunderclap",
    "absorb-elements",
    "alarm",
    "catapult",
    "cure-wounds",
    "detect-magic",
    "disguise-self",
    "expeditious-retreat",
    "faerie-fire",
    "false-life",
    "feather-fall",
    "grease",
    "identify",
    "jump",
    "longstrider",
    "purify-food-and-drink",
    "sanctuary",
    "snare",
    "tashas-caustic-brew",
    "aid",
    "alter-self",
    "arcane-lock",
    "blur",
    "continual-flame",
    "darkvision",
    "enhance-ability",
    "enlarge-reduce",
    "heat-metal",
    "invisibility",
    "kinetic-jaunt",
    "lesser-restoration",
    "levitate",
    "magic-mouth",
    "magic-weapon",
    "protection-from-poison",
    "pyrotechnics",
    "rope-trick",
    "see-invisibility",
    "skywrite",
    "spider-climb",
    "vortex-warp",
    "web",
    "ashardalons-stride",
    "blink",
    "catnap",
    "create-food-and-water",
    "dispel-magic",
    "elemental-weapon",
    "flame-arrows",
    "fly",
    "glyph-of-warding",
    "haste",
    "intellect-fortress",
    "protection-from-energy",
    "revivify",
    "tiny-servant",
    "water-breathing",
    "water-walk",
    "arcane-eye",
    "elemental-bane",
    "fabricate",
    "faithful-hound",
    "freedom-of-movement",
    "private-sanctum",
    "resilient-sphere",
    "secret-chest",
    "stone-shape",
    "stoneskin",
    "summon-construct",
    "animate-objects",
    "arcane-hand",
    "creation",
    "greater-restoration",
    "skill-empowerment",
    "transmute-rock",
    "wall-of-stone",
]

# Cuántos conoce o prepara cada clase. "conocidos": tabla de conjuros conocidos;
# "preparados": modificador + nivel (o medio nivel) de la clase, mínimo 1.
_PREPARA_2014 = {
    "cleric": "nivel",
    "druid": "nivel",
    "wizard": "nivel",
    "paladin": "mitad",
    "artificer": "mitad",
}

# Artífice (Tasha): trucos conocidos por nivel.
_TRUCOS_ARTIFICE = {1: 2, 10: 3, 14: 4}
# Caballero arcano y embaucador arcano (Manual del Jugador): conjuros conocidos
# desde el nivel 3 de la clase; trucos 2 (caballero) o 3 (embaucador), +1 en 10.
_CONOCIDOS_TERCIO = {3: 3, 4: 4, 7: 5, 8: 6, 10: 7, 11: 8, 13: 9, 14: 10, 16: 11, 19: 12, 20: 13}


def _escalonado(tabla: dict[int, int]) -> list[int]:
    out, actual = [], 0
    for nivel in range(1, 21):
        actual = tabla.get(nivel, actual)
        out.append(actual)
    return out


def _niveles(db: Path, edicion: str) -> dict[str, dict[str, list[int]]]:
    datos = json.loads((db / "src" / edicion / "en" / "5e-SRD-Levels.json").read_text())
    out: dict[str, dict[str, list[int]]] = {}
    for fila in datos:
        if fila.get("subclass") or "spellcasting" not in fila:
            continue
        clase, nivel, sc = fila["class"]["index"], fila["level"], fila["spellcasting"]
        tabla = out.setdefault(clase, {})
        for campo, nombre in (
            ("cantrips_known", "trucos"),
            ("spells_known", "conocidos"),
            ("prepared_spells", "preparados"),
        ):
            if campo in sc:
                tabla.setdefault(nombre, [0] * 20)[nivel - 1] = sc[campo]
    return out


def _listas_srd(db: Path, edicion: str, alias: dict[str, str]) -> dict[str, set[str]]:
    datos = json.loads((db / "src" / edicion / "en" / "5e-SRD-Spells.json").read_text())
    listas: dict[str, set[str]] = {}
    for sp in datos:
        slug = alias.get(sp["index"], sp["index"])
        for c in sp.get("classes", []):
            listas.setdefault(c["index"], set()).add(slug)
    return listas


def _completar_2014(listas: dict[str, set[str]]) -> dict[str, set[str]]:
    """Suma a las listas del SRD lo de los libros y corrige sus errores."""
    for clase, malos in QUITAR_SRD_2014.items():
        listas.setdefault(clase, set()).difference_update(malos)
    for tabla in (FUERA_DEL_SRD_2014, AMPLIADA_TASHA_2014, AGREGAR_SRD_2014):
        for clase, extra in tabla.items():
            listas.setdefault(clase, set()).update(extra)
    listas["artificer"] = set(ARTIFICE_2014)
    return listas


def ajustar() -> None:
    """Aplica las tablas de este archivo al JSON ya generado (no necesita
    5e-database). No saca lo que se borre de las tablas de los libros: para
    eso está ``QUITAR_SRD_2014`` o generar de nuevo."""
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    listas = {c: set(s) for c, s in datos["2014"]["listas"].items()}
    datos["2014"]["listas"] = {c: sorted(s) for c, s in _completar_2014(listas).items()}
    datos["2014"]["subclases"] = CONJUROS_SUBCLASE_2014
    _escribir(datos)


def _escribir(datos: dict[str, object]) -> None:
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"escrito {SALIDA}")


def generar(db: Path) -> dict[str, object]:
    salida: dict[str, object] = {}
    # ---- 2014
    listas = _completar_2014(_listas_srd(db, "2014", _ALIAS_2014))
    niveles = _niveles(db, "2014")
    cantidades: dict[str, dict[str, object]] = {}
    for clase, tabla in niveles.items():
        fila: dict[str, object] = {"trucos": tabla.get("trucos", [0] * 20)}
        if clase in _PREPARA_2014:
            fila["preparados"] = _PREPARA_2014[clase]
        elif "conocidos" in tabla:
            fila["conocidos"] = tabla["conocidos"]
        cantidades[clase] = fila
    cantidades["artificer"] = {"trucos": _escalonado(_TRUCOS_ARTIFICE), "preparados": "mitad"}
    tercio = _escalonado(_CONOCIDOS_TERCIO)
    cantidades["eldritch-knight"] = {
        "lista": "wizard",
        "trucos": _escalonado({3: 2, 10: 3}),
        "conocidos": tercio,
    }
    cantidades["arcane-trickster"] = {
        "lista": "wizard",
        "trucos": _escalonado({3: 3, 10: 4}),
        "conocidos": tercio,
    }
    salida["2014"] = {
        "listas": {c: sorted(s) for c, s in sorted(listas.items())},
        "cantidades": cantidades,
        "subclases": CONJUROS_SUBCLASE_2014,
    }
    # ---- 2024
    listas24 = _listas_srd(db, "2024", {"floating-disk": "tensers-floating-disk"})
    # Vigor arcano (SRD 5.2): hechicero y mago; 5e-database no lo tiene.
    for clase in ("sorcerer", "wizard"):
        listas24.setdefault(clase, set()).add("arcane-vigor")
    # El corpus 2024 no trae Cuchillo de hielo.
    for lista in listas24.values():
        lista.discard("ice-knife")
    niveles24 = _niveles(db, "2024")
    cant24 = {
        c: {"trucos": t.get("trucos", [0] * 20), "preparados_tabla": t["preparados"]}
        for c, t in niveles24.items()
        if "preparados" in t
    }
    salida["2024"] = {
        "listas": {c: sorted(s) for c, s in sorted(listas24.items())},
        "cantidades": cant24,
    }
    return salida


def main() -> None:
    if "--ajustar" in sys.argv:
        ajustar()
        return
    _escribir(generar(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/5e-database")))


if __name__ == "__main__":
    main()
