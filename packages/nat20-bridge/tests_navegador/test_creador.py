"""El creador paso a paso, usado como lo usaría un jugador."""

from __future__ import annotations

import re

from ayudas import (
    abrir,
    buscar_equipo,
    esperar_calculo,
    esperar_guardado,
    guardado_lento,
    panel,
    paso,
)
from playwright.sync_api import expect

CARS = ["Fuerza", "Destreza", "Constitución", "Inteligencia", "Sabiduría", "Carisma"]


def _matriz(pag):
    return [int(v) for v in pag.locator(".matriz select").evaluate_all("s => s.map(x => x.value)")]


def _elegir(pag, texto):
    pag.locator(".selector-ficha").first.get_by_role(
        "option", name=re.compile(f"^{re.escape(texto)}")
    ).first.click()


def test_armar_un_personaje_entero(pagina, motor):
    """De «Nuevo personaje» a la hoja, completando todo lo que pide."""
    abrir(pagina, "#inicio")
    pagina.get_by_role("link", name="+ Nuevo personaje").click()
    esperar_calculo(pagina)
    pagina.locator("[data-panel=creador] input[type=text]").fill("Tordek")
    paso(pagina, "Raza")
    pagina.locator("summary", has_text="Enano ·").click()
    _elegir(pagina, "Enano de las colinas")
    paso(pagina, "Clase")
    _elegir(pagina, "Guerrero")
    paso(pagina, "Trasfondo")
    _elegir(pagina, "Soldado")
    paso(pagina, "Características")
    expect(pagina.locator(".matriz select")).to_have_count(6)
    paso(pagina, "Elecciones")
    for _ in range(40):
        pagina.wait_for_load_state("networkidle")
        libres = pagina.locator(
            ".eleccion:has(.cuenta:not(.ok)) button.chip:not(.si):not([disabled])"
        )
        if not libres.count():
            break
        libres.first.click()
    paso(pagina, "Equipo")
    buscar_equipo(pagina, "Armaduras y escudos", "cota de malla").get_by_role(
        "button"
    ).first.click()
    paso(pagina, "Revisión")
    expect(pagina.locator(".ok-creador")).to_be_visible()
    pagina.get_by_role("button", name="Ver la hoja completa").click()
    expect(pagina.locator(".pestanas")).to_be_visible()
    expect(pagina.locator(".nombre-pj")).to_have_value("Tordek")
    esperar_calculo(pagina)
    guardado = motor.get("/v1/personajes").json()["personajes"]
    assert [p["nombre"] for p in guardado] == ["Tordek"]


def test_familia_abierta_no_se_cierra_sola(pagina, motor):
    """En una PC lenta el motor contesta después de abrir «Enano»: sigue abierto."""
    pagina.route("**/v1/interfaz/hoja", lambda r: (pagina.wait_for_timeout(1500), r.continue_()))
    abrir(pagina, "#inicio")
    pagina.get_by_role("link", name="+ Nuevo personaje").click()
    paso(pagina, "Raza")
    familia = pagina.locator(".selector-ficha summary", has_text="Enano ·")
    variante = pagina.get_by_role("option", name="Enano de las colinas")
    familia.click()
    esperar_calculo(pagina)
    pagina.wait_for_timeout(300)
    expect(variante.first).to_be_visible()
    familia.click()
    expect(variante).to_have_count(0)


def test_matriz_se_puede_cambiar_con_todo_repartido(pagina, crear):
    abrir(pagina, f"#crear/{crear()}")
    paso(pagina, "Características")
    assert _matriz(pagina) == [15, 14, 13, 12, 10, 8]
    for i, valor in ((0, 8), (3, 15), (5, 14), (0, 13)):
        pagina.locator(".matriz select").nth(i).select_option(str(valor))
        assert _matriz(pagina)[i] == valor
        assert sorted(_matriz(pagina), reverse=True) == [15, 14, 13, 12, 10, 8]


def test_puntos_se_cuentan_con_valores_raros(pagina, crear):
    abrir(pagina, f"#crear/{crear()}")
    paso(pagina, "Características")
    compra = pagina.locator("[data-k=compra]")
    fue = panel(pagina, "construccion").get_by_label("Fuerza")
    expect(compra).to_contain_text("27 de 27")
    for valor, texto in (
        ("18", "18 de 27"),
        ("", "Sin contar"),
        ("8", "18 de 27"),
        ("3", "18 de 27"),
    ):
        fue.fill(valor)
        if valor:
            expect(compra).to_contain_text(texto)
    fue.fill("15")
    panel(pagina, "construccion").get_by_label("Carisma").fill("15")
    expect(compra).to_contain_text("te pasaste por 9")


def test_valores_invalidos_vuelven_a_algo_usable(pagina, crear):
    abrir(pagina, f"#crear/{crear()}")
    paso(pagina, "Características")
    des = panel(pagina, "construccion").get_by_label("Destreza")
    for puesto, queda in (("", "10"), ("99", "30"), ("-4", "1")):
        des.fill(puesto)
        des.blur()
        expect(des).to_have_value(queda)


def test_idiomas_sabidos_se_ven(pagina, crear):
    abrir(pagina, f"#crear/{crear(species_slug='hill-dwarf')}")
    paso(pagina, "Elecciones")
    expect(pagina.locator("[data-k=idiomas-sabidos]")).to_contain_text("Común")
    expect(pagina.locator("[data-k=idiomas-sabidos]")).to_contain_text("Enano")


def test_cambiar_reglas_arriba_en_el_creador(pagina, crear):
    """El selector 2014/2024 de arriba tiene que dejar algo válido, igual que el del paso 1."""
    abrir(pagina, f"#crear/{crear(species_slug='hill-dwarf', background_slug='soldier')}")
    paso(pagina, "Raza")
    pagina.locator("header [data-edicion='2024']").click()
    expect(pagina.locator("header [data-edicion='2024']")).to_have_class("activo")
    pagina.wait_for_load_state("networkidle")
    expect(pagina.locator(".pasos")).to_contain_text("Especie")
    expect(pagina.locator(".error-motor").first).to_be_hidden()
    nombres = pagina.locator(".selector-ficha .opcion").all_inner_texts()
    assert "Enano de las colinas" not in nombres, "sigue la lista de razas de 2014"


def test_terminar_enseguida_no_pierde_el_ultimo_cambio(pagina, crear, motor):
    pid = crear()
    abrir(pagina, f"#crear/{pid}")
    # Un guardado lento (disco ocupado) no debería mostrar ni volver a guardar lo viejo.
    guardado_lento(pagina)
    pagina.locator("[data-panel=creador] input[type=text]").fill("Ultimo Nombre")
    paso(pagina, "Revisión")
    pagina.get_by_role("button", name="Ver la hoja completa").click()
    expect(pagina.locator(".pestanas")).to_be_visible()
    expect(pagina.locator(".nombre-pj")).to_have_value("Ultimo Nombre")


def test_cerrar_la_pagina_enseguida_guarda(pagina, crear, motor):
    pid = crear()
    abrir(pagina, f"#pj/{pid}")
    pagina.locator(".nombre-pj").fill("Guardame")
    pagina.goto("about:blank")
    pagina.wait_for_timeout(500)
    assert motor.get(f"/v1/personajes/{pid}").json()["nombre"] == "Guardame"


def test_guardado_se_ve_y_sobrevive_recargar(pagina, crear):
    pid = crear()
    abrir(pagina, f"#pj/{pid}")
    pagina.locator(".nombre-pj").fill("Mialee")
    esperar_guardado(pagina)
    pagina.reload()
    esperar_calculo(pagina)
    expect(pagina.locator(".nombre-pj")).to_have_value("Mialee")


def test_irse_mientras_cambian_las_reglas(pagina, crear):
    """Tocar «Reglas 2024» y enseguida Inicio no puede dar un error de JavaScript."""
    abrir(pagina, f"#crear/{crear()}")
    pagina.evaluate("""() => {
      document.querySelectorAll('.tarjeta-opcion')[1].click();
      document.querySelector('nav [data-nav=inicio]').click(); }""")
    expect(pagina.locator(".inicio")).to_be_visible()
    pagina.wait_for_timeout(800)
    encontrados, pagina.errores[:] = list(pagina.errores), []
    assert not encontrados
