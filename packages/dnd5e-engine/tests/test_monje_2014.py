"""Monje 2014 (Manual del Jugador): ki, Artes marciales, Ráfaga de golpes,
Defensa paciente, Paso del viento y Plenitud corporal (Mano Abierta).

Todas las pruebas corren con el corpus 2014 (``BundledAssetLoader(edition="2014")``).
El comportamiento 2024 lo siguen cubriendo las pruebas originales.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import (
    AttackFailed,
    AttackRolled,
    CastFailed,
    DamageApplied,
    DashTaken,
    HealingApplied,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.rest import recover_feature_uses
from tests.c20_support import act, combatant, events, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")
KI = "feature_use:ki"


@pytest.fixture(autouse=True)
def _edicion_2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _monje(level: int = 2, *, seed: int = 4, **fields: Any):
    base: dict[str, Any] = {
        "class_slug": "monk",
        "character_level": level,
        "dexterity": 16,
        "attack_bonus": 5,
    }
    return start([pc(**(base | fields))], seed=seed)


def _golpe(handle, **intent: Any) -> None:
    act(
        handle,
        "char:hero",
        intent_type="attack",
        weapon_id="unarmed-strike",
        target_id="mon:foe",
        **intent,
    )


def _rafaga(handle) -> None:
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="flurry-of-blows",
        activity_id="dnd5eactivity000",
    )


def _ki_gastado(live) -> int:
    return live.custom_counters_by_entity.get("char:hero", {}).get(KI, {}).get("spent", 0)


# ── Artes marciales ──────────────────────────────────────────────────────────


def test_el_dado_de_artes_marciales_es_d4_en_nivel_1() -> None:
    """Golpe sin armas: 1d4 + DES 3, entre 4 y 7, sin el d6 de 2024."""
    for seed in range(1, 12):
        handle, live = _monje(1, seed=seed)
        _golpe(handle)
        for hit in events(live, DamageApplied):
            assert 4 <= hit.amount <= (11 if hit.is_crit else 7)


def test_el_golpe_adicional_exige_antes_la_accion_de_atacar() -> None:
    """ "Cuando uses la acción de Atacar con un golpe sin armas o un arma de
    monje en tu turno, puedes hacer un golpe sin armas como acción adicional."
    Sin atacar antes, se rechaza sin tirar dados y sin gastar nada."""
    handle, live = _monje(1)
    _golpe(handle, use_bonus_action=True)
    assert [e.reason for e in events(live, AttackFailed)] == ["no_action_economy"]
    assert events(live, AttackRolled) == []
    monje = combatant(live)
    assert (monje.action_available, monje.bonus_action_available) == (True, True)
    assert live.current_actor_id == "char:hero"


def test_tras_atacar_el_turno_sigue_abierto_para_el_golpe_adicional() -> None:
    handle, live = _monje(1)
    _golpe(handle)
    assert live.current_actor_id == "char:hero"  # todavía puede golpear como adicional
    assert combatant(live).martial_arts_attack_taken
    _golpe(handle, use_bonus_action=True)
    assert len(events(live, AttackRolled)) == 2
    assert not combatant(live).bonus_action_available
    act(handle, "char:hero", intent_type="pass")
    assert live.current_actor_id == "mon:foe"


def test_atacar_con_un_arma_que_no_es_de_monje_no_habilita_el_golpe_adicional() -> None:
    """Espada larga: no es arma de monje. Un monje 1 (sin ki) termina el turno."""
    handle, live = _monje(1)
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
    assert live.current_actor_id == "mon:foe"


def test_la_cimitarra_no_es_arma_de_monje_en_2014() -> None:
    handle, live = _monje(1)
    act(handle, "char:hero", intent_type="attack", weapon_id="scimitar", target_id="mon:foe")
    assert not combatant(live).martial_arts_attack_taken


def test_la_espada_corta_si_es_arma_de_monje_en_2014() -> None:
    handle, live = _monje(1)
    act(handle, "char:hero", intent_type="attack", weapon_id="shortsword", target_id="mon:foe")
    assert combatant(live).martial_arts_attack_taken


def test_el_golpe_adicional_se_pierde_al_empezar_el_turno_siguiente() -> None:
    handle, live = _monje(1)
    _golpe(handle)
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    assert not combatant(live).martial_arts_attack_taken


# ── Ki y Ráfaga de golpes ────────────────────────────────────────────────────


def test_el_monje_2014_tiene_tantos_puntos_de_ki_como_su_nivel() -> None:
    from dnd5e_engine.orchestrator import _ki_available

    for level in (2, 5, 11, 20):
        _, live = _monje(level)
        assert _ki_available(live, combatant(live)) == level


def test_rafaga_antes_de_atacar_se_rechaza_sin_gastar_ki() -> None:
    handle, live = _monje(2)
    _rafaga(handle)
    assert [e.reason for e in events(live, CastFailed)] == ["no_action_economy"]
    assert _ki_gastado(live) == 0
    assert combatant(live).bonus_action_available


def test_rafaga_despues_de_atacar_da_dos_golpes_y_gasta_un_punto_de_ki() -> None:
    handle, live = _monje(2)
    _golpe(handle)
    _rafaga(handle)
    monje = combatant(live)
    assert (monje.flurry_strikes_remaining, monje.bonus_action_available) == (2, False)
    assert _ki_gastado(live) == 1
    _golpe(handle)
    _golpe(handle)
    assert len(events(live, AttackRolled)) == 3
    act(handle, "char:hero", intent_type="pass")
    assert live.current_actor_id == "mon:foe"


def test_rafaga_tambien_sirve_tras_atacar_con_cualquier_arma() -> None:
    """La Ráfaga solo pide "la acción de Atacar", con cualquier arma; el turno
    queda abierto porque al monje 2 le queda ki."""
    handle, live = _monje(2)
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
    assert live.current_actor_id == "char:hero"
    _rafaga(handle)
    assert combatant(live).flurry_strikes_remaining == 2


def test_sin_ki_no_hay_rafaga() -> None:
    handle, live = _monje(2)
    live.custom_counters_by_entity.setdefault("char:hero", {})[KI] = {"spent": 2}
    _golpe(handle)
    _rafaga(handle)
    assert [e.reason for e in events(live, CastFailed)] == ["no_uses_remaining"]
    assert combatant(live).flurry_strikes_remaining == 0


def test_el_ki_se_recupera_con_un_descanso_corto() -> None:
    ki = L14.get_feature("ki")
    assert ki is not None
    assert ki.uses is not None
    recovered = recover_feature_uses({KI: {"spent": 5}}, "sr", {"ki": ki.uses.recovery})
    assert recovered == {"ki": 0}


# ── Defensa paciente y Paso del viento ──────────────────────────────────────


def _ki_adicional(handle, feature_id: str, activity_id: str | None = None) -> None:
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id=feature_id,
        activity_id=activity_id,
    )


def test_defensa_paciente_esquiva_como_accion_adicional_por_un_ki() -> None:
    handle, live = _monje(2)
    _ki_adicional(handle, "patient-defense")
    monje = combatant(live)
    assert (monje.dodging, monje.bonus_action_available, monje.action_available) == (
        True,
        False,
        True,
    )
    assert _ki_gastado(live) == 1
    assert live.current_actor_id == "char:hero"


def test_paso_del_viento_correr_duplica_el_movimiento() -> None:
    handle, live = _monje(2)
    antes = combatant(live).movement_remaining
    _ki_adicional(handle, "step-of-the-wind", "dash")
    [dash] = events(live, DashTaken)
    assert dash.budget_consumed == "bonus_action"
    assert combatant(live).movement_remaining == 2 * antes
    assert _ki_gastado(live) == 1


def test_paso_del_viento_destrabarse() -> None:
    handle, live = _monje(2)
    _ki_adicional(handle, "step-of-the-wind", "disengage")
    assert combatant(live).disengaging_this_turn
    assert _ki_gastado(live) == 1


def test_paso_del_viento_sin_elegir_opcion_no_gasta_nada() -> None:
    handle, live = _monje(2)
    _ki_adicional(handle, "step-of-the-wind")
    assert [e.reason for e in events(live, CastFailed)] == ["activity_not_selected"]
    assert _ki_gastado(live) == 0
    assert combatant(live).bonus_action_available


def test_una_sola_accion_adicional_por_turno() -> None:
    handle, live = _monje(2)
    _ki_adicional(handle, "patient-defense")
    _ki_adicional(handle, "step-of-the-wind", "dash")
    assert [e.reason for e in events(live, CastFailed)] == ["no_action_economy"]
    assert _ki_gastado(live) == 1


def test_un_monje_de_nivel_1_no_tiene_defensa_paciente() -> None:
    handle, live = _monje(1)
    _ki_adicional(handle, "patient-defense")
    assert [e.reason for e in events(live, CastFailed)] == ["feature_not_granted"]


# ── Mano Abierta: Plenitud corporal ─────────────────────────────────────────


def test_plenitud_corporal_cura_tres_veces_el_nivel_una_vez_por_descanso_largo() -> None:
    handle, live = _monje(6, subclass_slug="way-of-the-open-hand", hp_current=5, hp_max=60)
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="wholeness-of-body",
        activity_id="dnd5eactivity000",
    )
    assert [e.amount for e in events(live, HealingApplied)] == [18]
    assert live.current_actor_id == "mon:foe"  # Plenitud corporal usa la acción
    monster_turn(handle)
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="wholeness-of-body",
        activity_id="dnd5eactivity000",
    )
    assert [e.reason for e in events(live, CastFailed)] == ["no_uses_remaining"]


# ── Golpe aturdidor ─────────────────────────────────────────────────────────


def _aturdir(handle, target: str = "mon:foe") -> None:
    act(
        handle,
        "char:hero",
        intent_type="use_feature",
        feature_id="stunning-strike",
        activity_id="dnd5eactivity000",
        target_id=target,
    )


def test_golpe_aturdidor_sin_impacto_previo_se_rechaza() -> None:
    handle, live = _monje(5, wisdom=16)
    _aturdir(handle)
    assert [e.reason for e in events(live, CastFailed)] == ["target_invalid"]
    assert _ki_gastado(live) == 0


def test_golpe_aturdidor_tras_impactar_gasta_ki_y_pide_salvacion_de_con() -> None:
    from dnd5e_engine.events import SaveRolled

    handle, live = _monje(5, wisdom=16)
    _golpe(handle)
    assert combatant(live).melee_hits_this_turn == ("mon:foe",)
    _aturdir(handle)
    assert events(live, CastFailed) == []
    assert _ki_gastado(live) == 1
    [save] = events(live, SaveRolled)
    assert save.ability == "con"
    assert save.dc == 8 + 3 + 3  # 8 + competencia 3 + SAB 3
    # No gasta acción ni acción adicional y el impacto ya se usó.
    monje = combatant(live)
    assert monje.bonus_action_available
    assert monje.melee_hits_this_turn == ()
    _aturdir(handle)
    assert [e.reason for e in events(live, CastFailed)] == ["target_invalid"]


def test_golpe_aturdidor_aturde_hasta_el_final_del_siguiente_turno_del_monje() -> None:
    """Se busca una semilla en la que el enemigo falle la salvación."""
    for seed in range(1, 40):
        handle, live = _monje(5, seed=seed, wisdom=20)
        _golpe(handle)
        if not combatant(live).melee_hits_this_turn:
            continue
        _aturdir(handle)
        foe_state = combatant(live, "mon:foe")
        if "stunned" not in {c.condition for c in foe_state.conditions}:
            continue
        break
    else:
        pytest.fail("ninguna semilla aturdió al enemigo")
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)  # aturdido: pierde su turno
    assert "stunned" in {c.condition for c in combatant(live, "mon:foe").conditions}
    act(handle, "char:hero", intent_type="pass")  # fin del siguiente turno del monje
    assert "stunned" not in {c.condition for c in combatant(live, "mon:foe").conditions}


def test_un_ataque_a_distancia_no_habilita_golpe_aturdidor() -> None:
    handle, live = _monje(5, wisdom=16, equipment=("shortbow",))
    act(handle, "char:hero", intent_type="attack", weapon_id="shortbow", target_id="mon:foe")
    assert combatant(live).melee_hits_this_turn == ()


# ── Tradiciones monásticas ──────────────────────────────────────────────────

TRADICIONES = [
    "way-of-the-open-hand",
    "way-of-shadow",
    "way-of-the-four-elements",
    "way-of-the-long-death",
    "way-of-the-sun-soul",
    "way-of-the-drunken-master",
    "way-of-the-kensei",
    "way-of-mercy",
    "way-of-the-astral-self",
    "way-of-the-ascendant-dragon",  # El tesoro de los dragones de Fizban
]


def test_el_monje_2014_ofrece_las_diez_tradiciones() -> None:
    assert sorted(L14.get_class("monk").subclass_identifiers) == sorted(TRADICIONES)


@pytest.mark.parametrize("tradicion", TRADICIONES)
def test_cada_tradicion_concede_sus_rasgos_en_3_6_11_y_17(tradicion: str) -> None:
    from dnd5e_engine.orchestrator import _granted_feature_slugs

    sub = L14.get_subclass(tradicion)
    assert sub is not None
    assert {g.level for g in sub.granted_features} == {3, 6, 11, 17}
    _, live = _monje(17, subclass_slug=tradicion)
    granted = _granted_feature_slugs(combatant(live))
    assert {g.slug for g in sub.granted_features} <= granted
    assert "ki" in granted
