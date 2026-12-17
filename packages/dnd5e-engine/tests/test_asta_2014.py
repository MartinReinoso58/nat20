"""PHB 2014 Maestro de armas de asta: golpe adicional con el otro extremo."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.events import AttackFailed, AttackRolled, DamageApplied
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, combatant, events, foe, pc, start

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _turno(feats: tuple[str, ...], arma: str = "glaive"):
    handle, live = start(
        [pc(feats=feats, strength=16, equipment=(arma,))], seed=3, encounter=[foe()]
    )
    act(handle, "char:hero", intent_type="attack", weapon_id=arma, target_id="mon:foe")
    act(
        handle,
        "char:hero",
        intent_type="attack",
        weapon_id=arma,
        target_id="mon:foe",
        use_bonus_action=True,
    )
    return live


def test_golpe_con_el_extremo_como_accion_adicional() -> None:
    live = _turno(("polearm-master",))
    tiros = [e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]
    assert len(tiros) == 2
    golpes = [e for e in events(live, DamageApplied) if e.target_id == "mon:foe"]
    assert golpes[-1].damage_type == "bludgeoning"
    assert golpes[-1].amount <= 4 * 2 + 3
    assert combatant(live).bonus_action_available is False


def test_sin_la_dote_el_turno_termina_tras_el_ataque() -> None:
    from dnd5e_engine.orchestrator import IntentRejectedError

    with pytest.raises(IntentRejectedError):
        _turno(())


def test_no_con_una_espada() -> None:
    live = _turno(("polearm-master",), arma="longsword")
    tiros = [e for e in events(live, AttackRolled) if e.attacker_id == "char:hero"]
    assert len(tiros) == 1 or events(live, AttackFailed)
