"""Los rechazos del motor en español, para la interfaz.

El motor avisa en inglés (``ValueError``) o con un código (``no_slot``). Las
rutas de siempre (``/v1/build``, ``/v1/combat``) los dejan así porque otros
programas los leen; las que usa la web los pasan por acá.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from dnd5e_srd_data.nombres import nombres_es

from nat20_bridge.fichas import nombre

#: Código de rechazo del motor (o del jugador automático) -> frase.
MOTIVOS = {
    "action_unavailable": "esa acción no está disponible",
    "activity_not_selected": "hay que elegir cuál de sus usos se quiere",
    "actor_incapacitated": "está incapacitado y no puede actuar",
    "actor_not_in_initiative": "no está en el combate",
    "blocked_path": "el camino está bloqueado",
    "combat_ended": "el combate ya terminó",
    "countered": "se lo contrarrestaron",
    "expended": "ya lo gastó",
    "feature_not_granted": "no tiene ese rasgo",
    "frightened": "está asustado y no puede acercarse",
    "insufficient_movement": "no le alcanza el movimiento",
    "invalid_charge_spend": "no se puede gastar esa cantidad de cargas",
    "invalid_damage_type": "ese tipo de daño no vale",
    "invalid_form": "no puede tomar esa forma",
    "knock_out_not_melee": "solo se puede dejar inconsciente con un ataque cuerpo a cuerpo",
    "no_action_economy": "no le quedan acciones para eso este turno",
    "no_charges_remaining": "no le quedan cargas",
    "no_feature_activity": "ese rasgo no se usa como acción",
    "no_granted_die": "no tiene ningún dado para gastar",
    "no_legendary_action": "ahora no puede usar una acción legendaria",
    "no_legendary_resistance": "no le queda Resistencia legendaria",
    "no_llega": "se acercó, pero no le alcanzó el movimiento",
    "no_slot": "no le quedan espacios de conjuro",
    "no_slots": "no le quedan espacios de conjuro",
    "no_spellcasting": "no puede lanzar ese conjuro",
    "no_target": "no hay ningún objetivo",
    "no_uses_remaining": "no le quedan usos",
    "not_actor_turn": "no es su turno",
    "not_adjacent": "tiene que estar al lado",
    "not_attuned": "no está sintonizado con ese objeto",
    "not_extended": "no está extendido",
    "not_in_combat": "no está en el combate",
    "occupied": "ese lugar está ocupado",
    "out_of_range": "está fuera de alcance",
    "ritual_in_combat": "un ritual tarda demasiado para lanzarlo en combate",
    "sin_armas": "no tiene armas para atacar",
    "sin_conjuros": "no tiene conjuros que sirvan ahora",
    "sin_lugar": "no hay lugar libre para acercarse",
    "sin_rasgo": "no tiene ese rasgo",
    "sin_terminar": "no terminó",
    "sin_trucos": "no tiene trucos que sirvan ahora",
    "speed_zero": "su velocidad es 0",
    "target_invalid": "ese objetivo no vale",
    "target_is_charmer": "no puede atacar a quien lo tiene hechizado",
    "unreachable": "no hay camino libre",
    "unsupported_activity": "el laboratorio todavía no sabe hacer eso",
    "weapon_already_fired": "esa arma ya se disparó este turno",
}

_CAR = {
    "str": "Fuerza",
    "dex": "Destreza",
    "con": "Constitución",
    "int": "Inteligencia",
    "wis": "Sabiduría",
    "cha": "Carisma",
    "strength": "Fuerza",
    "dexterity": "Destreza",
    "constitution": "Constitución",
    "intelligence": "Inteligencia",
    "wisdom": "Sabiduría",
    "charisma": "Carisma",
}


def motivo_es(codigo: object) -> str:
    return MOTIVOS.get(str(codigo or ""), "no se puede hacer eso ahora")


def _n(grupo: str, slug: str) -> str:
    return nombre(grupo, slug, slug.replace("-", " "))


def _habilidad(codigo: str) -> str:
    habilidades = nombres_es().get("skills", {})
    return habilidades.get(codigo) or codigo.replace("_", " ").replace("-", " ")


def _requisitos(texto: str) -> str:
    partes = re.split(r",\s*|\s+and\s+", texto)
    return ", ".join(re.sub(r"^\w+", lambda m: _CAR.get(m[0].lower(), m[0]), p) for p in partes)


_M = re.Match[str]
_Q = r"['\"]([^'\"]+)['\"]"
_REGLAS: tuple[tuple[str, Callable[[_M], str]], ...] = (
    (
        rf"{_Q} is a summoned creature",
        lambda m: f"«{_n('monsters', m[1])}» solo entra al combate con el conjuro que la invoca.",
    ),
    (rf"unknown monster: {_Q}", lambda m: f"No existe el monstruo «{m[1]}» en estas reglas."),
    (rf"unknown species: {_Q}", lambda m: f"No existe la raza «{m[1]}» en estas reglas."),
    (rf"unknown class: {_Q}", lambda m: f"No existe la clase «{m[1]}» en estas reglas."),
    (rf"unknown subclass: {_Q}", lambda m: f"No existe la subclase «{m[1]}» en estas reglas."),
    (rf"unknown background: {_Q}", lambda m: f"No existe el trasfondo «{m[1]}» en estas reglas."),
    (rf"unknown feat: {_Q}", lambda m: f"No existe la dote «{m[1]}» en estas reglas."),
    (rf"unknown spell: {_Q}", lambda m: f"No existe el conjuro «{m[1]}» en estas reglas."),
    (rf"unknown item: {_Q}", lambda m: f"No existe el objeto «{m[1]}» en estas reglas."),
    (
        rf"subclass {_Q} needs ([\w-]+) level (\d+); the build has (\d+)",
        lambda m: (
            f"La subclase «{_n('subclasses', m[1])}» necesita nivel {m[3]} de "
            f"{_n('classes', m[2])} (tiene {m[4]})."
        ),
    ),
    (
        rf"subclass {_Q} is not a subclass",
        lambda m: f"La subclase «{_n('subclasses', m[1])}» no es de ninguna de sus clases.",
    ),
    (r"two subclasses for", lambda m: "Cada clase lleva una sola subclase."),
    (
        r"needs ([\w-]+) level (\d+); the build has (\d+)",
        lambda m: f"Eso necesita nivel {m[2]} de {_n('classes', m[1])} (tiene {m[3]}).",
    ),
    (
        r"no Ability Score Improvement at ([\w-]+) level (\d+)",
        lambda m: f"{_n('classes', m[1])} no tiene mejora de característica en el nivel {m[2]}.",
    ),
    (
        r"Ability Score Improvement at ([\w-]+) level (\d+) is already used",
        lambda m: f"La mejora del nivel {m[2]} de {_n('classes', m[1])} ya está usada.",
    ),
    (
        r"would raise (\w+) to (\d+); these increases stop at (\d+)",
        lambda m: (
            f"Una mejora llevaría {_CAR.get(m[1], m[1])} a {m[2]}, y no puede pasar de {m[3]}. "
            "Elegí otra característica."
        ),
    ),
    (
        r"Expertise in ([\w-]+) needs proficiency",
        lambda m: (
            "Para tener pericia en una habilidad primero hay que ser competente en ella "
            f"({_habilidad(m[1])})."
        ),
    ),
    (
        rf"feat {_Q} is an Epic Boon and needs character level (\d+)",
        lambda m: f"«{_n('feats', m[1])}» es un don épico: pide nivel {m[2]} de personaje.",
    ),
    (
        rf"feat {_Q} needs character level (\d+)",
        lambda m: f"La dote «{_n('feats', m[1])}» pide nivel {m[2]} de personaje.",
    ),
    (
        rf"feat {_Q} is not repeatable",
        lambda m: (
            f"La dote «{_n('feats', m[1])}» está elegida dos veces "
            "(puede venir del trasfondo o de la raza)."
        ),
    ),
    (
        rf"feat {_Q} gives \+1 to one of",
        lambda m: f"Falta elegir a qué característica suma +1 la dote «{_n('feats', m[1])}».",
    ),
    (
        rf"feat {_Q} needs (.+)",
        lambda m: f"La dote «{_n('feats', m[1])}» pide {_requisitos(m[2])}.",
    ),
    (
        r"does not take that feat|build lacks it",
        lambda m: "Hay elecciones de una dote que no tiene.",
    ),
    (
        r"size:, weapon:, tool: and darkvision:",
        lambda m: "Esas elecciones de raza son solo de las reglas 2014.",
    ),
    (
        rf"species {_Q} (?:does not choose|does not offer)",
        lambda m: "Esa raza no ofrece esa elección.",
    ),
    (
        rf"species {_Q} chooses (\d+) weapon or tool",
        lambda m: f"Esa raza da a elegir {m[2]} armas o herramientas, no más.",
    ),
    (
        r"not a valid (?:size|weapon|tool|darkvision) choice",
        lambda m: "Una elección de la raza no es válida.",
    ),
    (rf"species {_Q} grants no feat", lambda m: "Esa raza no da ninguna dote."),
    (r"repeats skill picks", lambda m: "Elegiste la misma habilidad dos veces."),
    (
        r"repeats Magic Initiate spell lists",
        lambda m: (
            "Dos «Iniciado en la magia» usan la misma lista de conjuros: "
            "cada uno tiene que ser de una lista distinta."
        ),
    ),
    (
        r"repeats Magic Initiate spells",
        lambda m: (
            "Un conjuro está elegido en dos «Iniciado en la magia»: cada conjuro va una sola vez."
        ),
    ),
    (r"repeats a Strixhaven", lambda m: "Elegiste dos veces la misma facultad de Strixhaven."),
    (r"selected_choices repeats", lambda m: "Hay una elección repetida."),
    (
        rf"{_Q} is chosen twice with different abilities",
        lambda m: f"El conjuro «{_n('spells', m[1])}» está elegido dos veces.",
    ),
    (
        rf"(?:Magic|Strixhaven) Initiate.*?: {_Q} is not on the",
        lambda m: f"El conjuro «{_n('spells', m[1])}» no está en la lista de esa dote.",
    ),
    (
        rf"(?:Magic|Strixhaven) Initiate.*?: {_Q} is",
        lambda m: f"El conjuro «{_n('spells', m[1])}» no vale para esa dote.",
    ),
    (
        r"Magic Initiate|magic-initiate",
        lambda m: "Falta algo en las elecciones de «Iniciado en la magia».",
    ),
    (r"Strixhaven Initiate", lambda m: "Falta algo en las elecciones de «Iniciado de Strixhaven»."),
    (
        r"selected_choices picks .* where the build allows (.+)",
        lambda m: "Hay más elecciones hechas de las que permiten la clase, la raza y el nivel.",
    ),
    (
        r"selected_choices|choice needs|2014 rule|2014 only|not a gift",
        lambda m: "Hay una elección que no corresponde a este personaje. Revisá las elecciones.",
    ),
    (r"attuned_items repeats", lambda m: "Hay un objeto sintonizado dos veces."),
    (
        r"attuned_items has (\d+) items; .* more than (\d+)",
        lambda m: f"Hay {m[1]} objetos sintonizados y se puede como mucho {m[2]}.",
    ),
    (
        rf"attuned item {_Q} is not in equipment",
        lambda m: f"«{_n('items', m[1])}» está sintonizado pero no está en el equipo.",
    ),
    (
        rf"{_Q} does not require attunement",
        lambda m: f"«{_n('items', m[1])}» no pide sintonía.",
    ),
    (r"more than one suit of armor", lambda m: "Solo se puede llevar puesta una armadura."),
    (r"more than one Shield", lambda m: "Solo se puede llevar un escudo."),
    (r"ac_calc_mode", lambda m: "Esa forma de calcular la CA no vale con la armadura puesta."),
    (
        r"does not equal the sum of classes",
        lambda m: "Los niveles de las clases no suman el total.",
    ),
    (r"needs class_slug or classes", lambda m: "Falta elegir la clase."),
    (
        r"must be a positive int|levels must be positive",
        lambda m: "El nivel tiene que ser al menos 1.",
    ),
    (r"party must be non-empty", lambda m: "Falta elegir al menos un personaje."),
    (r"encounter must", lambda m: "Falta elegir al menos un enemigo."),
    (r"start cell", lambda m: "Un combatiente empieza en un lugar bloqueado o fuera del mapa."),
    (rf"unknown monster: {_Q}", lambda m: f"No existe el monstruo «{m[1]}» en estas reglas."),
)

_INGLES = re.compile(
    r"\b(?:the|is|are|not|needs|must|with|has|have|does|of|for|unknown|should|required)\b", re.I
)


def error_es(exc: object) -> str:
    """El mensaje en español. Los que ya lo están pasan igual, y los de
    validación campo por campo también: la web los arma con sus nombres."""
    texto = str(exc)
    for patron, frase in _REGLAS:
        m = re.search(patron, texto, re.S)
        if m:
            return frase(m)
    if "validation error" in texto or not _INGLES.search(texto):
        return texto
    return "Esa combinación no la permiten las reglas elegidas."


__all__ = ["MOTIVOS", "error_es", "motivo_es"]
