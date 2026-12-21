"""PHB 2014 multiclase: cada clase elige su propia subclase
(``subclass_slug`` + ``extra_subclass_slugs``)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _channel_ability, _subclass_class_level
from tests.c20_support import combatant, pc, start

L14 = BundledAssetLoader(edition="2014")
STATS = {"str": 15, "dex": 14, "con": 13, "int": 14, "wis": 10, "cha": 8}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _hoja(**kw: object):  # type: ignore[no-untyped-def]
    base: dict[str, object] = {
        "species_slug": "human",
        "classes": {"fighter": 3, "rogue": 3},
        "ability_scores": STATS,
    }
    return derive_sheet(make_build_spec(**(base | kw)), loader=L14)  # type: ignore[arg-type]


def test_dos_subclases_dan_rasgos_de_ambas() -> None:
    hoja = _hoja(subclass_slug="champion", extra_subclass_slugs=("arcane-trickster",))
    assert "improved-critical" in hoja.features
    assert "arcane-trickster-spellcasting" in hoja.features
    # Embaucador arcano 3 = lanzador de un tercio: nivel 1 de lanzador.
    assert hoja.spell_slots == {1: 2}


def test_el_orden_de_las_subclases_no_importa() -> None:
    a = _hoja(subclass_slug="champion", extra_subclass_slugs=("thief",))
    b = _hoja(subclass_slug="thief", extra_subclass_slugs=("champion",))
    assert set(a.features) == set(b.features)


def test_dos_subclases_de_la_misma_clase_no_se_aceptan() -> None:
    with pytest.raises(ValueError, match="only one"):
        _hoja(subclass_slug="champion", extra_subclass_slugs=("battle-master",))


def test_subclase_extra_antes_de_su_nivel_no_se_acepta() -> None:
    with pytest.raises(ValueError, match="needs rogue level 3"):
        _hoja(classes={"fighter": 3, "rogue": 2}, extra_subclass_slugs=("thief",))


def test_subclase_extra_de_una_clase_que_no_tiene() -> None:
    with pytest.raises(ValueError, match="not a subclass"):
        _hoja(extra_subclass_slugs=("life-domain",))


def test_en_combate_cuenta_la_subclase_extra() -> None:
    hero = pc(
        class_slug="fighter",
        classes={"fighter": 3, "cleric": 1},
        character_level=4,
        subclass_slug="champion",
        extra_subclass_slugs=("life-domain",),
    )
    _, live = start([hero], seed=7)
    c = combatant(live)
    assert c.subclass_slugs == {"champion", "life-domain"}
    assert _subclass_class_level(c, "life-domain", "cleric") == 1
    assert _channel_ability(c) == "wis"
