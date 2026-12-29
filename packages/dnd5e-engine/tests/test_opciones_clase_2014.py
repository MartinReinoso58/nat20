"""Opciones de clase 2014: rasgos opcionales de Tasha, invocaciones, metamagia,
infusiones y competencias del artífice."""

from __future__ import annotations

from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import CharacterBuildSpec, derive_sheet
from dnd5e_engine.build_spec import AbilityScores

L14 = BundledAssetLoader(edition="2014")
CLASES = tuple(L14.list_slugs("classes"))


def _hoja(clases: dict[str, int], *elegidos: str, subclase: str | None = None, **kw: Any) -> Any:
    return derive_sheet(
        CharacterBuildSpec(
            species_slug="human",
            classes=clases,
            subclass_slug=subclase,
            ability_scores=AbilityScores(
                strength=10, dexterity=14, constitution=12, intelligence=14, wisdom=14, charisma=15
            ),
            selected_choices=elegidos,
            **kw,
        ),
        loader=L14,
    )


def _opcionales(clase: str) -> set[str]:
    doc = L14.get_class(clase)
    assert doc is not None
    return {g.slug for g in doc.granted_features if g.optional}


@pytest.mark.parametrize("clase", CLASES)
def test_nadie_recibe_un_rasgo_opcional_sin_elegirlo(clase: str) -> None:
    assert not _opcionales(clase) & set(_hoja({clase: 20}).features)


def test_todas_las_clases_del_manual_tienen_opcionales() -> None:
    assert [c for c in CLASES if not _opcionales(c)] == ["artificer"]


def test_explorador_diestro_reemplaza_y_mejora_la_velocidad() -> None:
    base = _hoja({"ranger": 6})
    hoja = _hoja({"ranger": 6}, "deft-explorer-tce", "deft-explorer-roving-tce")
    assert "natural-explorer" in base.features
    assert "natural-explorer" not in hoja.features
    assert hoja.base_speed == base.base_speed + 5
    assert hoja.movement_modes.climb == hoja.movement_modes.swim == hoja.base_speed


def test_un_opcional_pide_su_nivel() -> None:
    with pytest.raises(ValueError, match="not an option"):
        _hoja({"rogue": 2}, "steady-aim-tce")
    assert "steady-aim-tce" in _hoja({"rogue": 3}, "steady-aim-tce").features


def test_golpes_benditos_ocupa_el_lugar_del_rasgo_del_dominio() -> None:
    for dominio, rasgo in (
        ("life-domain", "divine-strike"),
        ("light-domain", "light-domain-potent-spellcasting"),
    ):
        assert rasgo in _hoja({"cleric": 8}, subclase=dominio).features
        elegido = _hoja({"cleric": 8}, "blessed-strikes-tce", subclase=dominio)
        assert rasgo not in elegido.features


def test_influencia_cautivadora_da_las_dos_habilidades() -> None:
    hoja = _hoja({"warlock": 2}, "beguiling-influence")
    assert {"deception", "persuasion"} <= hoja.skill_proficiencies
    assert not {"deception", "persuasion"} & _hoja({"warlock": 2}).skill_proficiencies


def test_se_eligen_como_las_demas_opciones() -> None:
    brujo = _hoja({"warlock": 5}, "pact-of-the-talisman", "gift-of-the-depths", "eldritch-mind")
    assert brujo.movement_modes.swim == brujo.base_speed
    assert "pact-of-the-talisman" in brujo.chosen_features
    assert "seeking-spell" in _hoja({"sorcerer": 3}, "seeking-spell").features
    assert (
        "infusion-enhanced-weapon" in _hoja({"artificer": 2}, "infusion-enhanced-weapon").features
    )


def test_infusiones_conocidas_por_nivel() -> None:
    doc = L14.get_class("artificer")
    assert doc is not None
    (eleccion,) = doc.feature_choices
    conocidas = {
        n: sum(p.count for p in eleccion.schedule if p.level <= n) for n in (1, 2, 6, 10, 14, 18)
    }
    assert conocidas == {1: 0, 2: 4, 6: 6, 10: 8, 14: 10, 18: 12}


def test_artifice_como_segunda_clase_da_menos_competencias() -> None:
    primera = _hoja({"artificer": 1})
    segunda = _hoja({"wizard": 1, "artificer": 1})
    assert primera.save_proficiencies == {"con", "int"}
    assert "simple_melee" in primera.weapon_proficiencies
    assert segunda.save_proficiencies == {"int", "wis"}
    assert "simple_melee" not in segunda.weapon_proficiencies
    assert {"light", "medium", "shield"} <= segunda.armor_training


def test_mente_sobrenatural_da_ventaja_en_concentracion(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from dnd5e_engine import orchestrator as o

    monkeypatch.setattr(o, "_save_projection", lambda c: {})
    brujo: Any = SimpleNamespace(feats=(), chosen_features=("eldritch-mind",))
    monkeypatch.setattr(o, "is_2014", lambda: True)
    assert o._concentration_sources(brujo).advantage == ("trait",)
    monkeypatch.setattr(o, "is_2014", lambda: False)
    assert o._concentration_sources(brujo).advantage == ()


def test_imponer_las_manos_e_inspiracion_siguen_2014() -> None:
    manos, inspiracion = L14.get_feature("lay-on-hands"), L14.get_feature("bardic-inspiration")
    assert manos is not None
    assert inspiracion is not None
    assert [a.activation.type for a in manos.activities] == ["action", "action"]
    duracion = inspiracion.activities[0].duration
    assert (duracion.value, duracion.units) == ("10", "minute")
