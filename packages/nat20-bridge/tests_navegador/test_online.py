"""Una partida online entre quien hostea y un amigo, sin salir a internet."""

from __future__ import annotations

import json
import re

import pytest
from ayudas import abrir
from playwright.sync_api import expect


@pytest.fixture
def partida(motor, datos):
    motor.put("/v1/sala/anfitrion", json={"nombre": "Martin"}).raise_for_status()
    r = motor.post("/v1/sala/campanas", json={"nombre": "La Mina", "edicion": "2014"}).json()
    cid = r["campanas"][-1]["id"]
    motor.post("/v1/sala/abrir", json={"campana": cid, "internet": False}).raise_for_status()
    # Sin internet no hay link: el código de invitación sale de los datos guardados.
    guardado = "".join(
        p.read_text(encoding="utf-8") for p in datos.rglob("*.json") if "sala" in p.name
    )
    yield re.search(r'"invitacion": *"([^"]+)"', guardado).group(1)
    motor.post("/v1/sala/cerrar")
    motor.delete(f"/v1/sala/campanas/{cid}")


def test_partida_entre_dos(pagina, navegador, motor, crear, partida):
    crear("Rurik", classes={"fighter": 3}, equipment=["longsword"])
    host_url = motor.post("/v1/sala/entrar").json()["url"]
    pagina.goto(host_url)
    expect(pagina.locator("#gente")).to_contain_text("Martin")
    invitacion = f"{host_url.split('#')[0]}#invitacion={partida}"
    ctx = navegador.new_context()
    amigo = ctx.new_page()
    errores: list[str] = []
    amigo.on("pageerror", lambda e: errores.append(str(e)))
    try:
        amigo.goto(invitacion)
        expect(amigo.locator("h1").last).to_contain_text("La Mina")
        amigo.locator("#nombre").fill("Ana")
        amigo.locator("#clave").fill("una-clave-larga")
        amigo.get_by_role("button", name="Crear usuario y entrar").click()
        expect(amigo.locator("#gente")).to_contain_text("Ana")
        expect(pagina.locator("#gente")).to_contain_text("Ana")
        # Chat: lo que escribe otro es texto, nunca HTML.
        amigo.get_by_label("Mensaje").fill("<b>hola</b>")
        amigo.get_by_role("button", name="Enviar").click()
        expect(pagina.locator("#registro")).to_contain_text("<b>hola</b>")
        # Tirada secreta de Ana: la ven ella y el máster.
        amigo.get_by_role("button", name="d20", exact=True).click()
        expect(pagina.locator("#registro .tirada")).to_have_count(1)
        # El personaje de quien hostea se ve en la mesa de los dos.
        pagina.get_by_label("Mi personaje").select_option(index=1)
        expect(amigo.locator("#gente")).to_contain_text("Rurik")
        # Ana arma el suyo adentro de la partida.
        amigo.get_by_role("link", name="+ Armar uno nuevo").click()
        expect(amigo.locator("[data-k=ca]")).not_to_have_text("–")
        amigo.locator("[data-panel=creador] input[type=text]").fill("Mialee")
        expect(amigo.locator(".estado-guardado")).to_have_text("✓ Guardado")
        # Lo de Ana no aparece entre los personajes de quien hostea.
        assert [p["nombre"] for p in motor.get("/v1/personajes").json()["personajes"]] == ["Rurik"]
        assert not errores
    finally:
        ctx.close()
        motor.post("/v1/sala/cerrar")
        # Al cerrar, quien estaba mirando recibe «partida cerrada» (503): es lo esperado.
        expect(pagina.locator("h1").last).to_have_text("La partida está cerrada", timeout=20000)
        pagina.errores[:] = [e for e in pagina.errores if not e.startswith("503 ")]


def test_con_partida_abierta_no_cambian_las_reglas(pagina, partida):
    abrir(pagina, "#inicio")
    pagina.locator("header [data-edicion='2024']").click()
    expect(pagina.locator("#aviso")).to_be_visible()
    expect(pagina.locator("header [data-edicion='2014']")).to_have_class("activo")


def test_primera_campana_llega_hasta_el_link(pagina, motor):
    """Desde cero, con un solo botón. Así empieza quien nunca abrió una partida."""
    motor.put("/v1/sala/anfitrion", json={"nombre": "Martin"}).raise_for_status()
    # Acá no hay internet: se abre igual, pero sin salir a buscar el link.
    pagina.route(
        "**/v1/sala/abrir",
        lambda r: r.continue_(
            post_data=json.dumps({**r.request.post_data_json, "internet": False})
        ),
    )
    pagina.goto("/anfitrion.html")
    try:
        pagina.get_by_label("Nombre de la campaña").fill("Desde cero")
        pagina.get_by_role("button", name="Crear y abrir partida").click()
        expect(pagina.get_by_text("Tu link va a aparecer acá")).to_be_visible()
        expect(pagina.get_by_role("button", name="Entrar a la partida")).to_be_visible()
    finally:
        motor.post("/v1/sala/cerrar")
        for c in motor.get("/v1/sala").json()["campanas"]:
            if c["nombre"] == "Desde cero":
                motor.delete(f"/v1/sala/campanas/{c['id']}")
