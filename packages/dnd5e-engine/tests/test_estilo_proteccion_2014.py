"""PHB 2014 estilo de combate Protección: con escudo, el guerrero usa su
reacción para dar desventaja a un ataque contra un aliado a 5 pies."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import AttackRolled, ReactionTriggered
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.spatial import cell_id
from tests.c20_support import act, combatant, events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _ataque_al_aliado(
    *, estilo: str | None = "protection", escudo: bool = True, protector_en: str = cell_id(0, 0)
):
    protector = pc(
        "char:guardian",
        fighting_style=estilo,
        equipment=("shield",) if escudo else (),
        zone_id=protector_en,
    )
    aliado = pc("char:ally", initiative=19, hp_current=10, zone_id=cell_id(1, 0))
    handle, live = start([protector, aliado], seed=3, encounter=[foe(zone_id=cell_id(2, 0))])
    act(handle, "char:guardian", intent_type="pass")
    act(handle, "char:ally", intent_type="pass")
    monster_turn(handle)
    [ataque] = [e for e in events(live, AttackRolled) if e.attacker_id == "mon:foe"]
    return ataque, live


def test_el_estilo_se_elige_en_la_hoja() -> None:
    sheet = derive_sheet(
        make_build_spec(
            species_slug="human",
            class_slug="fighter",
            level=1,
            ability_scores={"str": 15},
            selected_choices=("protection",),
        ),
        loader=L14,
    )
    assert "protection" in sheet.chosen_features
    _, live = start([pc(chosen_features=sheet.chosen_features)], seed=1)
    assert combatant(live).fighting_styles == ("protection",)


def test_proteccion_da_desventaja_y_gasta_la_reaccion() -> None:
    ataque, live = _ataque_al_aliado()
    assert ataque.target_id == "char:ally"
    assert "protection" in ataque.disadvantage_sources
    # La reacción se gasta (se recupera recién al empezar su turno siguiente).
    assert [(e.actor_id, e.reaction_name) for e in events(live, ReactionTriggered)] == [
        ("char:guardian", "protection")
    ]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"escudo": False},
        {"estilo": None},
        {"protector_en": cell_id(0, 3)},  # a más de 5 pies del aliado
    ],
)
def test_sin_escudo_estilo_o_cercania_no_hay_proteccion(kwargs) -> None:
    ataque, live = _ataque_al_aliado(**kwargs)
    assert "protection" not in ataque.disadvantage_sources
    assert not events(live, ReactionTriggered)


def test_en_2024_no_hay_proteccion() -> None:
    set_lib_loader_for_tests(L24)
    ataque, _ = _ataque_al_aliado()
    assert "protection" not in ataque.disadvantage_sources


def _dano_al_aliado(estilo: str | None, seed: int) -> tuple[int, list[tuple[str, str]]]:
    from dnd5e_engine.events import DamageApplied

    guardian = pc("char:guardian", fighting_style=estilo, zone_id=cell_id(0, 0))
    aliado = pc("char:ally", initiative=19, hp_current=10, zone_id=cell_id(1, 0))
    handle, live = start(
        [guardian, aliado],
        seed=seed,
        encounter=[foe(zone_id=cell_id(2, 0), attack_bonus=20, damage_dice="3d6+10")],
    )
    act(handle, "char:guardian", intent_type="pass")
    act(handle, "char:ally", intent_type="pass")
    monster_turn(handle)
    dano = sum(e.amount for e in events(live, DamageApplied) if e.target_id == "char:ally")
    return dano, [(e.actor_id, e.reaction_name) for e in events(live, ReactionTriggered)]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_intercepcion_baja_el_dano(seed: int) -> None:
    entero, nada = _dano_al_aliado(None, seed)
    menos, reacciones = _dano_al_aliado("interception", seed)
    assert nada == []
    assert reacciones == [("char:guardian", "interception")]
    assert menos <= entero - (1 + 2)
