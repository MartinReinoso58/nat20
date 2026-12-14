"""Reglas 2014 (PHB) en modo 2014, y que el modo 2024 siga igual que el original."""

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.attack import _is_monk_weapon
from dnd5e_engine.activities.scale import resolve_scale_value
from dnd5e_engine.lib_loader import current_edition, set_lib_loader_for_tests

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()


@pytest.fixture
def edicion_2014():
    set_lib_loader_for_tests(L14)
    yield L14
    set_lib_loader_for_tests(None)


@pytest.fixture
def edicion_2024():
    set_lib_loader_for_tests(L24)
    yield L24
    set_lib_loader_for_tests(None)


def test_la_edicion_por_defecto_es_2024():
    set_lib_loader_for_tests(None)
    assert current_edition() == "2024"


def test_variable_de_entorno_elige_2014(monkeypatch):
    monkeypatch.setenv("NAT20_EDITION", "2014")
    set_lib_loader_for_tests(None)
    try:
        assert current_edition() == "2014"
    finally:
        set_lib_loader_for_tests(None)


@pytest.mark.parametrize("level", range(1, 21))
def test_2014_monk_scale(level):
    expected = "d4" if level < 5 else "d6" if level < 11 else "d8" if level < 17 else "d10"
    assert resolve_scale_value("monk", "die", level=level, loader=L14) == expected


@pytest.mark.parametrize("level", range(1, 21))
def test_2024_monk_scale_sin_cambios(level):
    expected = "d6" if level < 5 else "d8" if level < 11 else "d10" if level < 17 else "d12"
    assert resolve_scale_value("monk", "die", level=level, loader=L24) == expected


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("quarterstaff", True),
        ("shortsword", True),
        ("longsword", False),
        ("greatclub", False),
        ("scimitar", False),
        ("dagger", True),
    ],
)
def test_2014_monk_weapon(edicion_2014, slug, expected):
    weapon = L14.get_weapon(slug)
    assert weapon is not None
    assert bool(_is_monk_weapon(weapon)) == expected


@pytest.mark.parametrize(
    ("slug", "expected"),
    [("quarterstaff", True), ("shortsword", True), ("scimitar", True), ("longsword", False)],
)
def test_2024_monk_weapon_sin_cambios(edicion_2024, slug, expected):
    assert bool(_is_monk_weapon(L24.get_weapon(slug))) == expected


@pytest.mark.parametrize(
    ("loader", "casos"),
    [
        (L14, [(10, 10), (30, 15), (90, 45)]),
        (L24, [(10, 10), (30, 15), (90, 30)]),
    ],
    ids=["2014-sin-tope", "2024-tope-30"],
)
def test_concentracion(loader, casos):
    from tests.test_concentration_check_event import ConcentrationCheck, _damage

    set_lib_loader_for_tests(loader)
    try:
        for damage, dc in casos:
            live = _damage(damage)
            checks = [e for e in live.event_log if isinstance(e, ConcentrationCheck)]
            assert len(checks) == 1
            assert checks[0].dc == dc
    finally:
        set_lib_loader_for_tests(None)


def test_monje_2014_trae_sus_rasgos_2014():
    monk = L14.get_class("monk")
    slugs = {g.slug for g in monk.granted_features}
    assert {"ki", "flurry-of-blows", "patient-defense", "step-of-the-wind"} <= slugs
    assert "monks-focus" not in slugs  # rasgo 2024
    assert L14.get_feature("uncanny-metabolism") is None  # no cae al corpus 2024
