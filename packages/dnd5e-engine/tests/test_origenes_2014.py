"""Razas y trasfondos 2014: lo que se elige y lo que cambia la CA o la iniciativa."""

from __future__ import annotations

import random
from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.save_primitive import _species_magic_resistance_2014
from dnd5e_engine.build_party import build_party_member
from dnd5e_engine.build_spec import (
    CharacterBuildSpec,
    CombatInstance,
    DerivedSheet,
    derive_sheet,
    make_build_spec,
)
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _resolve_initiative
from dnd5e_engine.spatial import cell_id
from tests.c20_support import combatant, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader(edition="2024")


@pytest.fixture(autouse=True)
def _edicion_2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _spec(raza: str, *, clase: str = "fighter", nivel: int = 1, **kw: object) -> CharacterBuildSpec:
    kw.setdefault("ability_scores", {"dexterity": 14})
    return make_build_spec(species_slug=raza, class_slug=clase, level=nivel, **kw)  # type: ignore[arg-type]


def _hoja(raza: str, **kw: object) -> DerivedSheet:
    return derive_sheet(_spec(raza, **kw), loader=L14)


@pytest.mark.parametrize("raza", L14.list_slugs("species"))
def test_una_raza_sin_elegir_nada_sigue_funcionando(raza: str) -> None:
    """Un personaje guardado antes de que la raza ofreciera la elección."""
    spec = _spec(raza)
    assert derive_sheet(spec, loader=L14).size is None
    miembro = build_party_member(spec, CombatInstance(entity_id="char:a", name="A"), loader=L14)
    _, live = start([miembro.model_copy(update={"zone_id": cell_id(0, 0)})], seed=1)
    especie = L14.get_species(raza)
    assert especie is not None
    assert combatant(live, "char:a").creature_size == especie.size.value


@pytest.mark.parametrize("trasfondo", L14.list_slugs("backgrounds"))
def test_un_trasfondo_sin_elegir_nada_sigue_funcionando(trasfondo: str) -> None:
    assert _hoja("human", background_slug=trasfondo).ac == 12


def test_las_competencias_fijas_de_los_libros_llegan_a_la_hoja() -> None:
    assert "athletics" in _hoja("goliath-volo").skill_proficiencies
    mago = _hoja("mountain-dwarf", clase="wizard")
    assert {"light", "medium"} <= mago.armor_training
    for enano in ("duergar-scag", "mark-of-warding-eberron"):
        armas = _hoja(enano, clase="wizard").weapon_proficiencies
        assert {"battleaxe", "handaxe", "light-hammer", "warhammer"} <= armas


def test_yuan_ti_de_volo_inmune_al_veneno() -> None:
    hoja = _hoja("yuan-ti-pureblood-volo")
    assert "poison" in hoja.damage_immunities
    assert "poisoned" in hoja.condition_immunities


def test_el_gnomo_de_la_escritura_tiene_astucia_gnoma() -> None:
    _, live = start([pc(species_slug="mark-of-scribing-eberron")], seed=1)
    gnomo = combatant(live, "char:hero")
    assert _species_magic_resistance_2014(gnomo, "wis")
    assert not _species_magic_resistance_2014(gnomo, "dex")


# ── Elecciones ──────────────────────────────────────────────────────────────
def test_el_tamano_elegido_llega_al_combate() -> None:
    spec = _spec("harengon-motm", selected_choices=("size:small",))
    miembro = build_party_member(spec, CombatInstance(entity_id="char:a", name="A"), loader=L14)
    assert miembro.creature_size == "small"
    _, live = start([miembro.model_copy(update={"zone_id": cell_id(0, 0)})], seed=1)
    assert combatant(live, "char:a").creature_size == "small"


def test_linaje_personalizado_elige_vision_en_la_oscuridad() -> None:
    con = _hoja("custom-lineage-tce", selected_choices=("darkvision:60",))
    assert con.senses.darkvision == 60
    assert not _hoja("custom-lineage-tce").senses.darkvision


def test_armas_a_eleccion() -> None:
    dos = ("weapon:longsword", "weapon:longbow")
    armas = _hoja("hobgoblin-volo", clase="wizard", selected_choices=dos).weapon_proficiencies
    assert {"longsword", "longbow"} <= armas
    _hoja("githyanki-motm", selected_choices=("tool:art:smith",))


@pytest.mark.parametrize(
    ("raza", "elegido"),
    [
        ("human", ("size:small",)),
        ("human", ("darkvision:60",)),
        ("human", ("weapon:longsword",)),
        ("hobgoblin-volo", ("weapon:club",)),
        ("hobgoblin-volo", ("tool:thief",)),
        ("hobgoblin-volo", ("weapon:longsword", "weapon:longbow", "weapon:maul")),
        ("githyanki-motm", ("weapon:longsword", "tool:thief")),
        ("harengon-motm", ("size:large",)),
        ("custom-lineage-tce", ("darkvision:120",)),
    ],
)
def test_no_se_elige_lo_que_la_raza_no_ofrece(raza: str, elegido: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match=r"species|token"):
        _hoja(raza, selected_choices=elegido)


def test_en_2024_no_hay_elecciones_de_raza_2014() -> None:
    spec = _spec("human", selected_choices=("size:small",))
    with pytest.raises(ValueError, match="2014 only"):
        derive_sheet(spec, loader=L24)


# ── CA ──────────────────────────────────────────────────────────────────────
def test_tortuga_ca_17_con_o_sin_destreza_y_armadura() -> None:
    assert _hoja("tortle-motm").ac == 17
    assert _hoja("tortle-motm", equipment=("shield",)).ac == 19
    assert _hoja("tortle-motm", equipment=("plate-armor",)).ac == 17


@pytest.mark.parametrize("raza", ["lizardfolk-volo", "lizardfolk-motm"])
def test_hombre_lagarto_13_mas_destreza_o_la_armadura_si_es_mejor(raza: str) -> None:
    assert _hoja(raza).ac == 15
    assert _hoja(raza, equipment=("shield",)).ac == 17
    assert _hoja(raza, equipment=("leather-armor",)).ac == 15  # 11 + 2 es peor
    assert _hoja(raza, equipment=("plate-armor",)).ac == 18


def test_la_defensa_del_barbaro_vale_si_supera_a_la_armadura_natural() -> None:
    fuerte = {"dexterity": 16, "constitution": 18}
    assert _hoja("lizardfolk-motm", clase="barbarian", ability_scores=fuerte).ac == 17


def test_forjado_mas_uno_siempre() -> None:
    assert _hoja("warforged-eberron").ac == 13
    assert _hoja("warforged-eberron", equipment=("plate-armor", "shield")).ac == 21


def test_piel_de_dragon_solo_sin_armadura() -> None:
    dote = ("feat:fighter:4:dragon-hide", "feat-ability:dragon-hide:str")
    assert _hoja("dragonborn", nivel=4, selected_choices=dote).ac == 15
    con_cuero = _hoja("dragonborn", nivel=4, selected_choices=dote, equipment=("leather-armor",))
    assert con_cuero.ac == 13


def test_hoja_revivida_con_la_cimitarra_doble() -> None:
    dote = ("feat:fighter:4:revenant-blade-eberron", "feat-ability:revenant-blade-eberron:str")
    arma = ("double-bladed-scimitar",)
    assert _hoja("wood-elf", nivel=4, selected_choices=dote).ac == 13  # DES 16
    assert _hoja("wood-elf", nivel=4, selected_choices=dote, equipment=arma).ac == 14


def test_magia_svirfneblin_da_sus_conjuros_con_inteligencia() -> None:
    hoja = _hoja(
        "svirfneblin-scag", nivel=4, selected_choices=("feat:fighter:4:svirfneblin-magic-scag",)
    )
    assert set(hoja.slotless_casts) == {"blindness-deafness", "blur", "disguise-self"}
    assert hoja.spell_abilities["blur"] == "int"


# ── Iniciativa ──────────────────────────────────────────────────────────────
def test_el_liebren_suma_su_competencia_a_la_iniciativa() -> None:
    def tirada(raza: str) -> int:
        miembro = pc(species_slug=raza, character_level=5, initiative=None)
        return _resolve_initiative(miembro, random.Random(4), frozenset())

    assert tirada("harengon-motm") == tirada("human") + 3
    set_lib_loader_for_tests(L24)
    assert tirada("harengon-motm") == tirada("human")
