"""Conjuros 2014 (SRD 5.1) en modo 2014: se leen de ``canonical_2014/spells``,
los nuevos de 2024 no aparecen y cada uno se puede lanzar en combate."""

from __future__ import annotations

import random
from collections.abc import Iterator
from pathlib import Path

import dnd5e_srd_data
import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.dice import roll_expr
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, start, wizard

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()
CORPUS_2014 = Path(dnd5e_srd_data.__file__).parent / "canonical_2014" / "spells"
CONJUROS_2014 = sorted(
    p.stem
    for p in CORPUS_2014.glob("*.json")
    if '"source": "homebrew"' not in p.read_text(encoding="utf-8")
)


@pytest.fixture
def edicion_2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def test_estan_los_conjuros_del_srd_51() -> None:
    assert len(CONJUROS_2014) == 319
    assert "floating-disk" in CONJUROS_2014


def _healing(loader: BundledAssetLoader, slug: str) -> tuple[int | None, int | None]:
    spell = loader.get_spell(slug)
    assert spell is not None
    heal = next(a for a in spell.activities if a.kind == "heal").healing
    assert heal is not None
    return heal.number, heal.denomination


@pytest.mark.parametrize(
    ("slug", "dados_2014", "dados_2024"),
    [("cure-wounds", (1, 8), (2, 8)), ("healing-word", (1, 4), (2, 4))],
)
def test_curacion_2014_y_2024(slug: str, dados_2014: tuple, dados_2024: tuple) -> None:
    assert _healing(L14, slug) == dados_2014
    assert _healing(L24, slug) == dados_2024


@pytest.mark.parametrize(
    "slug", ["arcane-vigor", "divine-smite", "sorcerous-burst", "tensers-floating-disk"]
)
def test_conjuros_solo_2024_no_existen_en_2014(slug: str) -> None:
    assert L14.get_spell(slug) is None
    assert slug not in L14.list_slugs("spells")
    assert L24.get_spell(slug) is not None


def test_conjuros_de_otros_libros_caen_a_2024() -> None:
    # Hex no está en el SRD 5.1: mientras no haya versión 2014 se usa la 2024.
    assert L14.get_spell("hex") is not None


def test_uuid_2024_resuelve_a_la_version_2014() -> None:
    fireball_2024 = L24.get_spell("fireball")
    assert fireball_2024 is not None
    found = L14.get_spell_by_uuid(fireball_2024.foundry_uuid)
    assert found is not None
    assert found.slug == "fireball"
    assert found.foundry_uuid != fireball_2024.foundry_uuid


@pytest.mark.parametrize(
    ("expr", "minimo", "maximo"),
    [("(floor(4 / 2))d8 + 5", 7, 21), ("(floor(2 + 3 / 2))d6", 3, 18), ("ceil(3 / 2)d4", 2, 8)],
)
def test_formulas_con_floor(expr: str, minimo: int, maximo: int) -> None:
    rng = random.Random(1)
    for _ in range(50):
        assert minimo <= roll_expr(expr, rng) <= maximo


TODOS_2014 = sorted(p.stem for p in CORPUS_2014.glob("*.json"))


@pytest.mark.parametrize("slug", TODOS_2014)
def test_cada_conjuro_2014_se_lanza_sin_romper(edicion_2014: None, slug: str) -> None:
    spell = L14.get_spell(slug)
    assert spell is not None
    handle, live = start(
        [
            wizard(
                initiative=25,
                character_level=20,
                spells_known=[slug],
                spell_slots={level: 3 for level in range(1, 10)},
            )
        ],
        seed=3,
    )
    before = len(live.event_log)
    intent: dict = {"intent_type": "cast_spell", "spell_id": slug, "target_id": "mon:foe"}
    if spell.level:
        intent["slot_level"] = spell.level
    act(handle, "char:wiz", **intent)
    assert len(live.event_log) > before


@pytest.mark.usefixtures("edicion_2014")
@pytest.mark.parametrize(
    ("spell", "slot", "cantidad"),
    [
        ("magic-missile", 1, 3),
        ("magic-missile", 3, 5),
        ("scorching-ray", 2, 3),
        ("scorching-ray", 4, 5),
    ],
)
def test_dardos_y_rayos_segun_el_espacio(spell: str, slot: int, cantidad: int) -> None:
    """PHB 2014: tres dardos (+1 por nivel sobre 1) y tres rayos (+1 por nivel sobre 2)."""
    from dnd5e_engine.events import CastFailed, DamageApplied
    from dnd5e_engine.spatial import cell_id
    from tests.c20_support import act, events, foe, pc, start

    handle, live = start(
        [
            pc(
                class_slug="wizard",
                character_level=9,
                intelligence=18,
                attack_bonus=30,
                spells_known=[spell],
                spell_slots={1: 4, 2: 3, 3: 3, 4: 3},
            )
        ],
        seed=2,
        # Lejos: un rayo contra alguien a 5 pies tendría desventaja.
        encounter=[foe(hp_current=300, hp_max=300, zone_id=cell_id(6, 0))],
    )
    act(
        handle,
        "char:hero",
        intent_type="cast_spell",
        spell_id=spell,
        target_id="mon:foe",
        target_ids=["mon:foe"] * cantidad,
        slot_level=slot,
    )
    assert events(live, CastFailed) == []
    assert len(events(live, DamageApplied)) == cantidad


def test_rayo_abrasador_2024_tambien_tira_tres_rayos() -> None:
    from dnd5e_engine.events import DamageApplied
    from tests.c20_support import act, events, foe, pc, start

    set_lib_loader_for_tests(BundledAssetLoader())
    try:
        handle, live = start(
            [
                pc(
                    class_slug="wizard",
                    character_level=5,
                    intelligence=18,
                    attack_bonus=30,
                    spells_known=["scorching-ray"],
                    spell_slots={2: 3},
                )
            ],
            seed=2,
            encounter=[foe(hp_current=300, hp_max=300)],
        )
        act(
            handle,
            "char:hero",
            intent_type="cast_spell",
            spell_id="scorching-ray",
            target_id="mon:foe",
            target_ids=["mon:foe"] * 3,
            slot_level=2,
        )
        assert len(events(live, DamageApplied)) == 3
    finally:
        set_lib_loader_for_tests(None)
