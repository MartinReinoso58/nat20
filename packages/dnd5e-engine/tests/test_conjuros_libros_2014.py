"""Conjuros 2014 de los libros (Manual del Jugador fuera del SRD, Xanathar y
Tasha): están en modo 2014 con su versión 2014 y el motor resuelve los que
atacan, piden salvación o curan."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackRolled, DamageApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, foe, start, wizard

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader(edition="2024")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


@pytest.mark.parametrize(
    ("slug", "libro"),
    [
        ("hex", "Manual del Jugador"),
        ("chromatic-orb", "Manual del Jugador"),
        ("toll-the-dead", "Xanathar"),
        ("absorb-elements", "Xanathar"),
        ("mind-sliver", "Tasha"),
        ("summon-beast", "Tasha"),
    ],
)
def test_conjuros_de_los_libros(slug: str, libro: str) -> None:
    spell = L14.get_spell(slug)
    assert spell is not None
    assert libro in (spell.provenance.source_url or "")
    assert spell.provenance.license_tag == "uso-personal"


def test_ocultos_y_sin_cambios_en_2024() -> None:
    assert L14.get_spell("summon-dragon") is None
    assert L24.get_spell("toll-the-dead") is None
    hex24 = L24.get_spell("hex")
    assert hex24 is not None
    assert hex24.provenance.license_tag != "uso-personal"


def _lanzar(slug: str, nivel: int | None = None):
    handle, live = start(
        [
            wizard(
                initiative=25,
                spells_known=[slug],
                spell_slots={1: 4, 2: 3, 3: 3},
            )
        ],
        seed=2,
        encounter=[foe(hp_current=500, hp_max=500)],
    )
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id=slug,
        target_id="mon:foe",
        slot_level=nivel,
    )
    return live


def test_orbe_cromatico_ataca_con_acido() -> None:
    live = _lanzar("chromatic-orb", 1)
    assert events(live, AttackRolled)
    danos = events(live, DamageApplied)
    assert all(str(d.damage_type) == "acid" for d in danos)


def test_doblar_por_los_muertos_pide_sabiduria() -> None:
    live = _lanzar("toll-the-dead")
    assert [s.ability for s in events(live, SaveRolled)] == ["wis"]


def test_causar_miedo_asusta_si_falla() -> None:
    live = _lanzar("cause-fear", 1)
    salvacion = events(live, SaveRolled)[0]
    foe_ = next(c for c in live.initiative if c.entity_id == "mon:foe")
    asustado = any(c.condition == "frightened" for c in foe_.conditions)
    assert asustado == (not salvacion.succeeded)
