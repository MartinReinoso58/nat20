"""La hoja: conjuros, equipo, puntos de golpe, subir de nivel."""

from __future__ import annotations

import base64
import re

import pytest
from ayudas import abrir, buscar_equipo, esperar_calculo, esperar_guardado, panel, paso, pestana
from playwright.sync_api import expect


def _pg(pag):
    return pag.locator("[data-k=pg]").inner_text()


def test_lista_de_conjuros_completa(pagina, crear, motor):
    """Todos los conjuros de mago que puede lanzar tienen que estar en la lista."""
    abrir(pagina, f"#pj/{crear(classes={'wizard': 17})}")
    pestana(pagina, "conjuros")
    todos = [
        c for c in motor.get("/v1/interfaz/catalogo").json()["conjuros"] if "wizard" in c["clases"]
    ]
    assert len(todos) > 80
    assert panel(pagina, "conjuros").locator(".resultado").count() == len(todos)


def test_lista_de_equipo_completa(pagina, crear, motor):
    """Entre los cuatro grupos tienen que estar todos los objetos, sin cortes."""
    abrir(pagina, f"#pj/{crear()}")
    pestana(pagina, "equipo")
    objetos = motor.get("/v1/interfaz/catalogo").json()["objetos"]
    vistos = {
        g: buscar_equipo(pagina, g, "").count()
        for g in ("Armas", "Armaduras y escudos", "Equipo de aventuras", "Objetos mágicos")
    }
    assert sum(vistos.values()) == len(objetos), vistos


def test_buscar_equipo_sin_elegir_grupo(pagina, crear):
    """Escribir «cota de malla» apenas se abre Equipo tiene que encontrarla."""
    abrir(pagina, f"#pj/{crear()}")
    pestana(pagina, "equipo")
    eq = panel(pagina, "equipo")
    eq.locator("input[type=search]").fill("cota de malla")
    expect(eq.locator(".resultado").first).to_contain_text("Cota de malla", timeout=1500)


def test_agregar_y_quitar_equipo_cambia_la_ca(pagina, crear):
    abrir(pagina, f"#pj/{crear()}")
    pestana(pagina, "equipo")
    eq = panel(pagina, "equipo")
    ca = pagina.locator("[data-k=ca]")
    expect(ca).to_have_text("12")
    buscar_equipo(pagina, "Armaduras y escudos", "cota de malla").first.get_by_role(
        "button"
    ).click()
    expect(ca).to_have_text("16")
    eq.locator(".mi-item").get_by_role("button", name="Quitar").click()
    expect(ca).to_have_text("12")


def test_dos_armaduras_avisa_en_castellano(pagina, crear):
    pid = crear(equipment=["chain-mail", "plate-armor"])
    pagina.goto(f"/#pj/{pid}")
    expect(pagina.locator(".error-motor")).to_contain_text("una armadura")


def test_pg_actuales_no_pasan_del_maximo(pagina, crear):
    abrir(pagina, f"#pj/{crear()}")
    pestana(pagina, "combate")
    maximo = int(_pg(pagina).split("/")[1])
    actuales = panel(pagina, "combate").get_by_label("Actuales")
    actuales.fill(str(maximo + 50))
    actuales.blur()
    esperar_guardado(pagina)
    assert _pg(pagina) == f"{maximo}/{maximo}"
    actuales = panel(pagina, "combate").get_by_label("Actuales")
    actuales.fill("3")
    actuales.blur()
    expect(pagina.locator("[data-k=pg]")).to_have_text(f"3/{maximo}")


def test_subir_de_nivel(pagina, crear, motor):
    pid = crear()
    abrir(pagina, f"#pj/{pid}")
    antes = int(_pg(pagina).split("/")[1])
    pagina.locator(".boton-subir").click()
    pagina.locator(".tarjeta-opcion", has_text="Guerrero 2").click()
    paso(pagina, "Listo")
    pagina.get_by_role("button", name="Ver la hoja completa").click()
    expect(pagina.locator(".pestanas")).to_be_visible()
    esperar_calculo(pagina)
    assert motor.get(f"/v1/personajes/{pid}").json()["datos"]["build"]["classes"] == {"fighter": 2}
    # d10: 6 fijo + 1 de Constitución (13, +1 de humano = 14: +2)
    assert int(_pg(pagina).split("/")[1]) == antes + 8


@pytest.mark.parametrize("espera_ms", [0, 1500])
def test_cancelar_la_subida(pagina, crear, motor, espera_ms):
    """Cancelar vuelve atrás, también si ya se había guardado sola la subida."""
    pid = crear()
    abrir(pagina, f"#subir/{pid}")
    pagina.locator(".tarjeta-opcion", has_text="Guerrero 2").click()
    pagina.wait_for_timeout(espera_ms)
    pagina.get_by_role("button", name="Cancelar la subida").click()
    expect(pagina.locator(".pestanas")).to_be_visible()
    esperar_calculo(pagina)
    pagina.wait_for_timeout(1000)
    assert motor.get(f"/v1/personajes/{pid}").json()["datos"]["build"]["classes"] == {"fighter": 1}


def test_salir_a_mitad_de_la_subida_no_sube(pagina, crear, motor):
    """Recargar o irse sin terminar no deja el nivel subido."""
    pid = crear()
    abrir(pagina, f"#subir/{pid}")
    pagina.locator(".tarjeta-opcion", has_text="Guerrero 2").click()
    pagina.wait_for_timeout(1200)
    pagina.on("dialog", lambda d: d.accept())
    pagina.reload()
    esperar_calculo(pagina)
    expect(pagina.locator(".tarjeta-opcion").first).to_contain_text("Guerrero 2")
    assert motor.get(f"/v1/personajes/{pid}").json()["datos"]["build"]["classes"] == {"fighter": 1}


def test_salir_con_la_subida_completa_avisa(pagina, crear, motor):
    """En «Listo», irse por el menú no puede perder la subida sin decir nada."""
    pid = crear()
    abrir(pagina, f"#subir/{pid}")
    pagina.locator(".tarjeta-opcion", has_text="Guerrero 2").click()
    paso(pagina, "Listo")
    preguntas: list[str] = []
    pagina.on("dialog", lambda d: (preguntas.append(d.message), d.accept()))
    pagina.locator("nav [data-nav=inicio]").click()
    pagina.wait_for_timeout(1000)
    clases = motor.get(f"/v1/personajes/{pid}").json()["datos"]["build"]["classes"]
    assert clases == {"fighter": 2} or preguntas or pagina.locator("#aviso:visible").count()


def test_multiclase_y_subclases(pagina, crear):
    pid = crear(classes={"fighter": 3, "wizard": 2})
    abrir(pagina, f"#pj/{pid}")
    con = panel(pagina, "construccion")
    con.get_by_label("Subclase").nth(0).select_option(label="Campeón")
    con.get_by_label("Subclase").nth(1).select_option(index=1)
    esperar_guardado(pagina)
    expect(pagina.locator(".resumen-pj")).to_contain_text("Guerrero 3 (Campeón) / Mago 2 (")
    expect(pagina.locator(".error-motor")).to_be_hidden()


def test_cambiar_reglas_en_la_hoja(pagina, crear):
    abrir(pagina, f"#pj/{crear(species_slug='hill-dwarf', background_slug='soldier')}")
    pagina.locator("header [data-edicion='2024']").click()
    expect(pagina.locator(".resumen-pj")).to_contain_text("Reglas 2024")
    pagina.wait_for_load_state("networkidle")
    expect(pagina.locator(".error-motor")).to_be_hidden()
    expect(pagina.locator(".panel[data-panel=construccion]")).not_to_contain_text(
        "no existe en estas reglas"
    )


def test_dos_armas_iguales(pagina, crear):
    """Un pícaro con dos dagas: el segundo «Agregar» no puede ignorarse en silencio."""
    abrir(pagina, f"#pj/{crear()}")
    pestana(pagina, "equipo")
    eq = panel(pagina, "equipo")
    daga = buscar_equipo(pagina, "Armas", "daga").first
    daga.get_by_role("button").click()
    if daga.get_by_role("button").is_enabled():
        daga.get_by_role("button").click()
    texto = " ".join(eq.locator(".mi-item").all_inner_texts())
    assert eq.locator(".mi-item").count() == 2 or "2" in texto


def test_bajar_de_nivel_no_deja_pg_de_mas(pagina, crear):
    pid = crear(classes={"fighter": 5}, datos={"hp_current": 44})
    abrir(pagina, f"#pj/{pid}")
    nivel = panel(pagina, "construccion").locator(".fila-clase input[type=number]")
    nivel.fill("1")
    nivel.blur()
    esperar_guardado(pagina)
    actual, maximo = map(int, _pg(pagina).split("/"))
    assert actual <= maximo


def test_subir_sin_elegir_clase_no_muestra_null(pagina, crear):
    abrir(pagina, f"#subir/{crear()}")
    for titulo in ("Puntos de golpe", "Qué gana"):
        boton = pagina.locator(".pasos button", has_text=titulo)
        if boton.is_enabled():
            boton.click()
            pagina.wait_for_load_state("networkidle")
            assert not re.search(r"\b(null|undefined|NaN)\b", pagina.locator("#vista").inner_text())


@pytest.mark.parametrize(
    ("edicion", "build"),
    [("2014", {"species_slug": "variant-human"}), ("2024", {"background_slug": "sage"})],
)
def test_repartir_puntos_no_muestra_error(pagina, crear, motor, edicion, build):
    """Con los puntos a medio repartir no va un error rojo."""
    abrir(pagina, f"#pj/{crear(edicion=edicion, **build)}")
    expect(pagina.locator(".error-motor")).to_be_hidden()
    mas = pagina.locator(".eleccion .chip button", has_text="+").first
    with pagina.expect_response("**/v1/interfaz/hoja"):
        mas.click()
    pagina.wait_for_timeout(200)
    expect(pagina.locator(".error-motor")).to_be_hidden(timeout=1500)


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def test_imagen_del_personaje(pagina, crear, motor):
    pid = crear("Con Cara")
    abrir(pagina, f"#pj/{pid}")
    entrada = pagina.locator(".caja-retrato input[type=file]")
    entrada.set_input_files(
        {"name": "roto.png", "mimeType": "image/png", "buffer": b"no soy una imagen"}
    )
    expect(pagina.locator("#aviso")).to_contain_text("No pude abrir esa imagen")
    entrada.set_input_files({"name": "cara.png", "mimeType": "image/png", "buffer": PNG})
    expect(pagina.locator(".caja-retrato img")).to_be_visible()
    esperar_guardado(pagina)
    pagina.reload()
    esperar_calculo(pagina)
    expect(pagina.locator(".caja-retrato img")).to_be_visible()
    pagina.locator("nav [data-nav=inicio]").click()
    expect(pagina.locator(".tarjeta img.retrato")).to_be_visible()
    abrir(pagina, f"#pj/{pid}")
    pagina.locator(".caja-retrato").get_by_role("button", name="Quitar").click()
    esperar_guardado(pagina)
    assert motor.get(f"/v1/personajes/{pid}").json().get("retrato") is None


def test_filtros_de_conjuros(pagina, crear, motor):
    """Nivel y libro muestran justo lo que dicen; multiclase, la lista de cada clase."""
    abrir(pagina, f"#pj/{crear(classes={'wizard': 9, 'cleric': 5})}")
    pestana(pagina, "conjuros")
    conjuros = motor.get("/v1/interfaz/catalogo").json()["conjuros"]
    p = panel(pagina, "conjuros")
    for clase, nombre in (("wizard", "Mago"), ("cleric", "Clérigo")):
        p.get_by_role("group", name="Clase").get_by_role("button", name=nombre).click()
        p.get_by_role("group", name="Nivel").get_by_role("button", name="Nivel 3").click()
        esperados = [c for c in conjuros if clase in c["clases"] and c["nivel"] == 3]
        expect(p.locator(".resultado")).to_have_count(len(esperados))
        p.get_by_role("group", name="Libro").get_by_role("button", name="Xanathar").click()
        expect(p.locator(".resultado")).to_have_count(
            sum("Xanathar" in c["libro"] for c in esperados)
        )
        p.get_by_role("group", name="Libro").get_by_role("button", name="Todos").click()


def test_quitar_equipo_deja_volver_a_agregarlo(pagina, crear):
    abrir(pagina, f"#pj/{crear()}")
    pestana(pagina, "equipo")
    boton = buscar_equipo(pagina, "Armas", "daga").first.get_by_role("button")
    boton.click()
    panel(pagina, "equipo").locator(".mi-item").get_by_role("button", name="Quitar").click()
    expect(boton).to_be_enabled(timeout=1500)
    expect(boton).to_have_text("Agregar")


def test_imagen_en_la_hoja_impresa(pagina, crear):
    pid = crear()
    abrir(pagina, f"#pj/{pid}")
    pagina.locator(".caja-retrato input[type=file]").set_input_files(
        {"name": "cara.png", "mimeType": "image/png", "buffer": PNG}
    )
    esperar_guardado(pagina)
    abrir(pagina, f"#imprimir/{pid}")
    pagina.emulate_media(media="print")
    imagen = pagina.locator("#vista img.i-retrato")
    expect(imagen).to_be_visible()
    assert imagen.evaluate("i => i.complete && i.naturalWidth > 0")
