"""Pruebas masivas: miles de casos al azar por área, en 2014 y en 2024.

Cada caso arma algo al azar (un personaje, un combate, un conjuro lanzado, un
objeto usado, un monstruo peleando, cambios de modos...) y lo hace correr por
el motor real. Clasifica cada caso en:

* ``ok`` — anduvo y cumple las reglas básicas que se revisan (PG entre 0 y el
  máximo, CA razonable, el combate avanza...);
* ``rechazado`` — el motor dijo que no con un motivo (una acción ilegal, un
  personaje mal armado): es lo esperado para un caso al azar;
* ``error`` — una excepción inesperada o una regla básica rota: eso es un bug.

Uso::

    uv run python tools/pruebas_masivas.py --casos 10000 --procesos 4
    uv run python tools/pruebas_masivas.py --area combates --edicion 2014 --casos 200

Escribe un resumen en ``--salida`` (JSON) con cada tipo de error, cuántas
veces salió y la semilla de un caso que lo reproduce (``--repro area:ed:semilla``).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import random
import re
import sys
import tempfile
import time
import traceback
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

AREAS = (
    "personajes",
    "combates",
    "conjuros",
    "objetos",
    "monstruos",
    "modos",
    "dados",
)
EDICIONES = ("2014", "2024")


class Rechazo(Exception):
    """El motor rechazó el caso con un motivo: no es un bug."""


# ── Catálogo por edición (se arma una vez por proceso) ───────────────────────

_CAT: dict[str, Any] = {}


def _catalogo(edicion: str) -> dict[str, Any]:
    if edicion in _CAT:
        return _CAT[edicion]
    from dnd5e_engine import configure_lib_loader
    from dnd5e_srd_data.loader import BundledAssetLoader
    from dnd5e_srd_data.schema.item import Armor, MagicItem, Weapon

    loader = BundledAssetLoader(edition=edicion)  # type: ignore[arg-type]
    configure_lib_loader(loader)
    subclases: dict[str, list[str]] = {}
    for slug in loader.list_slugs("subclasses"):
        sub = loader.get_subclass(slug)
        if sub is not None:
            subclases.setdefault(sub.class_identifier, []).append(slug)
    armas, armaduras, magicos, objetos = [], [], [], []
    for slug in loader.list_slugs("items"):
        item = loader.get_item(slug)
        objetos.append(slug)
        if isinstance(item, Weapon):
            armas.append(slug)
        elif isinstance(item, Armor):
            armaduras.append(slug)
        elif isinstance(item, MagicItem):
            magicos.append(slug)
    clases = loader.list_slugs("classes")
    lanzadores = [
        c
        for c in clases
        if str(loader.get_class(c).spellcasting.progression) not in ("none", "")
    ]
    conjuros_por_nivel: dict[int, list[str]] = {}
    for slug in loader.list_slugs("spells"):
        sp = loader.get_spell(slug)
        if sp is not None:
            conjuros_por_nivel.setdefault(sp.level, []).append(slug)
    from dnd5e_engine.activities.conjuration import uses_summon_roll_data

    monstruos = []
    for slug in loader.list_slugs("monsters"):
        m = loader.get_monster(slug)
        # Las criaturas de invocación solo entran con su conjuro (el bridge
        # las rechaza solas).
        if m is not None and not uses_summon_roll_data(m):
            monstruos.append((slug, float(m.cr or 0)))
    cat = {
        "loader": loader,
        "razas": loader.list_slugs("species"),
        "clases": clases,
        "lanzadores": lanzadores,
        "subclases": subclases,
        "trasfondos": loader.list_slugs("backgrounds"),
        "armas": armas,
        "armaduras": armaduras,
        "magicos": magicos,
        "objetos": objetos,
        "conjuros": conjuros_por_nivel,
        "monstruos": monstruos,
    }
    _CAT[edicion] = cat
    return cat


# ── Personajes al azar ───────────────────────────────────────────────────────

_ARRAY = [15, 14, 13, 12, 10, 8]
_HAB = ["str", "dex", "con", "int", "wis", "cha"]


def _caracteristicas(rng: random.Random) -> dict[str, int]:
    if rng.random() < 0.5:
        vals = _ARRAY[:]
        rng.shuffle(vals)
    else:
        vals = [sum(sorted(rng.randint(1, 6) for _ in range(4))[1:]) for _ in range(6)]
    return dict(zip(_HAB, vals, strict=True))


def _build_al_azar(
    rng: random.Random,
    cat: dict[str, Any],
    *,
    nivel: int | None = None,
    clase: str | None = None,
    equipo: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    nivel = nivel or rng.randint(1, 20)
    clase = clase or rng.choice(cat["clases"])
    build: dict[str, Any] = {
        "species_slug": rng.choice(cat["razas"]),
        "ability_scores": _caracteristicas(rng),
    }
    if nivel >= 2 and rng.random() < 0.2:
        otra = rng.choice([c for c in cat["clases"] if c != clase])
        primera = rng.randint(1, nivel - 1)
        build["classes"] = {clase: primera, otra: nivel - primera}
        nivel_clase = primera
    else:
        build["class_slug"] = clase
        build["level"] = nivel
        nivel_clase = nivel
    subs = cat["subclases"].get(clase, [])
    # A veces antes del nivel en que se elige: el motor debe rechazarlo.
    if subs and rng.random() < (0.9 if nivel_clase >= 3 else 0.5):
        build["subclass_slug"] = rng.choice(subs)
    if cat["trasfondos"] and rng.random() < 0.8:
        build["background_slug"] = rng.choice(cat["trasfondos"])
    if equipo is None:
        eq: list[str] = []
        if rng.random() < 0.9 and cat["armas"]:
            eq += rng.sample(cat["armas"], k=min(len(cat["armas"]), rng.randint(1, 2)))
        if rng.random() < 0.6 and cat["armaduras"]:
            eq.append(rng.choice(cat["armaduras"]))
        equipo = tuple(dict.fromkeys(eq))
    build["equipment"] = equipo
    return build


def _conjuros_al_azar(
    rng: random.Random, cat: dict[str, Any], max_nivel: int
) -> list[str]:
    pool = [s for lvl, ss in cat["conjuros"].items() if lvl <= max_nivel for s in ss]
    return rng.sample(pool, k=min(len(pool), rng.randint(0, 5))) if pool else []


def _derivar(
    build: dict[str, Any], *, nombre: str, eid: str, conjuros: list[str], zona: str
):
    from dnd5e_engine import make_build_spec
    from nat20_bridge.sheet import derive_sheet

    try:
        spec = make_build_spec(**build)
        return derive_sheet(
            spec,
            name=nombre,
            entity_id=eid,
            loader=_CAT_ACTUAL["loader"],
            spells_known=conjuros,
            zone_id=zona,
            initiative=None,
        )
    except (ValueError, KeyError) as exc:  # pydantic.ValidationError es ValueError
        if isinstance(exc, KeyError):
            raise  # un KeyError al armar un personaje es un bug, no un rechazo
        errores = getattr(exc, "errors", None)
        if callable(errores):
            e0 = errores()[0]
            raise Rechazo(f"{e0.get('loc')}: {e0['msg']}") from exc
        raise Rechazo(str(exc).splitlines()[0]) from exc


_CAT_ACTUAL: dict[str, Any] = {}


def _revisar_hoja(m: Any, nivel_total: int) -> None:
    assert m.character_level == nivel_total, (
        f"nivel {m.character_level} != {nivel_total}"
    )
    assert 1 <= m.hp_max <= 20 * 12 + 20 * 10 + 40, f"PG máximos raros: {m.hp_max}"
    assert m.hp_current == m.hp_max, f"PG actuales {m.hp_current} != máximo {m.hp_max}"
    assert 5 <= m.ac <= 35, f"CA rara: {m.ac}"
    for hab in (
        "strength",
        "dexterity",
        "constitution",
        "intelligence",
        "wisdom",
        "charisma",
    ):
        v = getattr(m, hab)
        assert 1 <= v <= 30, f"{hab} fuera de rango: {v}"
    for lvl, n in m.spell_slots.items():
        assert 1 <= int(lvl) <= 9 and 0 <= n <= 4, f"espacios raros: {m.spell_slots}"
    for lvl, n in m.pact_slots.items():
        assert 1 <= int(lvl) <= 5 and 0 <= n <= 4, (
            f"espacios de pacto raros: {m.pact_slots}"
        )
    assert m.base_speed >= 0, f"velocidad negativa: {m.base_speed}"


def _nivel_total(build: dict[str, Any]) -> int:
    return sum(build["classes"].values()) if "classes" in build else build["level"]


def _max_nivel_conjuro(m: Any) -> int:
    niveles = [int(k) for k, v in {**m.spell_slots, **m.pact_slots}.items() if v]
    return max(niveles, default=0)


# ── Combate ──────────────────────────────────────────────────────────────────


def _monstruo_spec(slug: str, n: int, zona: str):
    from dnd5e_engine import EncounterMemberSpec
    from dnd5e_engine.lib_loader import is_2014

    m = _CAT_ACTUAL["loader"].get_monster(slug)
    return EncounterMemberSpec(
        entity_id=f"mon:{slug}-{n}",
        entity_type="Monster",
        name=f"{m.name} {n}",
        initiative=None,
        hp_current=m.hp,
        hp_max=m.hp,
        ac=m.ac or 10,
        attack_bonus=None if is_2014() else 0,
        dexterity=m.ability_scores.dex,
        zone_id=zona,
        monster_template_slug=slug,
        creature_type=str(m.creature_type),
        damage_resistances=list(m.damage_resistances),
        damage_immunities=list(m.damage_immunities),
        damage_vulnerabilities=list(m.damage_vulnerabilities),
        condition_immunities=list(m.condition_immunities),
    )


def _vecina(zona: str, ancho: int, rng: random.Random) -> str:
    x, y = (int(v) for v in zona.split(","))
    opciones = [
        (x + dx, y + dy)
        for dx in (-1, 0, 1)
        for dy in (-1, 0, 1)
        if (dx or dy) and 0 <= x + dx < ancho and 0 <= y + dy < ancho
    ]
    nx, ny = rng.choice(opciones)
    return f"{nx},{ny}"


async def _intentar(handle: Any, actor: str, **campos: Any) -> str:
    from dnd5e_engine import IntentRejectedError, PlayerIntent, submit_player_intent

    try:
        intent = PlayerIntent(**campos)
    except ValueError:
        return "rechazado"
    try:
        await submit_player_intent(handle, actor, intent)
    except IntentRejectedError:
        return "rechazado"
    except (TypeError, KeyError, AttributeError, IndexError, AssertionError) as exc:
        exc.add_note(f"{actor}: {campos}")
        raise
    except ValueError as exc:
        # El motor no sabe resolver ese caso todavía (BACKLOG): no es un crash.
        que = (
            campos.get("spell_id") or campos.get("item_id") or campos.get("feature_id")
        )
        que = que or campos.get("weapon_id") or campos["intent_type"]
        _NO_SOPORTADO[f"{campos['intent_type']} {que}: {_firma(str(exc))}"] += 1
        return "no_soportado"
    return "ok"


_NO_SOPORTADO: Counter[str] = Counter()


class _CapturaAvisos(logging.Handler):
    """Cuenta los avisos del motor que marcan algo que no supo resolver."""

    def emit(self, record: logging.LogRecord) -> None:
        msg = record.getMessage()
        if msg.startswith("monster_action_unresolvable"):
            nombre = re.sub(
                r" \d+$", "", msg.split("name=", 1)[-1].split(" error=", 1)[0]
            )
            error = _firma(msg.split("error=", 1)[-1])
            _NO_SOPORTADO[f"monstruo {nombre}: {error}"] += 1


def _instalar_captura() -> None:
    raiz = logging.getLogger()
    if not any(isinstance(h, _CapturaAvisos) for h in raiz.handlers):
        raiz.addHandler(_CapturaAvisos(level=logging.WARNING))


def _vivos(live: Any, ids: set[str]) -> list[str]:
    return [e for e in ids if e not in live.dead_ids and live.tracked_hp.get(e, 1) > 0]


async def _turno_personaje(
    handle: Any,
    actor: str,
    member: Any,
    rng: random.Random,
    forzado: dict[str, Any] | None,
) -> None:
    from dnd5e_engine import get_live

    live = get_live(handle)
    enemigos = _vivos(live, set(live.encounter_ids))
    aliados = _vivos(live, set(live.party_ids))
    armas = [e for e in member.equipment if e in _CAT_ACTUAL["armas"]] or [
        "unarmed-strike"
    ]
    if forzado:
        await _intentar(handle, actor, **forzado)
    for _ in range(rng.randint(1, 4)):
        live = get_live(handle)
        if live.ended or not _es_turno(live, actor):
            return
        if not enemigos:
            break
        objetivo = rng.choice(enemigos)
        r = rng.random()
        if r < 0.35:
            zona = live.actor_zone.get(objetivo)
            if zona:
                await _intentar(
                    handle,
                    actor,
                    intent_type="move",
                    target_zone_id=_vecina(zona, 12, rng),
                )
            await _intentar(
                handle,
                actor,
                intent_type="attack",
                target_id=objetivo,
                weapon_id=rng.choice(armas),
            )
        elif r < 0.6 and member.spells_known:
            sp = rng.choice(member.spells_known)
            nivel = _CAT_ACTUAL["loader"].get_spell(sp).level
            blanco = rng.choice(
                [objetivo, actor, rng.choice(aliados) if aliados else actor, None]
            )
            await _intentar(
                handle,
                actor,
                intent_type="cast_spell",
                spell_id=sp,
                target_id=blanco,
                slot_level=nivel or None,
            )
        elif r < 0.7 and member.equipment:
            await _intentar(
                handle,
                actor,
                intent_type="use_item",
                item_id=rng.choice(member.equipment),
            )
        elif r < 0.78 and (member.feats or member.chosen_features):
            feat = rng.choice(list(member.feats) + list(member.chosen_features))
            await _intentar(
                handle,
                actor,
                intent_type="use_feature",
                feature_id=feat,
                target_id=objetivo,
            )
        else:
            tipo = rng.choice(
                ["dodge", "dash", "disengage", "hide", "help", "grapple", "shove"]
            )
            extra = (
                {"target_id": objetivo} if tipo in ("help", "grapple", "shove") else {}
            )
            await _intentar(handle, actor, intent_type=tipo, **extra)
    live = get_live(handle)
    if not live.ended and _es_turno(live, actor):
        res = await _intentar(handle, actor, intent_type="pass")
        if res != "ok":
            raise AssertionError(f"no se pudo pasar el turno de {actor}")


def _es_turno(live: Any, actor: str) -> bool:
    if not 0 <= live.current_turn_index < len(live.initiative):
        return False
    return live.initiative[live.current_turn_index].entity_id == actor


async def _pelear(
    party: list[Any],
    encounter: list[Any],
    seed: int,
    rng: random.Random,
    *,
    rondas: int = 12,
    primer_turno: dict[str, dict[str, Any]] | None = None,
) -> None:
    from dnd5e_engine import (
        GridScene,
        IntentRejectedError,
        advance_monster_turn,
        drain_pending_events,
        end_combat,
        get_live,
        start_combat,
    )

    try:
        res = await start_combat(
            session_id=f"p{seed}",
            party=party,
            encounter=encounter,
            grid_scene=GridScene(width=12, height=12),
            rng_seed=seed,
        )
    except ValueError as exc:
        raise Rechazo(str(exc).splitlines()[0]) from exc
    handle = res.handle
    miembros = {m.entity_id: m for m in party}
    forzados = dict(primer_turno or {})
    try:
        pasos = 0
        sin_avance = 0
        ultimo = None
        while pasos < 60 * rondas:
            pasos += 1
            live = get_live(handle)
            if live.ended or live.round_number > rondas:
                break
            actual = live.initiative[live.current_turn_index].entity_id
            clave = (live.round_number, live.current_turn_index)
            sin_avance = sin_avance + 1 if clave == ultimo else 0
            ultimo = clave
            if sin_avance > 8:
                raise AssertionError(f"combate trabado en el turno de {actual}")
            if actual in miembros and actual not in live.dead_ids:
                await _turno_personaje(
                    handle, actual, miembros[actual], rng, forzados.pop(actual, None)
                )
            elif actual.startswith("char:"):
                await _intentar(handle, actual, intent_type="pass")
            else:
                try:
                    await advance_monster_turn(handle)
                except IntentRejectedError:
                    pass
                except Exception as exc:
                    exc.add_note(f"turno del monstruo {actual}")
                    raise
            for ev in drain_pending_events(handle):
                amount = getattr(ev, "amount", None)
                if ev.type == "damage_applied" and amount is not None:
                    assert amount >= 0, f"daño negativo: {ev}"
            _revisar_vida(get_live(handle))
    finally:
        await end_combat(handle)


def _revisar_vida(live: Any) -> None:
    for c in live.initiative:
        eid = c.entity_id
        if eid in live.transformations or eid in live.summons:
            continue
        hp = live.tracked_hp.get(eid, c.hp_current)
        assert hp >= 0, f"{eid} con PG negativos: {hp}"
        assert hp <= c.hp_max, f"{eid} con más PG que el máximo: {hp}/{c.hp_max}"


def _monstruos_para(rng: random.Random, nivel: int, k: int) -> list[str]:
    tope = max(0.25, nivel / 2 + 1)
    pool = [s for s, cr in _CAT_ACTUAL["monstruos"] if cr <= tope]
    return [rng.choice(pool) for _ in range(k)]


def _party(rng: random.Random, cat: dict[str, Any], k: int, nivel: int) -> list[Any]:
    party = []
    for i in range(k):
        for _intento in range(6):
            build = _build_al_azar(rng, cat, nivel=nivel)
            try:
                m = _derivar(
                    build,
                    nombre=f"PJ{i}",
                    eid=f"char:pj{i}",
                    conjuros=[],
                    zona=f"0,{i}",
                )
            except Rechazo:
                continue
            # Solo quien lanza conjuros (por clase) recibe conjuros al azar.
            conj = (
                _conjuros_al_azar(rng, cat, _max_nivel_conjuro(m))
                if m.spell_abilities
                else []
            )
            m = m.model_copy(update={"spells_known": conj})
            party.append(m)
            break
    if not party:
        raise Rechazo("no salió ningún personaje válido")
    return party


# ── Áreas ────────────────────────────────────────────────────────────────────


def caso_personajes(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    build = _build_al_azar(rng, cat)
    m = _derivar(build, nombre="PJ", eid="char:pj", conjuros=[], zona="0,0")
    _revisar_hoja(m, _nivel_total(build))


def caso_combates(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    nivel = rng.randint(1, 20)
    party = _party(rng, cat, rng.randint(1, 4), nivel)
    mons = _monstruos_para(rng, nivel, rng.randint(1, 4))
    enc = [_monstruo_spec(s, n + 1, f"6,{n}") for n, s in enumerate(mons)]
    asyncio.run(_pelear(party, enc, i, rng))


def caso_conjuros(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    clase = rng.choice(cat["lanzadores"])
    build = _build_al_azar(rng, cat, nivel=rng.randint(1, 20), clase=clase)
    build.pop("classes", None)
    build["class_slug"] = clase
    build["level"] = build.get("level") or rng.randint(1, 20)
    m = _derivar(build, nombre="Mago", eid="char:mago", conjuros=[], zona="0,0")
    tope = _max_nivel_conjuro(m)
    pool = [s for lvl, ss in cat["conjuros"].items() if lvl <= tope for s in ss]
    sp = pool[i % len(pool)] if i < len(pool) * 2 else rng.choice(pool)
    m = m.model_copy(update={"spells_known": [sp]})
    nivel_sp = cat["loader"].get_spell(sp).level
    mons = _monstruos_para(rng, _nivel_total(build), rng.randint(1, 3))
    enc = [
        _monstruo_spec(s, n + 1, f"{rng.randint(1, 6)},{n}") for n, s in enumerate(mons)
    ]
    objetivo = rng.choice([enc[0].entity_id, "char:mago", None])
    forz = {
        "intent_type": "cast_spell",
        "spell_id": sp,
        "target_id": objetivo,
        "slot_level": rng.randint(nivel_sp, max(nivel_sp, tope)) if nivel_sp else None,
    }
    asyncio.run(_pelear([m], enc, i, rng, rondas=3, primer_turno={"char:mago": forz}))


def caso_objetos(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    obj = (
        cat["objetos"][i % len(cat["objetos"])]
        if i < len(cat["objetos"])
        else rng.choice(cat["objetos"])
    )
    build = _build_al_azar(rng, cat, equipo=(obj,))
    if getattr(cat["loader"].get_item(obj), "requires_attunement", False):
        build["attuned_items"] = (obj,)
    m = _derivar(build, nombre="PJ", eid="char:pj", conjuros=[], zona="0,0")
    _revisar_hoja(m, _nivel_total(build))
    mons = _monstruos_para(rng, _nivel_total(build), 1)
    enc = [_monstruo_spec(mons[0], 1, "1,0")]
    if obj in cat["armas"]:
        forz = {
            "intent_type": "attack",
            "target_id": enc[0].entity_id,
            "weapon_id": obj,
        }
    else:
        forz = {
            "intent_type": "use_item",
            "item_id": obj,
            "target_id": rng.choice([enc[0].entity_id, None]),
        }
    asyncio.run(_pelear([m], enc, i, rng, rondas=3, primer_turno={"char:pj": forz}))


def caso_monstruos(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    mons = cat["monstruos"]
    slug, cr = mons[i % len(mons)] if i < len(mons) * 3 else rng.choice(mons)
    nivel = max(1, min(20, int(cr) + rng.randint(-1, 3)))
    party = _party(rng, cat, rng.randint(1, 3), nivel)
    enc = [_monstruo_spec(slug, 1, "3,0")]
    if rng.random() < 0.4:
        enc.append(_monstruo_spec(slug, 2, "3,1"))
    asyncio.run(_pelear(party, enc, i, rng, rondas=6))


def caso_dados(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    from dnd5e_engine import (
        CheckSpec,
        HitDicePool,
        resolve_check,
        resolve_long_rest,
        resolve_short_rest,
        roll_dice_str,
    )

    n, caras, mod = (
        rng.randint(1, 20),
        rng.choice([4, 6, 8, 10, 12, 20, 100]),
        rng.randint(-5, 10),
    )
    expr = f"{n}d{caras}{mod:+d}" if mod else f"{n}d{caras}"
    total = roll_dice_str(expr, rng=random.Random(i))
    assert n + mod <= total <= n * caras + mod, f"{expr} dio {total}"
    scores = {
        h: rng.randint(1, 20)
        for h in (
            "strength",
            "dexterity",
            "constitution",
            "intelligence",
            "wisdom",
            "charisma",
        )
    }
    kind = rng.choice(["skill", "ability", "saving_throw"])
    spec = CheckSpec(
        kind=kind,
        ability_scores=scores,
        proficient_skills=(),
        proficient_saves=(),
        proficiency_bonus=rng.randint(2, 6),
        skill="athletics" if kind == "skill" else None,
        ability=None if kind == "skill" else rng.choice(list(scores)),
        dc=rng.randint(5, 30),
        advantage=rng.random() < 0.3,
        disadvantage=rng.random() < 0.3,
        rng=random.Random(i),
    )
    r = resolve_check(spec)
    assert r.success == (r.roll_total >= spec.dc), (
        f"tirada {r.roll_total} vs CD {spec.dc}: {r.success}"
    )
    total_dados = rng.randint(1, 20)
    pool = HitDicePool(
        hit_die_size=rng.choice([6, 8, 10, 12]),
        dice_remaining=rng.randint(0, total_dados),
        dice_total=total_dados,
    )
    out = resolve_short_rest(
        pool,
        rng.randint(0, pool.dice_remaining),
        rng.randint(-1, 5),
        rng=random.Random(i),
    )
    assert out.healed >= 0 and out.dice_remaining >= 0, f"descanso corto raro: {out}"
    hp_max = rng.randint(1, 200)
    hp = rng.randint(0, hp_max)
    largo = resolve_long_rest(pool, hp, hp_max)
    # PHB 2014: sin al menos 1 PG al empezar, el descanso largo no sirve.
    espera = 0 if hp == 0 and cat["loader"].edition == "2014" else hp_max
    assert largo.hp_current == espera, f"descanso largo no llena la vida: {largo}"
    assert largo.dice_remaining <= pool.dice_total


_MODOS_CLIENT: dict[str, Any] = {}


def caso_modos(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    """Una secuencia corta de operaciones de los modos sobre el bridge real,
    revisando que lo oficial nunca se rompa y que los interruptores manden."""

    try:
        _modos_secuencia(rng, cat, i)
    finally:
        # create_app instala su propio loader: se vuelve al del proceso.
        from dnd5e_engine import configure_lib_loader

        configure_lib_loader(cat["loader"])


def _modos_secuencia(rng: random.Random, cat: dict[str, Any], i: int) -> None:
    from fastapi.testclient import TestClient
    from nat20_bridge.app import create_app
    from nat20_bridge.state import BridgeState

    edicion = cat["loader"].edition
    with tempfile.TemporaryDirectory() as tmp:
        client = TestClient(
            create_app(
                BridgeState(
                    homebrew_path=Path(tmp) / "homebrew.json", default_edition=edicion
                )
            )
        )
        oficial = cat["loader"]
        creados: list[tuple[str, str]] = []
        editados: list[tuple[str, str]] = []
        for paso in range(5):
            op = rng.choice(
                [
                    "crear",
                    "crear",
                    "editar",
                    "editar",
                    "modos",
                    "personaje",
                    "patch",
                    "borrar",
                ]
            )
            cat_ = rng.choice(
                [
                    "monsters",
                    "spells",
                    "items",
                    "feats",
                    "species",
                    "classes",
                    "subclasses",
                    "backgrounds",
                ]
            )
            slugs = oficial.list_slugs(cat_)
            if not slugs:
                continue
            origen = rng.choice(slugs)
            if op == "crear":
                nombre = f"Propio {i} {paso}"
                cambios = {"description": "x"} if rng.random() < 0.5 else {}
                if cat_ == "monsters":
                    cambios["hp"] = rng.randint(1, 300)
                r = client.post(
                    f"/v1/homebrew/{cat_}/desde/{origen}",
                    json={
                        "nombre": nombre,
                        "cambios": cambios,
                        "edicion": rng.choice(["ambas", edicion]),
                    },
                )
                assert r.status_code == 200, (
                    f"crear desde {cat_}/{origen}: {r.status_code} {r.text[:200]}"
                )
                creados.append((cat_, r.json()["slug"]))
            elif op == "editar":
                cambios = {"description": f"editado {paso}"}
                if cat_ == "monsters":
                    cambios["hp"] = rng.randint(1, 300)
                r = client.put(
                    f"/v1/ediciones/{cat_}/{origen}", json={"cambios": cambios}
                )
                assert r.status_code == 200, (
                    f"editar {cat_}/{origen}: {r.status_code} {r.text[:200]}"
                )
                editados.append((cat_, origen))
                visto = client.get(f"/v1/srd/{cat_}/{origen}").json()
                modos = client.get("/v1/modos").json()
                if modos["edicion_contenido"]:
                    assert visto["description"] == cambios["description"], (
                        "la edición no se ve"
                    )
            elif op == "modos":
                client.put(
                    "/v1/modos",
                    json={
                        "homebrew": rng.random() < 0.7,
                        "edicion_contenido": rng.random() < 0.7,
                    },
                )
            elif op == "patch" and creados:
                _, slug = rng.choice(creados)
                r = client.patch(
                    f"/v1/homebrew/{slug}", json={"activo": rng.random() < 0.5}
                )
                assert r.status_code == 200, r.text[:200]
            elif op == "borrar" and editados:
                c2, s2 = editados.pop()
                r = client.delete(f"/v1/ediciones/{c2}/{s2}")
                assert r.status_code in (204, 404), r.text[:200]
            elif op == "personaje":
                build = _build_al_azar(rng, cat)
                body = {
                    "name": "PJ",
                    "build": build,
                    "ajustes": {
                        "hp_max": rng.randint(1, 300),
                        "ac": rng.randint(5, 30),
                    },
                }
                r = client.post("/v1/party/validate", json=body)
                assert r.status_code in (200, 422), (
                    f"personaje: {r.status_code} {r.text[:200]}"
                )
                if (
                    r.status_code == 200
                    and client.get("/v1/modos").json()["edicion_contenido"]
                ):
                    assert r.json()["member"]["hp_max"] == body["ajustes"]["hp_max"]
        # Invariantes finales.
        modos = client.get("/v1/modos").json()
        for c2, s2 in editados:
            visto = client.get(f"/v1/srd/{c2}/{s2}").json()
            original = getattr(oficial, _GET[c2])(s2).model_dump(mode="json")
            if not modos["edicion_contenido"]:
                assert visto == original, (
                    f"modo edición apagado pero {c2}/{s2} sigue editado"
                )
        for c2, s2 in creados:
            r = client.get(f"/v1/srd/{c2}/{s2}")
            if not modos["homebrew"]:
                assert r.status_code == 404, f"modo homebrew apagado pero se ve {s2}"


_GET = {
    "monsters": "get_monster",
    "spells": "get_spell",
    "items": "get_item",
    "feats": "get_feat",
    "species": "get_species",
    "classes": "get_class",
    "subclasses": "get_subclass",
    "backgrounds": "get_background",
}

CASOS: dict[str, Callable[[random.Random, dict[str, Any], int], None]] = {
    "personajes": caso_personajes,
    "combates": caso_combates,
    "conjuros": caso_conjuros,
    "objetos": caso_objetos,
    "monstruos": caso_monstruos,
    "modos": caso_modos,
    "dados": caso_dados,
}


# ── Ejecución ────────────────────────────────────────────────────────────────

_NUM = re.compile(r"\d+")
_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"")


def _firma(msg: str) -> str:
    return _NUM.sub("N", _QUOTED.sub("'…'", msg.splitlines()[0] if msg else ""))[:160]


def _donde(exc: BaseException) -> str:
    tb = traceback.extract_tb(exc.__traceback__)
    propios = [
        f for f in tb if "nat20" in f.filename and "pruebas_masivas" not in f.filename
    ]
    f = (propios or tb)[-1]
    return f"{Path(f.filename).name}:{f.lineno}"


def correr_tramo(
    area: str, edicion: str, desde: int, hasta: int, semilla: int
) -> dict[str, Any]:
    cat = _catalogo(edicion)
    from dnd5e_engine import configure_lib_loader

    configure_lib_loader(cat["loader"])
    _CAT_ACTUAL.clear()
    _CAT_ACTUAL.update(cat)
    _NO_SOPORTADO.clear()
    _instalar_captura()
    estados: Counter[str] = Counter()
    rechazos: Counter[str] = Counter()
    errores: dict[str, dict[str, Any]] = {}
    lentos = 0
    for i in range(desde, hasta):
        rng = random.Random(f"{semilla}:{area}:{edicion}:{i}")
        t0 = time.monotonic()
        try:
            CASOS[area](rng, cat, i)
            estados["ok"] += 1
        except Rechazo as exc:
            estados["rechazado"] += 1
            rechazos[_firma(str(exc))] += 1
        except Exception as exc:  # noqa: BLE001 - justamente buscamos lo inesperado
            estados["error"] += 1
            clave = f"{type(exc).__name__} en {_donde(exc)}: {_firma(str(exc))}"
            e = errores.setdefault(
                clave, {"veces": 0, "repro": f"{area}:{edicion}:{i}", "detalle": ""}
            )
            e["veces"] += 1
            if not e["detalle"]:
                e["detalle"] = "".join(traceback.format_exception(exc)[-6:])[-1500:]
        if time.monotonic() - t0 > 20:
            lentos += 1
    return {
        "estados": dict(estados),
        "rechazos": dict(rechazos),
        "errores": errores,
        "no_soportado": dict(_NO_SOPORTADO),
        "lentos": lentos,
    }


def _sumar(total: dict[str, Any], parte: dict[str, Any]) -> None:
    for k in ("estados", "rechazos", "no_soportado"):
        c = Counter(total.setdefault(k, {}))
        c.update(parte[k])
        total[k] = dict(c)
    total["lentos"] = total.get("lentos", 0) + parte["lentos"]
    errs = total.setdefault("errores", {})
    for clave, e in parte["errores"].items():
        if clave in errs:
            errs[clave]["veces"] += e["veces"]
        else:
            errs[clave] = dict(e)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", type=int, default=10000, help="casos por área y edición")
    ap.add_argument("--area", choices=AREAS, action="append")
    ap.add_argument("--edicion", choices=EDICIONES, action="append")
    ap.add_argument("--procesos", type=int, default=4)
    ap.add_argument("--semilla", type=int, default=20261219)
    ap.add_argument("--salida", type=Path, default=Path("pruebas-masivas.json"))
    ap.add_argument(
        "--repro", help="area:edicion:i — corre un caso solo y muestra el error"
    )
    args = ap.parse_args()

    if args.repro:
        area, edicion, i = args.repro.split(":")
        cat = _catalogo(edicion)
        _CAT_ACTUAL.update(cat)
        CASOS[area](random.Random(f"{args.semilla}:{area}:{edicion}:{i}"), cat, int(i))
        print("ok")
        return 0

    areas = args.area or list(AREAS)
    ediciones = args.edicion or list(EDICIONES)
    tramo = max(1, args.casos // (args.procesos * 4))
    trabajos = [
        (a, e, d, min(d + tramo, args.casos), args.semilla)
        for a in areas
        for e in ediciones
        for d in range(0, args.casos, tramo)
    ]
    resumen: dict[str, dict[str, Any]] = {}
    t0 = time.monotonic()
    with ProcessPoolExecutor(max_workers=args.procesos) as pool:
        futuros = {pool.submit(correr_tramo, *t): t for t in trabajos}
        for n, fut in enumerate(futuros, 1):
            a, e, *_ = futuros[fut]
            _sumar(resumen.setdefault(f"{a}/{e}", {}), fut.result())
            if n % max(1, len(trabajos) // 20) == 0:
                print(
                    f"{n}/{len(trabajos)} tramos, {time.monotonic() - t0:.0f}s",
                    flush=True,
                )
    args.salida.write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    hubo_errores = False
    for clave, r in sorted(resumen.items()):
        print(f"{clave}: {r['estados']} errores distintos: {len(r['errores'])}")
        for err, e in sorted(r["errores"].items(), key=lambda kv: -kv[1]["veces"])[:8]:
            hubo_errores = True
            print(f"   {e['veces']:>5}× {err}  (repro {e['repro']})")
    return 1 if hubo_errores else 0


if __name__ == "__main__":
    sys.exit(main())
