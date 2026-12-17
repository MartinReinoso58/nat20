"""PHB 2014: Esquiva asombrosa (pícaro 5) e Indomable (guerrero 9)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import DamageApplied, ReactionTriggered, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _turno_enemigo(hero, enemigo, seed: int):
    handle, live = start([hero], seed=seed, encounter=[enemigo])
    act(handle, "char:hero", intent_type="pass")
    monster_turn(handle)
    return live


def _dano_al_picaro(nivel: int, seed: int) -> tuple[int, list[str]]:
    live = _turno_enemigo(
        pc(class_slug="rogue", character_level=nivel, hp_max=100, hp_current=100),
        foe(attack_bonus=20, damage_dice="2d6+6"),
        seed,
    )
    dano = sum(e.amount for e in events(live, DamageApplied) if e.target_id == "char:hero")
    return dano, [e.reaction_name for e in events(live, ReactionTriggered)]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_esquiva_asombrosa_reduce_a_la_mitad(seed: int) -> None:
    entero, sin_reaccion = _dano_al_picaro(4, seed)
    mitad, reacciones = _dano_al_picaro(5, seed)
    assert sin_reaccion == []
    assert reacciones == ["uncanny-dodge"]
    assert mitad == entero // 2


def _aliento(nivel: int, seed: int):
    """Un guerrero con CON 3 frente al aliento de un dragón verde joven."""
    return _turno_enemigo(
        pc(class_slug="fighter", character_level=nivel, constitution=3, hp_max=200, hp_current=200),
        foe(monster_template_slug="green-dragon-wyrmling", hp_current=38, hp_max=38, ac=12),
        seed,
    )


@pytest.mark.parametrize("seed", [2, 4])
def test_indomable_repite_la_salvacion_fallida(seed: int) -> None:
    sin = _aliento(8, seed)
    con = _aliento(9, seed)
    [antes] = events(sin, SaveRolled)
    [despues] = events(con, SaveRolled)
    assert not antes.succeeded
    assert despues.roll_total != antes.roll_total  # es otra tirada
    assert con.custom_counters_by_entity["char:hero"]["feature_use:indomitable"] == {"spent": 1}
    assert "feature_use:indomitable" not in sin.custom_counters_by_entity.get("char:hero", {})


def test_indomable_sin_usos_no_repite() -> None:
    hero = pc(
        class_slug="fighter",
        character_level=9,
        constitution=3,
        hp_max=200,
        hp_current=200,
        custom_counters={"feature_use:indomitable": {"spent": 1}},
    )
    live = _turno_enemigo(
        hero, foe(monster_template_slug="green-dragon-wyrmling", hp_current=38, hp_max=38), 2
    )
    [salvacion] = events(live, SaveRolled)
    assert salvacion.roll_total == next(iter(events(_aliento(8, 2), SaveRolled))).roll_total


def _flechazo(nivel_monje: int, seed: int) -> tuple[int, list[str]]:
    """Un explorador (arco largo) le dispara desde 30 pies a un monje DES 16."""
    from dnd5e_engine.spatial import cell_id

    live = _turno_enemigo(
        pc(class_slug="monk", character_level=nivel_monje, dexterity=16, hp_max=80, hp_current=80),
        foe(monster_template_slug="scout", zone_id=cell_id(6, 0), hp_current=16, hp_max=16),
        seed,
    )
    dano = sum(e.amount for e in events(live, DamageApplied) if e.target_id == "char:hero")
    return dano, [e.reaction_name for e in events(live, ReactionTriggered)]


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_desviar_proyectiles_reduce_el_dano(seed: int) -> None:
    entero, nada = _flechazo(2, seed)
    reducido, reacciones = _flechazo(3, seed)
    assert nada == []
    if entero:
        assert reacciones == ["deflect-missiles"]
        assert reducido <= max(0, entero - (1 + 3 + 3))


@pytest.mark.parametrize("seed", [2, 4])
def test_afortunado_tira_otra_vez_una_salvacion_fallida(seed: int) -> None:
    hero = pc(
        class_slug="wizard",
        character_level=5,
        constitution=3,
        hp_max=200,
        hp_current=200,
        feats=("lucky",),
    )
    live = _turno_enemigo(
        hero, foe(monster_template_slug="green-dragon-wyrmling", hp_current=38, hp_max=38), seed
    )
    assert live.custom_counters_by_entity["char:hero"]["feature_use:lucky"] == {"spent": 1}


def test_afortunado_repite_un_ataque_fallado() -> None:
    from dnd5e_engine.events import AttackRolled

    usados = 0
    for seed in range(1, 15):
        handle, live = start(
            [pc(feats=("lucky",), strength=10, equipment=("longsword",))],
            seed=seed,
            encounter=[foe(ac=15)],
        )
        act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")
        gastado = live.custom_counters_by_entity.get("char:hero", {}).get("feature_use:lucky")
        [tiro] = [e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]
        if gastado:
            usados += 1
        else:
            assert tiro.is_hit
    assert usados
