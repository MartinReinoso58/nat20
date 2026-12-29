"""Las 12 clases 2014 (SRD 5.1) en el motor: se arman en todos los niveles,
entran en combate y sus rasgos clave que el motor resuelve funcionan."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.activities.scale import resolve_scale_value
from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import CastFailed, DashTaken, HealingApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _own_attacks_per_action
from tests.c20_support import act, combatant, events, pc, start

L14 = BundledAssetLoader(edition="2014")
CLASES = sorted(L14.list_slugs("classes"))
BASE = {"str": 14, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 14}


@pytest.fixture(autouse=True)
def _edicion_2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def test_estan_las_doce_clases_del_manual_y_el_artifice() -> None:
    assert CLASES == [
        "artificer",
        "barbarian",
        "bard",
        "cleric",
        "druid",
        "fighter",
        "monk",
        "paladin",
        "ranger",
        "rogue",
        "sorcerer",
        "warlock",
        "wizard",
    ]


@pytest.mark.parametrize("clase", CLASES)
@pytest.mark.parametrize("nivel", [1, 3, 5, 11, 20])
def test_cada_clase_se_arma_y_entra_en_combate(clase: str, nivel: int) -> None:
    sheet = derive_sheet(
        make_build_spec(species_slug="human", class_slug=clase, level=nivel, ability_scores=BASE),
        loader=L14,
    )
    assert sheet.hp_max > 0
    _, live = start([pc(class_slug=clase, character_level=nivel)], seed=1)
    assert combatant(live).class_slug == clase


@pytest.mark.parametrize("clase", CLASES)
def test_cada_rasgo_concedido_existe_en_el_corpus_2014(clase: str) -> None:
    for grant in L14.get_class(clase).granted_features:
        assert L14.get_feature(grant.slug) is not None, grant.slug


@pytest.mark.parametrize(
    ("clase", "nivel", "ataques"),
    [
        ("fighter", 4, 1),
        ("fighter", 5, 2),
        ("fighter", 11, 3),
        ("fighter", 20, 4),
        ("barbarian", 5, 2),
        ("paladin", 5, 2),
        ("ranger", 5, 2),
        ("monk", 5, 2),
        ("rogue", 20, 1),
        ("wizard", 20, 1),
    ],
)
def test_ataque_adicional_2014(clase: str, nivel: int, ataques: int) -> None:
    _, live = start([pc(class_slug=clase, character_level=nivel)], seed=1)
    assert _own_attacks_per_action(combatant(live)) == ataques


@pytest.mark.parametrize(
    ("clase", "escala", "nivel", "valor"),
    [
        ("barbarian", "rage-damage", 1, 2),
        ("barbarian", "rage-damage", 9, 3),
        ("barbarian", "rage-damage", 16, 4),
        ("rogue", "sneak-attack", 1, "1d6"),
        ("rogue", "sneak-attack", 19, "10d6"),
        ("bard", "inspiration", 1, "d6"),
        ("bard", "inspiration", 15, "d12"),
    ],
)
def test_escalas_2014(clase: str, escala: str, nivel: int, valor: Any) -> None:
    assert resolve_scale_value(clase, escala, level=nivel, loader=L14) == valor


def _usar(handle, **intent: Any) -> None:
    act(handle, "char:hero", intent_type="use_feature", **intent)


def _gastado(live, slug: str) -> int:
    return (
        live.custom_counters_by_entity.get("char:hero", {})
        .get(f"feature_use:{slug}", {})
        .get("spent", 0)
    )


def test_furia_2014() -> None:
    handle, live = start([pc(class_slug="barbarian", character_level=1)], seed=1)
    _usar(handle, feature_id="rage", activity_id="dnd5eactivity000")
    assert events(live, CastFailed) == []
    assert _gastado(live, "rage") == 1


def test_tomar_aliento_2014_cura_1d10_mas_nivel_una_vez_por_descanso_corto() -> None:
    handle, live = start(
        [pc(class_slug="fighter", character_level=3, hp_current=5, hp_max=40)], seed=1
    )
    _usar(handle, feature_id="second-wind", activity_id="zumaUC11cpntqme1")
    [heal] = events(live, HealingApplied)
    assert 1 + 3 <= heal.amount <= 10 + 3
    assert L14.get_feature("second-wind").uses.max == "1"


def test_oleada_de_accion_2014() -> None:
    handle, live = start([pc(class_slug="fighter", character_level=2)], seed=1)
    _usar(handle, feature_id="action-surge", activity_id="jtpVG47zPBUI0CZ5")
    assert events(live, CastFailed) == []
    assert combatant(live).extra_actions_remaining == 1


def test_imposicion_de_manos_2014() -> None:
    handle, live = start(
        [pc(class_slug="paladin", character_level=4, hp_current=5, hp_max=40)], seed=1
    )
    _usar(
        handle,
        feature_id="lay-on-hands",
        activity_id="gXZh9aGHcywV9huC",
        target_id="char:hero",
        pool_points=7,
    )
    assert [e.amount for e in events(live, HealingApplied)] == [7]


def test_accion_astuta_2014_correr_como_accion_adicional() -> None:
    handle, live = start([pc(class_slug="rogue", character_level=2)], seed=1)
    act(handle, "char:hero", intent_type="dash", use_bonus_action=True)
    [dash] = events(live, DashTaken)
    assert dash.budget_consumed == "bonus_action"


def test_inspiracion_de_bardo_2014() -> None:
    ally = pc("char:ally", initiative=10)
    handle, live = start([pc(class_slug="bard", character_level=1, charisma=16), ally], seed=1)
    _usar(
        handle,
        feature_id="bardic-inspiration",
        activity_id="dnd5eactivity000",
        target_id="char:ally",
    )
    assert events(live, CastFailed) == []
    assert any(e.id == "effect:inspired" for e in live.active_effects.get("char:ally", []))


# ── Golpe divino 2014 ───────────────────────────────────────────────────────


def _paladin(nivel: int = 5, **kwargs: Any):
    from tests.c20_support import foe

    encounter = [foe(**kwargs)] if kwargs else None
    return start(
        [
            pc(
                class_slug="paladin",
                character_level=nivel,
                strength=16,
                attack_bonus=20,
                spell_slots={1: 4, 2: 2},
            )
        ],
        seed=3,
        encounter=encounter,
    )


def _espadazo(handle) -> None:
    act(handle, "char:hero", intent_type="attack", weapon_id="longsword", target_id="mon:foe")


def _smite(handle, slot: int) -> None:
    _usar(
        handle,
        feature_id="divine-smite",
        activity_id="dnd5eactivity000",
        target_id="mon:foe",
        slot_level=slot,
    )


def _radiante(live) -> list[int]:
    from dnd5e_engine.events import DamageApplied

    return [e.amount for e in events(live, DamageApplied) if e.damage_type == "radiant"]


def test_golpe_divino_sin_impactar_se_rechaza() -> None:
    handle, live = _paladin()
    _smite(handle, 1)
    assert [e.reason for e in events(live, CastFailed)] == ["target_invalid"]
    assert live.spell_slots_by_entity["char:hero"][1] == 4


@pytest.mark.parametrize(("slot", "dados"), [(1, 2), (2, 3)])
def test_golpe_divino_2d8_mas_1d8_por_nivel(slot: int, dados: int) -> None:
    handle, live = _paladin()
    _espadazo(handle)
    _smite(handle, slot)
    assert events(live, CastFailed) == []
    [dano] = _radiante(live)
    assert dados <= dano <= 8 * dados
    # un solo golpe divino por impacto
    _smite(handle, 1)
    assert [e.reason for e in events(live, CastFailed)] == ["target_invalid"]


def test_golpe_divino_gasta_el_espacio() -> None:
    handle, live = _paladin()
    _espadazo(handle)
    _smite(handle, 2)
    assert live.spell_slots_by_entity["char:hero"] == {1: 4, 2: 1}


def test_golpe_divino_sin_espacio_se_rechaza() -> None:
    handle, live = _paladin()
    _espadazo(handle)
    _smite(handle, 3)
    assert [e.reason for e in events(live, CastFailed)] == ["no_slot"]


def test_golpe_divino_suma_1d8_contra_muertos_vivientes() -> None:
    maximos = []
    for creature_type in ("humanoid", "undead"):
        handle, live = _paladin(creature_type=creature_type)
        _espadazo(handle)
        _smite(handle, 1)
        maximos.append(_radiante(live))
    assert all(len(r) == 1 for r in maximos)
    assert 3 <= maximos[1][0] <= 24


@pytest.mark.parametrize(
    ("slot", "tipo", "nivel_de_dados"),
    [
        (1, "humanoid", 1),
        (3, "humanoid", 3),
        (4, "humanoid", 4),
        (5, "humanoid", 4),
        (5, "fiend", 5),
    ],
)
def test_tope_de_5d8_y_extra_contra_infernales(slot: int, tipo: str, nivel_de_dados: int) -> None:
    """Base 2d8 + 1d8 por nivel sobre el 1.º: nivel 4 o más da 5d8; contra
    infernales o muertos vivientes, uno más."""
    from dnd5e_engine import PlayerIntent
    from dnd5e_engine.orchestrator import _divine_smite_dice_level

    _, live = _paladin(creature_type=tipo)
    intent = PlayerIntent(
        intent_type="use_feature",
        feature_id="divine-smite",
        activity_id="dnd5eactivity000",
        target_id="mon:foe",
        slot_level=slot,
    )
    assert _divine_smite_dice_level(live, intent) == nivel_de_dados


# ── Canalizar divinidad 2014 ────────────────────────────────────────────────


def _clerigo(nivel: int, *, foes=None, party_extra=(), **fields: Any):
    from tests.c20_support import foe

    base = {"class_slug": "cleric", "character_level": nivel, "wisdom": 18}
    return start(
        [pc(**(base | fields)), *party_extra],
        seed=2,
        encounter=foes or [foe(creature_type="undead")],
    )


def _expulsar(handle) -> None:
    _usar(handle, feature_id="channel-divinity-turn-undead", activity_id="dnd5eactivity000")


def _condiciones(live, entity_id: str = "mon:foe") -> set[str]:
    return {c.condition for c in combatant(live, entity_id).conditions}


def test_expulsar_muertos_vivientes_gasta_un_uso_y_la_accion() -> None:
    from dnd5e_engine.events import SaveRolled

    handle, live = _clerigo(2)
    _expulsar(handle)
    assert events(live, CastFailed) == []
    [save] = events(live, SaveRolled)
    assert (save.ability, save.dc) == ("wis", 8 + 2 + 4)
    assert _gastado(live, "channel-divinity-cleric") == 1
    assert live.current_actor_id == "mon:foe"  # usó la acción
    if not save.succeeded:
        assert "frightened" in _condiciones(live)


def test_expulsar_solo_afecta_muertos_vivientes_a_30_pies() -> None:
    from dnd5e_engine.events import SaveRolled
    from dnd5e_engine.spatial import cell_id
    from tests.c20_support import foe

    lejos = foe(entity_id="mon:far", creature_type="undead", zone_id=cell_id(9, 9))
    vivo = foe(entity_id="mon:live", creature_type="humanoid", zone_id=cell_id(2, 0))
    handle, live = _clerigo(2, foes=[foe(creature_type="undead"), lejos, vivo])
    _expulsar(handle)
    assert [s.target_id for s in events(live, SaveRolled)] == ["mon:foe"]


def test_sin_usos_no_hay_expulsar() -> None:
    handle, live = _clerigo(2)
    live.custom_counters_by_entity.setdefault("char:hero", {})[
        "feature_use:channel-divinity-cleric"
    ] = {"spent": 1}
    _expulsar(handle)
    assert [e.reason for e in events(live, CastFailed)] == ["no_uses_remaining"]
    assert combatant(live).action_available


def test_la_expulsion_termina_al_recibir_dano() -> None:
    from dnd5e_engine.events import DamageApplied, EffectExpired

    for seed in range(1, 40):
        from tests.c20_support import foe

        handle, live = start(
            [pc(class_slug="cleric", character_level=2, wisdom=18)],
            seed=seed,
            encounter=[foe(creature_type="undead")],
        )
        _expulsar(handle)
        if "frightened" in _condiciones(live):
            break
    else:
        pytest.fail("ninguna semilla expulsó al muerto viviente")
    from dnd5e_engine.orchestrator import _emit

    _emit(live, DamageApplied(target_id="mon:foe", amount=3, damage_type="fire", is_overkill=False))
    assert any(
        isinstance(e, EffectExpired) and e.effect_id == "effect:turned" for e in live.event_log
    )
    assert "frightened" not in _condiciones(live)


def test_destruir_muertos_vivientes_en_nivel_5() -> None:
    from tests.c20_support import foe

    for seed in range(1, 40):
        handle, live = start(
            [pc(class_slug="cleric", character_level=5, wisdom=18)],
            seed=seed,
            encounter=[
                foe(
                    creature_type="undead", monster_template_slug="zombie", hp_current=22, hp_max=22
                )
            ],
        )
        _expulsar(handle)
        from dnd5e_engine.events import SaveRolled

        if not events(live, SaveRolled)[0].succeeded:
            break
    else:
        pytest.fail("ninguna semilla hizo fallar la salvación")
    assert live.tracked_hp["mon:foe"] == 0  # zombi VD 1/4 ≤ 1/2


def test_preservar_la_vida_reparte_hasta_la_mitad_de_los_pg() -> None:
    ally = pc("char:ally", initiative=10, hp_current=2, hp_max=40, zone_id=_celda(1, 1))
    handle, live = _clerigo(
        2, subclass_slug="life-domain", hp_current=1, hp_max=20, party_extra=(ally,)
    )
    _usar(
        handle,
        feature_id="channel-divinity-preserve-life",
        activity_id="dnd5eactivity000",
        target_ids=("char:hero", "char:ally"),
    )
    assert events(live, CastFailed) == []
    # 5 × 2 = 10: 9 al clérigo (1 → 10, la mitad de 20) y 1 al aliado.
    assert [(e.target_id, e.amount) for e in events(live, HealingApplied)] == [
        ("char:hero", 9),
        ("char:ally", 1),
    ]


def _celda(x: int, y: int) -> str:
    from dnd5e_engine.spatial import cell_id

    return cell_id(x, y)


# ── Forma salvaje 2014 ──────────────────────────────────────────────────────

_FORMA = "FsDnynyqno8XNHgf"


def _druida(nivel: int, **fields: Any):
    base = {"class_slug": "druid", "character_level": nivel, "hp_current": 20, "hp_max": 20}
    return start([pc(**(base | fields))], seed=1)


def _transformar(handle, forma: str) -> None:
    _usar(handle, feature_id="wild-shape", activity_id=_FORMA, form_id=forma)


@pytest.mark.parametrize(
    ("nivel", "forma", "permitida"),
    [
        (2, "wolf", True),  # VD 1/4
        (2, "giant-crab", False),  # nada: no antes del nivel 4
        (2, "crocodile", False),  # VD 1/2
        (4, "crocodile", True),
        (4, "giant-eagle", False),  # vuela: no antes del nivel 8
        (8, "brown-bear", True),
    ],
)
def test_bestias_permitidas_por_nivel(nivel: int, forma: str, permitida: bool) -> None:
    handle, live = _druida(nivel)
    _transformar(handle, forma)
    fallos = [e.reason for e in events(live, CastFailed)]
    assert fallos == ([] if permitida else ["invalid_form"])


def test_la_bestia_da_sus_pg_y_el_sobrante_pasa_al_druida() -> None:
    from dnd5e_engine.events import DamageApplied, TempHpApplied
    from dnd5e_engine.orchestrator import _emit

    handle, live = _druida(2)
    _transformar(handle, "wolf")
    assert [e.amount for e in events(live, TempHpApplied)] == [11]  # PG del lobo
    assert not combatant(live).action_available  # en 2014 cuesta la acción
    _emit(
        live,
        DamageApplied(target_id="char:hero", amount=15, damage_type="slashing", is_overkill=False),
    )
    assert live.transforms.get("char:hero") is None  # volvió a su forma
    assert live.tracked_hp["char:hero"] == 20 - 4
    assert live.tracked_temp_hp.get("char:hero", 0) == 0


def test_dos_usos_por_descanso_corto() -> None:
    assert resolve_scale_value("druid", "wild-shape-uses", level=2, loader=L14) == 2


@pytest.mark.parametrize(
    ("nivel", "forma", "permitida"),
    [(2, "brown-bear", True), (6, "brown-bear", True), (2, "giant-eagle", False)],
)
def test_circulo_de_la_luna(nivel: int, forma: str, permitida: bool) -> None:
    if L14.get_subclass("circle-of-the-moon") is None:
        pytest.skip("Círculo de la Luna todavía no cargado")
    handle, live = _druida(nivel, subclass_slug="circle-of-the-moon")
    _transformar(handle, forma)
    assert [e.reason for e in events(live, CastFailed)] == ([] if permitida else ["invalid_form"])
    if permitida:
        assert combatant(live).action_available  # acción adicional


# ── Subclases ───────────────────────────────────────────────────────────────

SUBCLASES = sorted(
    (clase, sub) for clase in CLASES for sub in L14.get_class(clase).subclass_identifiers
)


def test_hay_111_subclases_2014() -> None:
    # 107 + Dracoguardián y Camino del Dragón Ascendente (Fizban) + Dominio de
    # la Muerte y Rompejuramentos (Guía del Dungeon Master).
    assert len(SUBCLASES) == 111


@pytest.mark.parametrize(("clase", "sub"), SUBCLASES)
def test_cada_subclase_se_arma_en_nivel_20_con_sus_rasgos(clase: str, sub: str) -> None:
    from dnd5e_engine.orchestrator import _granted_feature_slugs

    sheet = derive_sheet(
        make_build_spec(
            species_slug="human", class_slug=clase, level=20, subclass_slug=sub, ability_scores=BASE
        ),
        loader=L14,
    )
    assert sheet.hp_max > 0
    _, live = start([pc(class_slug=clase, character_level=20, subclass_slug=sub)], seed=1)
    granted = _granted_feature_slugs(combatant(live))
    assert {g.slug for g in L14.get_subclass(sub).granted_features} <= granted


def test_el_artifice_es_medio_lanzador_redondeando_hacia_arriba() -> None:
    from dnd5e_engine.spellcasting import derive_spell_slots

    assert derive_spell_slots("artificer", "artificer", 1) == {1: 2}
    assert derive_spell_slots("artificer", "artificer", 5) == {1: 4, 2: 2}


@pytest.mark.parametrize(("nivel", "espacios"), [(1, {}), (2, {1: 2}), (5, {1: 4, 2: 2})])
def test_paladin_2014_sin_espacios_en_nivel_1(nivel: int, espacios: dict[int, int]) -> None:
    from dnd5e_engine.spellcasting import derive_spell_slots

    assert derive_spell_slots("paladin", "half", nivel) == espacios


@pytest.mark.parametrize(
    ("nivel", "subclase", "permitida"),
    [(10, "circle-of-the-moon", True), (9, "circle-of-the-moon", False), (10, None, False)],
)
def test_forma_salvaje_elemental_de_la_luna(
    nivel: int, subclase: str | None, permitida: bool
) -> None:
    from dnd5e_engine.orchestrator import _feature_use_spent

    handle, live = _druida(nivel, subclass_slug=subclase)
    _transformar(handle, "fire-elemental")
    fallos = [e.reason for e in events(live, CastFailed)]
    if permitida:
        assert fallos == []
        assert live.transforms["char:hero"].form_slug == "fire-elemental"
        assert _feature_use_spent(live, "char:hero", "wild-shape") == 2
    else:
        assert fallos == ["invalid_form"]


def test_golpe_divino_con_un_solo_ataque() -> None:
    """Paladín 3 (sin Ataque adicional): el turno sigue abierto tras impactar
    para poder gastar el Golpe divino; sin espacios, el turno termina."""
    for seed in range(1, 30):
        handle, live = start(
            [
                pc(
                    class_slug="paladin",
                    character_level=3,
                    strength=16,
                    attack_bonus=20,
                    spell_slots={1: 3},
                )
            ],
            seed=seed,
        )
        _espadazo(handle)
        if combatant(live).smite_hits_this_turn:
            break
    assert live.initiative[live.current_turn_index].entity_id == "char:hero"
    _smite(handle, 1)
    assert events(live, CastFailed) == []
    assert len(_radiante(live)) == 1
    act(handle, "char:hero", intent_type="pass")
    sin_espacios, live2 = start(
        [pc(class_slug="paladin", character_level=3, strength=16, attack_bonus=20, spell_slots={})],
        seed=seed,
    )
    _espadazo(sin_espacios)
    assert live2.initiative[live2.current_turn_index].entity_id != "char:hero"
