"""Revisión del motor contra los libros de 2014: un caso por regla corregida."""

from __future__ import annotations

import random
from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.apply import apply_damage
from dnd5e_engine.death_saves import roll_death_save
from dnd5e_engine.events import (
    AttackRolled,
    ConcentrationCheck,
    DamageApplied,
    Death,
    DeathSaveRolled,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import (
    _build_hydration_payload,
    _emit,
    _end_what_incapacitation_ends,
    _LiveCombat,
    _maybe_roll_death_save,
    _roll_simple_save,
)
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
