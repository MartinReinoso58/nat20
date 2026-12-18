"""Efectos de dotes 2014: el +1 de las medias dotes, Resiliente, Observador,
Maestro en armaduras medias, Tirador de primera, Experto en ballestas,
Francotirador de conjuros y Centinela."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from typing import Any

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.build_spec import derive_sheet, make_build_spec
from dnd5e_engine.events import AttackRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from dnd5e_engine.orchestrator import _get_live, start_combat
from dnd5e_engine.spatial import cell_id
from dnd5e_engine.specs import GridScene
from tests.c20_support import act, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")
L24 = BundledAssetLoader()
BASE = {"str": 15, "dex": 16, "con": 14, "int": 10, "wis": 13, "cha": 8}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _sheet(*choices: str, loader: BundledAssetLoader = L14, **kw: Any):
    args = {
        "species_slug": "human",
        "class_slug": "fighter",
        "level": 4,
        "ability_scores": BASE,
        "selected_choices": choices,
    }
    return derive_sheet(make_build_spec(**(args | kw)), loader=loader)


# ── Medias dotes ────────────────────────────────────────────────────────────


def test_media_dote_con_una_sola_opcion_suma_sola() -> None:
    sin = _sheet()
    con = _sheet("feat:fighter:4:durable")
    assert con.ability_scores.constitution - sin.ability_scores.constitution == 1


def test_media_dote_con_opciones_usa_la_eleccion() -> None:
    sheet = _sheet("feat:fighter:4:athlete", "feat-ability:athlete:dex")
    assert sheet.ability_scores.dexterity == _sheet().ability_scores.dexterity + 1
    assert sheet.ability_scores.strength == _sheet().ability_scores.strength


def test_media_dote_con_opciones_sin_eleccion_da_error() -> None:
    with pytest.raises(ValueError, match="feat-ability:athlete"):
        _sheet("feat:fighter:4:athlete")


def test_media_dote_rechaza_una_caracteristica_que_no_ofrece() -> None:
    with pytest.raises(ValueError):
        _sheet("feat:fighter:4:athlete", "feat-ability:athlete:cha")


def test_eleccion_de_una_dote_que_no_se_toma_da_error() -> None:
    with pytest.raises(ValueError, match="does not take"):
        _sheet("feat-ability:athlete:str")


def test_media_dote_no_pasa_de_20() -> None:
    sheet = _sheet("feat:fighter:4:durable", ability_scores=BASE | {"con": 20})
    assert sheet.ability_scores.constitution == 20


def test_token_feat_ability_mal_formado() -> None:
    with pytest.raises(ValueError):
        _sheet("feat:fighter:4:athlete", "feat-ability:athlete:fuerza")


# ── Resiliente, Observador, Maestro en armaduras medias ─────────────────────


def test_resiliente_da_salvacion_y_mas_uno() -> None:
    sheet = _sheet("feat:fighter:4:resilient", "feat-ability:resilient:wis")
    assert "wis" in sheet.save_proficiencies
    assert sheet.ability_scores.wisdom == _sheet().ability_scores.wisdom + 1


def test_observador_suma_5_a_la_percepcion_pasiva() -> None:
    sin = _sheet()
    con = _sheet("feat:fighter:4:observant", "feat-ability:observant:wis")
    # +5 de la dote; SAB 14 → 15 no cambia el modificador.
    assert con.passive_perception - sin.passive_perception == 5


def test_maestro_en_armaduras_medias_permite_des_3() -> None:
    armadura = {"equipment": ("half-plate-armor",)}
    alta = BASE | {"dex": 17}
    sin = _sheet(ability_scores=alta, **armadura)
    con = _sheet("feat:fighter:4:medium-armor-master", ability_scores=alta, **armadura)
    assert con.ac - sin.ac == 1
    baja = _sheet("feat:fighter:4:medium-armor-master", **armadura)  # DES 17 (humano): mod +3
    assert baja.ac == sin.ac + 1
    poca = BASE | {"dex": 14}  # DES 15: mod +2
    assert (
        _sheet("feat:fighter:4:medium-armor-master", ability_scores=poca, **armadura).ac
        == _sheet(ability_scores=poca, **armadura).ac
    )


# ── Combate: Tirador de primera, Experto en ballestas, Francotirador ────────


def _a_distancia(
    seed: int, *, feats: tuple[str, ...], dx: int, cover: str | None = None, ac: int = 1
) -> AttackRolled:
    """El héroe (0,0) dispara un arco corto a un enemigo a ``dx`` casillas."""
    cover_cells = {cell_id(dx - 1, 0): cover} if cover else {}
    result = asyncio.run(
        start_combat(
            session_id=f"dotes-2014-{seed}",
            party=[pc(feats=feats, dexterity=16, equipment=("shortbow",))],
            encounter=[foe(zone_id=cell_id(dx, 0), ac=ac)],
            grid_scene=GridScene(width=30, height=3, cover_cells=cover_cells),
            rng_seed=seed,
        )
    )
    live = _get_live(result.handle)
    act(result.handle, "char:hero", intent_type="attack", weapon_id="shortbow", target_id="mon:foe")
    [tiro] = [e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]
    return tiro


def test_tirador_de_primera_ignora_la_desventaja_por_distancia_larga() -> None:
    # Arco corto 80/320: a 100 pies es alcance largo.
    sin = _a_distancia(1, feats=(), dx=20)
    con = _a_distancia(1, feats=("sharpshooter",), dx=20)
    assert "range:long" in sin.disadvantage_sources
    assert "range:long" not in con.disadvantage_sources


@pytest.mark.parametrize("seed", range(1, 13))
def test_tirador_de_primera_ignora_la_cobertura(seed: int) -> None:
    con = _a_distancia(seed, feats=("sharpshooter",), dx=4, cover="three_quarters", ac=12)
    sin = _a_distancia(seed, feats=(), dx=4, cover="three_quarters", ac=12)
    if con.natural not in (1, 20):
        assert con.is_hit == (con.roll_total >= 12)
        assert sin.is_hit == (sin.roll_total >= 17)


def test_experto_en_ballestas_dispara_cuerpo_a_cuerpo_sin_desventaja() -> None:
    sin = _a_distancia(2, feats=(), dx=1)
    con = _a_distancia(2, feats=("crossbow-expert",), dx=1)
    assert "ranged_in_melee" in sin.disadvantage_sources
    assert "ranged_in_melee" not in con.disadvantage_sources


def test_en_2024_tirador_de_primera_no_cambia_la_distancia_larga() -> None:
    set_lib_loader_for_tests(L24)
    tiro = _a_distancia(1, feats=("sharpshooter",), dx=20)
    assert "range:long" in tiro.disadvantage_sources


# ── Centinela ───────────────────────────────────────────────────────────────


_GUERRERO = {"class_slug": "fighter", "character_level": 5, "strength": 16}


def _huye(feats: tuple[str, ...]) -> tuple[AttackRolled, str | None]:
    hero = pc(feats=feats, equipment=("greatsword",), **_GUERRERO)
    handle, live = start([hero], seed=1)
    act(handle, "char:hero", intent_type="pass")
    act(handle, "mon:foe", intent_type="move", target_zone_id=cell_id(4, 0))
    [reaccion] = [e for e in events(live, AttackRolled) if e.is_opportunity_attack]
    return reaccion, live.actor_zone.get("mon:foe")


def test_centinela_deja_en_0_la_velocidad_del_que_huye() -> None:
    reaccion, casilla = _huye(("sentinel",))
    assert reaccion.is_hit
    assert casilla == cell_id(1, 0)  # no llega a salir de su casilla


def test_sin_centinela_el_enemigo_conserva_movimiento() -> None:
    reaccion, casilla = _huye(())
    assert reaccion.is_hit
    assert casilla == cell_id(4, 0)


def test_centinela_ataca_aunque_se_destrabe() -> None:
    hero = pc(feats=("sentinel",), equipment=("greatsword",), **_GUERRERO)
    handle, live = start([hero], seed=1)
    act(handle, "char:hero", intent_type="pass")
    act(handle, "mon:foe", intent_type="disengage")
    act(handle, "mon:foe", intent_type="move", target_zone_id=cell_id(4, 0))
    assert [e for e in events(live, AttackRolled) if e.is_opportunity_attack]


def _se_acerca(feats: tuple[str, ...], arma: str) -> tuple[list[AttackRolled], str | None]:
    hero = pc(feats=feats, equipment=(arma,), **_GUERRERO)
    handle, live = start([hero], seed=1, encounter=[foe(zone_id=cell_id(5, 0))])
    act(handle, "char:hero", intent_type="pass")
    act(handle, "mon:foe", intent_type="move", target_zone_id=cell_id(1, 0))
    return [e for e in events(live, AttackRolled) if e.is_opportunity_attack], live.actor_zone.get(
        "mon:foe"
    )


def test_armas_de_asta_ataca_al_entrar_en_el_alcance() -> None:
    ataques, casilla = _se_acerca(("polearm-master",), "glaive")
    assert len(ataques) == 1
    assert casilla == cell_id(1, 0)
    sin, _ = _se_acerca((), "glaive")
    assert sin == []
    espada, _ = _se_acerca(("polearm-master",), "greatsword")
    assert espada == []


def test_asta_y_centinela_lo_frenan_en_el_borde_del_alcance() -> None:
    ataques, casilla = _se_acerca(("polearm-master", "sentinel"), "glaive")
    assert len(ataques) == 1
    if ataques[0].is_hit:
        assert casilla == cell_id(3, 0)  # a 15 pies: no llega a entrar a 10
