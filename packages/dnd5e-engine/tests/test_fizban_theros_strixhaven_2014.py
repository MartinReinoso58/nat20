"""Contenido 2014 de El tesoro de los dragones de Fizban, Odiseas míticas de
Theros y Strixhaven: un plan de estudios caótico."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import DamageApplied, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.spatial import cell_id
from tests.c20_support import act, combatant, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()
BASE = {"str": 10, "dex": 10, "con": 14, "int": 10, "wis": 10, "cha": 10}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _hoja(**kw):
    args = {"species_slug": "human", "class_slug": "fighter", "level": 1, "ability_scores": BASE}
    return derive_sheet(make_build_spec(**(args | kw)), loader=L14)


def _libro(doc) -> str:
    return doc.provenance.source_url.removeprefix("libro:")


# ── Corpus ───────────────────────────────────────────────────────────────────


def test_los_dracónidos_de_fizban_son_quince() -> None:
    draconidos = [s for s in L14.list_slugs("species") if s.endswith("-ftd")]
    assert len(draconidos) == 15
    for familia in ("chromatic", "gem", "metallic"):
        assert sum(familia in s for s in draconidos) == 5


def test_subclases_de_fizban() -> None:
    assert "drakewarden" in L14.get_class("ranger").subclass_identifiers
    assert "way-of-the-ascendant-dragon" in L14.get_class("monk").subclass_identifiers


@pytest.mark.parametrize(
    ("tipo", "slug", "libro"),
    [
        ("species", "owlin-scc", "Strixhaven"),
        ("species", "leonin-moot", "Theros"),
        ("species", "satyr-moot", "Theros"),
        ("feat", "gift-of-the-gem-dragon", "Fizban"),
        ("feat", "draconic-gift-draconic-senses", "Fizban"),
        ("feat", "supernatural-gift-nyxborn", "Theros"),
        ("feat", "strixhaven-mascot", "Strixhaven"),
        ("background", "athlete-moot", "Theros"),
        ("background", "witherbloom-student", "Strixhaven"),
        ("spell", "silvery-barbs", "Strixhaven"),
        ("spell", "summon-draconic-spirit", "Fizban"),
        ("item", "flail-of-tiamat-flail", "Fizban"),
        ("item", "scaled-ornament-stirring", "Fizban"),
        ("item", "khrusor-spear-of-heliod-spear", "Theros"),
        ("item", "quandrix-primer", "Strixhaven"),
        ("monster", "draconic-spirit-ftd", "Fizban"),
    ],
)
def test_cada_libro_esta_cargado_solo_en_2014(tipo: str, slug: str, libro: str) -> None:
    doc = getattr(L14, f"get_{tipo}")(slug)
    assert doc is not None
    assert libro in _libro(doc)
    assert getattr(L24, f"get_{tipo}")(slug) is None


def test_los_dones_son_dotes_de_categoria_don() -> None:
    assert L14.get_feat("supernatural-gift-unscarred").category == "epic_boon"
    assert L14.get_feat("draconic-gift-scaled-toughness").category == "epic_boon"
    assert L14.get_feat("gift-of-the-chromatic-dragon").category == "general"


def test_los_nombres_van_en_español() -> None:
    assert L14.get_species("leonin-moot").name.startswith("Leonino")
    assert L14.get_feat("supernatural-gift-anvilwrought").name.startswith(
        "Don sobrenatural: Forjado en el yunque"
    )
    assert L14.get_item("mastix-whip-of-erebos-whip").name.startswith("Mastix, látigo de Erebos")


# ── Hojas ────────────────────────────────────────────────────────────────────


def test_el_buhónido_vuela_y_ve_120_pies() -> None:
    sheet = _hoja(species_slug="owlin-scc", selected_choices=("species:dex+2,wis+1",))
    assert sheet.senses.darkvision == 120
    assert L14.get_species("owlin-scc").movement.fly == 30
    assert sheet.ability_scores.dexterity == 12
    assert sheet.ability_scores.wisdom == 11


def test_el_leonino_suma_con_y_fue_y_camina_35() -> None:
    sheet = _hoja(species_slug="leonin-moot")
    assert sheet.base_speed == 35
    assert sheet.ability_scores.constitution == 16
    assert sheet.ability_scores.strength == 11


def test_el_trasfondo_de_strixhaven_da_su_dote() -> None:
    sheet = _hoja(background_slug="lorehold-student")
    assert "strixhaven-initiate-lorehold" in sheet.feats
    assert {"history", "religion"} <= sheet.skill_proficiencies


def test_el_dracónido_rojo_resiste_el_fuego() -> None:
    sheet = _hoja(
        species_slug="dragonborn-chromatic-red-ftd", selected_choices=("species:str+2,con+1",)
    )
    assert "fire" in sheet.model_dump_json()


# ── Combate ──────────────────────────────────────────────────────────────────


def _goblin(entity_id: str, col: int, row: int):
    return foe(
        entity_id=entity_id,
        name=entity_id.removeprefix("mon:"),
        monster_template_slug="goblin",
        initiative=1,
        hp_current=60,
        hp_max=60,
        zone_id=cell_id(col, row),
    )


def test_el_aliento_del_dracónido_cromático_es_una_línea_de_2d10_a_nivel_5() -> None:
    handle, live = start(
        [
            pc(
                "char:drake",
                class_slug="fighter",
                species_slug="dragonborn-chromatic-red-ftd",
                character_level=5,
                constitution=14,
            )
        ],
        seed=3,
        encounter=[_goblin("mon:a", 0, 1), _goblin("mon:b", 0, 4), _goblin("mon:c", 3, 3)],
    )
    act(
        handle,
        "char:drake",
        intent_type="use_feature",
        feature_id="dragonborn-chromatic-red-ftd-breath",
        target_id="mon:a",
        direction=(0, 1),
    )
    salvaciones = events(live, SaveRolled)
    assert {e.target_id for e in salvaciones} == {"mon:a", "mon:b"}
    assert {e.ability for e in salvaciones} == {"dex"}
    assert {e.dc for e in salvaciones} == {8 + 2 + 3}
    danos = [e for e in events(live, DamageApplied) if e.target_id in ("mon:a", "mon:b")]
    assert danos
    assert all(e.damage_type == "fire" for e in danos)
    assert max(e.amount for e in danos) <= 20
    # Usos: el BC (3 a nivel 5) por descanso largo; gastó uno.
    contadores = live.custom_counters_by_entity["char:drake"]
    assert list(contadores.values()) == [{"spent": 1}]
    # Cambió un ataque: con Ataque extra le queda otro golpe.
    drake = combatant(live, "char:drake")
    assert drake.attack_action_engaged
    assert drake.attacks_remaining == 1


def test_la_lanza_psíquica_de_raulothim_pide_inteligencia() -> None:
    handle, live = start(
        [
            pc(
                "char:wiz",
                class_slug="wizard",
                character_level=7,
                intelligence=16,
                spells_known=["raulothims-psychic-lance"],
                spell_slots={4: 1},
            )
        ],
        seed=1,
        encounter=[_goblin("mon:a", 3, 0)],
    )
    act(
        handle,
        "char:wiz",
        intent_type="cast_spell",
        spell_id="raulothims-psychic-lance",
        target_id="mon:a",
        slot_level=4,
    )
    [salvacion] = events(live, SaveRolled)
    assert salvacion.ability == "int"


# ── Objetos y dotes que se aplican solos ─────────────────────────────────────


def _equipada(*objetos: str):
    sintonia = tuple(o for o in objetos if L14.get_item(o).requires_attunement)
    return derive_sheet(
        make_build_spec(
            species_slug="human",
            class_slug="fighter",
            level=5,
            ability_scores=BASE,
            equipment=objetos,
            attuned_items=sintonia,
        ),
        loader=L14,
    )


def test_la_piel_de_bronce_fundido_da_resistencia_al_fuego_sin_desventaja_en_sigilo() -> None:
    hoja = _equipada("molten-bronze-skin-plate-armor")
    assert hoja.ac == 18
    assert "fire" in hoja.damage_resistances
    assert L14.get_item("molten-bronze-skin-plate-armor").stealth_disadvantage is False


def test_el_adorno_escamoso_turbado_suma_1_a_la_ca() -> None:
    assert _equipada("plate-armor", "scaled-ornament-stirring").ac == 19
    assert _equipada("plate-armor", "scaled-ornament-slumbering").ac == 18


@pytest.mark.parametrize(
    ("arma", "bono"),
    [
        ("dragons-wrath-weapon-wakened-longsword", 2),
        ("dragonlance-lance", 3),
        ("khrusor-spear-of-heliod-spear", 3),
        ("two-birds-sling-sling", 1),
    ],
)
def test_las_armas_de_los_libros_traen_su_bonificador(arma: str, bono: int) -> None:
    assert L14.get_item(arma).magical_bonus == bono


def test_el_don_del_dragon_gema_sube_una_caracteristica_mental() -> None:
    hoja = _hoja(
        level=4,
        selected_choices=(
            "feat:fighter:4:gift-of-the-gem-dragon",
            "feat-ability:gift-of-the-gem-dragon:wis",
        ),
    )
    assert hoja.ability_scores.wisdom == 12  # 10 + 1 del humano + 1 de la dote


def test_el_aliento_a_nivel_1_es_1d10_y_tiene_2_usos() -> None:
    from dnd5e_engine.activities.scale import build_scale_values

    escala = build_scale_values(
        class_slug="fighter",
        subclass_slug=None,
        species_slug="dragonborn-gem-topaz-ftd",
        level=1,
        loader=L14,
    )
    assert escala["dragonborn-gem-topaz-ftd-breath.breath"] == "1d10"
    escala17 = build_scale_values(
        class_slug="fighter",
        subclass_slug=None,
        species_slug="dragonborn-gem-topaz-ftd",
        level=17,
        loader=L14,
    )
    assert escala17["dragonborn-gem-topaz-ftd-breath.breath"] == "4d10"
