"""Objetos mágicos 2014 de los libros (Guía del DM fuera del SRD, Xanathar,
Tasha y Eberron): están en la lista y sus números se aplican solos."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from dnd5e_srd_data.loader import BundledAssetLoader
from dnd5e_srd_data.schema.item import Armor, Weapon

from dnd5e_engine.events import AttackRolled, SaveRolled
from dnd5e_engine.lib_loader import set_lib_loader_for_tests
from tests.c20_support import act, events, hold_person, pc, start, wizard

L14 = BundledAssetLoader(edition="2014")


@pytest.fixture(autouse=True)
def _e2014() -> Iterator[None]:
    set_lib_loader_for_tests(L14)
    yield
    set_lib_loader_for_tests(None)


def _libro(slug: str) -> str:
    item = L14.get_item(slug)
    assert item is not None
    return item.provenance.source_url or ""


@pytest.mark.parametrize(
    ("slug", "libro"),
    [
        ("rod-of-the-pact-keeper-1", "Guía del Dungeon Master"),
        ("sentinel-shield", "Guía del Dungeon Master"),
        ("instrument-of-the-bards-doss-lute", "Guía del Dungeon Master"),
        ("moon-touched-sword-longsword", "Xanathar"),
        ("wand-of-smiles", "Xanathar"),
        ("amulet-of-the-devout-3", "Tasha"),
        ("barrier-tattoo", "Tasha"),
        ("docent", "Eberron"),
        ("armblade-longsword", "Eberron"),
    ],
)
def test_objetos_de_los_libros(slug: str, libro: str) -> None:
    assert libro in _libro(slug)
    assert L14.get_item(slug).provenance.license_tag == "uso-personal"  # type: ignore[union-attr]


def test_no_estan_en_2024() -> None:
    assert BundledAssetLoader(edition="2024").get_item("rod-of-the-pact-keeper-1") is None


def test_armas_y_armaduras_de_los_libros() -> None:
    hoz = L14.get_item("moon-sickle-2")
    assert isinstance(hoz, Weapon)
    assert (hoz.magical_bonus, hoz.requires_attunement) == (2, True)
    malla = L14.get_item("efreeti-chain-chain-mail")
    assert isinstance(malla, Armor)
    assert (malla.base_ac, malla.magical_bonus) == (16, 3)
    assert isinstance(L14.get_item("sentinel-shield"), Armor)


def test_vara_del_pacto_sube_la_cd() -> None:
    cds = []
    for equipo in [(), ("rod-of-the-pact-keeper-2",)]:
        handle, live = start(
            [pc(), wizard(initiative=25, equipment=equipo, attuned_items=equipo)], seed=1
        )
        hold_person(handle, "char:hero")
        cds.append(events(live, SaveRolled)[0].dc)
    assert cds[1] - cds[0] == 2


def test_hoz_lunar_suma_al_ataque() -> None:
    def ataque(arma: str) -> int:
        handle, live = start([pc(strength=10, equipment=(arma,), attuned_items=(arma,))], seed=10)
        act(handle, "char:hero", intent_type="attack", weapon_id=arma, target_id="mon:foe")
        return events(live, AttackRolled)[0].roll_total

    assert ataque("moon-sickle-3") - ataque("sickle") == 3
    # Sin sintonía, un arma que la pide no da su bonificador.
    handle, live = start([pc(strength=10)], seed=10)
    act(handle, "char:hero", intent_type="attack", weapon_id="moon-sickle-3", target_id="mon:foe")
    assert events(live, AttackRolled)[0].roll_total == ataque("sickle")


def test_vara_del_pacto_sube_el_ataque_de_conjuro_y_no_el_de_arma() -> None:
    def tiradas(equipo: tuple[str, ...]) -> tuple[int, int]:
        handle, live = start(
            [
                wizard(
                    "char:wiz",
                    initiative=25,
                    spells_known=["fire-bolt"],
                    equipment=equipo,
                    attuned_items=equipo,
                )
            ],
            seed=4,
        )
        act(handle, "char:wiz", intent_type="cast_spell", spell_id="fire-bolt", target_id="mon:foe")
        conjuro = events(live, AttackRolled)[0].roll_total
        handle, live = start(
            [pc("char:wiz", strength=10, equipment=equipo, attuned_items=equipo)], seed=4
        )
        act(handle, "char:wiz", intent_type="attack", weapon_id="dagger", target_id="mon:foe")
        return conjuro, events(live, AttackRolled)[0].roll_total

    sin, con = tiradas(()), tiradas(("rod-of-the-pact-keeper-2",))
    assert con[0] - sin[0] == 2
    assert con[1] == sin[1]
