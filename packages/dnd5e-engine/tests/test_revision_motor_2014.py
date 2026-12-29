"""Revisión del motor contra los libros de 2014: un caso por regla corregida."""

from __future__ import annotations

import random
from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.apply import apply_damage
from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.death_saves import roll_death_save
from dnd5e_engine.events import (
    AttackRolled,
    CastFailed,
    CheckRolled,
    ConcentrationCheck,
    DamageApplied,
    Death,
    DeathSaveRolled,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import (
    IntentRejectedError,
    _build_hydration_payload,
    _emit,
    _end_what_incapacitation_ends,
    _LiveCombat,
    _maybe_roll_death_save,
    _roll_simple_save,
    push_combatant,
)
from dnd5e_engine.rest import HitDicePool, resolve_long_rest, resolve_short_rest
from dnd5e_engine.rules.defenses import _ADAMANTINE_SLUGS, _SILVERED_SLUGS
from dnd5e_engine.spatial import cell_id
from dnd5e_engine.types.effects import ActiveEffect, ActiveEffectChange
from tests.c20_support import act, combatant, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")
HERO = "char:hero"
FOE = "mon:foe"


@pytest.fixture(autouse=True)
def e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _dano(target: str, amount: int, tipo: Any = "slashing", **extra: Any) -> DamageApplied:
    return DamageApplied(
        target_id=target, amount=amount, damage_type=tipo, is_overkill=False, **extra
    )


def _golpe(live: _LiveCombat, target: str, *partes: tuple[int, str]) -> None:
    """Un solo golpe con varias partes, como lo emite ``apply_damage``."""
    for i, (amount, tipo) in enumerate(partes):
        ev = _dano(target, amount, tipo)
        ev._more_parts = i < len(partes) - 1
        _emit(live, ev)


def _bendicion(target: str = HERO) -> ActiveEffect:
    return ActiveEffect(
        id="effect:bless",
        name="Bless",
        origin="cast:bless:char:otro",
        target_id=target,
        changes=[ActiveEffectChange(key="system.bonuses.abilities.save", mode="add", value="+100")],
    )


def _concentrado(live: _LiveCombat, who: str = HERO) -> None:
    live.concentration_chain[who] = [(FOE, "effect:x", f"cast:x:{who}")]


# ── agotamiento ─────────────────────────────────────────────────────────────


def test_agotamiento_3_da_desventaja_en_todas_las_salvaciones() -> None:
    _, live = start([pc(exhaustion_level=3)], seed=1)
    payload = _build_hydration_payload(live)
    assert set(payload["save_modifiers"][HERO]["passive_save_dis"]) == {
        "STR", "DEX", "CON", "INT", "WIS", "CHA",
    }  # fmt: skip
    assert payload["check_modifiers"][HERO]["disadvantage"] is True


def test_agotamiento_3_da_desventaja_en_la_salvacion_contra_muerte() -> None:
    _, live = start([pc(exhaustion_level=3)], seed=1)
    heroe = combatant(live)
    rng = random.Random(4)
    exitos = 0
    for _ in range(2000):
        ev = roll_death_save(heroe.model_copy(update={"hp_current": 0}), rng).events[-1]
        exitos += getattr(ev, "roll_total", 0) >= 10
    assert 0.27 < exitos / 2000 < 0.34  # 0,55 al cuadrado = 0,3025


# ── salvaciones fuera de una actividad ──────────────────────────────────────


def test_bendicion_suma_a_muerte_concentracion_y_salvacion_simple() -> None:
    _, live = start([pc()], seed=1, active_effects=[_bendicion()])
    _concentrado(live)
    _emit(live, _dano(HERO, 5))
    assert events(live, ConcentrationCheck)[0].roll_total > 100
    assert _roll_simple_save(live, combatant(live), "wis", 10).roll_total > 100
    live.tracked_hp[HERO] = 0
    _maybe_roll_death_save(live)
    assert events(live, DeathSaveRolled)[0].roll_total > 100


def test_sin_dano_no_hay_salvacion_de_concentracion() -> None:
    _, live = start([pc()], seed=1)
    _concentrado(live)
    _emit(live, _dano(HERO, 0))
    assert events(live, ConcentrationCheck) == []


# ── un golpe, varios tipos ──────────────────────────────────────────────────


def test_un_golpe_con_dos_tipos_es_un_solo_dano() -> None:
    _, live = start([pc(hp_current=10, hp_max=10)], seed=1)
    _concentrado(live)
    _golpe(live, HERO, (14, "slashing"), (8, "fire"))
    assert [e.reason for e in events(live, Death)] == ["instant_kill"]
    assert [e.dc for e in events(live, ConcentrationCheck)] == [11]


def test_caer_a_cero_con_la_primera_parte_no_cuenta_un_fallo() -> None:
    _, live = start([pc(hp_current=10, hp_max=20)], seed=1)
    _golpe(live, HERO, (12, "slashing"), (3, "fire"))
    assert live.tracked_hp[HERO] == 0
    assert not combatant(live).death_saves.get("failures")


def test_los_pg_temporales_cubren_el_golpe_entero() -> None:
    _, live = start([pc()], seed=1)
    live.tracked_temp_hp[HERO] = 5
    _golpe(live, HERO, (4, "slashing"), (4, "fire"))
    assert live.tracked_hp[HERO] == 27
    assert live.tracked_temp_hp[HERO] == 0


# ── 0 PG ────────────────────────────────────────────────────────────────────


def test_el_dano_quita_la_estabilidad_y_empieza_de_cero() -> None:
    _, live = start([pc()], seed=1)
    live.tracked_hp[HERO] = 0
    for i, c in enumerate(live.initiative):
        if c.entity_id == HERO:
            live.initiative[i] = c.model_copy(
                update={
                    "hp_current": 0,
                    "death_saves": {"successes": 3, "failures": 2, "is_stable": True},
                }
            )
    _emit(live, _dano(HERO, 1))
    assert combatant(live).death_saves == {"successes": 0, "failures": 1, "is_stable": False}


def test_noquear_deja_a_cero_estable_e_inconsciente() -> None:
    _, live = start([pc()], seed=1, encounter=[foe(hp_current=5, hp_max=5), foe(entity_id="mon:b")])
    _emit(live, _dano(FOE, 9, knock_out=True))
    assert live.tracked_hp[FOE] == 0
    assert FOE in live.knocked_out_ids
    assert FOE not in live.dead_ids
    _emit(live, _dano(HERO, 99, knock_out=True))
    assert HERO not in live.dead_ids
    assert combatant(live).death_saves["is_stable"] is True


# ── defensas físicas ────────────────────────────────────────────────────────


def _daño_a(slug: str, kind: str, **kw: Any) -> int:
    m = L14.get_monster(slug)
    assert m is not None
    _, live = start([pc()], seed=1, encounter=[foe(monster_template_slug=slug)])
    target = combatant(live, FOE)

    class Ctx:
        passive_damage_modifiers: dict[str, Any] = {}  # noqa: RUF012
        knock_out_exempt_ids: frozenset[str] = frozenset()
        undead_fortitude_holds: dict[str, bool] = {}  # noqa: RUF012
        rng = random.Random(1)

        @staticmethod
        def event_emitter(_: Any) -> None: ...

    return apply_damage(target, {kind: 10}, Ctx(), **kw)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("slug", "kind", "kw", "esperado"),
    [
        ("werewolf", "slashing", {}, 0),
        ("werewolf", "slashing", {"magical": True}, 10),
        ("werewolf", "slashing", {"material": "silvered"}, 10),
        ("werewolf", "slashing", {"material": "adamantine"}, 0),
        ("iron-golem", "slashing", {"material": "adamantine"}, 10),
        ("rakshasa", "bludgeoning", {"material": "silvered"}, 0),
        ("ochre-jelly", "slashing", {"magical": True}, 0),
        ("swarm-of-bats", "piercing", {"magical": True}, 5),
        ("treant", "piercing", {"magical": True}, 5),
        ("gargoyle", "piercing", {"magical": True}, 10),
        ("gargoyle", "piercing", {}, 5),
        ("horned-devil", "piercing", {"material": "silvered"}, 10),
    ],
)
def test_defensas_fisicas(slug: str, kind: str, kw: dict[str, Any], esperado: int) -> None:
    assert _daño_a(slug, kind, **kw) == esperado


def test_los_materiales_nombran_perfiles_que_existen() -> None:
    # Estos son del Manual de monstruos y no del SRD.
    faltan = {"jackalwere", "spined-devil", "helmed-horror"}
    for slug in (_SILVERED_SLUGS | _ADAMANTINE_SLUGS) - faltan:
        m = L14.get_monster(slug)
        assert m is not None, slug
        assert {"slashing", "piercing"} <= {*m.damage_resistances, *m.damage_immunities}


# ── tirada de ataque ────────────────────────────────────────────────────────


def _ataque(live: _LiveCombat) -> AttackRolled:
    return events(live, AttackRolled)[0]


def _atacar(arma: str, *, foes: list[Any] | None = None, seed: int = 3, **kw: Any) -> _LiveCombat:
    intent = kw.pop("intent", {})
    handle, live = start([pc(equipment=[arma], **kw)], seed=seed, encounter=foes)
    act(handle, HERO, intent_type="attack", weapon_id=arma, target_id=FOE, **intent)
    return live


def test_pesada_depende_del_tamano() -> None:
    normal = _atacar("greatsword", species_slug="human", strength=8)
    chico = _atacar("greatsword", species_slug="lightfoot-halfling", strength=18)
    assert _ataque(normal).advantage == "normal"
    assert _ataque(chico).advantage == "disadvantage"


def test_lanza_de_caballeria_a_5_pies() -> None:
    assert _ataque(_atacar("lance")).advantage == "disadvantage"


def test_conjuro_a_distancia_con_enemigo_a_5_pies() -> None:
    handle, live = start(
        [pc(class_slug="wizard", character_level=1, spells_known=["fire-bolt"])], seed=3
    )
    act(handle, HERO, intent_type="cast_spell", spell_id="fire-bolt", target_id=FOE)
    assert _ataque(live).advantage == "disadvantage"


def _total(live: _LiveCombat) -> int:
    return sum(e.amount for e in events(live, DamageApplied) if e.target_id == FOE)


def _derribado() -> ActiveEffect:
    return ActiveEffect(
        id="effect:prone", name="Prone", origin="x", target_id=FOE, statuses={"prone"}
    )


def _picaro(**kw: Any) -> list[int]:
    out = []
    for seed in range(30):
        intent: dict[str, Any] = {
            "intent_type": "attack", "weapon_id": "dagger", "target_id": FOE,
        }  # fmt: skip
        party = [
            pc(class_slug="rogue", character_level=19, equipment=["dagger"], attack_bonus=30),
            *kw.get("aliados", []),
        ]
        handle, live = start(party, seed=seed, active_effects=kw.get("efectos", []))
        act(handle, HERO, **intent)
        if events(live, AttackRolled)[0].is_hit:
            out.append(_total(live))
    return out


def test_furtivo_con_objetivo_derribado() -> None:
    assert min(_picaro(efectos=[_derribado()])) >= 11  # 10d6 + 1d4


def test_furtivo_no_salta_con_aliado_si_hay_desventaja() -> None:
    aliado = pc("char:aliado", zone_id=cell_id(2, 0), initiative=2)
    veneno = ActiveEffect(
        id="effect:v", name="v", origin="x", target_id=HERO, statuses={"poisoned"}
    )
    assert min(_picaro(aliados=[aliado])) >= 11
    assert max(_picaro(aliados=[aliado], efectos=[veneno])) <= 8


# ── críticos ────────────────────────────────────────────────────────────────


def _critico() -> ActiveEffect:
    """Paralizado a 5 pies: todo impacto es crítico."""
    return ActiveEffect(id="effect:p", name="p", origin="x", target_id=FOE, statuses={"paralyzed"})


def test_un_critico_duplica_los_dados_de_los_bonificadores() -> None:
    bono = ActiveEffect(
        id="effect:b",
        name="b",
        origin="x",
        target_id=HERO,
        changes=[
            ActiveEffectChange(key="system.bonuses.mwak.damage", mode="add", value="10d1[radiant]")
        ],
    )
    handle, live = start(
        [pc(equipment=["mace"], attack_bonus=30)], seed=3, active_effects=[bono, _critico()]
    )
    act(handle, HERO, intent_type="attack", weapon_id="mace", target_id=FOE)
    radiante = [e.amount for e in events(live, DamageApplied) if e.damage_type == "radiant"]
    assert radiante == [20]


def test_castigo_divino_se_duplica_con_un_critico() -> None:
    def tirar(efectos: list[ActiveEffect]) -> list[int]:
        out = []
        for seed in range(40):
            handle, live = start(
                [
                    pc(
                        class_slug="paladin",
                        character_level=2,
                        equipment=["mace"],
                        attack_bonus=30,
                        spell_slots={1: 2},
                    )
                ],
                seed=seed,
                active_effects=efectos,
            )
            act(handle, HERO, intent_type="attack", weapon_id="mace", target_id=FOE)
            golpe = events(live, AttackRolled)[0]
            if not golpe.is_hit or golpe.is_crit != bool(efectos):
                continue
            act(
                handle,
                HERO,
                intent_type="use_feature",
                feature_id="divine-smite",
                activity_id="dnd5eactivity000",
                target_id=FOE,
                slot_level=1,
            )
            out.append(events(live, DamageApplied)[-1].amount)
        return out

    assert max(tirar([])) <= 16
    criticos = tirar([_critico()])
    assert min(criticos) >= 4
    assert max(criticos) > 16


# ── furia ───────────────────────────────────────────────────────────────────


def _furia(live: _LiveCombat) -> bool:
    return any(e.id == "effect:rage" for e in live.active_effects.get(HERO, []))


def _barbaro(**kw: Any) -> tuple[Any, _LiveCombat]:
    base: dict[str, Any] = {
        "class_slug": "barbarian",
        "character_level": 5,
        "strength": 10,
        "attack_bonus": 30,
        "hp_current": 90,
        "hp_max": 90,
    }
    handle, live = start([pc(**(base | kw))], seed=5)
    act(handle, HERO, intent_type="use_feature", feature_id="rage")
    assert _furia(live)
    return handle, live


def _pasar(handle: Any) -> None:
    from tests.c20_support import monster_turn

    act(handle, HERO, intent_type="pass")
    monster_turn(handle)


def test_la_furia_sigue_si_recibiste_dano() -> None:
    handle, live = _barbaro()
    _pasar(handle)
    live.event_log.append(_dano(HERO, 3))
    act(handle, HERO, intent_type="pass")
    assert _furia(live)


def test_la_furia_acaba_sin_atacar_ni_recibir_dano() -> None:
    handle, live = _barbaro()
    act(handle, HERO, intent_type="pass")
    live.event_log[:] = [e for e in live.event_log if not isinstance(e, DamageApplied)]
    # El monstruo no llega a actuar: se abre otra vez el turno del bárbaro.
    from tests.c20_support import monster_turn

    monster_turn(handle)
    live.event_log[:] = [e for e in live.event_log if not isinstance(e, DamageApplied)]
    act(handle, HERO, intent_type="pass")
    assert not _furia(live)


def test_aturdido_no_corta_la_furia_e_inconsciente_si() -> None:
    _, live = _barbaro()
    _end_what_incapacitation_ends(live, HERO, "stunned")
    assert _furia(live)
    _end_what_incapacitation_ends(live, HERO, "unconscious")
    assert not _furia(live)


def _golpe_en_furia(arma: str, **kw: Any) -> int:
    zona = kw.pop("lejos", None)
    foes = [foe(zone_id=cell_id(4, 0))] if zona else None
    base: dict[str, Any] = {
        "class_slug": "barbarian", "character_level": 1, "attack_bonus": 30, "equipment": [arma],
    }  # fmt: skip
    handle, live = start([pc(**(base | kw))], seed=5, encounter=foes)
    act(handle, HERO, intent_type="use_feature", feature_id="rage")
    con = live.active_effects[HERO]
    act(handle, HERO, intent_type="attack", weapon_id=arma, target_id=FOE)
    total = _total(live)
    handle, live = start([pc(**(base | kw))], seed=5, encounter=foes)
    act(handle, HERO, intent_type="attack", weapon_id=arma, target_id=FOE)
    assert con
    return total - _total(live)


def test_el_dano_de_furia_pide_fuerza_y_cuerpo_a_cuerpo() -> None:
    assert _golpe_en_furia("rapier", strength=16) == 2
    assert _golpe_en_furia("rapier", strength=8, dexterity=16) == 0
    assert _golpe_en_furia("javelin", strength=16) == 2
    assert _golpe_en_furia("javelin", strength=16, lejos=True) == 0


def test_con_armadura_pesada_la_furia_no_suma_ni_resiste() -> None:
    assert _golpe_en_furia("rapier", strength=16, equipment=["rapier", "chain-mail"]) == 0


# ── maldición del filo maléfico ─────────────────────────────────────────────


def test_el_maldito_recibe_critico_con_19_tambien_de_conjuros() -> None:
    maldicion = ActiveEffect(
        id="effect:hexblades-curse",
        name="m",
        origin=f"feature:the-hexblade-hexblades-curse:{HERO}",
        target_id=FOE,
    )
    vistos = set()
    for seed in range(120):
        handle, live = start(
            [pc(class_slug="warlock", character_level=1, spells_known=["eldritch-blast"])],
            seed=seed,
            encounter=[foe(zone_id=cell_id(4, 0))],
            active_effects=[maldicion],
        )
        act(handle, HERO, intent_type="cast_spell", spell_id="eldritch-blast", target_id=FOE)
        r = _ataque(live)
        if r.natural == 19:
            vistos.add(r.is_crit)
    assert vistos == {True}


# ── contrahechizo ───────────────────────────────────────────────────────────


def _duelo(slot: int, *, cs_slot: int = 3, seed: int = 9, int_reactor: int = 18) -> _LiveCombat:
    mago = {"class_slug": "wizard", "character_level": 11, "intelligence": 18}
    handle, live = start(
        [
            pc(
                "char:reactor",
                initiative=20,
                spells_known=["counterspell"],
                spell_slots={3: 1, 5: 1},
                **(mago | {"intelligence": int_reactor}),
            ),
            pc(initiative=19, zone_id=cell_id(0, 1), spells_known=["fireball"],
               spell_slots={3: 1, 5: 1}, **mago),
        ],
        seed=seed,
    )  # fmt: skip
    act(
        handle,
        "char:reactor",
        intent_type="ready",
        reaction_trigger="cast_spell",
        spell_id="counterspell",
        slot_level=cs_slot,
    )
    act(handle, HERO, intent_type="cast_spell", spell_id="fireball", target_id=FOE, slot_level=slot)
    return live


def test_contrahechizo_anula_sin_tirar_y_se_gastan_los_dos_espacios() -> None:
    live = _duelo(3)
    assert [e.reason for e in events(live, CastFailed)] == ["countered"]
    assert events(live, CheckRolled) == []
    assert live.spell_slots_by_entity["char:reactor"][3] == 0
    assert live.spell_slots_by_entity[HERO][3] == 0
    assert not combatant(live, "char:reactor").reaction_available


def test_contrahechizo_por_encima_del_espacio_tira_contra_10_mas_nivel() -> None:
    vistos = set()
    for seed in range(20):
        live = _duelo(5, seed=seed)
        prueba = events(live, CheckRolled)[0]
        assert (prueba.dc, prueba.modifier) == (15, 4)
        assert bool(events(live, CastFailed)) == prueba.succeeded
        vistos.add(prueba.succeeded)
    assert vistos == {True, False}
    assert events(_duelo(5, cs_slot=5), CheckRolled) == []


# ── acciones ────────────────────────────────────────────────────────────────


def test_esconderse_cuesta_la_accion_y_va_contra_la_percepcion_pasiva() -> None:
    handle, live = start(
        [pc(dexterity=16)], seed=2, encounter=[foe(monster_template_slug="goblin")]
    )
    with pytest.raises(IntentRejectedError):
        act(handle, HERO, intent_type="hide")  # a la vista
    assert combatant(live).action_available
    live.topology._default_lighting = "dim"
    act(handle, HERO, intent_type="hide")
    assert events(live, CheckRolled)[0].dc == 9  # goblin: Percepción pasiva 9
    assert not combatant(live).action_available


def _dos_armas(arma: str, equipo: list[str]) -> int:
    handle, live = start([pc(equipment=equipo)], seed=2)
    act(handle, HERO, intent_type="attack", weapon_id=equipo[0], target_id=FOE)
    if live.initiative[live.current_turn_index].entity_id == HERO:
        act(handle, HERO, intent_type="attack", weapon_id=arma, target_id=FOE)
    return len([e for e in events(live, AttackRolled) if e.attacker_id == HERO])


def test_dos_armas_iguales_y_nunca_a_distancia() -> None:
    assert _dos_armas("shortsword", ["shortsword", "shortsword"]) == 2
    assert _dos_armas("shortsword", ["shortsword"]) == 1
    assert _dos_armas("hand-crossbow", ["shortsword", "hand-crossbow"]) == 1


def _disparos(**kw: Any) -> int:
    handle, live = start(
        [
            pc(
                class_slug="fighter",
                character_level=5,
                equipment=["light-crossbow"],
                weapon_proficiencies=["simple_ranged"],
                **kw,
            )
        ],
        seed=2,
    )
    for _ in range(2):
        act(handle, HERO, intent_type="attack", weapon_id="light-crossbow", target_id=FOE)
    return len(events(live, AttackRolled))


def test_experto_en_ballestas_ignora_la_recarga() -> None:
    assert _disparos() == 1
    assert _disparos(feats=["crossbow-expert"]) == 2


def test_la_recarga_es_por_accion() -> None:
    handle, live = start(
        [pc(class_slug="fighter", character_level=5, equipment=["light-crossbow"])], seed=2
    )
    act(handle, HERO, intent_type="attack", weapon_id="light-crossbow", target_id=FOE)
    act(handle, HERO, intent_type="use_feature", feature_id="action-surge")
    for i, c in enumerate(live.initiative):
        if c.entity_id == HERO:
            live.initiative[i] = c.model_copy(update={"attacks_remaining": 0})
    act(handle, HERO, intent_type="attack", weapon_id="light-crossbow", target_id=FOE)
    assert len(events(live, AttackRolled)) == 2


def test_el_agotamiento_da_desventaja_en_la_iniciativa() -> None:
    def media(nivel: int) -> float:
        total = 0
        for seed in range(300):
            _, live = start([pc(initiative=None, exhaustion_level=nivel)], seed=seed)
            total += combatant(live).initiative
        return total / 300

    assert media(0) - media(1) > 2


# ── movimiento y agarres ────────────────────────────────────────────────────


def _estado(who: str, *names: str) -> ActiveEffect:
    return ActiveEffect(
        id=f"effect:{names[0]}", name=names[0], origin="x", target_id=who, statuses=set(names)
    )


def _mover(col: int, row: int = 0, **kw: Any) -> _LiveCombat:
    handle, live = start(kw.pop("party", [pc()]), seed=1, encounter=[foe(zone_id=cell_id(9, 9))],
                         **kw)  # fmt: skip
    act(handle, HERO, intent_type="move", target_zone_id=cell_id(col, row))
    return live


def test_arrastrarse_cuesta_el_doble() -> None:
    live = _mover(3, active_effects=[_estado(HERO, "prone")])
    assert combatant(live).movement_remaining == 0
    live = _mover(4, active_effects=[_estado(HERO, "prone")])
    assert live.actor_zone[HERO] == cell_id(0, 0)


def test_cruzar_a_un_aliado_es_terreno_dificil() -> None:
    aliados = [pc(f"char:a{i}", zone_id=cell_id(1, i), initiative=2) for i in range(2)]
    live = _mover(2, party=[pc(), *aliados])
    assert combatant(live).movement_remaining == 15


def _agarrar(slug: str, seed: int = 0) -> tuple[Any, _LiveCombat]:
    for s in range(seed, 60):
        handle, live = start(
            [pc(strength=20, species_slug="human", class_slug="fighter", character_level=5,
                skill_proficiencies=["athletics"])],
            seed=s,
            encounter=[foe(monster_template_slug=slug)],
        )  # fmt: skip
        act(handle, HERO, intent_type="grapple", target_id=FOE)
        if any(c.condition == "grappled" for c in combatant(live, FOE).conditions):
            return handle, live
    raise AssertionError("no agarró nunca")


def test_no_se_agarra_ni_empuja_a_alguien_dos_tamanos_mayor() -> None:
    for accion in ("grapple", "shove"):
        handle, live = start(
            [pc(species_slug="human")],
            seed=1,
            encounter=[foe(monster_template_slug="adult-red-dragon")],
        )
        with pytest.raises(IntentRejectedError):
            act(handle, HERO, intent_type=accion, target_id=FOE)
        assert combatant(live).action_available


def test_al_moverse_arrastra_a_media_velocidad() -> None:
    handle, live = _agarrar("orc")
    act(handle, HERO, intent_type="move", target_zone_id=cell_id(0, 3))
    assert live.actor_zone[HERO] == cell_id(0, 3)
    assert combatant(live).movement_remaining == 0
    assert live.topology.distance_ft(live.actor_zone[FOE], cell_id(0, 3)) == 5
    assert any(c.condition == "grappled" for c in combatant(live, FOE).conditions)


def test_separarlos_termina_el_agarre() -> None:
    _, live = _agarrar("orc")
    push_combatant(live, FOE, cell_id(0, 0), 10)
    assert not any(c.condition == "grappled" for c in combatant(live, FOE).conditions)


# ── descansos ───────────────────────────────────────────────────────────────


def test_descansos_2014() -> None:
    pool = HitDicePool(hit_die_size=6, dice_remaining=4, dice_total=5)
    corto = resolve_short_rest(pool, 4, -5, rng=random.Random(1))
    assert 0 in corto.rolls
    assert min(corto.rolls) == 0
    largo = resolve_long_rest(pool, 0, 30, exhaustion_level=2)
    assert (largo.healed, largo.hp_current, largo.exhaustion_level) == (0, 0, 2)
    assert resolve_long_rest(pool, 1, 30).hp_current == 30


# ── fuente de magia ─────────────────────────────────────────────────────────


def _hechicero(nivel: int, activity: str, slot: int) -> _LiveCombat:
    handle, live = start(
        [pc(class_slug="sorcerer", character_level=nivel, spell_slots={1: 2, 4: 0})], seed=1
    )
    if activity == "qAphJay1yKd7VWxH":
        live.custom_counters_by_entity.setdefault(HERO, {})["feature_use:font-of-magic"] = {
            "spent": 3
        }
    act(
        handle,
        HERO,
        intent_type="use_feature",
        feature_id="font-of-magic",
        activity_id=activity,
        slot_level=slot,
    )
    return live


def test_fuente_de_magia_2014() -> None:
    creado = _hechicero(6, "rYDgagyWjp6f3jtO", 4)
    assert creado.spell_slots_by_entity[HERO][4] == 1
    convertido = _hechicero(6, "qAphJay1yKd7VWxH", 1)
    assert convertido.spell_slots_by_entity[HERO][1] == 1
    assert not combatant(convertido).bonus_action_available


# ── hoja de personaje ───────────────────────────────────────────────────────


def _hoja(clases: dict[str, int], especie: str = "human", *, edition: str = "2014", **kw: Any):  # type: ignore[no-untyped-def]
    puntos = {
        "strength": 8,
        "dexterity": 14,
        "constitution": 18,
        "intelligence": 14,
        "wisdom": 12,
        "charisma": 14,
    } | kw.pop("puntos", {})
    return derive_sheet(
        make_build_spec(classes=clases, species_slug=especie, ability_scores=puntos, **kw),
        loader=BundledAssetLoader(edition=edition),
    )


def test_movimiento_del_monje_y_del_barbaro() -> None:
    assert [_hoja({"monk": n}).base_speed for n in (1, 2, 6, 10, 14, 18)] == [
        30, 40, 45, 50, 55, 60,
    ]  # fmt: skip
    assert _hoja({"monk": 6}, equipment=("shield",)).base_speed == 30
    fuerte = {"puntos": {"strength": 15}}
    assert _hoja({"barbarian": 5}, **fuerte).base_speed == 40
    assert _hoja({"barbarian": 5}, equipment=("plate-armor",), **fuerte).base_speed == 30


def test_el_enano_no_se_frena_con_armadura_pesada() -> None:
    assert _hoja({"fighter": 1}, "hill-dwarf", equipment=("plate-armor",)).base_speed == 25
    assert _hoja({"fighter": 1}, equipment=("plate-armor",)).base_speed == 20


def test_campeon_primigenio_y_pureza_de_cuerpo() -> None:
    base, alto = _hoja({"barbarian": 19}), _hoja({"barbarian": 20})
    assert alto.ability_scores.strength == base.ability_scores.strength + 4
    assert alto.ability_scores.constitution == 23
    assert "poison" in _hoja({"monk": 10}).damage_immunities
    assert "poisoned" in _hoja({"monk": 10}).condition_immunities
    assert "poison" not in _hoja({"monk": 9}).damage_immunities


def test_una_sola_defensa_sin_armadura() -> None:
    assert _hoja({"monk": 1, "barbarian": 1}).ac == 13
    assert _hoja({"barbarian": 1, "monk": 1}).ac == 16


def test_sintonizacion_del_artifice() -> None:
    objetos = (
        "cloak-of-protection",
        "ring-of-protection",
        "boots-of-elvenkind",
        "headband-of-intellect",
        "gloves-of-missile-snaring",
    )
    lib = BundledAssetLoader(edition="2014")
    piden = tuple(s for s in objetos if (i := lib.get_item(s)) and i.requires_attunement)
    assert len(piden) == 4
    kw: dict[str, Any] = {"equipment": piden, "attuned_items": piden}
    assert _hoja({"artificer": 10}, **kw).ac
    with pytest.raises(ValueError, match="no more than 3"):
        _hoja({"artificer": 9}, **kw)


def test_competencias_de_subclase_y_dote() -> None:
    guerra = _hoja({"cleric": 1}, subclass_slug="war-domain", equipment=("plate-armor", "shield"))
    assert not guerra.untrained_armor
    assert "martial_melee" in guerra.weapon_proficiencies
    assert not _hoja({"wizard": 1}, equipment=("elven-chain",)).untrained_armor


def test_armadura_y_escudo_sin_competencia() -> None:
    mago = _hoja({"wizard": 1}, equipment=("shield",))
    assert (mago.ac, mago.untrained_armor) == (14, True)
    nuevo = _hoja({"wizard": 1}, "human", edition="2024", equipment=("shield",))
    assert (nuevo.ac, nuevo.untrained_armor) == (12, False)

    handle, live = start(
        [
            pc(
                class_slug="wizard",
                equipment=["longsword", "plate-armor"],
                spells_known=["fire-bolt"],
                untrained_armor=True,
            )
        ],
        seed=3,
    )
    act(handle, HERO, intent_type="cast_spell", spell_id="fire-bolt", target_id=FOE)
    assert [e.reason for e in events(live, CastFailed)] == ["no_spellcasting"]
    assert combatant(live).action_available
    assert _roll_simple_save(live, combatant(live), "dex", 10).advantage == "disadvantage"
    assert _roll_simple_save(live, combatant(live), "wis", 10).advantage == "normal"
    act(handle, HERO, intent_type="attack", weapon_id="longsword", target_id=FOE)
    assert events(live, AttackRolled)[0].advantage == "disadvantage"


# ── fin de turno a mano ─────────────────────────────────────────────────────


@pytest.mark.parametrize("manual", [False, True])
def test_con_fin_de_turno_a_mano_la_accion_no_cierra_el_turno(manual: bool) -> None:
    handle, live = start([pc(spells_known=["fire-bolt"], equipment=["club"])], seed=2)
    live.manual_turn_end = manual
    golpe = {"intent_type": "attack", "weapon_id": "club", "target_id": FOE}
    act(handle, HERO, intent_type="cast_spell", spell_id="fire-bolt", target_id=FOE)

    def turno() -> str:
        return live.initiative[live.current_turn_index].entity_id

    assert turno() == (HERO if manual else FOE)
    if not manual:
        return
    with pytest.raises(IntentRejectedError):
        act(handle, HERO, **golpe)  # ya gastó la acción
    act(handle, HERO, intent_type="move", target_zone_id=cell_id(0, 2))
    assert live.actor_zone[HERO] == cell_id(0, 2)
    act(handle, HERO, intent_type="pass")
    assert turno() == FOE


def test_start_combat_acepta_la_opcion() -> None:
    import inspect

    from dnd5e_engine import start_combat

    assert inspect.signature(start_combat).parameters["manual_turn_end"].default is False
