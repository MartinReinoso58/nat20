"""Las criaturas del Manual de Monstruos cargadas a mano para el modo 2014."""

from __future__ import annotations

import json
import re

import pytest

from dnd5e_srd_data.loader import BundledAssetLoader
from tools.contenido_2014.monstruos_mm import AQUI, _competencia, documento, fichas

L14 = BundledAssetLoader(edition="2014")
FICHAS = {f["slug"]: f for f in fichas()}
NUMEROS = {
    n["slug"]: n
    for n in json.loads((AQUI / "monstruos_mm_numeros.json").read_text(encoding="utf-8"))
}


def test_estan_las_111() -> None:
    assert len(FICHAS) == len(NUMEROS) == 111
    assert set(FICHAS) == set(NUMEROS) <= set(L14.list_slugs("monsters"))
    for slug in FICHAS:
        m = L14.get_monster(slug)
        assert m is not None and m.provenance.source == "homebrew"


@pytest.mark.parametrize("slug", sorted(FICHAS))
def test_ficha(slug: str) -> None:
    m = L14.get_monster(slug)
    assert m is not None
    assert m.provenance.license_tag == "uso-personal"
    assert m.description
    # Los puntos de golpe salen de sus dados y su Constitución.
    dados = re.fullmatch(r"(\d+)d(\d+)(?: ([+-]) (\d+))?", m.hp_dice)
    assert dados
    n, caras = int(dados[1]), int(dados[2])
    suma = int(dados[4] or 0) * (-1 if dados[3] == "-" else 1)
    assert suma == n * ((m.ability_scores.con - 10) // 2)
    if slug != "demilich":  # el libro le da el máximo
        assert m.hp == max(1, n * (caras + 1) // 2 + suma)
    assert m.proficiency_bonus == _competencia(m.cr)
    # Lo escrito en el archivo es lo que genera la herramienta.
    doc, _, _ = documento(FICHAS[slug], NUMEROS[slug])
    assert [a["description"] for a in doc["actions"]] == [a.description for a in m.actions]
    # Casi todas pueden pelear solas; el pixie no tiene ataques en el libro.
    ofensivas = [x for a in m.actions for x in a.activities if x.kind in ("attack", "save")]
    assert bool(ofensivas) == (slug != "pixie")
