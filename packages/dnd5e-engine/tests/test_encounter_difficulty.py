"""Dificultad de encuentros 2014 (método Kobold Fight Club) y 2024."""

from __future__ import annotations

from fractions import Fraction

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.encounter import (
    encounter_multiplier_2014,
    evaluate_encounter,
    xp_for_cr,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests


@pytest.fixture
def corpus_2014():
    set_lib_loader_for_tests(BundledAssetLoader(edition="2014"))
    yield
    set_lib_loader_for_tests(None)


def test_xp_for_cr_accepts_fractions_and_strings():
    assert xp_for_cr(0.25) == 50
    assert xp_for_cr("1/8") == 25
    assert xp_for_cr(Fraction(1, 2)) == 100
    assert xp_for_cr(5) == 1800
    with pytest.raises(ValueError):
        xp_for_cr(31)


@pytest.mark.parametrize(
    ("monsters", "party", "expected"),
    [
        (1, 4, 1.0),
        (2, 4, 1.5),
        (6, 4, 2.0),
        (7, 4, 2.5),
        (14, 4, 3.0),
        (15, 4, 4.0),
        (1, 2, 1.5),  # grupo chico: un escalón arriba
        (15, 1, 5.0),
        (1, 6, 0.5),  # grupo grande: un escalón abajo
        (2, 7, 1.0),
    ],
)
def test_multiplier_2014(monsters, party, expected):
    assert encounter_multiplier_2014(monsters, party) == expected


def test_four_goblins_vs_four_level_1_is_deadly_2014(corpus_2014):
    # 4 goblins = 200 PX x2 = 400 ajustados; umbral mortal del grupo = 400.
    result = evaluate_encounter([1, 1, 1, 1], ["goblin"] * 4)
    assert result.edition == "2014"
    assert result.total_xp == 200
    assert result.adjusted_xp == 400
    assert result.difficulty == "deadly"
    assert result.difficulty_es == "mortal"
    assert result.thresholds == {"easy": 100, "medium": 200, "hard": 300, "deadly": 400}


def test_easy_and_trivial_2014():
    assert evaluate_encounter([5] * 4, [1], edition="2014").difficulty == "trivial"
    assert evaluate_encounter([3] * 4, [2], edition="2014").difficulty == "easy"
    assert evaluate_encounter([3] * 4, [3], edition="2014").difficulty == "medium"


def test_2024_budget_has_no_multiplier():
    # 4 personajes de nivel 1: bajo 200, moderado 300, alto 400.
    low = evaluate_encounter([1] * 4, [0.25] * 4, edition="2024")
    assert (low.multiplier, low.adjusted_xp, low.difficulty) == (1.0, 200, "low")
    assert evaluate_encounter([1] * 4, [1, 0.25, 0.25], edition="2024").difficulty == "moderate"
    assert evaluate_encounter([1] * 4, [1, 1], edition="2024").difficulty == "high"
    over = evaluate_encounter([1] * 4, [2, 0.25], edition="2024")
    assert over.difficulty == "beyond-high"
    assert over.difficulty_es == "por encima de alto"


def test_slug_uses_active_corpus_cr(corpus_2014):
    result = evaluate_encounter([5], ["adult-red-dragon"])
    assert result.total_xp == 18000


def test_bad_input():
    with pytest.raises(ValueError):
        evaluate_encounter([], [1])
    with pytest.raises(ValueError):
        evaluate_encounter([21], [1])
    with pytest.raises(KeyError):
        evaluate_encounter([1], ["no-existe"], edition="2014")
