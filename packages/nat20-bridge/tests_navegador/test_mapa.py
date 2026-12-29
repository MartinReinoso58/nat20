"""El combate con mapa de la partida online, como máster y como jugador."""

from __future__ import annotations

import base64
import re
import secrets

import pytest
from playwright.sync_api import expect
from test_online import partida  # noqa: F401 (es una fixture)

ZOOM = 36
DATOS = {
    "nombre": "Ana",
    "edicion": "2014",
    "resumen": "Mago 5",
    "datos": {
        "build": {
            "species_slug": "human",
            "classes": {"wizard": 5},
            "ability_scores": {"str": 8, "dex": 14, "con": 13, "int": 15, "wis": 10, "cha": 12},
            "equipment": ["dagger"],
        },
        "conjuros": ["fireball", "fire-bolt", "magic-missile", "cure-wounds"],
    },
}
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class Mesa:
    def __init__(self, dm, ana, uid):
        self.dm, self.ana, self.uid = dm, ana, uid

    def pedir(self, metodo, ruta, cuerpo=None, quien=None):
        r = (quien or self.dm).evaluate(
            """async ([m, r, c]) => { const x = await fetch(r, { method: m,
            headers: c ? { "Content-Type": "application/json" } : {}, body: c ? JSON.stringify(c) : undefined });
            return { codigo: x.status, datos: await x.json() }; }""",
            [metodo, ruta, cuerpo],
        )
        return r

    def mapa(self, quien=None):
        return self.pedir("GET", "/sala/estado", quien=quien)["datos"]["mapa"]

    def poner(self, **datos):
        r = self.pedir("POST", "/sala/mapa/fichas", datos)
        assert r["codigo"] == 200, r
        return r["datos"]["id"]

    def turno_de(self, fid):
        for _ in range(12):
            if self.mapa()["combate"]["turno_de"] == fid:
                return
            self.pedir("POST", "/sala/mapa/combate/turno")
        pytest.fail("nunca le llegó el turno")


def tocar(pag, x, y):
    """Clic en el medio de una casilla."""
    pag.locator(".mapa-lienzo").click(position={"x": (x + 0.5) * ZOOM, "y": (y + 0.5) * ZOOM})


def esperar_fichas(pag, n):
    pag.wait_for_timeout(50)
    for _ in range(60):
        if pag.evaluate("MP.e ? MP.e.fichas.length : -1") == n:
            return
        pag.wait_for_timeout(50)
    pytest.fail(f"no llegaron {n} fichas")


@pytest.fixture
def mesa(pagina, navegador, motor, partida):  # noqa: F811
    host = motor.post("/v1/sala/entrar").json()["url"]
    pagina.goto(host)
    expect(pagina.locator("#gente")).to_contain_text("Martin")
    ctx = navegador.new_context(viewport={"width": 1280, "height": 900})
    ana = ctx.new_page()
    ana.set_default_timeout(8000)
    ana.on("pageerror", lambda e: pagina.errores.append(f"JavaScript de Ana: {e.stack or e}"))
    ana.goto(f"{host.split('#')[0]}#invitacion={partida}")
    usuario = f"Ana {secrets.token_hex(4)}"  # los usuarios quedan de una prueba a otra
    ana.locator("#nombre").fill(usuario)
    ana.locator("#clave").fill("una-clave-larga")
    ana.locator("form button.boton").click()
    expect(ana.locator("#gente")).to_contain_text(usuario)
    m = Mesa(pagina, ana, ana.evaluate("V.estado.yo"))
    pid = m.pedir("POST", "/v1/personajes", DATOS, ana)["datos"]["id"]
    assert m.pedir("PUT", "/sala/mesa", {"pid": pid}, ana)["codigo"] == 200
    yield m
    ctx.close()
    motor.post("/v1/sala/cerrar")
    expect(pagina.locator("h1").last).to_have_text("La partida está cerrada", timeout=20000)
    pagina.errores[:] = [e for e in pagina.errores if not e.startswith("503 ")]


def test_combate_entero_en_la_pantalla(mesa):
    """Poner fichas, empezar, moverse, tirar un conjuro de área y terminar, con clics."""
    dm, ana = mesa.dm, mesa.ana
    ana.get_by_role("button", name="Poner a Ana en el mapa").click()
    tocar(ana, 2, 2)
    esperar_fichas(dm, 1)
    dm.get_by_label("Buscar monstruo").fill("ogro")
    dm.locator(".mapa-res button").first.click()
    tocar(dm, 8, 2)
    esperar_fichas(ana, 2)
    assert mesa.mapa(ana)["fichas"][1]["pg"] is None
    dm.get_by_role("button", name="Empezar combate").click()
    expect(ana.locator(".orden-turnos li")).to_have_count(2)
    mesa.turno_de(mesa.mapa()["fichas"][0]["id"])
    tocar(ana, 2, 2)
    expect(ana.locator(".botonera")).to_contain_text("Bola de fuego")
    tocar(ana, 3, 2)
    expect(ana.locator("#mapa-lado")).to_contain_text("Movió 5 pies")
    ana.locator(".boton-accion", has_text="Bola de fuego").click()
    tocar(ana, 9, 2)
    expect(ana.locator("#registro")).to_contain_text("Bola de fuego")
    expect(dm.locator("#registro")).to_contain_text("contra CD")
    ana.get_by_role("button", name="Terminar turno").click()
    expect(ana.get_by_role("button", name="Terminar turno")).to_have_count(0)
    dm.get_by_role("button", name="Terminar combate").click()
    expect(ana.locator(".orden-turnos")).to_have_count(0)


def test_paredes_puertas_e_imagen_en_la_pantalla(mesa):
    dm, ana = mesa.dm, mesa.ana
    mesa.poner(tipo="pj", de=mesa.uid, x=2, y=2)
    mesa.poner(tipo="monstruo", slug="goblin", x=8, y=2)
    esperar_fichas(ana, 2)
    dm.get_by_role("button", name="Paredes").click()
    dm.get_by_role("radio", name=re.compile("Puerta")).check()
    lienzo = dm.locator(".mapa-lienzo")
    for y in (0, 10):
        lienzo.click(position={"x": 5 * ZOOM, "y": max(y * ZOOM, 2)})
    esperar_fichas(ana, 1)
    dm.keyboard.press("Escape")
    ana.locator(".mapa-lienzo").click(position={"x": 5 * ZOOM, "y": 5 * ZOOM})
    expect(ana.locator("#aviso")).to_contain_text("al lado de la puerta")
    dm.locator("#mapa-lado input[type=file]").set_input_files(
        {"name": "m.png", "mimeType": "image/png", "buffer": PNG}
    )
    expect(dm.get_by_role("button", name="Cambiar imagen")).to_be_visible()
    ana.wait_for_timeout(300)
    assert ana.evaluate("!!MP.img")


def test_sin_ficha_no_ve_a_los_enemigos(mesa):
    """Antes de poner su ficha, o después de sacarla, no ve todo el mapa."""
    fid = mesa.poner(tipo="pj", de=mesa.uid, x=2, y=2)
    mesa.poner(tipo="monstruo", slug="goblin", x=8, y=2)
    mesa.pedir("POST", "/sala/mapa/paredes", {"tipo": "pared", "x1": 5, "y1": 0, "x2": 5, "y2": 20})
    assert len(mesa.mapa(mesa.ana)["fichas"]) == 1
    r = mesa.pedir("DELETE", f"/sala/mapa/fichas/{fid}", quien=mesa.ana)
    assert r["codigo"] == 403  # si pudiera sacarla, se quedaría mirando
    mesa.pedir("DELETE", f"/sala/mapa/fichas/{fid}")
    assert mesa.mapa(mesa.ana)["fichas"] == []


def test_el_registro_no_nombra_a_los_ocultos(mesa):
    mesa.poner(tipo="pj", de=mesa.uid, x=2, y=2)
    mesa.poner(tipo="otro", nombre="Emboscada", x=8, y=2, oculto=True)
    mesa.pedir("POST", "/sala/mapa/combate")
    mesa.pedir("POST", "/sala/mapa/combate/turno")
    registro = mesa.pedir("GET", "/sala/estado", quien=mesa.ana)["datos"]["registro"]
    assert "Emboscada" not in str(registro)


def test_un_area_no_delata_a_los_ocultos(mesa):
    mesa.poner(tipo="pj", de=mesa.uid, x=2, y=2)
    mesa.poner(tipo="otro", nombre="Emboscada", x=8, y=2, oculto=True)
    ficha = mesa.mapa(mesa.ana)["fichas"][0]["id"]
    bola = {"accion": "conjuro:fireball", "punto": {"x": 8.5, "y": 2.5}}
    r = mesa.pedir("POST", f"/sala/mapa/fichas/{ficha}/actuar", bola, mesa.ana)
    assert r["codigo"] == 200, r
    assert "Emboscada" not in str(r)


def test_quien_llega_en_pleno_combate_tiene_turno(mesa):
    mesa.poner(tipo="monstruo", slug="goblin", x=8, y=2)
    mesa.pedir("POST", "/sala/mapa/combate")
    fid = mesa.poner(tipo="pj", de=mesa.uid, x=2, y=2)
    assert fid in mesa.mapa()["combate"]["orden"]


def test_sacar_al_que_tiene_el_turno_no_gasta_el_del_siguiente(mesa):
    fid = mesa.poner(tipo="pj", de=mesa.uid, x=2, y=2)
    gob = mesa.poner(tipo="monstruo", slug="goblin", x=20, y=15)
    mesa.pedir("POST", "/sala/mapa/combate")
    mesa.turno_de(fid)
    r = mesa.pedir("PATCH", f"/sala/mapa/fichas/{fid}", {"x": 8, "y": 2}, mesa.ana)
    assert r["datos"]["pies"] == 30
    mesa.turno_de(gob)
    mesa.pedir("DELETE", f"/sala/mapa/fichas/{gob}")
    r = mesa.pedir("PATCH", f"/sala/mapa/fichas/{fid}", {"x": 7, "y": 2}, mesa.ana)
    assert r["codigo"] == 200, r


def test_muchas_zonas_no_traban_la_partida(mesa):
    mesa.pedir("PATCH", "/sala/mapa", {"cols": 60, "filas": 40})
    fid = mesa.poner(tipo="pj", de=mesa.uid, x=2, y=2)
    for i in range(60):
        mesa.pedir(
            "POST",
            "/sala/mapa/paredes",
            {"tipo": "pared", "x1": i, "y1": 20, "x2": i + 1, "y2": 20},
        )
    zona = {"forma": "circulo", "dx": 30, "dy": 10, "pies": 200, "por": fid}
    for _ in range(20):
        assert mesa.pedir("POST", "/sala/mapa/zonas", zona, mesa.ana)["codigo"] == 200
    ms = mesa.ana.evaluate(
        "async () => { const t = performance.now(); await (await fetch('/sala/estado')).json(); return performance.now() - t; }"
    )
    assert ms < 500


def test_el_mapa_entra_en_un_celular(mesa):
    mesa.ana.set_viewport_size({"width": 390, "height": 844})
    assert mesa.ana.evaluate("document.documentElement.scrollWidth") <= 390
