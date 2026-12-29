"""Monstruos 2014 (SRD 5.1): el corpus 2014 trae sus propios monstruos y el
motor los usa en combate."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.monster_actions import multiattack_count
from dnd5e_engine.events import AttackRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader(edition="2024")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def test_lista_2014() -> None:
    slugs = set(L14.list_slugs("monsters"))
    # SRD 5.1 + los 9 espíritus del Caldero de Tasha + el espíritu dracónico (Fizban)
    # + las criaturas del Manual de Monstruos que el SRD no trae.
    assert len(slugs) == 324 + 9 + 1 + 111
    # Monstruos con nombre 2014 que en 2024 cambiaron o no están.
    assert {"goblin", "orc", "hobgoblin", "kobold", "androsphinx"} <= slugs
    assert "goblin-warrior" not in slugs


@pytest.mark.parametrize(
    ("slug", "pg", "ca", "vd"),
    [
        ("goblin", 7, 15, 0.25),
        ("orc", 15, 13, 0.5),
        ("owlbear", 59, 13, 3),
        ("troll", 84, 15, 5),
        ("adult-red-dragon", 256, 19, 17),
    ],
)
def test_estadisticas(slug: str, pg: int, ca: int, vd: float) -> None:
    m = L14.get_monster(slug)
    assert m is not None
    assert (m.hp, m.ac, m.cr) == (pg, ca, vd)


def test_el_orco_ataca() -> None:
    handle, live = start(
        [pc("char:hero", initiative=1)],
        seed=3,
        encounter=[foe(monster_template_slug="orc", initiative=20, hp_current=15, hp_max=15)],
    )
    monster_turn(handle)
    assert events(live, AttackRolled)


@pytest.mark.parametrize(
    ("slug", "ataques"),
    [("adult-red-dragon", 4), ("glabrezu", 4), ("marilith", 7), ("owlbear", 2), ("orc", 1)],
)
def test_multiataque_2014(slug: str, ataques: int) -> None:
    monster = L14.get_monster(slug)
    assert monster is not None
    # Dragón: Presencia aterradora + mordisco + 2 garras.
    assert multiattack_count(monster) == ataques


@pytest.mark.parametrize("slug", ["bat", "glabrezu", "water-elemental", "adult-red-dragon"])
def test_todo_el_dano_se_puede_tirar(slug: str) -> None:
    monster = L14.get_monster(slug)
    assert monster is not None
    for action in [*monster.actions, *monster.legendary_actions]:
        for activity in action.activities:
            for part in getattr(getattr(activity, "damage", None), "parts", []):
                assert part.types
                assert "@mod" not in part.bonus or activity.kind == "attack"
                assert part.number or part.custom.formula or part.bonus


def test_todos_los_monstruos_actuan() -> None:
    for slug in ("glabrezu", "water-elemental", "adult-gold-dragon", "bat", "roper"):
        monster = L14.get_monster(slug)
        assert monster is not None
        handle, _ = start(
            [pc("char:hero", initiative=1, hp_current=500, hp_max=500)],
            seed=1,
            encounter=[
                foe(
                    monster_template_slug=slug,
                    initiative=20,
                    hp_current=monster.hp,
                    hp_max=monster.hp,
                )
            ],
        )
        monster_turn(handle)
