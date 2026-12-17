"""Invocaciones del Caldero de Tasha en modo 2014: cada conjuro ``summon-*``
sienta su espíritu con CA base + nivel, PG según el nivel del espacio, el bono
de ataque de conjuros del lanzador, daño + nivel y tantos ataques como la
mitad del nivel."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader
from dnd5e_srd_data.schema.common import SummonActivity

from dnd5e_engine.activities.conjuration import SUMMONS
from dnd5e_engine.events import CombatantJoined, DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c21_support import act, combatant, foe, joined, start, summoner

L14 = BundledAssetLoader(edition="2014")
TASHA = {
    # conjuro: (nivel mínimo, CA base, PG al mínimo, PG por nivel extra)
    "summon-beast": (2, 11, 30, 5),
    "summon-fey": (3, 12, 30, 10),
    "summon-shadowspawn": (3, 11, 35, 15),
    "summon-undead": (3, 11, 30, 10),
    "summon-aberration": (4, 11, 40, 10),
    "summon-construct": (4, 13, 40, 15),
    "summon-elemental": (4, 11, 50, 10),
    "summon-celestial": (5, 11, 40, 10),
    "summon-fiend": (6, 12, 50, 15),
}


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


@pytest.mark.parametrize("spell_id", sorted(TASHA))
def test_cada_invocacion_tiene_su_espiritu_en_2014(spell_id: str) -> None:
    spell = L14.get_spell(spell_id)
    assert spell is not None
    [activity] = spell.activities
    assert isinstance(activity, SummonActivity)
    monster = L14.get_monster(SUMMONS[spell_id].stat_block_slug)
    assert monster is not None
    assert monster.provenance.source == "homebrew"
    assert BundledAssetLoader().get_monster(SUMMONS[spell_id].stat_block_slug) is None


@pytest.mark.parametrize("spell_id", sorted(TASHA))
def test_el_espiritu_escala_con_el_nivel(spell_id: str) -> None:
    minimo, ca, pg, por_nivel = TASHA[spell_id]
    nivel = minimo + 1
    handle, live = start(
        [summoner(spells_known=[spell_id], spell_slots={nivel: 1})],
        seed=1,
        encounter=[foe(zone_id="5,5")],
    )
    act(handle, "char:summoner", intent_type="cast_spell", spell_id=spell_id, slot_level=nivel)
    [event] = joined(live, "char:summoner")
    assert isinstance(event, CombatantJoined)
    assert (event.ac, event.hp_max) == (ca + nivel, pg + por_nivel)
    summon = live.summons[event.entity_id]
    assert summon.magnitudes.attack_bonus == 8  # mago 9 con INT 18
    assert summon.magnitudes.attack_damage_bonus == nivel
    assert summon.attacks_per_action == nivel // 2


def test_la_bestia_ataca_con_el_nivel_sumado() -> None:
    """Espíritu bestial a nivel 2: un golpe de 1d8 + 4 (FUE 18) + 2."""
    handle, live = start(
        [summoner(spells_known=["summon-beast"], spell_slots={2: 1})],
        seed=3,
        encounter=[foe(zone_id="2,0", ac=1)],
    )
    act(handle, "char:summoner", intent_type="cast_spell", spell_id="summon-beast", slot_level=2)
    [event] = joined(live, "char:summoner")
    spirit = combatant(live, event.entity_id)
    act(
        handle,
        spirit.entity_id,
        intent_type="attack",
        stat_block_action_id="maul",
        target_id="mon:foe",
    )
    [golpe] = [e for e in live.event_log if isinstance(e, DamageApplied)]
    assert (golpe.target_id, golpe.damage_type) == ("mon:foe", "piercing")
    assert 7 <= golpe.amount <= 22  # 1d8 (2d8 en crítico) + 4 + 2
