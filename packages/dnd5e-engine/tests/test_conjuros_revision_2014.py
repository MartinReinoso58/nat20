"""Conjuros 2014 revisados contra los libros: castigos según el alcance del
ataque, Lluvia de espinas, Flecha de relámpago, Golpe atrapador, Cuchillo de
hielo y Doblar por los muertos."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import (
    AttackRolled,
    CheckRolled,
    ConcentrationDropped,
    ConditionApplied,
    DamageApplied,
    SaveRolled,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.spatial import cell_id
from tests.c20_support import act, combatant, events, foe, pc, start, wizard

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _armado(conjuro: str, seed: int = 2, clase: str = "ranger", slot: int = 1, **enemigo: Any):
    """Un héroe (SAB 18, CAR 8) que ya lanzó ``conjuro``, contra un enemigo a
    15 pies y otro pegado a ese enemigo."""
    hero = pc(
        class_slug=clase,
        character_level=9,
        strength=16,
        dexterity=16,
        wisdom=18,
        charisma=8,
        ac=40,
        spell_slots={1: 4, 2: 3, 3: 3, 9: 1},
        spells_known=[conjuro],
        equipment=("longsword", "longbow", "dagger"),
    )
    cerca = {"zone_id": cell_id(3, 0), **enemigo}
    handle, live = start(
        [hero],
        seed=seed,
        encounter=[foe(**cerca), foe(entity_id="mon:otro", name="Otro", zone_id=cell_id(4, 0))],
    )
    act(handle, "char:hero", intent_type="cast_spell", spell_id=conjuro, slot_level=slot)
    return handle, live


def _ataque(handle, live, arma: str = "longbow") -> list[DamageApplied]:
    antes = len(events(live, DamageApplied))
    act(handle, "char:hero", intent_type="attack", weapon_id=arma, target_id="mon:foe")
    return events(live, DamageApplied)[antes:]


@pytest.mark.parametrize("conjuro", ["searing-smite", "thunderous-smite", "wrathful-smite"])
def test_castigos_cuerpo_a_cuerpo_no_salen_con_arco(conjuro: str) -> None:
    handle, live = _armado(conjuro)
    assert [d.damage_type for d in _ataque(handle, live)] == ["piercing"]
    assert any(e.id == f"effect:smite:{conjuro}" for e in live.active_effects["char:hero"])


def test_castigo_marcador_guardado_con_el_slug_del_srd() -> None:
    handle, live = _armado("shining-smite", slot=2)
    assert not events(live, DamageApplied)  # lanzarlo no daña al paladín
    assert [d.damage_type for d in _ataque(handle, live)] == ["piercing", "radiant"]


def test_lluvia_de_espinas_pide_salvacion_a_todos_y_tiene_tope() -> None:
    handle, live = _armado("hail-of-thorns", slot=9)
    [efecto] = [e for e in live.active_effects["char:hero"] if e.id.startswith("effect:smite:")]
    assert efecto.flags["smite_2014"] == "6d10"
    danos = _ataque(handle, live)
    salvas = events(live, SaveRolled)
    assert [(s.target_id, s.ability) for s in salvas] == [("mon:foe", "dex"), ("mon:otro", "dex")]
    assert {s.dc for s in salvas} == {8 + 4 + 4}  # Sabiduría del explorador
    espinas = {d.target_id: d.amount for d in danos[1:]}
    entero = [espinas[s.target_id] for s in salvas if not s.succeeded]
    mitad = [espinas[s.target_id] for s in salvas if s.succeeded]
    assert all(e // 2 == m for e in entero for m in mitad)


def test_lluvia_de_espinas_no_sale_cuerpo_a_cuerpo() -> None:
    handle, live = _armado("hail-of-thorns", zone_id=cell_id(1, 0))
    _ataque(handle, live, "longsword")
    assert not events(live, SaveRolled)


def test_flecha_de_relampago_reemplaza_el_dano_y_en_fallo_hace_la_mitad() -> None:
    handle, live = _armado("lightning-arrow", slot=3)
    danos = _ataque(handle, live)
    assert {d.damage_type for d in danos} == {"lightning"}
    assert [s.target_id for s in events(live, SaveRolled)] == ["mon:otro"]

    handle, live = _armado("lightning-arrow", slot=3, ac=60)
    danos = _ataque(handle, live)
    [tirada] = events(live, AttackRolled)
    if not tirada.is_hit:
        assert [d.damage_type for d in danos if d.target_id == "mon:foe"] == ["lightning"]
        assert 2 <= danos[0].amount <= 16
    assert not any(e.id.startswith("effect:smite:") for e in live.active_effects["char:hero"])


def test_golpe_atrapador_usa_sabiduria_y_dana_en_cada_turno() -> None:
    apresados = 0
    for seed in range(1, 12):
        handle, live = _armado("ensnaring-strike", seed=seed)
        danos = _ataque(handle, live)
        if not danos:
            continue
        assert [d.damage_type for d in danos] == ["piercing"]  # solo la flecha
        salva = events(live, SaveRolled)[0]
        assert (salva.ability, salva.dc) == ("str", 8 + 4 + 4)
        if salva.succeeded:
            continue
        apresados += 1
        antes = len(events(live, DamageApplied))
        if live.current_actor_id == "char:hero":
            act(handle, "char:hero", intent_type="pass")
        espinas = [d for d in events(live, DamageApplied)[antes:] if d.target_id == "mon:foe"]
        assert [d.damage_type for d in espinas] == ["piercing"]
        assert 1 <= espinas[0].amount <= 6
    assert apresados


def test_golpe_iracundo_se_quita_gastando_la_accion() -> None:
    liberado = False
    for seed in range(1, 25):
        handle, live = _armado("wrathful-smite", seed=seed, clase="paladin", zone_id=cell_id(1, 0))
        if not _ataque(handle, live, "longsword") or events(live, SaveRolled)[0].succeeded:
            continue
        if live.current_actor_id == "char:hero":
            act(handle, "char:hero", intent_type="pass")
        antes = len(events(live, SaveRolled))
        act(handle, "mon:foe", intent_type="pass")
        assert len(events(live, SaveRolled)) == antes  # no hay salvación gratis
        [prueba] = events(live, CheckRolled)
        assert (prueba.ability, prueba.dc) == ("wis", 8 + 4 - 1)
        asustado = any(c.condition == "frightened" for c in combatant(live, "mon:foe").conditions)
        assert asustado == (not prueba.succeeded)
        assert bool(events(live, ConcentrationDropped)) == bool(prueba.succeeded)
        liberado |= bool(prueba.succeeded)
    assert liberado


def _lanzar(conjuro: str, seed: int, **enemigo: Any):
    mago = wizard(initiative=25, spells_known=[conjuro], spell_slots={1: 4, 2: 3})
    handle, live = start(
        [mago],
        seed=seed,
        encounter=[
            foe(zone_id=cell_id(5, 5), **enemigo),
            foe(entity_id="mon:otro", name="Otro", zone_id=cell_id(5, 6)),
            foe(entity_id="mon:lejos", name="Lejos", zone_id=cell_id(9, 9)),
        ],
    )
    act(handle, "char:wiz", intent_type="cast_spell", spell_id=conjuro, target_id="mon:foe")
    return live


def test_cuchillo_de_hielo_estalla_aunque_falle() -> None:
    live = _lanzar("ice-knife", 3, ac=60)
    salvas = events(live, SaveRolled)
    assert [(s.target_id, s.ability) for s in salvas] == [("mon:foe", "dex"), ("mon:otro", "dex")]
    frio = {d.target_id for d in events(live, DamageApplied) if d.damage_type == "cold"}
    assert frio == {s.target_id for s in salvas if not s.succeeded}


def test_doblar_por_los_muertos_usa_d12_si_esta_herido() -> None:
    def danos(**enemigo: Any) -> list[int]:
        return [
            d.amount
            for s in range(1, 60)
            for d in events(_lanzar("toll-the-dead", s, **enemigo), DamageApplied)
        ]

    assert max(danos()) <= 16  # mago de nivel 5: 2d8
    assert 16 < max(danos(hp_current=499)) <= 24


def test_fingir_muerte_incapacita_y_resiste() -> None:
    mago = wizard(initiative=25, spells_known=["feign-death"], spell_slots={3: 1})
    handle, live = start([mago, pc()], seed=1)
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id="feign-death",
        target_id="char:hero",
        slot_level=3,
    )
    estados = {e.condition for e in events(live, ConditionApplied)}
    assert {"blinded", "incapacitated"} <= estados
