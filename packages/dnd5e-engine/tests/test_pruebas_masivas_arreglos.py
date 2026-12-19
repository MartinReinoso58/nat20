"""Errores que encontró la tanda masiva de pruebas (tools/pruebas_masivas.py)."""

import asyncio
import random
from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader
from dnd5e_srd_data.schema.common import DamagePartBlock

from dnd5e_engine import (
    EncounterMemberSpec,
    GridScene,
    PartyMemberSpec,
    advance_monster_turn,
    drain_pending_events,
    end_combat,
    get_live,
    start_combat,
)
from dnd5e_engine.activities.dice import _roll_limited_explosions, roll_damage_part
from dnd5e_engine.lib_loader import set_lib_loader_for_tests


@pytest.fixture(autouse=True)
def _bundled_loader() -> Iterator[None]:
    set_lib_loader_for_tests(BundledAssetLoader())
    yield
    set_lib_loader_for_tests(None)


def test_parte_de_dano_vacia_no_rompe() -> None:
    vacia = DamagePartBlock.model_validate(
        {
            "bonus": "",
            "custom": {"enabled": False, "formula": ""},
            "denomination": 0,
            "number": None,
            "scaling": {"formula": "", "mode": "", "number": 1},
            "types": ["piercing"],
        }
    )
    assert roll_damage_part(vacia, random.Random(1)) == 0


def test_dados_que_explotan_con_limite() -> None:
    for seed in range(300):
        total = int(_roll_limited_explosions("2d8x3=8", random.Random(seed), crit=False))
        assert 2 <= total <= 8 * 5  # 2 dados base + como mucho 3 extra
    # Con un solo extra permitido, nunca pasa de 3 dados.
    assert all(
        int(_roll_limited_explosions("2d8x1=8", random.Random(s), crit=False)) <= 24
        for s in range(300)
    )
    # En un crítico se duplican los dados base.
    assert all(
        int(_roll_limited_explosions("1d8x0=8", random.Random(s), crit=True)) >= 2
        for s in range(50)
    )


def test_estallido_hechicero_tira_dano() -> None:
    spell = BundledAssetLoader().get_spell("sorcerous-burst")
    part = spell.activities[0].damage.parts[0]
    block = part.model_copy(
        update={"custom": part.custom.model_copy(update={"formula": "1d8x3=8"})}
    )
    assert 1 <= roll_damage_part(block, random.Random(4)) <= 32


def _pelea(monster: str, rondas: int = 3) -> list[object]:
    async def go() -> list[object]:
        m = BundledAssetLoader().get_monster(monster)
        res = await start_combat(
            session_id="t",
            party=[
                PartyMemberSpec(
                    entity_id="char:a",
                    name="A",
                    initiative=1,
                    hp_current=200,
                    hp_max=200,
                    ac=5,
                    zone_id="0,0",
                )
            ],
            encounter=[
                EncounterMemberSpec(
                    entity_id="mon:m",
                    entity_type="Monster",
                    name=m.name,
                    monster_template_slug=monster,
                    initiative=20,
                    hp_current=m.hp,
                    hp_max=m.hp,
                    zone_id="1,0",
                )
            ],
            grid_scene=GridScene(width=8, height=8),
            rng_seed=3,
        )
        from dnd5e_engine import PlayerIntent, submit_player_intent

        eventos: list[object] = []
        for _ in range(rondas):
            await advance_monster_turn(res.handle)
            eventos += drain_pending_events(res.handle)
            if get_live(res.handle).ended:
                break
            await submit_player_intent(res.handle, "char:a", PlayerIntent(intent_type="pass"))
        await end_combat(res.handle)
        return eventos

    return asyncio.run(go())


@pytest.mark.parametrize("monster", ["air-elemental", "night-hag", "pit-fiend", "homunculus"])
def test_monstruos_2024_que_trababan_el_combate(monster: str) -> None:
    eventos = _pelea(monster)
    for ev in eventos:
        if getattr(ev, "type", "") == "damage_applied":
            assert ev.amount >= 0  # type: ignore[attr-defined]
