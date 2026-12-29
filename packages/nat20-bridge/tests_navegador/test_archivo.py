"""Cargar contenido propio desde un archivo y guardarlo para compartir."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import httpx
import pytest
from ayudas import abrir, esperar_calculo, paso
from playwright.sync_api import expect

EJEMPLO = (
    Path(__file__).parents[1] / "src/nat20_bridge/web/plantillas/cartomante.txt"
).read_bytes()
MALO = "<img src=x onerror=\"document.title='colado'\">"


@pytest.fixture(autouse=True)
def sin_contenido(motor):
    yield
    for e in motor.get("/v1/homebrew/detalle").json()["entradas"]:
        motor.delete(f"/v1/homebrew/{e['slug']}")


def _subir(pag, contenido, nombre="x.txt"):
    datos = contenido if isinstance(contenido, bytes) else contenido.encode()
    pag.locator(".archivo-zona input[type=file]").set_input_files(
        {"name": nombre, "mimeType": "application/octet-stream", "buffer": datos}
    )
    return pag.locator(".archivo-panel")


def _cargar(pag, contenido, nombre="x.txt"):
    _subir(pag, contenido, nombre).get_by_role("button", name="Cargar").click()
    expect(pag.locator(".archivo-panel")).to_be_empty()
    pag.wait_for_load_state("networkidle")


def _pedir(motor, que, contenido):
    datos = contenido if isinstance(contenido, bytes) else contenido.encode()
    return motor.post(
        f"/v1/contenido/{que}",
        json={"nombre": "x", "contenido": base64.b64encode(datos).decode()},
    )


def _tabla(pag):
    return pag.locator(".bloque", has_text="Tu contenido propio (").locator("tr")


def test_el_ejemplo_se_baja_y_se_carga(pagina):
    abrir(pagina, "#propio")
    with pagina.expect_download() as d:
        pagina.get_by_role("link", name="bajá el ejemplo del Cartomante").click()
    assert Path(d.value.path()).read_bytes() == EJEMPLO
    panel = _subir(pagina, EJEMPLO, "Cartomante.txt")
    expect(panel).to_contain_text("El Cartomante")
    expect(panel.locator(".error-motor")).to_have_count(0)
    panel.get_by_role("button", name="Cargar").click()
    expect(_tabla(pagina).filter(has_text="Naipe viviente")).to_be_visible()


@pytest.mark.parametrize(
    ("tipo", "nombre"),
    [
        ("clases", "Cartomante"),
        ("razas", "Naipe viviente"),
        ("trasfondos", "Tahúr de taberna"),
        ("dotes", "As en la manga"),
        ("conjuros", "Castillo de naipes"),
        ("objetos", "Estoque del arlequín"),
        ("monstruos", "Comodín"),
    ],
)
def test_lo_cargado_sale_en_su_seccion(pagina, motor, tipo, nombre):
    assert _pedir(motor, "cargar", EJEMPLO).status_code == 200
    abrir(pagina, f"#compendio/{tipo}")
    pagina.locator("#vista input[type=search]").first.fill(nombre)
    pagina.locator("#vista .comp-item").filter(has_text=nombre).first.click()
    expect(pagina.locator("#vista .ficha").first).to_contain_text(nombre)


def test_personaje_con_lo_cargado(pagina, motor, crear):
    _pedir(motor, "cargar", EJEMPLO)
    pid = crear(
        species_slug="hb-naipe-viviente",
        classes={"hb-cartomante": 5},
        subclass_slug="hb-baraja-de-espadas",
        background_slug="hb-tahur-de-taberna",
        equipment=["hb-estoque-del-arlequin"],
    )
    abrir(pagina, f"#pj/{pid}")
    expect(pagina.locator("#vista")).to_contain_text("Cartomante")
    abrir(pagina, f"#crear/{pid}")
    paso(pagina, "Conjuros")
    expect(pagina.locator("#vista")).to_contain_text("Castillo de naipes")
    abrir(pagina, f"#imprimir/{pid}")
    expect(pagina.locator("#vista")).to_contain_text("Baraja del destino")


def test_borrar_lo_que_usa_un_personaje_no_rompe(pagina, motor, crear):
    _pedir(motor, "cargar", EJEMPLO)
    pid = crear(species_slug="hb-naipe-viviente", classes={"hb-cartomante": 3})
    for slug in ("hb-naipe-viviente", "hb-cartomante"):
        motor.delete(f"/v1/homebrew/{slug}")
    abrir(pagina, "#inicio")
    pagina.goto(f"/#pj/{pid}")
    expect(pagina.locator(".nombre-pj")).to_have_value("Prueba")
    pagina.wait_for_load_state("networkidle")


def test_ida_y_vuelta(pagina, motor):
    _pedir(motor, "cargar", EJEMPLO)
    antes = motor.get("/v1/homebrew/detalle").json()["entradas"]
    abrir(pagina, "#propio")
    pagina.get_by_text("Guardar en un archivo para compartir").click()
    with pagina.expect_download() as d:
        pagina.get_by_role("button", name="Guardar archivo").click()
    paquete = Path(d.value.path()).read_bytes()
    panel = _subir(pagina, paquete, "x.json")
    expect(panel.get_by_role("button", name="No hay nada nuevo")).to_be_disabled()
    for e in antes:
        motor.delete(f"/v1/homebrew/{e['slug']}")
    abrir(pagina, "#propio")
    _cargar(pagina, paquete, "x.json")
    assert {e["slug"] for e in motor.get("/v1/homebrew/detalle").json()["entradas"]} == {
        e["slug"] for e in antes
    }


def test_no_pisa_lo_tuyo_sin_marcarlo(pagina, motor):
    _pedir(motor, "cargar", "DOTE: As\nLa mía.")
    abrir(pagina, "#propio")
    panel = _subir(pagina, "DOTE: As\nLa otra.")
    expect(panel.get_by_role("button", name="No hay nada nuevo")).to_be_disabled()
    panel.get_by_role("checkbox").check()
    panel.get_by_role("button", name="Cargar 1 cosa").click()
    expect(pagina.locator(".archivo-panel")).to_be_empty()
    r = motor.get("/v1/homebrew/entrada/hb-as").json()
    assert r["raw"]["description"] == "La otra."


def test_lo_escrito_no_se_ejecuta(pagina, motor):
    """HTML en nombres y textos: se ve como texto en todos lados."""
    texto = (
        f"Nombre: {MALO}\nAutor: {MALO}\nDOTE: Dote {MALO}\n{MALO}\n\nOBJETO: Cosa {MALO}\n{MALO}\n"
    )
    texto += f"RAZA: Raza {MALO}\n{MALO}\nRASGO: {MALO}\n{MALO}\n"
    abrir(pagina, "#propio")
    expect(_subir(pagina, texto)).to_contain_text("<img src=x")
    _cargar(pagina, texto)
    slugs = {e["category"]: e["slug"] for e in motor.get("/v1/homebrew/detalle").json()["entradas"]}
    for ruta in (
        "propio",
        "inicio",
        f"compendio/dotes/{slugs['feats']}",
        f"compendio/objetos/{slugs['items']}",
        f"compendio/razas/{slugs['species']}",
        f"propio/editar/{slugs['feats']}",
    ):
        abrir(pagina, f"#{ruta}")
        expect(pagina.locator("img[src=x]")).to_have_count(0)
        assert "colado" not in pagina.title()


@pytest.mark.parametrize(
    "contenido",
    [
        b"",
        b"hola",
        b"%PDF-1.7",
        b"PK\x03\x04roto",
        b"\x89PNG\r\n\x00\x00",
        b'{"formato": "nat20-contenido", "entr',
        b'{"foo": 1}',
        b"[" * 50_000,
    ],
    ids=["vacio", "texto", "pdf", "word", "imagen", "cortado", "ajeno", "anidado"],
)
def test_archivos_rotos(pagina, contenido):
    abrir(pagina, "#propio")
    panel = _subir(pagina, contenido)
    expect(panel.locator(".error-motor")).not_to_be_empty()
    expect(panel.get_by_role("button")).to_have_count(0)


CLASE = "CLASE: A\nDado de golpe: d8\nSalvaciones: Destreza\n"


@pytest.mark.parametrize(
    "contenido",
    [
        "DOTE: A\nNivel mínimo: " + "1" * 5000,
        '{"formato": "nat20-contenido", "version": ' + "1" * 5000 + "}",
        CLASE + "Conjuros: .",
        '{"formato":"nat20-contenido","version":1,"entradas":[{"categoria":"feats","datos":{"slug":[1]}}]}',
    ],
    ids=["numero", "numero-json", "punto", "slug-lista"],
)
def test_archivo_raro_da_un_mensaje(motor, contenido):
    r = _pedir(motor, "revisar", contenido)
    assert r.status_code in (200, 422), r.text


def test_letra_invalida_da_un_mensaje(motor):
    _pedir(motor, "cargar", "DOTE: As\nHola")
    paquete = motor.post("/v1/contenido/exportar", json={}).json()
    paquete["entradas"][0]["datos"]["description"] = "Hola \ud800"
    assert _pedir(motor, "cargar", json.dumps(paquete)).status_code in (200, 422)


def _rasgo(maximo):
    datos = {"slug": "hb-x", "name": "X", "uses": {"max": maximo}}
    fila = {"categoria": "features", "edicion": "2014", "datos": datos}
    return json.dumps({"formato": "nat20-contenido", "version": 1, "entradas": [fila]})


@pytest.mark.parametrize(
    "contenido",
    [_rasgo("1" * 26 + "x"), "DOTE: A\n" + " " * 6000 + "x"],
    ids=["cuenta", "espacios"],
)
def test_archivo_no_traba_nat20(motor, contenido):
    """Casos chicos a propósito: el doble de largo ya no terminaría nunca."""
    motor.timeout = httpx.Timeout(60)
    r = _pedir(motor, "revisar", contenido)
    assert r.elapsed.total_seconds() < 1


def test_entra_en_un_celular(pagina, motor):
    pagina.set_viewport_size({"width": 390, "height": 844})
    abrir(pagina, "#propio")
    expect(_subir(pagina, EJEMPLO)).to_contain_text("Cartomante")
    ancho = pagina.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, ancho


def test_personaje_nuevo_con_clase_cargada(pagina, motor, crear):
    """La clase propia aparece en el creador y sirve para calcular la hoja."""
    pid = crear()
    abrir(pagina, "#propio")
    _cargar(pagina, EJEMPLO)
    pagina.goto(f"/#crear/{pid}")
    esperar_calculo(pagina)
    paso(pagina, "Clase")
    pagina.get_by_role("option", name=re.compile("^Cartomante")).click()
    esperar_calculo(pagina)
    expect(pagina.locator(".error-motor")).to_be_hidden()
