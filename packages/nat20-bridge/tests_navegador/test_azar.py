"""Clics al azar por toda la interfaz. Tarda, así que solo corre si se pide:

NAT20_AZAR=45 (segundos por semilla). Falla con cualquier error de JavaScript,
error interno del motor o texto roto (undefined, NaN, [object Object]).
"""

from __future__ import annotations

import os
import random
import re
import time

import pytest
from ayudas import abrir
from playwright.sync_api import Error as PlaywrightError

SEGUNDOS = int(os.environ.get("NAT20_AZAR", "0"))
TOCABLE = (
    "#vista button:visible:not([disabled]), #vista select:visible, "
    "#vista input[type=number]:visible, .nav a, .tarjeta a"
)


@pytest.mark.skipif(not SEGUNDOS, reason="se pide con NAT20_AZAR=segundos")
@pytest.mark.parametrize("semilla", range(4))
def test_clics_al_azar(pagina, crear, semilla):
    azar = random.Random(semilla)
    pid = crear(edicion=("2014", "2024")[semilla % 2])
    pagina.on("dialog", lambda d: d.dismiss())
    abrir(pagina, f"#crear/{pid}")
    fin = time.time() + SEGUNDOS
    rotos: set[str] = set()
    while time.time() < fin:
        cosas = pagina.locator(TOCABLE)
        try:
            cosa = cosas.nth(azar.randrange(cosas.count()))
            etiqueta = cosa.evaluate("e => e.tagName", timeout=500)
            if etiqueta == "SELECT":
                opciones = cosa.locator("option:not([disabled])")
                valor = opciones.nth(azar.randrange(opciones.count())).get_attribute(
                    "value", timeout=500
                )
                cosa.select_option(valor, timeout=500)
            elif etiqueta == "INPUT":
                cosa.fill(azar.choice(["", "0", "7", "20", "99", "-3", "2.5"]), timeout=500)
                cosa.blur(timeout=500)
            else:
                cosa.click(timeout=500)
            if azar.random() < 0.04:
                pagina.evaluate(
                    "h => { location.hash = h }", f"#{azar.choice(['pj', 'crear', 'subir'])}/{pid}"
                )
            texto = pagina.locator("#vista").inner_text(timeout=500)
        except (PlaywrightError, ValueError):
            continue  # la pantalla cambió debajo del clic
        rotos.update(re.findall(r".{0,40}(?:undefined|\bNaN\b|\[object).{0,30}", texto))
        pagina.wait_for_timeout(40)
    assert not rotos, "\n".join(sorted(rotos))
