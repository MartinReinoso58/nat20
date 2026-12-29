# ruff: noqa: E501  (tablas de datos, una subclase por línea)
"""Conjuros que cada subclase 2014 da o suma a la lista de su clase.

Solo datos de juego (qué conjuro, a qué nivel), revisados contra los libros en
español. ``tools/listas_conjuros.py`` los escribe en ``listas_conjuros.json``
(``2014`` -> ``subclases``) y ``dnd5e_srd_data.listas_conjuros`` los lee.

* ``siempre``: nivel de la CLASE -> conjuros que el personaje tiene siempre
  preparados (o conoce, si su clase conoce conjuros) sin contar en su límite.
* ``amplia``: nivel del CONJURO -> conjuros que se suman a la lista de la clase
  y se eligen como cualquier otro (los patrones del brujo).
* ``variantes``: lo mismo, según una elección (el terreno, el tipo de genio).

El libro en español del Asesino de monstruos repite por error la tabla del
Caminante del horizonte: acá va la del original. Lo mismo con el truco Astilla
mental de la Mente aberrante, que la traducción dejó afuera.
"""

from __future__ import annotations

from typing import Any


def _filas(texto: str) -> dict[str, list[str]]:
    """``"1: bless, cure-wounds; 3: ..."`` -> nivel -> slugs."""
    filas: dict[str, list[str]] = {}
    for fila in texto.split(";"):
        nivel, _, slugs = fila.partition(":")
        filas[nivel.strip()] = [s.strip() for s in slugs.split(",")]
    return filas


_SIEMPRE: dict[str, dict[str, str]] = {
    "artificer": {
        "alchemist": "3: healing-word, ray-of-sickness; 5: flaming-sphere, acid-arrow; 9: gaseous-form, mass-healing-word; 13: blight, death-ward; 17: cloudkill, raise-dead",
        "armorer": "3: magic-missile, thunderwave; 5: mirror-image, shatter; 9: hypnotic-pattern, lightning-bolt; 13: fire-shield, greater-invisibility; 17: passwall, wall-of-force",
        "artillerist": "3: shield, thunderwave; 5: scorching-ray, shatter; 9: fireball, wind-wall; 13: ice-storm, wall-of-fire; 17: cone-of-cold, wall-of-force",
        "battle-smith": "3: heroism, shield; 5: branding-smite, warding-bond; 9: aura-of-vitality, conjure-barrage; 13: aura-of-purity, fire-shield; 17: banishing-smite, mass-cure-wounds",
    },
    "cleric": {
        "arcana-domain": "1: detect-magic, magic-missile; 3: magic-weapon, arcanists-magic-aura; 5: dispel-magic, magic-circle; 7: arcane-eye, secret-chest; 9: planar-binding, teleportation-circle",
        "death-domain": "1: false-life, ray-of-sickness; 3: blindness-deafness, ray-of-enfeeblement; 5: animate-dead, vampiric-touch; 7: blight, death-ward; 9: antilife-shell, cloudkill",
        "forge-domain": "1: identify, searing-smite; 3: heat-metal, magic-weapon; 5: elemental-weapon, protection-from-energy; 7: fabricate, wall-of-fire; 9: animate-objects, creation",
        "grave-domain": "1: spare-the-dying, bane, false-life; 3: gentle-repose, ray-of-enfeeblement; 5: revivify, vampiric-touch; 7: blight, death-ward; 9: antilife-shell, raise-dead",
        "knowledge-domain": "1: command, identify; 3: augury, suggestion; 5: nondetection, speak-with-dead; 7: arcane-eye, confusion; 9: legend-lore, scrying",
        "life-domain": "1: bless, cure-wounds; 3: lesser-restoration, spiritual-weapon; 5: beacon-of-hope, revivify; 7: death-ward, guardian-of-faith; 9: mass-cure-wounds, raise-dead",
        "light-domain": "1: light, burning-hands, faerie-fire; 3: flaming-sphere, scorching-ray; 5: daylight, fireball; 7: guardian-of-faith, wall-of-fire; 9: flame-strike, scrying",
        "nature-domain": "1: animal-friendship, speak-with-animals; 3: barkskin, spike-growth; 5: plant-growth, wind-wall; 7: dominate-beast, grasping-vine; 9: insect-plague, tree-stride",
        "order-domain": "1: command, heroism; 3: hold-person, zone-of-truth; 5: mass-healing-word, slow; 7: compulsion, locate-creature; 9: commune, dominate-person",
        "peace-domain": "1: heroism, sanctuary; 3: aid, warding-bond; 5: beacon-of-hope, sending; 7: aura-of-purity, resilient-sphere; 9: greater-restoration, telepathic-bond",
        "tempest-domain": "1: fog-cloud, thunderwave; 3: gust-of-wind, shatter; 5: call-lightning, sleet-storm; 7: control-water, ice-storm; 9: destructive-wave, insect-plague",
        "trickery-domain": "1: charm-person, disguise-self; 3: mirror-image, pass-without-trace; 5: blink, dispel-magic; 7: dimension-door, polymorph; 9: dominate-person, modify-memory",
        "twilight-domain": "1: faerie-fire, sleep; 3: moonbeam, see-invisibility; 5: aura-of-vitality, tiny-hut; 7: aura-of-life, greater-invisibility; 9: circle-of-power, mislead",
        "war-domain": "1: divine-favor, shield-of-faith; 3: magic-weapon, spiritual-weapon; 5: crusaders-mantle, spirit-guardians; 7: freedom-of-movement, stoneskin; 9: flame-strike, hold-monster",
    },
    "druid": {
        "circle-of-spores": "2: chill-touch; 3: blindness-deafness, gentle-repose; 5: animate-dead, gaseous-form; 7: blight, confusion; 9: cloudkill, contagion",
        "circle-of-wildfire": "2: burning-hands, cure-wounds; 3: flaming-sphere, scorching-ray; 5: plant-growth, revivify; 7: aura-of-life, fire-shield; 9: flame-strike, mass-cure-wounds",
    },
    "paladin": {
        "oath-of-conquest": "3: armor-of-agathys, command; 5: hold-person, spiritual-weapon; 9: bestow-curse, fear; 13: dominate-beast, stoneskin; 17: cloudkill, dominate-person",
        "oath-of-devotion": "3: protection-from-evil-and-good, sanctuary; 5: lesser-restoration, zone-of-truth; 9: beacon-of-hope, dispel-magic; 13: freedom-of-movement, guardian-of-faith; 17: commune, flame-strike",
        "oath-of-glory": "3: guiding-bolt, heroism; 5: enhance-ability, magic-weapon; 9: haste, protection-from-energy; 13: compulsion, freedom-of-movement; 17: commune, flame-strike",
        "oath-of-redemption": "3: sanctuary, sleep; 5: calm-emotions, hold-person; 9: counterspell, hypnotic-pattern; 13: resilient-sphere, stoneskin; 17: hold-monster, wall-of-force",
        "oath-of-the-ancients": "3: ensnaring-strike, speak-with-animals; 5: misty-step, moonbeam; 9: plant-growth, protection-from-energy; 13: ice-storm, stoneskin; 17: commune-with-nature, tree-stride",
        "oath-of-the-crown": "3: command, compelled-duel; 5: warding-bond, zone-of-truth; 9: aura-of-vitality, spirit-guardians; 13: banishment, guardian-of-faith; 17: circle-of-power, geas",
        "oath-of-the-watchers": "3: alarm, detect-magic; 5: moonbeam, see-invisibility; 9: counterspell, nondetection; 13: aura-of-purity, banishment; 17: hold-monster, scrying",
        "oath-of-vengeance": "3: bane, hunters-mark; 5: hold-person, misty-step; 9: haste, protection-from-energy; 13: banishment, dimension-door; 17: hold-monster, scrying",
        "oathbreaker": "3: hellish-rebuke, inflict-wounds; 5: crown-of-madness, darkness; 9: animate-dead, bestow-curse; 13: blight, confusion; 17: contagion, dominate-person",
    },
    "ranger": {
        "drakewarden": "3: thaumaturgy",
        "fey-wanderer": "3: charm-person; 5: misty-step; 9: dispel-magic; 13: dimension-door; 17: mislead",
        "gloom-stalker": "3: disguise-self; 5: rope-trick; 9: fear; 13: greater-invisibility; 17: seeming",
        "horizon-walker": "3: protection-from-evil-and-good; 5: misty-step; 9: haste; 13: banishment; 17: teleportation-circle",
        "monster-slayer": "3: protection-from-evil-and-good; 5: zone-of-truth; 9: magic-circle; 13: banishment; 17: hold-monster",
        "swarmkeeper": "3: mage-hand, faerie-fire; 5: web; 9: gaseous-form; 13: arcane-eye; 17: insect-plague",
    },
    "sorcerer": {
        "aberrant-mind": "1: mind-sliver, arms-of-hadar, dissonant-whispers; 3: calm-emotions, detect-thoughts; 5: hunger-of-hadar, sending; 7: black-tentacles, summon-aberration; 9: telepathic-bond, telekinesis",
        "clockwork-soul": "1: alarm, protection-from-evil-and-good; 3: aid, lesser-restoration; 5: dispel-magic, protection-from-energy; 7: freedom-of-movement, summon-construct; 9: greater-restoration, wall-of-force",
    },
    "warlock": {
        "the-celestial": "1: light, sacred-flame",
        "the-undying": "1: spare-the-dying",
    },
}

_AMPLIA_BRUJO: dict[str, str] = {
    "the-archfey": "1: faerie-fire, sleep; 2: calm-emotions, phantasmal-force; 3: blink, plant-growth; 4: dominate-beast, greater-invisibility; 5: dominate-person, seeming",
    "the-celestial": "1: cure-wounds, guiding-bolt; 2: flaming-sphere, lesser-restoration; 3: daylight, revivify; 4: guardian-of-faith, wall-of-fire; 5: flame-strike, greater-restoration",
    "the-fathomless": "1: create-or-destroy-water, thunderwave; 2: gust-of-wind, silence; 3: lightning-bolt, sleet-storm; 4: control-water, summon-elemental; 5: arcane-hand, cone-of-cold",
    "the-fiend": "1: burning-hands, command; 2: blindness-deafness, scorching-ray; 3: fireball, stinking-cloud; 4: fire-shield, wall-of-fire; 5: flame-strike, hallow",
    "the-genie": "1: detect-evil-and-good; 2: phantasmal-force; 3: create-food-and-water; 4: phantasmal-killer; 5: creation; 9: wish",
    "the-great-old-one": "1: dissonant-whispers, hideous-laughter; 2: detect-thoughts, phantasmal-force; 3: clairvoyance, sending; 4: black-tentacles, dominate-beast; 5: dominate-person, telekinesis",
    "the-hexblade": "1: shield, wrathful-smite; 2: blur, branding-smite; 3: blink, elemental-weapon; 4: phantasmal-killer, staggering-smite; 5: banishing-smite, cone-of-cold",
    "the-undying": "1: false-life, ray-of-sickness; 2: blindness-deafness, silence; 3: feign-death, speak-with-dead; 4: aura-of-life, death-ward; 5: contagion, legend-lore",
}

#: Círculo de la Tierra: terreno -> conjuros de círculo. La clave es el slug del
#: rasgo que elige el jugador.
_TERRENOS: dict[str, str] = {
    "circle-of-the-land-arctic": "3: hold-person, spike-growth; 5: sleet-storm, slow; 7: freedom-of-movement, ice-storm; 9: commune-with-nature, cone-of-cold",
    "circle-of-the-land-coast": "3: mirror-image, misty-step; 5: water-breathing, water-walk; 7: control-water, freedom-of-movement; 9: conjure-elemental, scrying",
    "circle-of-the-land-desert": "3: blur, silence; 5: create-food-and-water, protection-from-energy; 7: blight, hallucinatory-terrain; 9: insect-plague, wall-of-stone",
    "circle-of-the-land-forest": "3: barkskin, spider-climb; 5: call-lightning, plant-growth; 7: divination, freedom-of-movement; 9: commune-with-nature, tree-stride",
    "circle-of-the-land-grassland": "3: invisibility, pass-without-trace; 5: daylight, haste; 7: divination, freedom-of-movement; 9: dream, insect-plague",
    "circle-of-the-land-mountain": "3: spider-climb, spike-growth; 5: lightning-bolt, meld-into-stone; 7: stone-shape, stoneskin; 9: passwall, wall-of-stone",
    "circle-of-the-land-swamp": "3: acid-arrow, darkness; 5: water-walk, stinking-cloud; 7: freedom-of-movement, locate-creature; 9: insect-plague, scrying",
    "circle-of-the-land-underdark": "3: spider-climb, web; 5: gaseous-form, stinking-cloud; 7: greater-invisibility, stone-shape; 9: cloudkill, insect-plague",
}

_GENIOS: dict[str, str] = {
    "the-genie-dao": "1: sanctuary; 2: spike-growth; 3: meld-into-stone; 4: stone-shape; 5: wall-of-stone",
    "the-genie-djinni": "1: thunderwave; 2: gust-of-wind; 3: wind-wall; 4: greater-invisibility; 5: seeming",
    "the-genie-efreeti": "1: burning-hands; 2: scorching-ray; 3: fireball; 4: fire-shield; 5: flame-strike",
    "the-genie-marid": "1: fog-cloud; 2: blur; 3: sleet-storm; 4: control-water; 5: cone-of-cold",
}


def _tabla() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for clase, subs in _SIEMPRE.items():
        for slug, texto in subs.items():
            out[slug] = {"clase": clase, "siempre": _filas(texto)}
    for slug, texto in _AMPLIA_BRUJO.items():
        out.setdefault(slug, {"clase": "warlock"})["amplia"] = _filas(texto)
    out["the-genie"]["variantes"] = {s: {"amplia": _filas(t)} for s, t in _GENIOS.items()}
    out["circle-of-the-land"] = {
        "clase": "druid",
        "variantes": {s: {"siempre": _filas(t)} for s, t in _TERRENOS.items()},
    }
    return out


CONJUROS_SUBCLASE_2014: dict[str, dict[str, Any]] = _tabla()
