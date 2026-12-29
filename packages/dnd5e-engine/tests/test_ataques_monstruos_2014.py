"""Manual de Monstruos 2014: con ``attack_bonus=None`` un monstruo ataca con
los números de su perfil (característica + competencia al impactar y el
modificador al daño), y los datos dan los valores impresos."""

from __future__ import annotations

import re
from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackRolled, DamageApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import events, foe, monster_turn, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _tirar(slug: str, semillas: int = 60) -> tuple[set[int], int, int, set[int]]:
    """(modificadores al impactar, daño mínimo y máximo sin críticos, CD)."""
    m = L14.get_monster(slug)
    assert m is not None
    mods: set[int] = set()
    dcs: set[int] = set()
    danios: list[int] = []
    for semilla in range(semillas):
        handle, live = start(
            [pc("char:hero", initiative=1, ac=1, hp_current=900, hp_max=900)],
            seed=semilla,
            encounter=[
                foe(
                    monster_template_slug=slug,
                    initiative=20,
                    hp_current=m.hp,
                    hp_max=m.hp,
                    attack_bonus=None,
                )
            ],
        )
        monster_turn(handle)
        tiradas = events(live, AttackRolled)
        mods |= {e.modifier for e in tiradas}
        dcs |= {e.dc for e in events(live, SaveRolled)}
        if not any(e.is_crit for e in tiradas):
            danios += [e.amount for e in events(live, DamageApplied)]
    return mods, min(danios, default=0), max(danios, default=0), dcs


@pytest.mark.parametrize(
    ("slug", "impacto", "danio"),
    [
        ("ogre", 6, "2d8+4"),
        ("orc", 5, "1d12+3"),
        ("goblin", 4, "1d6+2"),
        ("skeleton", 4, "1d6+2"),
        ("ghoul", 2, "2d6+2"),
        ("mage", 5, "1d4+2"),
        ("mule", 2, "1d4+2"),
        ("clay-golem", 8, "2d10+5"),
        ("bearded-devil", 5, "1d8+2"),
    ],
)
def test_ataca_con_los_numeros_del_perfil(slug: str, impacto: int, danio: str) -> None:
    partes = re.fullmatch(r"(\d+)d(\d+)\+(\d+)", danio)
    assert partes is not None
    n, caras, mod = (int(x) for x in partes.groups())
    mods, menor, mayor, _ = _tirar(slug)
    assert mods == {impacto}
    assert menor >= n + mod
    if slug != "bearded-devil":  # su otro ataque pega más
        assert mayor <= n * caras + mod


def test_las_salvaciones_usan_la_cd_del_perfil() -> None:
    assert _tirar("specter", 20)[3] == {10}
    assert _tirar("adult-red-dragon", 5)[3] == {21}


def test_un_bonificador_fijo_sigue_mandando() -> None:
    handle, live = start(
        [pc("char:hero", initiative=1)],
        seed=3,
        encounter=[foe(monster_template_slug="ogre", initiative=20)],
    )
    monster_turn(handle)
    assert {e.modifier for e in events(live, AttackRolled)} == {0}


def test_datos_corregidos() -> None:
    def m(slug: str):  # type: ignore[no-untyped-def]
        x = L14.get_monster(slug)
        assert x is not None
        return x

    assert (m("lizardfolk").ac, m("azer").ac) == (15, 17)
    assert m("duergar").hp_dice == "4d8 + 8"
    assert m("silver-dragon-wyrmling").senses.darkvision == 60
    assert m("steam-mephit").senses.darkvision == 60
    assert (m("priest").skills.religion, m("lich").skills.arcana) == (4, 18)
    assert (m("night-hag").skills.deception, m("night-hag").senses.passive_perception) == (7, 16)
    assert m("half-red-dragon-veteran").skills.perception == 2
    assert m("adult-blue-dragon").saving_throws.wis == 7
    for slug in ("werewolf", "weretiger", "wereboar", "werebear"):
        assert (m(slug).movement.walk, m(slug).movement.climb) == (30, 0)
