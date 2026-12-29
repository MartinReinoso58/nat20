"""Las listas de conjuros con contenido propio sumado."""

from collections.abc import Iterator

import pytest

from dnd5e_srd_data import listas_conjuros as lc


@pytest.fixture(autouse=True)
def _limpio() -> Iterator[None]:
    yield
    lc.configurar_listas_propias("2014")


def test_lo_propio_se_suma_y_no_saca_nada() -> None:
    mago = lc.listas_conjuros_oficiales("2014")["wizard"]
    lc.configurar_listas_propias(
        "2014",
        listas={"wizard": ["hb-x"], "hb-clase": ["hb-x"]},
        cantidades={"hb-clase": {"trucos": [2] * 20}, "wizard": {"trucos": [99] * 20}},
    )
    assert lc.listas_conjuros("2014")["wizard"] == mago | {"hb-x"}
    assert lc.clases_del_conjuro("2014", "hb-x") == ("hb-clase", "wizard")
    assert lc.cantidades_conjuros("2014")["hb-clase"]["trucos"][0] == 2
    # Una clase del corpus conserva la suya, y la otra edición no se entera.
    assert lc.cantidades_conjuros("2014")["wizard"]["trucos"][0] == 3
    assert "hb-x" not in lc.listas_conjuros("2024")["wizard"]


def test_apagado_vuelve_a_lo_oficial() -> None:
    lc.configurar_listas_propias("2014", listas={"wizard": ["hb-x"]})
    lc.configurar_listas_propias("2014")
    assert lc.listas_conjuros("2014") == lc.listas_conjuros_oficiales("2014")
