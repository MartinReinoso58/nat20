"""Cargar contenido propio desde un archivo y guardarlo para compartir."""

import base64
import io
import json
import time
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from nat20_bridge.app import WEB_DIR, create_app
from nat20_bridge.state import BridgeState

EJEMPLO = (WEB_DIR / "plantillas" / "cartomante.txt").read_bytes()


def _cliente(carpeta: Path) -> TestClient:
    carpeta.mkdir(exist_ok=True)
    state = BridgeState(homebrew_path=carpeta / "homebrew.json", default_edition="2014")
    return TestClient(create_app(state))


@pytest.fixture
def web(tmp_path: Path) -> TestClient:
    return _cliente(tmp_path / "a")


def _pedir(web: TestClient, que: str, datos: bytes | str, nombre: str = "x.txt", **mas: Any) -> Any:
    crudo = datos.encode() if isinstance(datos, str) else datos
    cuerpo = {"nombre": nombre, "contenido": base64.b64encode(crudo).decode(), **mas}
    return web.post(f"/v1/contenido/{que}", json=cuerpo)


def _bien(web: TestClient, que: str, datos: bytes | str, nombre: str = "x.txt", **mas: Any) -> Any:
    r = _pedir(web, que, datos, nombre, **mas)
    assert r.status_code == 200, r.text
    return r.json()


def _propio(web: TestClient, slug: str) -> dict[str, Any]:
    return dict(web.get(f"/v1/homebrew/entrada/{slug}").json()["raw"])


# ── la plantilla ────────────────────────────────────────────────────────────


def test_el_ejemplo_se_lee_entero(web: TestClient) -> None:
    rev = _bien(web, "revisar", EJEMPLO)
    assert (rev["nombre"], rev["avisos"]) == ("El Cartomante", [])
    assert all(not e["errores"] and not e["avisos"] for e in rev["entradas"])
    assert {e["categoria"] for e in rev["entradas"]} == {
        "classes", "subclasses", "species", "backgrounds", "feats", "spells", "items", "monsters",
    }  # fmt: skip
    # Revisar no guarda nada.
    assert web.get("/v1/homebrew/detalle").json()["entradas"] == []


def test_cada_cosa_queda_en_su_seccion(web: TestClient) -> None:
    _bien(web, "cargar", EJEMPLO)
    assert web.get("/v1/modos").json()["homebrew"] is True
    cat = web.get("/v1/interfaz/catalogo").json()
    clase = next(c for c in cat["clases"] if c["slug"] == "hb-cartomante")
    assert [s["slug"] for s in clase["subclases"]] == ["hb-baraja-de-espadas"]
    for seccion, slug in (
        ("especies", "hb-naipe-viviente"),
        ("trasfondos", "hb-tahur-de-taberna"),
        ("dotes", "hb-as-en-la-manga"),
        ("conjuros", "hb-castillo-de-naipes"),
        ("objetos", "hb-estoque-del-arlequin"),
    ):
        assert slug in {x["slug"] for x in cat[seccion]}
    monstruos = web.get("/v1/laboratorio/monstruos").json()
    assert "hb-comodin" in {m["slug"] for m in monstruos}


CARTOMANTE: dict[str, Any] = {
    "nombre": "Arcano",
    "datos": {
        "build": {
            "species_slug": "hb-naipe-viviente",
            "classes": {"hb-cartomante": 5},
            "subclass_slug": "hb-baraja-de-espadas",
            "background_slug": "hb-tahur-de-taberna",
            "ability_scores": {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 16},
            "equipment": ["hb-estoque-del-arlequin"],
            "attuned_items": [],
        },
        "_tokens": ["skill:history", "skill:perception", "skill:insight"],
        "conjuros": ["hb-carta-cortante", "hb-castillo-de-naipes"],
    },
}


def test_el_cartomante_pelea(web: TestClient) -> None:
    _bien(web, "cargar", EJEMPLO)
    body = {
        "personajes": [CARTOMANTE],
        "monstruos": [{"slug": "hb-comodin", "cantidad": 1}],
        "veces": 10,
        "semilla": 3,
    }
    r = web.post("/v1/laboratorio/simular", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["personajes"][0]["danio_total"] > 0
    assert r.json()["derrotas"] + r.json()["victorias"] > 0


def test_la_plantilla_en_word(web: TestClient) -> None:
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    texto = "DOTE: Suertudo\nReglas: 2014\nSiempre cae de pie."
    parrafos = "".join(f"<w:p><w:r><w:t>{x}</w:t></w:r></w:p>" for x in texto.split("\n"))
    rev = _bien(web, "revisar", _docx(f'<w:d xmlns:w="{w}">{parrafos}</w:d>'), "Suerte.docx")
    assert rev["nombre"] == "Suerte"
    assert rev["entradas"][0]["descripcion"] == "Siempre cae de pie."


def _docx(xml: str) -> bytes:
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("word/document.xml", xml)
    return f.getvalue()


@pytest.mark.parametrize(
    ("texto", "dice"),
    [
        ("CLASE: Rara\nDado de golpe: d7\nSalvaciones: Fuerza", "Renglón 2"),
        ("SUBCLASE: Suelta\nDe la clase: Inexistente\nHola.", "Inexistente"),
        ("CONJURO: Bum\nNivel: 12\nEscuela: evocación\nHola.", "Renglón 2"),
        ("CONJURO: Bum\nNivel: 1\nEscuela: cocina\nHola.", "Renglón 3"),
        ("ARMA: Palo\nHola.", "Base"),
        ("DOTE: Uno\nHola.\n\nDOTE: Uno\nChau.", "dos veces"),
    ],
)
def test_los_errores_dicen_donde(web: TestClient, texto: str, dice: str) -> None:
    rev = _bien(web, "revisar", texto)
    errores = " ".join(x for e in rev["entradas"] for x in e["errores"])
    assert dice in errores
    assert "validation error" not in errores


def test_lo_que_falla_no_frena_lo_demas(web: TestClient) -> None:
    r = _bien(web, "cargar", "DOTE: Buena\nHola.\n\nCONJURO: Mala\nNivel: 30\nHola.")
    assert r["cargadas"] == ["hb-buena"]
    assert r["con_errores"] == 1


def test_una_clase_rota_arrastra_a_su_subclase(web: TestClient) -> None:
    texto = "CLASE: Rota\nDado de golpe: d7\n\nSUBCLASE: Hija\nDe la clase: Rota\nHola."
    assert _bien(web, "cargar", texto)["cargadas"] == []
    assert web.get("/v1/homebrew/detalle").json()["entradas"] == []


# ── guardar para compartir ──────────────────────────────────────────────────


def _paquete(web: TestClient, **pedido: Any) -> dict[str, Any]:
    r = web.post("/v1/contenido/exportar", json=pedido)
    assert r.status_code == 200, r.text
    return dict(r.json())


def test_ida_y_vuelta(web: TestClient, tmp_path: Path) -> None:
    _bien(web, "cargar", EJEMPLO)
    paquete = _paquete(web, nombre="Naipes", autor="Yo")
    otro = _cliente(tmp_path / "b")
    rev = _bien(otro, "revisar", json.dumps(paquete), "n.json")
    assert (rev["nombre"], rev["autor"]) == ("Naipes", "Yo")
    assert all(not e["errores"] and e["estado"] == "nueva" for e in rev["entradas"])
    _bien(otro, "cargar", json.dumps(paquete), "n.json")
    assert _paquete(otro, nombre="Naipes", autor="Yo")["entradas"] == paquete["entradas"]
    # Volver a subirlo no cambia nada.
    de_nuevo = _bien(otro, "revisar", json.dumps(paquete), "n.json")
    assert {e["estado"] for e in de_nuevo["entradas"]} == {"igual"}


def test_una_clase_viaja_con_lo_suyo(web: TestClient) -> None:
    _bien(web, "cargar", EJEMPLO)
    slugs = {e["datos"]["slug"] for e in _paquete(web, slugs=["hb-cartomante"])["entradas"]}
    assert {"hb-baraja-de-espadas", "hb-carta-cortante", "hb-cartomante-leer-la-suerte"} <= slugs
    assert "hb-comodin" not in slugs


def test_sin_nada_no_se_guarda(web: TestClient) -> None:
    assert web.post("/v1/contenido/exportar", json={"slugs": []}).status_code == 422


# ── lo que ya estaba ────────────────────────────────────────────────────────


def test_no_pisa_lo_tuyo_sin_permiso(web: TestClient) -> None:
    _bien(web, "cargar", "DOTE: Suerte\nPrimera versión.")
    nueva = "DOTE: Suerte\nSegunda versión."
    assert _bien(web, "revisar", nueva)["entradas"][0]["estado"] == "distinta"
    assert _bien(web, "cargar", nueva) == {
        "cargadas": [],
        "salteadas": ["hb-suerte"],
        "con_errores": 0,
    }
    assert _propio(web, "hb-suerte")["description"] == "Primera versión."
    assert _bien(web, "cargar", nueva, reemplazar=True)["cargadas"] == ["hb-suerte"]
    assert _propio(web, "hb-suerte")["description"] == "Segunda versión."


def test_queda_copia_de_lo_anterior(web: TestClient, tmp_path: Path) -> None:
    _bien(web, "cargar", "DOTE: Suerte\nPrimera versión.")
    _bien(web, "cargar", "DOTE: Suerte\nSegunda versión.", reemplazar=True)
    copia = (tmp_path / "a" / "homebrew.antes-de-importar.json").read_text(encoding="utf-8")
    assert json.loads(copia)["hb-suerte"]["raw"]["description"] == "Primera versión."


def test_mismo_nombre_de_otro_tipo(web: TestClient) -> None:
    _bien(web, "cargar", "DOTE: Suerte\nHola.")
    rev = _bien(web, "revisar", "OBJETO: Suerte\nHola.")
    assert "otra cosa con ese nombre" in rev["entradas"][0]["errores"][0]


# ── archivos raros o con mala intención ─────────────────────────────────────


def _con(**cambios: Any) -> str:
    datos = {"slug": "hb-x", "name": "X", "description": "x"} | cambios
    fila = {"categoria": "feats", "edicion": "2014", "datos": datos}
    return json.dumps({"formato": "nat20-contenido", "version": 1, "entradas": [fila]})


@pytest.mark.parametrize(
    "datos",
    [
        b"",
        b"   \n ",
        b"hola, que tal",
        b"%PDF-1.7 bla",
        b"\x89PNG\r\n\x00\x00\x00",
        b"PK\x03\x04 roto",
        b'{"formato": "nat20-contenido", "version": 1, "entr',
        b'{"formato": "otro"}',
        b"[1, 2]",
        b'{"formato": "nat20-contenido", "version": 99, "entradas": [{}]}',
        b'{"formato": "nat20-contenido", "version": 1, "entradas": [3]}',
        b"[" * 100_000,
    ],
)
def test_archivos_que_no_sirven(web: TestClient, datos: bytes) -> None:
    for que in ("revisar", "cargar"):
        r = _pedir(web, que, datos)
        assert r.status_code == 422, r.text
        assert isinstance(r.json()["detail"], str)


def test_demasiado_anidado(web: TestClient) -> None:
    hondo: list[Any] = []
    for _ in range(60):
        hondo = [hondo]
    assert _pedir(web, "revisar", _con(raro=hondo)).status_code == 422


def test_entrada_sin_pies_ni_cabeza(web: TestClient) -> None:
    paquete = {"formato": "nat20-contenido", "version": 1, "entradas": [{"datos": {"a": 1}}]}
    assert _bien(web, "revisar", json.dumps(paquete))["entradas"][0]["errores"]


def test_word_con_entidades(web: TestClient) -> None:
    bomba = '<!DOCTYPE d [<!ENTITY a "aaaa">]><d>&a;</d>'
    r = _pedir(web, "revisar", _docx(bomba), "x.docx")
    assert r.status_code == 422
    assert "raro" in r.json()["detail"]


@pytest.mark.parametrize(
    "cambios",
    [
        {"slug": "../../afuera"},
        {"slug": "fireball"},
        {"slug": 7},
        {"name": ""},
        {"category": "inventada"},
        {"description": "tirá 99999999d99999999"},
        {"min_level": 10**12},
    ],
)
def test_entradas_que_no_sirven(web: TestClient, cambios: dict[str, Any]) -> None:
    rev = _bien(web, "revisar", _con(**cambios))
    assert rev["entradas"][0]["errores"]
    assert _bien(web, "cargar", _con(**cambios))["cargadas"] == []


def test_lo_escrito_adentro_no_se_ejecuta(web: TestClient) -> None:
    """Queda como texto, tal cual: la página lo muestra con ``textContent``."""
    malo = "<img src=x onerror=alert(1)> __import__('os').system('ls')"
    _bien(web, "cargar", f"DOTE: Trampa\n{malo}")
    assert _propio(web, "hb-trampa")["description"] == malo


@pytest.mark.parametrize(
    "cuenta",
    ["__import__('os').getcwd()", "(" * 5000 + "1" + ")" * 5000],
    ids=["codigo", "parentesis"],
)
def test_cuenta_maliciosa_en_los_usos(web: TestClient, cuenta: str) -> None:
    _bien(web, "cargar", EJEMPLO)
    paquete = _paquete(web, slugs=["hb-cartomante"])
    for fila in paquete["entradas"]:
        if fila["datos"]["slug"] == "hb-cartomante-leer-la-suerte":
            fila["datos"]["uses"]["max"] = cuenta
    rev = _bien(web, "revisar", json.dumps(paquete), "x.json")
    clase = next(e for e in rev["entradas"] if e["slug"] == "hb-cartomante")
    assert any("cuenta que no entiendo" in x for x in clase["errores"])


@pytest.mark.parametrize("slug", ["../../../../etc/algo", "9" * 5000])
def test_referencia_que_sale_a_otra_carpeta(web: TestClient, slug: str) -> None:
    _bien(web, "cargar", EJEMPLO)
    paquete = _paquete(web, slugs=["hb-naipe-viviente"])
    raza = next(f for f in paquete["entradas"] if f["categoria"] == "species")
    raza["datos"]["granted_features"][0]["slug"] = slug
    rev = _bien(web, "revisar", json.dumps(paquete), "x.json")
    fila = next(e for e in rev["entradas"] if e["categoria"] == "species")
    assert "no es válido" in fila["errores"][0]


UNA_CLASE = "CLASE: A\nDado de golpe: d8\nSalvaciones: Destreza\n"


@pytest.mark.parametrize(
    ("texto", "dice"),
    [
        ("DOTE: A\nNivel mínimo: " + "1" * 5000, "demasiado grande"),
        (UNA_CLASE + "Conjuros: .", "completo con Carisma"),
        (UNA_CLASE + "Nivel de subclase: 99", "de 1 a 20"),
        (UNA_CLASE + "RASGO nivel 99: B\nHola.", "de 1 a 20"),
    ],
)
def test_datos_raros_dan_un_mensaje(web: TestClient, texto: str, dice: str) -> None:
    assert dice in " ".join(_bien(web, "revisar", texto)["entradas"][0]["errores"])


def test_nivel_kilometrico_en_un_rasgo(web: TestClient) -> None:
    _bien(web, "revisar", UNA_CLASE + "RASGO nivel " + "1" * 5000 + ": B\nHola.")


def test_paquetes_raros_dan_un_mensaje(web: TestClient) -> None:
    largo = '{"formato": "nat20-contenido", "version": ' + "1" * 5000 + "}"
    assert _pedir(web, "revisar", largo).status_code == 422
    assert _pedir(web, "revisar", _con(description="Hola \ud800")).status_code == 422
    for slug in ([1], {"a": 1}):
        assert _bien(web, "revisar", _con(slug=slug))["entradas"][0]["errores"]
    errores = _bien(web, "revisar", _con(min_level="x"))["entradas"][0]["errores"]
    assert "«category»: falta." in errores
    assert "validation" not in " ".join(errores)


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _muchos_parrafos(n: int) -> bytes:
    return _docx(f"<w:d {W}>" + "<w:p>" * n + "<w:r><w:t>x</w:t></w:r>" + "</w:p>" * n + "</w:d>")


@pytest.mark.parametrize(
    "datos",
    [
        _con(uses={"max": "1" * 100_000 + "x"}),
        _con(uses={"max": "1" * 150 + "x"}),
        _con(description="1" * 1_000_000),
        _con(description="1" + " " * 1_000_000 + "x"),
        "DOTE: A\n" + " " * 1_000_000 + "x",
        "DOTE: A\n" + "* " * 500_000 + "x",
        "DOTE: A\n" + "a " * 500_000 + ": x",
        "CONJURO: A\nComponentes: " + "(" * 1_000_000,
        "DOTE: A\n" + "\n" * 500_000 + "b: c\n" * 5_000,
        _muchos_parrafos(50_000),
    ],
    ids=["cuenta", "cuenta-corta", "digitos", "dado", "espacios", "asteriscos", "letras",
         "parentesis", "vacios", "word"],
)  # fmt: skip
def test_un_archivo_raro_no_traba_nat20(web: TestClient, datos: bytes | str) -> None:
    desde = time.monotonic()
    assert _pedir(web, "revisar", datos).status_code in (200, 422)
    assert time.monotonic() - desde < 5


# ── listas de conjuros ──────────────────────────────────────────────────────


def test_copiar_una_clase_conserva_sus_conjuros(web: TestClient) -> None:
    r = web.post("/v1/homebrew/classes/desde/bard", json={"nombre": "Juglar", "edicion": "2014"})
    web.put("/v1/modos", json={"homebrew": True})
    cat = web.get("/v1/interfaz/catalogo").json()
    clase = next(c for c in cat["clases"] if c["slug"] == r.json()["slug"])
    bardo = next(c for c in cat["clases"] if c["slug"] == "bard")
    assert clase["lanzador"] == bardo["lanzador"]


def test_la_ficha_cuenta_lo_que_hace(web: TestClient) -> None:
    _bien(web, "cargar", EJEMPLO)
    assert (
        "Salvación: Destreza, 3d6 cortante" in _propio(web, "hb-castillo-de-naipes")["description"]
    )
    assert "2d6+4 cortante" in _propio(web, "hb-comodin")["actions"][0]["description"]
