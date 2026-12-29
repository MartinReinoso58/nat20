"""Laboratorio de pruebas de la interfaz: combates a la vista (turno a turno,
narrados en español) y simulaciones repetidas con estadísticas.

Los personajes llegan como la interfaz los guarda (``nombre`` + ``datos``);
acá se arman igual que en la hoja. Los personajes que no maneja la persona
juegan con una estrategia simple: atacar al enemigo con menos vida con su
mejor arma (todos los ataques que el motor le deje) o, si no tiene armas, con
un truco de daño; si el arma es cuerpo a cuerpo y no llega, se acerca."""

from __future__ import annotations

import asyncio
import contextlib
import statistics
import time
from collections import Counter
from dataclasses import dataclass
from typing import Any

from dnd5e_engine import (
    GridScene,
    PlayerIntent,
    advance_monster_turn,
    drain_pending_events,
    end_combat,
    get_live,
    start_combat,
    submit_player_intent,
)
from dnd5e_engine.activities.conjuration import uses_summon_roll_data
from dnd5e_engine.events import CombatantJoined
from dnd5e_engine.orchestrator import IntentRejectedError
from dnd5e_engine.rules.character import subclass_gate_level
from dnd5e_srd_data.loader import AssetLoader
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, ValidationError

from nat20_bridge.errores_es import error_es
from nat20_bridge.fichas import nombre as nombre_es
from nat20_bridge.fichas import nombre_libre
from nat20_bridge.models import (
    AjustesPersonaje,
    BuildRequest,
    PartyValidateRequest,
    resolve_seed,
)
from nat20_bridge.narrar_es import narrar
from nat20_bridge.routes_combat import (
    _build_encounter_specs,
    _build_party_specs,
    _drain,
    _evict_least_recently_used,
)
from nat20_bridge.state import BridgeState, CombatSession

# Trucos de daño que la estrategia automática sabe usar.
_TRUCOS_DE_DANIO = (
    "eldritch-blast",
    "fire-bolt",
    "toll-the-dead",
    "sacred-flame",
    "ray-of-frost",
    "chill-touch",
    "starry-wisp",
    "sorcerous-burst",
    "produce-flame",
    "shocking-grasp",
    "vicious-mockery",
    "acid-splash",
    "poison-spray",
    "thorn-whip",
    "mind-sliver",
    "frostbite",
    "infestation",
    "primal-savagery",
)
# Conjuros con espacio que la estrategia automática usa para pegar, del que
# más pega al que menos (los de área solo si no agarran a un aliado).
_CONJUROS_DE_DANIO = (
    "finger-of-death",
    "disintegrate",
    "blight",
    "vampiric-touch",
    "fireball",
    "scorching-ray",
    "melfs-acid-arrow",
    "acid-arrow",
    "shatter",
    "inflict-wounds",
    "guiding-bolt",
    "chromatic-orb",
    "ice-knife",
    "ray-of-sickness",
    "magic-missile",
)
# Radio en casillas de los de área: si un aliado queda adentro, no se tira.
_AREA = {"fireball": 4, "shatter": 2, "ice-knife": 1}
# Conjuros de varios rayos o dardos: cuántos tiran al nivel del conjuro.
_RAYOS = {"magic-missile": 3, "scorching-ray": 3}
# Curas: primero la de acción adicional, que deja la acción para pegar.
_CURAS = ("healing-word", "cure-wounds")
# Nombres para el resumen de la simulación.
_RECURSOS_ES = {
    "rage": "Furia",
    "action-surge": "Oleada de acción",
    "second-wind": "Nuevas energías",
    "flurry": "Ráfaga de golpes",
    "divine-smite": "Golpe divino",
}
MAX_SIMULACIONES = 500
MAX_RONDAS = 30


class PersonajeLab(BaseModel):
    nombre: str = "Personaje"
    datos: dict[str, Any]


class MonstruoLab(BaseModel):
    slug: str
    cantidad: int = Field(default=1, ge=1, le=12)


class CombateLab(BaseModel):
    personajes: list[PersonajeLab] = Field(min_length=1, max_length=8)
    monstruos: list[MonstruoLab] = Field(min_length=1, max_length=12)
    aliados: list[MonstruoLab] = Field(default_factory=list, max_length=6)
    semilla: int | None = None


class SimulacionLab(CombateLab):
    veces: int = Field(default=50, ge=1, le=MAX_SIMULACIONES)
    rondas: int = Field(default=15, ge=1, le=MAX_RONDAS)


class AcercarLab(BaseModel):
    actor_id: str
    target_id: str


class AccionLab(BaseModel):
    model_config = {"extra": "allow"}
    actor_id: str


# ── armar los personajes como la hoja ────────────────────────────────────────


def _tiradas(datos: dict[str, Any], loader: AssetLoader) -> dict[str, list[int]] | None:
    """Igual que ``tiradasParaMotor`` de la página: los niveles sin tirada
    guardada usan el promedio fijo."""
    guardadas = datos.get("hp_tiradas") or {}
    if not any(guardadas.values()):
        return None
    clases: dict[str, int] = datos["build"].get("classes") or {}
    out: dict[str, list[int]] = {}
    for i, (slug, nivel) in enumerate(clases.items()):
        cls = loader.get_class(slug)
        dado = int(str(cls.hit_die).lstrip("d")) if cls is not None else 8
        hacen = nivel - 1 if i == 0 else nivel
        propias = [max(1, min(dado, int(v))) for v in (guardadas.get(slug) or [])][:hacen]
        propias += [dado // 2 + 1] * (hacen - len(propias))
        out[slug] = propias
    return out


def _subclases_extra(slugs: Any, clases: dict[str, int], loader: AssetLoader) -> list[str]:
    """Subclases de las otras clases, solo las que ya llegaron a su nivel."""
    out: list[str] = []
    for slug in slugs or []:
        sub = loader.get_subclass(slug)
        cls = loader.get_class(sub.class_identifier) if sub is not None else None
        if sub is None or cls is None or sub.class_identifier not in clases:
            continue
        tope = subclass_gate_level(cls)
        if tope is None or clases[sub.class_identifier] >= tope:
            out.append(slug)
    return out


def peticion_personaje(p: PersonajeLab, loader: AssetLoader, indice: int) -> PartyValidateRequest:
    datos = p.datos
    b = dict(datos.get("build") or {})
    b["selected_choices"] = list(datos.get("_tokens") or [])
    clases: dict[str, int] = b.get("classes") or {}
    # La subclase solo cuenta desde su nivel (como en la página).
    if b.get("subclass_slug") and clases:
        primera, nivel = next(iter(clases.items()))
        cls = loader.get_class(primera)
        tope = subclass_gate_level(cls) if cls is not None else None
        if tope is not None and nivel < tope:
            b["subclass_slug"] = None
    b["extra_subclass_slugs"] = _subclases_extra(b.get("extra_subclass_slugs"), clases, loader)
    equipo = list(b.get("equipment") or [])
    b["attuned_items"] = [s for s in b.get("attuned_items") or [] if s in equipo]
    tiradas = _tiradas(datos, loader)
    if tiradas:
        b["hp_mode"] = "rolled"
        b["hp_rolls"] = tiradas
    ajustes = _ajustes_validos(datos.get("ajustes"))
    return PartyValidateRequest(
        name=p.nombre or "Personaje",
        entity_id=f"char:p{indice}",
        build=BuildRequest.model_validate(b),
        spells_known=list(datos.get("conjuros") or []),
        ajustes=AjustesPersonaje.model_validate(ajustes) if ajustes else None,
    )


def _ajustes_validos(crudos: object) -> dict[str, Any] | None:
    """Los ajustes a mano que el motor acepta; uno imposible (CA 45, PG 0) se
    deja afuera, como en la hoja, en vez de tumbar la simulación."""
    if not isinstance(crudos, dict):
        return None
    buenos: dict[str, Any] = {}
    for clave, valor in crudos.items():
        if valor is None or valor == "":
            continue
        try:
            AjustesPersonaje.model_validate({clave: valor})
        except ValidationError:
            continue
        buenos[clave] = valor
    return buenos or None


def _que_falla(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        campos = {
            "species_slug": "falta la raza",
            "classes": "falta la clase o el nivel",
            "ability_scores": "una característica no es un número",
            "hp_rolls": "una tirada de PG está vacía",
            "equipment": "el equipo tiene algo vacío",
        }
        for err in exc.errors():
            for parte in err.get("loc", ()):
                if parte in campos:
                    return campos[str(parte)]
        return "le faltan datos o tiene datos de otro tipo"
    if isinstance(exc, HTTPException):
        return error_es(exc.detail)
    return error_es(exc)


def _pedido(p: PersonajeLab, loader: AssetLoader, indice: int) -> PartyValidateRequest:
    try:
        return peticion_personaje(p, loader, indice)
    except Exception as exc:  # datos guardados raros: decir cuál y por qué
        raise HTTPException(
            status_code=422,
            detail=f"No se puede usar a «{p.nombre}»: {_que_falla(exc).rstrip('.')}. "
            "Abrilo y revisá su hoja.",
        ) from exc


def _slugs(monstruos: list[MonstruoLab]) -> list[str]:
    return [m.slug for m in monstruos for _ in range(m.cantidad)]


def _specs(state: BridgeState, req: CombateLab) -> tuple[list[Any], list[Any], dict[str, str]]:
    assert state.loader is not None
    pedidos = [_pedido(p, state.loader, i) for i, p in enumerate(req.personajes)]
    try:
        party, nombres_party = _build_party_specs(state, pedidos)
    except Exception as exc:
        # Buscar cuál de los personajes es el que el motor no acepta.
        for pedido in pedidos:
            try:
                _build_party_specs(state, [pedido])
            except Exception as uno:  # noqa: BLE001 - es para nombrar al que falla
                raise HTTPException(
                    status_code=422,
                    detail=f"No se puede usar a «{pedido.name}»: {_que_falla(uno).rstrip('.')}. "
                    "Abrilo y revisá su hoja.",
                ) from exc
        raise HTTPException(status_code=422, detail=_que_falla(exc)) from exc
    enemigos = _slugs(req.monstruos)
    try:
        foes, nombres_foes = _build_encounter_specs(state, enemigos)
        aliados, nombres_aliados = _build_encounter_specs(
            state,
            _slugs(req.aliados),
            side="party",
            first_number=len(enemigos) + 1,
            column=0,
            first_row=len(party),
        )
    except HTTPException as exc:
        raise HTTPException(status_code=exc.status_code, detail=error_es(exc.detail)) from exc
    nombres = {**nombres_party, **nombres_foes, **nombres_aliados}
    # Nombres de monstruos en español cuando los hay.
    for spec in [*foes, *aliados]:
        n = spec.entity_id.rsplit("-", 1)[-1]
        es = nombre_es("monsters", spec.monster_template_slug or "", "")
        if es:
            nombres[spec.entity_id] = f"{es} {n}"
    return party, foes + aliados, nombres


# ── estrategia automática ───────────────────────────────────────────────────


def _vivos(live: Any, ids: set[str]) -> list[str]:
    return [
        e
        for e in sorted(ids)
        if e not in live.dead_ids
        and e not in live.knocked_out_ids
        and live.tracked_hp.get(e, 1) > 0
    ]


def _promedio_arma(loader: AssetLoader, slug: str) -> float:
    item = loader.get_item(slug)
    total = 0.0
    for parte in getattr(item, "damage_parts", None) or ():
        dados = str(getattr(parte, "dice", "") or "")
        if "d" in dados:
            n, _, caras = dados.partition("d")
            try:
                total += int(n or 1) * (int(caras) + 1) / 2
            except ValueError:
                continue
    return total + float(getattr(item, "magical_bonus", 0) or 0)


def _armas(member: Any, loader: AssetLoader) -> list[tuple[str, bool]]:
    """(slug, a distancia) de las armas que lleva, la de más daño primero."""
    out = []
    for slug in member.equipment:
        item = loader.get_item(slug)
        if item is None or getattr(item, "item_kind", None) != "weapon":
            continue
        rango = getattr(item, "range", None)
        distancia = rango is not None and getattr(rango, "kind", "melee") == "ranged"
        out.append((slug, distancia))
    out.sort(key=lambda a: -_promedio_arma(loader, a[0]))
    return out


# Eventos de cada combate mientras juega la estrategia automática: los
# intentos fallidos (un ataque sin acción, por ejemplo) se descartan para no
# llenar la narración de "no pudo atacar".
_BUFFER: dict[str, list[Any]] = {}
_FALLIDOS = ("attack_failed", "cast_failed", "move_failed")


def _guardar_eventos(handle: Any) -> str:
    """Pasa los eventos nuevos al buffer; devuelve el motivo si fue un fallo."""
    nuevos = drain_pending_events(handle)
    fallo = next((e for e in nuevos if e.type in _FALLIDOS), None)
    if fallo is not None:
        return str(getattr(fallo, "reason", "") or "fallo")
    _BUFFER.setdefault(handle.handle_id, []).extend(nuevos)
    return ""


async def _intentar(handle: Any, actor: str, **campos: Any) -> str:
    """ "" si el motor lo hizo; si no, el motivo del rechazo."""
    try:
        await submit_player_intent(handle, actor, PlayerIntent(**campos))
    except IntentRejectedError as exc:
        drain_pending_events(handle)
        return str(exc.reason) or "rechazado"
    except ValueError:
        drain_pending_events(handle)
        return "no_soportado"
    return _guardar_eventos(handle)


def _es_su_turno(handle: Any, actor: str) -> bool:
    live = get_live(handle)
    if live.ended or not 0 <= live.current_turn_index < len(live.initiative):
        return False
    return bool(live.initiative[live.current_turn_index].entity_id == actor)


def _celdas_hacia(live: Any, actor: str, objetivo: str) -> list[str]:
    """Celdas libres para acercarse a ``objetivo``: primero las pegadas a él,
    después las que quedan más cerca, siempre lo menos lejos posible del actor."""
    desde, hacia = live.actor_zone.get(actor), live.actor_zone.get(objetivo)
    if not desde or not hacia:
        return []
    ax, ay = (int(v) for v in desde.split(","))
    tx, ty = (int(v) for v in hacia.split(","))
    ocupadas = set(live.actor_zone.values())
    candidatas = []
    for x in range(12):
        for y in range(12):
            celda = f"{x},{y}"
            if celda in ocupadas:
                continue
            al_objetivo = max(abs(x - tx), abs(y - ty))
            if al_objetivo >= max(abs(ax - tx), abs(ay - ty)):
                continue  # no acerca
            candidatas.append((al_objetivo, max(abs(x - ax), abs(y - ay)), celda))
    return [c for _, _, c in sorted(candidatas)[:20]]


async def acercarse(handle: Any, actor: str, objetivo: str) -> str:
    """Mueve al actor lo más cerca que le dé el movimiento. "" si se movió."""
    motivo = "sin_lugar"
    for celda in _celdas_hacia(get_live(handle), actor, objetivo):
        motivo = await _intentar(handle, actor, intent_type="move", target_zone_id=celda)
        if not motivo or motivo in ("speed_zero", "frightened", "combat_ended", "not_actor_turn"):
            return motivo
    return motivo


_SIN_ACCIONES = ("no_action_economy", "no_actions", "not_your_turn", "combat_ended")


async def _atacar(handle: Any, actor: str, objetivo: str, armas: list[tuple[str, bool]]) -> str:
    """Un ataque con la mejor arma que llegue; con una de cuerpo a cuerpo que
    no llega, primero se pone al lado. "" si atacó; si no, el último motivo."""
    motivo = "sin_armas"
    for slug, distancia in armas or [("unarmed-strike", False)]:
        golpe = {"intent_type": "attack", "target_id": objetivo, "weapon_id": slug}
        motivo = await _intentar(handle, actor, **golpe)
        if not motivo or motivo in _SIN_ACCIONES:
            return motivo
        if distancia:
            continue
        if not await acercarse(handle, actor, objetivo):
            motivo = await _intentar(handle, actor, **golpe)
            if not motivo or motivo in _SIN_ACCIONES:
                return motivo
    return motivo


async def _truco(handle: Any, actor: str, objetivo: str, trucos: list[str]) -> str:
    motivo = "sin_trucos"
    for sp in trucos:
        motivo = await _intentar(
            handle, actor, intent_type="cast_spell", spell_id=sp, target_id=objetivo
        )
        if not motivo or motivo in _SIN_ACCIONES:
            return motivo
    return motivo


# ── recursos: espacios de conjuro y rasgos de usos limitados ────────────────

# Lo que gastó cada personaje en cada pelea: {handle: {(actor, recurso): veces}}.
_USOS: dict[str, Counter[tuple[str, str]]] = {}


def _anotar(handle: Any, actor: str, recurso: str) -> None:
    _USOS.setdefault(handle.handle_id, Counter())[(actor, recurso)] += 1


def _actividad(loader: AssetLoader, rasgo: str, nombre: str = "") -> str | None:
    """El id de la actividad de un rasgo (la primera, o la que se llama ``nombre``)."""
    doc = loader.get_feature(rasgo)
    acts = getattr(doc, "activities", None) if doc is not None else None
    lista = list(acts.values() if isinstance(acts, dict) else acts or [])
    for a in lista:
        if not nombre or getattr(a, "name", "") == nombre:
            return str(a.id)
    return None


async def _rasgo(
    handle: Any, actor: str, loader: AssetLoader, rasgo: str, nombre: str = "", **extra: Any
) -> str:
    """Usa un rasgo de usos limitados. "" si el motor lo hizo."""
    act = _actividad(loader, rasgo, nombre)
    if act is None:
        return "sin_rasgo"
    return await _intentar(
        handle, actor, intent_type="use_feature", feature_id=rasgo, activity_id=act, **extra
    )


async def _gastar(handle: Any, actor: str, loader: AssetLoader, rasgo: str) -> bool:
    """Usa el rasgo y lo anota en lo gastado. True si el motor lo hizo."""
    if await _rasgo(handle, actor, loader, rasgo):
        return False
    _anotar(handle, actor, rasgo)
    return True


def _espacios(live: Any, actor: str) -> dict[int, int]:
    """Espacios que le quedan, contando los de pacto del brujo."""
    quedan = dict(live.spell_slots_by_entity.get(actor, {}))
    for nivel, n in live.pact_slots_by_entity.get(actor, {}).items():
        quedan[nivel] = quedan.get(nivel, 0) + n
    return quedan


async def _con_espacio(handle: Any, actor: str, nivel: int, rayos: int = 0, **intent: Any) -> str:
    """Lanza con el espacio más bajo que quede, desde ``nivel``. Con ``rayos``
    (Proyectil mágico, Rayo abrasador), todos van al mismo objetivo y suman uno
    por cada nivel de espacio por encima del del conjuro."""
    motivo = "no_slot"
    quedan = _espacios(get_live(handle), actor)
    for espacio in range(max(1, nivel), 10):
        # Sin espacio el motor rechaza el conjuro y además termina el turno.
        if not quedan.get(espacio):
            continue
        if rayos:
            intent["target_ids"] = (intent["target_id"],) * (rayos + espacio - nivel)
        motivo = await _intentar(handle, actor, slot_level=espacio, **intent)
        if motivo != "no_slot":
            return motivo
    return motivo


def _cerca(live: Any, a: str, b: str) -> int:
    za, zb = live.actor_zone.get(a), live.actor_zone.get(b)
    if not za or not zb:
        return 99
    ax, ay = (int(v) for v in za.split(","))
    bx, by = (int(v) for v in zb.split(","))
    return max(abs(ax - bx), abs(ay - by))


async def _conjuro_de_danio(
    handle: Any, actor: str, objetivo: str, conjuros: list[tuple[str, int]]
) -> str:
    """El conjuro con espacio que más pega y se pueda lanzar."""
    motivo = "sin_conjuros"
    live = get_live(handle)
    aliados = _vivos(live, set(live.party_ids))
    for slug, nivel in conjuros:
        radio = _AREA.get(slug)
        if radio is not None and any(_cerca(live, objetivo, a) <= radio for a in aliados):
            continue
        intent: dict[str, Any] = {
            "intent_type": "cast_spell",
            "spell_id": slug,
            "target_id": objetivo,
        }
        motivo = await _con_espacio(handle, actor, nivel, _RAYOS.get(slug, 0), **intent)
        if not motivo:
            _anotar(handle, actor, f"espacio:{slug}")
            return ""
        if motivo in _SIN_ACCIONES:
            return motivo
    return motivo


async def _curar(handle: Any, actor: str, curas: list[tuple[str, int]]) -> None:
    """Si un compañero está a la mitad de sus PG o menos (o caído), lo cura."""
    live = get_live(handle)
    heridos = [
        c
        for c in live.initiative
        if c.entity_id not in live.encounter_ids
        and c.entity_id not in live.dead_ids
        and live.tracked_hp.get(c.entity_id, c.hp_current) * 2 <= c.hp_max
    ]
    if not heridos:
        return
    herido = min(heridos, key=lambda c: live.tracked_hp.get(c.entity_id, 0) / max(1, c.hp_max))
    for slug, nivel in curas:
        intent: dict[str, Any] = {
            "intent_type": "cast_spell",
            "spell_id": slug,
            "target_id": herido.entity_id,
        }
        motivo = await _con_espacio(handle, actor, nivel, **intent)
        if (
            motivo
            and herido.entity_id != actor
            and not await acercarse(handle, actor, herido.entity_id)
        ):
            motivo = await _con_espacio(handle, actor, nivel, **intent)
        if not motivo:
            _anotar(handle, actor, f"espacio:{slug}")
            return


async def _golpe_divino(handle: Any, actor: str, loader: AssetLoader) -> None:
    """PHB 2014: tras impactar cuerpo a cuerpo, gasta el espacio más bajo."""
    live = get_live(handle)
    yo = next((c for c in live.initiative if c.entity_id == actor), None)
    for objetivo in list(getattr(yo, "smite_hits_this_turn", ()) or ()):
        quedan = live.spell_slots_by_entity.get(actor, {})
        espacio = next((n for n in range(1, 6) if quedan.get(n)), None)
        if espacio is None:
            return
        if await _rasgo(
            handle, actor, loader, "divine-smite", target_id=objetivo, slot_level=espacio
        ):
            return
        _anotar(handle, actor, "divine-smite")
        live = get_live(handle)


async def _antes_de_actuar(
    handle: Any, actor: str, member: Any, loader: AssetLoader, curas: list[tuple[str, int]]
) -> None:
    """Furia al empezar, curar a quien lo necesite y Nuevas energías si está mal."""
    clases = member.classes or {}
    live = get_live(handle)
    furioso = "effect:rage" in live.active_effect_ids.get(actor, [])
    if clases.get("barbarian") and not furioso:
        await _gastar(handle, actor, loader, "rage")
    if curas:
        await _curar(handle, actor, curas)
    live = get_live(handle)
    if clases.get("fighter") and live.tracked_hp.get(actor, member.hp_max) * 2 <= member.hp_max:
        await _gastar(handle, actor, loader, "second-wind")
    if getattr(loader, "edition", "2024") != "2014":
        # 2024: la Ráfaga es una acción adicional suelta; el motor cierra el
        # turno al terminar la acción de Atacar, así que va primero.
        live = get_live(handle)
        enemigos = _vivos(live, set(live.encounter_ids))
        if enemigos:
            await _rafaga(
                handle, actor, member, loader, min(enemigos, key=lambda e: _cerca(live, actor, e))
            )


async def _rafaga(handle: Any, actor: str, member: Any, loader: AssetLoader, objetivo: str) -> None:
    """Monje: Ráfaga de golpes con la acción adicional (gasta ki)."""
    if (member.classes or {}).get("monk", 0) < 2:
        return
    motivo = await _rasgo(handle, actor, loader, "flurry-of-blows")
    if motivo == "sin_rasgo":
        motivo = await _rasgo(handle, actor, loader, "monks-focus", "Flurry of Blows")
    if motivo:
        return
    _anotar(handle, actor, "flurry")
    for _ in range(3):
        if await _atacar(handle, actor, objetivo, [("unarmed-strike", False)]):
            return


def _conocidos(member: Any, loader: AssetLoader, slugs: tuple[str, ...]) -> list[tuple[str, int]]:
    out = []
    for slug in slugs:
        if slug in (member.spells_known or ()):
            sp = loader.get_spell(slug)
            if sp is not None and sp.level >= 1:
                out.append((slug, int(sp.level)))
    return out


async def _magia(
    handle: Any,
    actor: str,
    objetivo: str,
    conjuros: list[tuple[str, int]],
    trucos: list[str],
    armas: list[tuple[str, bool]],
) -> str:
    """Lanzador: conjuro con espacio, si no un truco, si no el arma."""
    motivo = await _conjuro_de_danio(handle, actor, objetivo, conjuros) if conjuros else "x"
    if motivo and motivo not in _SIN_ACCIONES and trucos:
        motivo = await _truco(handle, actor, objetivo, trucos)
    if motivo and motivo not in _SIN_ACCIONES:
        motivo = await _atacar(handle, actor, objetivo, armas)
    return motivo


@dataclass
class _Plan:
    """Lo que el personaje puede usar en su turno automático."""

    armas: list[tuple[str, bool]]
    trucos: list[str]
    conjuros: list[tuple[str, int]]
    armas_primero: bool
    paladin: bool
    oleada: bool


async def _accion(handle: Any, actor: str, objetivo: str, plan: _Plan) -> str:
    """Un paso del turno: conjuro, truco o ataque, y Golpe divino si impactó."""
    if (plan.trucos or plan.conjuros) and not plan.armas_primero:
        motivo = await _magia(handle, actor, objetivo, plan.conjuros, plan.trucos, plan.armas)
    else:
        motivo = await _atacar(handle, actor, objetivo, plan.armas)
        if motivo and motivo not in _SIN_ACCIONES and plan.trucos:
            motivo = await _truco(handle, actor, objetivo, plan.trucos)
    return motivo


async def turno_automatico(handle: Any, actor: str, member: Any, loader: AssetLoader) -> None:
    """Juega el turno de un personaje con la estrategia simple y lo termina.

    Gasta sus recursos como lo haría un jugador: Furia al empezar, cura a un
    compañero malherido, Nuevas energías si está a la mitad, conjuros con
    espacio antes que trucos (si es lanzador), Golpe divino al impactar,
    Oleada de acción cuando se le acaba la acción y Ráfaga de golpes."""
    armas = _armas(member, loader)
    magia = max(member.intelligence, member.wisdom, member.charisma)
    clases = member.classes or {}
    plan = _Plan(
        armas=armas,
        trucos=[s for s in _TRUCOS_DE_DANIO if s in (member.spells_known or ())],
        conjuros=_conocidos(member, loader, _CONJUROS_DE_DANIO),
        armas_primero=bool(armas) and magia <= max(member.strength, member.dexterity),
        paladin=clases.get("paladin", 0) >= 2,
        oleada=clases.get("fighter", 0) >= 2,
    )
    await _antes_de_actuar(handle, actor, member, loader, _conocidos(member, loader, _CURAS))
    objetivo = ""
    for _ in range(10):
        if not _es_su_turno(handle, actor):
            return
        live = get_live(handle)
        enemigos = _vivos(live, set(live.encounter_ids))
        if not enemigos:
            break
        objetivo = min(enemigos, key=lambda e: live.tracked_hp.get(e, 999))
        motivo = await _accion(handle, actor, objetivo, plan)
        if plan.paladin:
            await _golpe_divino(handle, actor, loader)
        if motivo and plan.oleada and motivo not in ("combat_ended", "not_your_turn"):
            plan.oleada = False
            if await _gastar(handle, actor, loader, "action-surge"):
                continue
        if motivo:
            break
    if objetivo and _es_su_turno(handle, actor) and _vivos(get_live(handle), {objetivo}):
        await _rafaga(handle, actor, member, loader, objetivo)
    if _es_su_turno(handle, actor):
        await _intentar(handle, actor, intent_type="pass")


def _lado_fuera(live: Any, miembros: dict[str, Any]) -> bool:
    """Un bando entero caído: el combate ya está decidido."""
    enemigos = _vivos(live, set(live.encounter_ids))
    pjs = _vivos(live, set(miembros))
    return not enemigos or not pjs


async def jugar_turno(
    handle: Any, miembros: dict[str, Any], loader: AssetLoader
) -> tuple[str, list[Any]]:
    """Juega el turno de quien le toque. Devuelve su id y lo que pasó."""
    _BUFFER[handle.handle_id] = list(drain_pending_events(handle))
    live = get_live(handle)
    actual = live.initiative[live.current_turn_index].entity_id
    if actual in miembros:
        if actual in live.dead_ids:
            await _intentar(handle, actual, intent_type="pass")
        else:
            await turno_automatico(handle, actual, miembros[actual], loader)
        if _es_su_turno(handle, actual):
            # Inconsciente o sin nada que hacer: pasar sí o sí.
            await _intentar(handle, actual, intent_type="pass")
    else:
        with contextlib.suppress(IntentRejectedError):
            await advance_monster_turn(handle)
        _guardar_eventos(handle)
    _guardar_eventos(handle)
    return str(actual), _BUFFER.pop(handle.handle_id, [])


# ── simulación ──────────────────────────────────────────────────────────────


async def _una_pelea(
    party: list[Any],
    encuentro: list[Any],
    semilla: int,
    rondas: int,
    loader: AssetLoader,
    sesion: str,
) -> dict[str, Any]:
    res = await start_combat(
        session_id=sesion,
        party=[m.model_copy(deep=True) for m in party],
        encounter=[m.model_copy(deep=True) for m in encuentro],
        grid_scene=GridScene(width=12, height=12),
        rng_seed=semilla,
    )
    handle = res.handle
    miembros = {m.entity_id: m for m in party}
    danio: Counter[str] = Counter()
    golpes: Counter[str] = Counter()
    ataques: Counter[str] = Counter()
    caidos: set[str] = set()
    curacion: Counter[str] = Counter()
    pasos = 0
    try:
        while pasos < 400 * rondas:
            pasos += 1
            live = get_live(handle)
            if live.ended or live.round_number > rondas or _lado_fuera(live, miembros):
                break
            actor, eventos = await jugar_turno(handle, miembros, loader)
            atacante = actor
            for ev in eventos:
                if ev.type == "attack_rolled":
                    atacante = ev.attacker_id
                if ev.type == "damage_applied":
                    danio[atacante] += ev.amount
                elif ev.type == "attack_rolled":
                    ataques[ev.attacker_id] += 1
                    golpes[ev.attacker_id] += int(ev.is_hit)
                elif ev.type in ("unconscious", "death"):
                    caidos.add(ev.target_id)
                elif ev.type == "healing_applied":
                    curacion[actor] += ev.amount
        live = get_live(handle)
        ronda_final = live.round_number
        pg = {e: live.tracked_hp.get(e, 0) for e in miembros}
        # Todo el grupo caído (aunque nadie haya muerto) es una derrota; todos
        # los enemigos fuera, una victoria. El motor solo lo marca si mueren.
        decidido = (
            "defeat_tpk"
            if not _vivos(live, set(miembros))
            else ("victory" if not _vivos(live, set(live.encounter_ids)) else "")
        )
    finally:
        usos = _USOS.pop(handle.handle_id, Counter())
        final = await end_combat(handle)
    return {
        "resultado": decidido or final.outcome.ended_reason,
        "rondas": min(ronda_final, rondas),
        "danio": dict(danio),
        "golpes": dict(golpes),
        "ataques": dict(ataques),
        "caidos": caidos,
        "muertos": {d.target_id for d in final.outcome.deaths},
        "pg": pg,
        "usos": usos,
        "curacion": dict(curacion),
    }


def _recursos(
    corridas: list[dict[str, Any]], eid: str, loader: AssetLoader
) -> list[dict[str, Any]]:
    """Lo que gastó un personaje, en promedio por pelea."""
    total: Counter[str] = Counter()
    for c in corridas:
        for (actor, recurso), veces in c["usos"].items():
            if actor == eid:
                total[recurso] += veces
    out = []
    for recurso, veces in total.most_common():
        if recurso.startswith("espacio:"):
            slug = recurso.removeprefix("espacio:")
            sp = loader.get_spell(slug)
            nombre = f"{nombre_es('spells', slug, sp.name if sp else slug)} (espacio de conjuro)"
        elif recurso == "divine-smite":
            nombre = "Golpe divino (espacio de conjuro)"
        else:
            nombre = _RECURSOS_ES.get(recurso) or nombre_libre(recurso)
        out.append({"nombre": nombre, "por_pelea": round(veces / len(corridas), 1)})
    return out


def _resumen(
    corridas: list[dict[str, Any]],
    party: list[Any],
    nombres: dict[str, str],
    loader: AssetLoader,
) -> dict[str, Any]:
    n = len(corridas)
    resultados = Counter(c["resultado"] for c in corridas)
    por_pj = []
    for m in party:
        eid = m.entity_id
        danios = [c["danio"].get(eid, 0) for c in corridas]
        rondas = [max(1, c["rondas"]) for c in corridas]
        ataques = sum(c["ataques"].get(eid, 0) for c in corridas)
        golpes = sum(c["golpes"].get(eid, 0) for c in corridas)
        por_pj.append(
            {
                "id": eid,
                "nombre": nombres.get(eid, m.name),
                "pg_max": m.hp_max,
                "danio_por_ronda": round(
                    statistics.mean(d / r for d, r in zip(danios, rondas, strict=True)), 1
                ),
                "danio_total": round(statistics.mean(danios), 1),
                "acierto": round(100 * golpes / ataques) if ataques else None,
                "cae": round(100 * sum(eid in c["caidos"] for c in corridas) / n),
                "muere": round(100 * sum(eid in c["muertos"] for c in corridas) / n),
                "pg_final": round(statistics.mean(c["pg"].get(eid, 0) for c in corridas), 1),
                "curacion": round(statistics.mean(c["curacion"].get(eid, 0) for c in corridas), 1),
                "recursos": _recursos(corridas, eid, loader),
            }
        )
    rondas_todas = [c["rondas"] for c in corridas]
    return {
        "veces": n,
        "victorias": round(100 * resultados.get("victory", 0) / n, 1),
        "derrotas": round(100 * resultados.get("defeat_tpk", 0) / n, 1),
        "sin_terminar": round(
            100 * (n - resultados.get("victory", 0) - resultados.get("defeat_tpk", 0)) / n, 1
        ),
        "rondas_promedio": round(statistics.mean(rondas_todas), 1),
        "rondas_min": min(rondas_todas),
        "rondas_max": max(rondas_todas),
        "personajes": por_pj,
        "histograma_rondas": dict(sorted(Counter(rondas_todas).items())),
    }


async def simular(state: BridgeState, req: SimulacionLab) -> dict[str, Any]:
    assert state.loader is not None
    party, encuentro, nombres = _specs(state, req)
    base = resolve_seed(req.semilla)
    inicio = time.perf_counter()
    corridas = []
    for i in range(req.veces):
        # Entre pelea y pelea, dejar contestar a los demás pedidos (la hoja,
        # la sala online): si no, el servidor queda mudo hasta terminar.
        await asyncio.sleep(0)
        try:
            corridas.append(
                await _una_pelea(
                    party, encuentro, base + i, req.rondas, state.loader, f"lab-sim-{base}-{i}"
                )
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    out = _resumen(corridas, party, nombres, state.loader)
    out["semilla"] = base
    out["segundos"] = round(time.perf_counter() - inicio, 2)
    return out


# ── combate a la vista ──────────────────────────────────────────────────────


def _opciones(member: Any, loader: AssetLoader) -> dict[str, Any]:
    armas = [
        {
            "slug": slug,
            "nombre": nombre_es("items", slug, getattr(loader.get_item(slug), "name", slug)),
            "distancia": distancia,
        }
        for slug, distancia in _armas(member, loader)
    ]
    conjuros = []
    for slug in member.spells_known or ():
        sp = loader.get_spell(slug)
        if sp is not None:
            conjuros.append(
                {"slug": slug, "nombre": nombre_es("spells", slug, sp.name), "nivel": sp.level}
            )
    conjuros.sort(key=lambda s: (s["nivel"], s["nombre"]))
    return {
        "armas": armas,
        "conjuros": conjuros,
        "espacios": {str(k): v for k, v in (member.spell_slots or {}).items()},
    }


def vista(session: CombatSession, miembros: dict[str, Any], loader: AssetLoader) -> dict[str, Any]:
    live = get_live(session.handle)
    filas = []
    for c in live.initiative:
        eid = c.entity_id
        filas.append(
            {
                "id": eid,
                "nombre": session.names.get(eid, c.name),
                "iniciativa": c.initiative,
                "pg": live.tracked_hp.get(eid, c.hp_current),
                "pg_max": c.hp_max,
                "ca": getattr(c, "ac", None),
                "bando": "pj"
                if eid in miembros
                else ("aliado" if eid in live.party_ids else "enemigo"),
                "muerto": eid in live.dead_ids,
                "estados": sorted(live.active_conditions.get(eid, set())),
                "celda": live.actor_zone.get(eid),
            }
        )
    actual = ""
    if 0 <= live.current_turn_index < len(live.initiative):
        actual = live.initiative[live.current_turn_index].entity_id
    return {
        "ronda": live.round_number,
        "actual": actual,
        "es_personaje": actual in miembros,
        "terminado": live.ended or _lado_fuera(live, miembros),
        "ganaron": bool(miembros) and not _vivos(live, set(live.encounter_ids)),
        "orden": filas,
        "ataques_restantes": live.turn.attacks_remaining,
        "opciones": _opciones(miembros[actual], loader) if actual in miembros else None,
        "semilla": session.seed,
    }


def _vd(cr: float) -> str:
    return {0.125: "1/8", 0.25: "1/4", 0.5: "1/2"}.get(cr, f"{cr:g}")


class _Laboratorio:
    """Los combates a la vista abiertos y lo que cada ruta hace con ellos."""

    def __init__(self, state: BridgeState) -> None:
        self.state = state
        # cid → miembros del grupo, para ofrecer armas y conjuros y jugar en automático.
        self.miembros: dict[str, dict[str, Any]] = {}

    @property
    def loader(self) -> AssetLoader:
        assert self.state.loader is not None
        return self.state.loader

    def sesion(self, cid: str) -> CombatSession:
        s = self.state.sessions.get(cid)
        if s is None or cid not in self.miembros:
            raise HTTPException(status_code=404, detail="Ese combate ya no existe.")
        return s

    async def saltar_muertos(self, cid: str, s: CombatSession) -> list[Any]:
        """Los muertos no juegan: si el turno es de uno, se pasa solo."""
        eventos: list[Any] = []
        for _ in range(64):
            live = get_live(s.handle)
            if live.ended or _lado_fuera(live, self.miembros[cid]):
                break
            actual = live.initiative[live.current_turn_index].entity_id
            if actual not in live.dead_ids:
                break
            _, nuevos = await jugar_turno(s.handle, self.miembros[cid], self.loader)
            eventos.extend(nuevos)
        return eventos

    def respuesta(self, cid: str, s: CombatSession, eventos: list[Any]) -> dict[str, Any]:
        muertos = get_live(s.handle).dead_ids
        crudos = [
            e.model_dump()
            for e in eventos
            if not (e.type == "turn_started" and e.actor_id in muertos)
        ]
        fallo = next((e for e in crudos if e["type"] in _FALLIDOS), None)
        return {
            "combate": cid,
            "fallo": str(fallo.get("reason") or "fallo") if fallo else "",
            "narracion": narrar(crudos, s.names),
            "vista": vista(s, self.miembros[cid], self.loader),
        }

    async def empezar(self, req: CombateLab) -> dict[str, Any]:
        state = self.state
        party, encuentro, nombres = _specs(state, req)
        semilla = resolve_seed(req.semilla)
        cid = f"lab{state.next_combat_id}"
        state.next_combat_id += 1
        escena = GridScene(width=12, height=12)
        try:
            res = await start_combat(
                session_id=cid,
                party=party,
                encounter=encuentro,
                grid_scene=escena,
                rng_seed=semilla,
                # A la vista, el turno lo cierra el jugador con «Terminar
                # turno»: atacar no lo termina, y quedan el movimiento y la
                # acción adicional.
                manual_turn_end=True,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=error_es(exc)) from exc
        s = CombatSession(handle=res.handle, names=nombres, grid=escena, seed=semilla)
        state.sessions[cid] = s
        self.miembros[cid] = {m.entity_id: m for m in party}
        eventos = _drain(s)
        await _evict_least_recently_used(state)
        for viejo in [c for c in self.miembros if c not in state.sessions]:
            del self.miembros[viejo]
        if cid not in state.sessions:
            raise HTTPException(status_code=503, detail="Demasiados combates abiertos.")
        return self.respuesta(cid, s, eventos)

    async def accion(self, cid: str, req: AccionLab) -> dict[str, Any]:
        s = self.sesion(cid)
        _drain(s)
        campos = req.model_dump(exclude={"actor_id"}, exclude_none=True)
        try:
            intent = PlayerIntent(**campos)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=error_es(exc)) from exc
        try:
            await submit_player_intent(s.handle, req.actor_id, intent)
        except IntentRejectedError as exc:
            _drain(s)
            raise HTTPException(status_code=409, detail=exc.reason) from exc
        except ValueError as exc:
            _drain(s)
            raise HTTPException(status_code=422, detail=error_es(exc)) from exc
        eventos = _drain(s)
        eventos += await self.saltar_muertos(cid, s)
        return self.respuesta(cid, s, eventos)

    async def acercar(self, cid: str, req: AcercarLab) -> dict[str, Any]:
        s = self.sesion(cid)
        _drain(s)
        _BUFFER[s.handle.handle_id] = []
        motivo = await acercarse(s.handle, req.actor_id, req.target_id)
        eventos = [*_BUFFER.pop(s.handle.handle_id, []), *_drain(s)]
        resp = self.respuesta(cid, s, eventos)
        resp["fallo"] = motivo
        return resp

    async def auto(self, cid: str) -> dict[str, Any]:
        s = self.sesion(cid)
        _drain(s)
        eventos: list[Any] = []
        if not get_live(s.handle).ended:
            _, eventos = await jugar_turno(s.handle, self.miembros[cid], self.loader)
        eventos = [*eventos, *_drain(s), *await self.saltar_muertos(cid, s)]
        for ev in eventos:
            if isinstance(ev, CombatantJoined):
                s.names[ev.entity_id] = ev.name
        return self.respuesta(cid, s, eventos)

    async def terminar(self, cid: str) -> dict[str, Any]:
        s = self.sesion(cid)
        _USOS.pop(s.handle.handle_id, None)
        final = await end_combat(s.handle)
        del self.state.sessions[cid]
        self.miembros.pop(cid, None)
        motivo = {
            "victory": "Ganaron los personajes.",
            "defeat_tpk": "Cayeron todos los personajes.",
            "flee": "Huyeron.",
            "forced": "Combate terminado a mano.",
        }.get(final.outcome.ended_reason, final.outcome.ended_reason)
        return {"resultado": final.outcome.ended_reason, "texto": motivo}

    def monstruos(self) -> list[dict[str, Any]]:
        loader = self.loader
        filas = []
        for slug in loader.list_slugs("monsters"):
            m = loader.get_monster(slug)
            # Las criaturas invocadas solo entran con su conjuro: sola no pelea.
            if m is None or uses_summon_roll_data(m):
                continue
            filas.append(
                {
                    "slug": slug,
                    "nombre": nombre_es("monsters", slug, m.name),
                    "vd": _vd(m.cr),
                    "pg": m.hp,
                    "ca": m.ac,
                }
            )
        filas.sort(key=lambda f: str(f["nombre"]).lower())
        return filas


def build_laboratorio_router(state: BridgeState) -> APIRouter:
    router = APIRouter()
    lab = _Laboratorio(state)

    @router.post("/v1/laboratorio/combate")
    async def empezar(req: CombateLab) -> dict[str, Any]:
        return await lab.empezar(req)

    @router.get("/v1/laboratorio/combate/{cid}")
    async def ver(cid: str) -> dict[str, Any]:
        s = lab.sesion(cid)
        return {"combate": cid, "narracion": [], "vista": vista(s, lab.miembros[cid], lab.loader)}

    @router.post("/v1/laboratorio/combate/{cid}/accion")
    async def accion(cid: str, req: AccionLab) -> dict[str, Any]:
        return await lab.accion(cid, req)

    @router.post("/v1/laboratorio/combate/{cid}/acercarse")
    async def acercar(cid: str, req: AcercarLab) -> dict[str, Any]:
        """Lleva al personaje lo más cerca del objetivo que le dé el movimiento."""
        return await lab.acercar(cid, req)

    @router.post("/v1/laboratorio/combate/{cid}/auto")
    async def auto(cid: str) -> dict[str, Any]:
        """Juega el turno de quien le toque (monstruo o personaje en automático)."""
        return await lab.auto(cid)

    @router.post("/v1/laboratorio/combate/{cid}/terminar")
    async def terminar(cid: str) -> dict[str, Any]:
        return await lab.terminar(cid)

    @router.post("/v1/laboratorio/simular")
    async def ruta_simular(req: SimulacionLab) -> dict[str, Any]:
        return await simular(state, req)

    @router.get("/v1/laboratorio/monstruos")
    def monstruos() -> list[dict[str, Any]]:
        return lab.monstruos()

    return router


__all__ = ["build_laboratorio_router", "peticion_personaje", "simular"]
