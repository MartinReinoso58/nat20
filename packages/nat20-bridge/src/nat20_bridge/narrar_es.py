"""Narración en español de los eventos de combate del motor (para el
laboratorio de la interfaz). Trabaja sobre los eventos ya pasados a dict
(``model_dump``). Lo que no tiene frase propia cae en la narración en inglés
de ``narrate``, para no perder nada."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from dnd5e_engine.events import CombatEvent
from dnd5e_srd_data.nombres import nombres_es
from pydantic import TypeAdapter

from nat20_bridge.narrate import narrate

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
_SILENCIO = {"turn_ended", "round_ended", "intent_submitted", "zone_transit_started"}
_EVENTO: TypeAdapter[Any] = TypeAdapter(CombatEvent)

_Frase = Callable[[dict[str, Any], Callable[[str | None], str]], str]
_FRASES: dict[str, _Frase] = {}


def _frase(tipo: str) -> Callable[[_Frase], _Frase]:
    def registrar(fn: _Frase) -> _Frase:
        _FRASES[tipo] = fn
        return fn

    return registrar


def _es(grupo: str, slug: str | None) -> str:
    if not slug:
        return ""
    limpio = slug.rsplit(":", 1)[-1]
    return nombres_es().get(grupo, {}).get(limpio) or limpio.replace("-", " ").replace("_", " ")


@_frase("round_started")
def _ronda(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"── Ronda {e['round_number']} ──"


@_frase("turn_started")
def _turno(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"Turno de {quien(e['actor_id'])}."


@_frase("attack_rolled")
def _ataque(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    if e.get("is_crit"):
        res = "¡CRÍTICO!"
    elif e.get("natural") == 1:
        res = "1 natural, falla sí o sí"
    elif e.get("is_hit"):
        res = "impacta"
    else:
        res = "falla"
    oport = " (ataque de oportunidad)" if e.get("is_opportunity_attack") else ""
    ventaja = {"advantage": " con ventaja", "disadvantage": " con desventaja"}.get(
        str(e.get("advantage")), ""
    )
    return (
        f"{quien(e['attacker_id'])} ataca a {quien(e['target_id'])}{oport}{ventaja}: "
        f"saca {e['roll_total']}, {res}."
    )


@_frase("damage_applied")
def _danio(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    tipo = _es("damage_types", e.get("damage_type"))
    return f"{quien(e['target_id'])} recibe {e['amount']} de daño {tipo}."


@_frase("healing_applied")
def _cura(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} recupera {e['amount']} puntos de golpe."


@_frase("save_rolled")
def _salvacion(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    car = _CAR.get(str(e.get("ability")), str(e.get("ability")))
    res = "la supera" if e.get("succeeded") else "falla"
    return (
        f"{quien(e['target_id'])} tira salvación de {car}: {e['roll_total']} "
        f"contra CD {e['dc']}, {res}."
    )


@_frase("concentration_check")
def _concentracion(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    res = "mantiene la concentración" if e.get("succeeded") else "pierde la concentración"
    return f"{quien(e['target_id'])} tira {e['roll_total']} contra CD {e['dc']}: {res}."


@_frase("condition_applied")
def _estado(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} queda {_es('conditions', e.get('condition')).lower()}."


@_frase("condition_removed")
def _sin_estado(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    estado = _es("conditions", e.get("condition")).lower()
    return f"{quien(e['target_id'])} deja de estar {estado}."


@_frase("spell_cast")
def _conjuro(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    nombre = _es("spells", e.get("spell_id"))
    if e.get("slot_level"):
        return f"{quien(e['actor_id'])} lanza {nombre} (espacio de nivel {e['slot_level']})."
    return f"{quien(e['actor_id'])} lanza {nombre}."


@_frase("cast_failed")
def _conjuro_falla(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    motivo = MOTIVOS.get(str(e.get("reason")), str(e.get("reason", "")))
    return f"{quien(e['actor_id'])} no pudo lanzar {_es('spells', e.get('spell_id'))} ({motivo})."


MOTIVOS = {
    "no_action_economy": "no le quedan acciones",
    "target_invalid": "objetivo no válido",
    "out_of_range": "fuera de alcance",
    "no_spellcasting": "no lanza conjuros",
    "no_slots": "sin espacios de conjuro",
    "action_unavailable": "acción no disponible",
}


@_frase("attack_failed")
def _ataque_falla(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    motivo = MOTIVOS.get(str(e.get("reason")), str(e.get("reason", "")))
    return f"{quien(e['actor_id'])} no pudo atacar ({motivo})."


@_frase("unconscious")
def _inconsciente(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} cae inconsciente."


@_frase("death")
def _muerte(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} muere."


@_frase("death_save_rolled")
def _salvacion_muerte(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return (
        f"{quien(e['target_id'])} tira salvación de muerte: {e['roll_total']} "
        f"(éxitos {e['running_successes']}, fallos {e['running_failures']})."
    )


@_frase("stabilized")
def _estable(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} queda estable."


@_frase("knocked_out")
def _noqueado(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} queda noqueado."


@_frase("zone_transit")
def _mueve(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['actor_id'])} se mueve de {e['from_zone']} a {e['to_zone']}."


@_frase("combatant_joined")
def _llega(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['entity_id'])} entra al combate."


@_frase("combatant_left")
def _sale(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['entity_id'])} sale del combate."


@_frase("actor_moved")
def _se_mueve(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['actor_id'])} se mueve {e['distance_ft']} pies."


@_frase("combatant_moved")
def _movido(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    verbo = "es empujado" if e.get("forced") else "se mueve"
    return f"{quien(e['actor_id'])} {verbo} {e['distance_ft']} pies."


@_frase("move_failed")
def _no_se_mueve(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    por = {
        "insufficient_movement": "no le alcanza el movimiento",
        "occupied": "ese lugar está ocupado",
        "unreachable": "no hay camino libre",
        "blocked_path": "el camino está bloqueado",
        "frightened": "está asustado y no puede acercarse",
        "speed_zero": "su velocidad es 0",
    }.get(str(e.get("reason", "")), "")
    return f"{quien(e['actor_id'])} no puede moverse" + (f": {por}." if por else ".")


@_frase("dash_taken")
def _corre(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['actor_id'])} corre: le quedan {e['doubled_movement_remaining']} pies."


@_frase("death_save_started")
def _muriendo(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} se está muriendo: empieza a tirar salvaciones de muerte."


@_frase("temphp_applied")
def _pg_temporales(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} gana {e['amount']} puntos de golpe temporales."


@_frase("reaction_triggered")
def _reaccion(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['actor_id'])} reacciona: {e['reaction_name']}."


@_frase("concentration_dropped")
def _suelta(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['target_id'])} pierde la concentración en {e['effect_name']}."


@_frase("effect_applied")
def _efecto(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    ef = e["effect"]
    conc = " (concentración)" if (ef.get("flags") or {}).get("concentration") else ""
    return f"{ef['name']} afecta a {quien(ef['target_id'])}{conc}."


@_frase("effect_expired")
def _efecto_fin(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    nombre = str(e.get("effect_id", "")).rsplit(":", 1)[-1].replace("-", " ")
    return f"Termina {nombre} sobre {quien(e['target_id'])}."


@_frase("recharge_rolled")
def _recarga(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    res = "se recarga" if e.get("succeeded") else "no se recarga"
    accion = str(e.get("action_slug", "")).replace("-", " ")
    return f"{accion.capitalize()} de {quien(e['monster_id'])} {res} (sacó {e['roll']})."


@_frase("legendary_action_used")
def _legendaria(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    accion = str(e.get("action_slug", "")).replace("-", " ")
    return f"{quien(e['actor_id'])} usa la acción legendaria {accion}."


@_frase("legendary_resistance_used")
def _resistencia_leg(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return f"{quien(e['actor_id'])} usa Resistencia legendaria y supera la tirada."


@_frase("check_rolled")
def _prueba(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    car = _CAR.get(str(e.get("ability")), str(e.get("ability")))
    hab = f" ({_es('skills', e.get('skill'))})" if e.get("skill") else ""
    res = "" if e.get("succeeded") is None else (", lo logra" if e["succeeded"] else ", falla")
    return f"{quien(e['actor_id'])} hace una prueba de {car}{hab}: {e['roll_total']}{res}."


@_frase("area_targeted")
def _area(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    atrapados = ", ".join(quien(i) for i in e.get("affected_ids") or []) or "nadie"
    return f"El área de {quien(e['actor_id'])} alcanza a: {atrapados}."


@_frase("combat_ended")
def _fin(e: dict[str, Any], quien: Callable[[str | None], str]) -> str:
    return "── Fin del combate ──"


def narrar(eventos: Sequence[dict[str, Any]], nombres: dict[str, str]) -> list[str]:
    """Una línea por evento con frase propia; los demás, en inglés."""

    def quien(eid: str | None) -> str:
        return nombres.get(eid or "", eid or "alguien")

    lineas: list[str] = []
    for e in eventos:
        tipo = str(e.get("type"))
        if tipo in _SILENCIO:
            continue
        fn = _FRASES.get(tipo)
        if fn is not None:
            try:
                lineas.append(fn(e, quien))
                continue
            except (KeyError, TypeError):
                pass
        try:
            texto = narrate([_EVENTO.validate_python(e)], nombres)
        except ValueError:
            texto = ""
        if texto:
            lineas.append(texto)
    return lineas


__all__ = ["narrar"]
