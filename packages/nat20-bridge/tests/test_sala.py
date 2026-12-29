"""Partidas online: lugares, permisos, sesiones y qué queda a la vista de internet."""

from __future__ import annotations

import asyncio
import http.client
import io
import json
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, ClassVar

import httpx
import pytest
from fastapi.testclient import TestClient

from nat20_bridge import sala_tunel
from nat20_bridge.app import create_app
from nat20_bridge.sala import Sala, tirar
from nat20_bridge.sala_app import RUTAS_PRESTADAS, Red, crear_app_sala
from nat20_bridge.sala_datos import SalaError, SalaStore
from nat20_bridge.state import BridgeState

HOST = "prueba.trycloudflare.com"
CLAVE = "clave-larga"
BUILD = {
    "species_slug": "human",
    "classes": {"fighter": 1},
    "ability_scores": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8},
    "equipment": ["longsword"],
}
PJ = {"nombre": "Tordek", "edicion": "2014", "resumen": "Guerrero 1", "datos": {"build": BUILD}}


class Mundo:
    def __init__(self, tmp_path: Path) -> None:
        self.state = BridgeState(homebrew_path=tmp_path / "homebrew.json", default_edition="2024")
        self.principal = create_app(self.state)
        self.sala = Sala(self.state)
        self.sala.store.nombrar_anfitrion("Martin")
        self.campana = self.sala.store.crear_campana("La mina", "2014")
        self.sala.activar(self.campana["id"])
        self.red = Red(8021)
        self.red.host_publico = HOST
        self.app = crear_app_sala(self.sala, self.red)

    def cliente(self, base: str = f"https://{HOST}") -> TestClient:
        return TestClient(self.app, base_url=base)

    def jugador(self, nombre: str) -> TestClient:
        c = self.cliente()
        r = c.post("/sala/registrar", json=self.alta(nombre))
        assert r.status_code == 200, r.text
        return c

    def alta(self, nombre: str) -> dict[str, str]:
        return {"codigo": self.campana["invitacion"], "nombre": nombre, "clave": CLAVE}

    def anfitrion(self) -> TestClient:
        c = self.cliente("http://127.0.0.1:8021")
        assert c.post("/sala/pase", json={"pase": self.sala.pase_anfitrion()}).status_code == 200
        return c


@pytest.fixture
def m(tmp_path: Path) -> Mundo:
    return Mundo(tmp_path)


def _estado(c: TestClient) -> dict[str, Any]:
    r = c.get("/sala/estado")
    assert r.status_code == 200, r.text
    return r.json()


def _uid(c: TestClient) -> str:
    return _estado(c)["yo"]


def test_entran_ocho_y_el_noveno_no(m: Mundo) -> None:
    clientes = [m.anfitrion()]
    for i in range(7):
        m.sala.frenos.olvidar("alta:testclient")
        clientes.append(m.jugador(f"Amigo {i}"))
    assert len(_estado(clientes[0])["gente"]) == 8
    noveno = m.cliente().post("/sala/registrar", json=m.alta("Noveno"))
    assert noveno.status_code == 409
    assert "completa" in noveno.json()["detail"]
    assert m.sala.store.buscar_usuario("Noveno") is None
    # Al sacar a alguien se libera un lugar, y la invitación vieja no sirve más.
    vieja = m.campana["invitacion"]
    assert clientes[0].post("/sala/sacar", json={"uid": _uid(clientes[3])}).status_code == 200
    assert clientes[3].get("/sala/estado").status_code == 401
    assert m.campana["invitacion"] != vieja
    assert m.cliente().post("/sala/registrar", json=m.alta("Noveno")).status_code == 200


def test_altas_simultaneas_no_pasan_de_ocho(m: Mundo) -> None:
    async def todos() -> list[int]:
        transporte = httpx.ASGITransport(app=m.app)

        async def uno(i: int) -> int:
            async with httpx.AsyncClient(transport=transporte, base_url=f"https://{HOST}") as c:
                for _ in range(200):
                    r = await c.post(
                        "/sala/registrar",
                        json=m.alta(f"Gente {i}"),
                        headers={"cf-connecting-ip": f"10.0.0.{i}"},
                    )
                    if "a la vez" not in r.text:
                        return r.status_code
                    m.sala.frenos.olvidar(f"alta:10.0.0.{i}")
                    await asyncio.sleep(0.02)
                return 0

        return await asyncio.gather(*(uno(i) for i in range(12)))

    codigos = asyncio.run(todos())
    assert sorted(codigos) == [200] * 7 + [409] * 5
    assert len(m.campana["miembros"]) == 8


def test_sin_sesion_no_se_ve_nada(m: Mundo) -> None:
    c = m.cliente()
    publicas = {"/", "/sala.js", "/sala.css", "/mapa.js", "/mapa.css", "/estilo.css", "/icono.svg"}
    for ruta in publicas:
        assert c.get(ruta).status_code == 200
    app = m.app.app
    for ruta in app.routes:
        camino = getattr(ruta, "path", "")
        for metodo in getattr(ruta, "methods", None) or ():
            if camino in publicas or camino in {
                "/sala/invitacion",
                "/sala/registrar",
                "/sala/entrar",
                "/sala/pase",
            }:
                continue
            r = c.request(metodo, camino.replace("{", "").replace("}", ""), follow_redirects=False)
            assert r.status_code in (401, 303), (metodo, camino)
    assert c.get("/app/app.js", follow_redirects=False).status_code == 303


def test_lo_del_que_hostea_no_existe_por_internet(m: Mundo) -> None:
    c = m.jugador("Ana")
    for metodo, ruta in [
        ("GET", "/v1/sala"),
        ("POST", "/v1/sala/cerrar"),
        ("POST", "/v1/sala/entrar"),
        ("GET", "/v1/homebrew"),
        ("GET", "/v1/ediciones"),
        ("POST", "/v1/laboratorio/simular"),
        ("POST", "/v1/combat"),
        ("DELETE", "/v1/homebrew/hb-x"),
        ("GET", "/docs"),
        ("GET", "/openapi.json"),
        ("GET", "/app/../app.py"),
        ("GET", "/app/%2e%2e/app.py"),
        ("GET", "/app/..%5capp.py"),
    ]:
        assert c.request(metodo, ruta).status_code in (404, 405), ruta
    prestadas = {
        (met, r.path)
        for r in m.app.app.routes
        for met in getattr(r, "methods", None) or ()
        if r.path.startswith("/v1/interfaz")
    }
    assert prestadas == set(RUTAS_PRESTADAS)


def test_host_y_origen_ajenos(m: Mundo) -> None:
    assert m.cliente("https://otra.com").get("/").status_code == 403
    c = m.jugador("Ana")
    malo = c.post("/sala/decir", json={"texto": "x"}, headers={"origin": "https://mala.com"})
    assert malo.status_code == 403
    bien = c.post("/sala/decir", json={"texto": "x"}, headers={"origin": f"https://{HOST}"})
    assert bien.status_code == 200


def test_cookie_y_cabeceras(m: Mundo) -> None:
    r = m.cliente().post("/sala/registrar", json=m.alta("Ana"))
    galleta = r.headers["set-cookie"].lower()
    assert all(x in galleta for x in ("httponly", "samesite=strict", "secure"))
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "access-control-allow-origin" not in r.headers


def test_pase_del_anfitrion(m: Mundo) -> None:
    pase = m.sala.pase_anfitrion()
    assert m.cliente().post("/sala/pase", json={"pase": pase}).status_code == 403
    local = m.cliente("http://127.0.0.1:8021")
    assert local.post("/sala/pase", json={"pase": pase}).status_code == 200
    assert local.post("/sala/pase", json={"pase": pase}).status_code == 401


def test_entrar_y_frenos(m: Mundo) -> None:
    m.jugador("Ana")
    c = m.cliente()
    assert c.post("/sala/entrar", json={"nombre": "ana", "clave": CLAVE}).status_code == 200
    # Sin contraseña no se entra como quien hostea.
    assert c.post("/sala/entrar", json={"nombre": "Martin", "clave": ""}).status_code == 401
    codigos = [
        c.post("/sala/entrar", json={"nombre": "Ana", "clave": f"mala{i}"}).status_code
        for i in range(25)
    ]
    assert codigos[0] == 401
    assert codigos[-1] == 429


def test_invitacion_falsa(m: Mundo) -> None:
    c = m.cliente()
    alta = {**m.alta("Ana"), "codigo": "ñinventada"}
    assert c.post("/sala/registrar", json=alta).status_code == 403
    assert c.post("/sala/invitacion", json={"codigo": "x"}).status_code == 403
    r = c.post("/sala/invitacion", json={"codigo": m.campana["invitacion"]})
    assert r.json() == {"campana": "La mina", "edicion": "2014", "lugares": 7}


@pytest.mark.parametrize("nombre", ["a", "x" * 25, "<b>hola</b>", "", "  ", "Martin", "MARTIN"])
def test_nombres_que_no_van(m: Mundo, nombre: str) -> None:
    assert m.cliente().post("/sala/registrar", json=m.alta(nombre)).status_code in (409, 422)


def test_claves(m: Mundo) -> None:
    corta = {**m.alta("Ana"), "clave": "corta"}
    assert m.cliente().post("/sala/registrar", json=corta).status_code == 422
    ana = m.jugador("Ana")
    texto = (m.state.data_dir / "sala.json").read_text(encoding="utf-8")
    assert CLAVE not in texto
    otra = m.cliente()
    otra.post("/sala/entrar", json={"nombre": "Ana", "clave": CLAVE})
    r = ana.post("/sala/clave", json={"actual": "nada", "nueva": "nueva-larga"})
    assert r.status_code == 403
    r = ana.post("/sala/clave", json={"actual": CLAVE, "nueva": "nueva-larga"})
    assert r.status_code == 200
    assert ana.get("/sala/estado").status_code == 200
    assert otra.get("/sala/estado").status_code == 401
    nueva = asyncio.run(m.sala.clave_provisoria(_uid(ana)))
    assert ana.get("/sala/estado").status_code == 401
    assert ana.post("/sala/entrar", json={"nombre": "Ana", "clave": nueva}).status_code == 200


def test_cada_uno_cambia_solo_lo_suyo(m: Mundo) -> None:
    ana, beto, master = m.jugador("Ana"), m.jugador("Beto"), m.anfitrion()
    pid = ana.post("/v1/personajes", json=PJ).json()["id"]
    assert ana.put("/sala/mesa", json={"pid": pid}).status_code == 200
    ua = _uid(ana)
    p = next(g for g in _estado(beto)["gente"] if g["uid"] == ua)["personaje"]
    assert p["listo"]
    assert p["pg"] == p["pg_max"] == 12
    # Los personajes de Ana no existen para Beto, ni con el id.
    assert beto.get("/v1/personajes").json() == {"personajes": []}
    assert beto.get(f"/v1/personajes/{pid}").status_code == 404
    assert beto.put(f"/v1/personajes/{pid}", json=PJ).status_code == 404
    assert beto.delete(f"/v1/personajes/{pid}").status_code == 404
    assert beto.put("/sala/mesa", json={"pid": pid}).status_code == 404
    assert beto.patch(f"/sala/mesa/{ua}", json={"pg": 1}).status_code == 403
    assert beto.get(f"/sala/hoja/{ua}").status_code == 403
    assert beto.put("/sala/notas", json={"notas": "x"}).status_code == 403
    assert beto.post("/sala/master", json={"uid": _uid(beto)}).status_code == 403
    assert beto.post("/sala/sacar", json={"uid": ua}).status_code == 403
    assert ana.patch(f"/sala/mesa/{ua}", json={"pg": 5}).status_code == 200
    assert master.patch(f"/sala/mesa/{ua}", json={"pg": 999, "pg_temp": 3}).status_code == 200
    p = next(g for g in _estado(beto)["gente"] if g["uid"] == ua)["personaje"]
    assert (p["pg"], p["pg_temp"]) == (12, 3)
    hoja = master.get(f"/sala/hoja/{ua}").json()
    assert hoja["ataques"][0]["bono"] == 5  # Fuerza 16 (+3) y competencia (+2)


def test_subir_de_nivel_mantiene_el_danio(m: Mundo) -> None:
    ana = m.jugador("Ana")
    pid = ana.post("/v1/personajes", json=PJ).json()["id"]
    ana.put("/sala/mesa", json={"pid": pid})
    ua = _uid(ana)
    ana.patch(f"/sala/mesa/{ua}", json={"pg": 9, "estados": "envenenado"})
    subido = {**PJ, "datos": {"build": {**BUILD, "classes": {"fighter": 2}}}}
    assert ana.put(f"/v1/personajes/{pid}", json=subido).status_code == 200
    p = m.campana["mesa"][ua]
    assert p["pg_max"] - p["pg"] == 3
    assert p["estados"] == "envenenado"
    assert ana.delete(f"/v1/personajes/{pid}").status_code == 204
    assert ua not in m.campana["mesa"]


def test_retrato(m: Mundo) -> None:
    ana, beto = m.jugador("Ana"), m.jugador("Beto")
    png = "data:image/png;base64,aG9sYQ=="
    pid = ana.post("/v1/personajes", json={**PJ, "retrato": png}).json()["id"]
    ana.put("/sala/mesa", json={"pid": pid})
    ua = _uid(ana)
    assert "aG9sYQ" not in beto.get("/sala/estado").text
    assert "retrato" not in ana.get("/v1/personajes?corta=1").json()["personajes"][0]
    assert ana.get("/v1/personajes").json()["personajes"][0]["retrato"] == png
    r = beto.get(f"/sala/retrato/{ua}")
    assert (r.content, r.headers["content-type"]) == (b"hola", "image/png")
    assert beto.get(f"/sala/retrato/{_uid(beto)}").status_code == 404
    rota = {**PJ, "retrato": "data:image/png;base64,%%%"}
    if ana.put(f"/v1/personajes/{pid}", json=rota).status_code == 200:
        assert beto.get(f"/sala/retrato/{ua}").status_code == 404


def test_personaje_roto_no_rompe_la_sala(m: Mundo) -> None:
    ana = m.jugador("Ana")
    for datos in ({}, {"build": "x"}, {"build": {"species_slug": "nada", "classes": {"z": 99}}}):
        pid = ana.post("/v1/personajes", json={**PJ, "datos": datos}).json()["id"]
        assert ana.put("/sala/mesa", json={"pid": pid}).status_code == 200
        assert _estado(ana)["gente"][1]["personaje"]["listo"] is False
        assert ana.get(f"/sala/hoja/{_uid(ana)}").status_code == 409


def test_reglas_de_la_campana(m: Mundo) -> None:
    ana = m.jugador("Ana")
    assert ana.get("/v1/modos").json()["edicion"] == "2014"
    assert ana.put("/v1/modos", json={"edicion": "2014"}).status_code == 200
    assert ana.put("/v1/modos", json={"edicion": "2024"}).status_code == 409
    assert ana.post("/v1/personajes", json={**PJ, "edicion": "2024"}).status_code == 409
    host = TestClient(m.principal)
    assert host.put("/v1/modos", json={"edicion": "2024"}).status_code == 409
    m.sala.desactivar()
    assert host.put("/v1/modos", json={"edicion": "2024"}).status_code == 200
    assert ana.get("/sala/estado").status_code == 503


def test_tope_de_personajes_y_de_tamanio(m: Mundo) -> None:
    ana = m.jugador("Ana")
    codigos = [ana.post("/v1/personajes", json=PJ).status_code for _ in range(21)]
    assert codigos == [200] * 20 + [409]
    enorme = {**PJ, "resumen": "x" * (3 * 1024 * 1024)}
    assert ana.post("/v1/personajes", json=enorme).status_code == 413


def test_tiradas_secretas_y_notas(m: Mundo) -> None:
    ana, beto, master = m.jugador("Ana"), m.jugador("Beto"), m.anfitrion()
    ana.post("/sala/decir", json={"texto": "<script>hola</script>"})
    r = ana.post("/sala/tirar", json={"dados": "1d20+5", "motivo": "Sigilo", "secreta": True})
    assert r.status_code == 200
    master.put("/sala/notas", json={"notas": "todos", "notas_master": "el villano es Beto"})
    assert [f["tipo"] for f in _estado(ana)["registro"]] == ["chat", "tirada"]
    assert [f["tipo"] for f in _estado(master)["registro"]] == ["chat", "tirada"]
    e = _estado(beto)
    assert [f["tipo"] for f in e["registro"]] == ["chat"]
    assert e["notas"] == "todos"
    assert e["notas_master"] is None
    assert "villano" not in json.dumps(e)


def test_master_se_puede_pasar(m: Mundo) -> None:
    ana, host = m.jugador("Ana"), m.anfitrion()
    assert host.post("/sala/master", json={"uid": _uid(ana)}).status_code == 200
    assert _estado(ana)["soy_master"]
    assert not _estado(host)["soy_master"]
    assert ana.post("/sala/sacar", json={"uid": _uid(host)}).status_code == 409
    assert host.post("/sala/sacar", json={"uid": _uid(ana)}).status_code == 200
    assert _estado(host)["soy_master"]


def test_el_creador_adentro_de_la_partida(m: Mundo) -> None:
    ana = m.jugador("Ana")
    r = ana.get("/app/")
    assert "en-partida.css" in r.text
    assert "Volver a la partida" in r.text
    for ruta in ("/app/app.js", "/app/estilo.css", "/app/en-partida.css"):
        assert ana.get(ruta).status_code == 200
    assert ana.get("/v1/interfaz/catalogo").status_code == 200
    assert ana.get("/v1/interfaz/ficha/clase/fighter").status_code == 200
    r = ana.post("/v1/interfaz/hoja", json={"name": "T", "build": BUILD})
    assert r.json()["edicion"] == "2014"


@pytest.mark.parametrize(
    "malo",
    [
        "",
        "hola",
        "1d20 5",
        "999d6",
        "1d1",
        "1d9999",
        "0d6",
        "d20" * 3,
        "1" * 50,
        "+",
        "²d6",
        "1+" * 12 + "1",
    ],
)
def test_dados_malos(malo: str) -> None:
    with pytest.raises(SalaError):
        tirar(malo)


def test_dados() -> None:
    for _ in range(200):
        t = tirar("2d6 + 3 - 1d4")
        a, b, c = t["detalle"]
        assert t["total"] == sum(a["caras"]) + 3 - sum(c["caras"])
        assert b == {"fijo": 3}
        v = tirar("d20", "ventaja")["detalle"][0]
        assert v["caras"][0] >= v["descartado"]
        d = tirar("1d20+2", "desventaja")["detalle"][0]
        assert d["caras"][0] <= d["descartado"]


def test_datos_quedan_y_archivo_roto_no_se_pisa(m: Mundo, tmp_path: Path) -> None:
    m.jugador("Ana")
    otra = SalaStore(tmp_path / "sala.json")
    assert otra.buscar_usuario("ana") is not None
    assert len(otra.campanas) == 1
    (tmp_path / "sala.json").write_text("{roto", encoding="utf-8")
    assert SalaStore(tmp_path / "sala.json").usuarios == {}
    assert next(iter(tmp_path.glob("sala.roto-*.json"))).read_text(encoding="utf-8") == "{roto"


# ── el panel de quien hostea, con servidores de verdad ───────────────────────

FALSO = """
import sys, time
print("INF Requesting new quick Tunnel on trycloudflare.com... https://api.trycloudflare.com", file=sys.stderr)
print("INF |  https://prueba-dos.trycloudflare.com  |", file=sys.stderr, flush=True)
print("INF Registered tunnel connection connIndex=0", file=sys.stderr, flush=True)
time.sleep(60)
"""


@pytest.fixture
def panel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    # Windows no ejecuta scripts con "#!": ahí el programa falso es un .cmd
    # que llama a Python con el script.
    script = tmp_path / "falso.py"
    script.write_text(FALSO, encoding="utf-8")
    if sys.platform == "win32":
        programa = tmp_path / "falso.cmd"
        programa.write_text(f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
    else:
        programa = tmp_path / "falso"
        programa.write_text(f"#!{sys.executable}\n{FALSO}", encoding="utf-8")
        programa.chmod(0o755)
    monkeypatch.setattr(
        sala_tunel, "conseguir_programa", lambda c, _=None: _con_carpeta(programa, c)
    )
    app = create_app(BridgeState(homebrew_path=tmp_path / "homebrew.json"))
    with TestClient(app, base_url="http://127.0.0.1:8020") as c:
        yield c


def _con_carpeta(programa: Path, carpeta: Path) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    return programa


def _hasta(f: Callable[[], bool]) -> None:
    for _ in range(200):
        if f():
            return
        time.sleep(0.05)
    pytest.fail("no pasó a tiempo")


def test_panel_de_punta_a_punta(panel: TestClient) -> None:
    assert (
        panel.post("/v1/sala/campanas", json={"nombre": "X", "edicion": "2014"}).status_code == 422
    )
    assert (
        panel.put("/v1/sala/anfitrion", json={"nombre": "Martin"}).json()["anfitrion"] == "Martin"
    )
    r = panel.post("/v1/sala/campanas", json={"nombre": "La mina", "edicion": "2014"}).json()
    cid = r["campanas"][0]["id"]
    assert panel.post("/v1/sala/entrar").status_code == 409
    assert panel.post("/v1/sala/abrir", json={"campana": cid}).status_code == 200
    assert panel.post("/v1/sala/abrir", json={"campana": cid}).status_code == 409
    assert panel.delete(f"/v1/sala/campanas/{cid}").status_code == 409
    _hasta(lambda: panel.get("/v1/sala").json()["link"] is not None)
    link = panel.get("/v1/sala").json()["link"]
    assert link.startswith("https://prueba-dos.trycloudflare.com/#invitacion=")
    url = panel.post("/v1/sala/entrar").json()["url"]
    base, pase = url.split("#pase=")
    with httpx.Client(base_url=base, trust_env=False) as yo:
        _hasta(lambda: yo.get("/").status_code == 200)
        assert yo.post("/sala/pase", json={"pase": pase}).status_code == 200
        e = yo.get("/sala/estado").json()
        assert e["soy_master"]
        assert e["url_nat20"] == "http://127.0.0.1:8020/"
        assert panel.post("/v1/sala/cerrar").json()["abierta"] is None
        with pytest.raises(httpx.ConnectError):
            yo.get("/")
    # Se puede volver a abrir, y el pase viejo no sirve.
    assert panel.post("/v1/sala/abrir", json={"campana": cid, "internet": False}).status_code == 200
    assert panel.get("/v1/sala").json()["conexion"]["estado"] == "local"


@pytest.mark.parametrize(
    "cabeceras",
    [
        {"host": "mala.com"},
        {"origin": "https://mala.com"},
        {"origin": "null"},
        {"host": "192.168.0.9:8020"},
    ],
)
def test_panel_solo_desde_esta_pc(panel: TestClient, cabeceras: dict[str, str]) -> None:
    assert panel.get("/v1/sala", headers=cabeceras).status_code == 403


def test_programa_cambiado_no_se_usa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sala_tunel.platform, "system", lambda: "Windows")
    monkeypatch.setattr(sala_tunel.platform, "machine", lambda: "AMD64")
    impostor = tmp_path / "impostor"
    impostor.write_bytes(b"otra cosa")
    monkeypatch.setattr(sala_tunel, "_BASE", tmp_path.as_uri() + "/")
    (tmp_path / "cloudflared-windows-amd64.exe").write_bytes(b"otra cosa")
    with pytest.raises(sala_tunel.TunelError, match="original"):
        sala_tunel.conseguir_programa(tmp_path / "c")
    assert list((tmp_path / "c").iterdir()) == []


def _correr_tunel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, guion: str, espera: float = 30
) -> list[tuple[str, str]]:
    programa = tmp_path / "falso"
    programa.write_text(f"#!{sys.executable}\nimport sys, time\n{guion}", encoding="utf-8")
    programa.chmod(0o755)
    monkeypatch.setattr(
        sala_tunel, "conseguir_programa", lambda c, _=None: _con_carpeta(programa, c)
    )
    monkeypatch.setattr(sala_tunel, "ESPERA", espera)
    avisos: list[tuple[str, str]] = []
    sala_tunel.Tunel(1, tmp_path / "c", lambda e, d: avisos.append((e, d)))._correr()
    return avisos


@pytest.mark.parametrize(
    ("salida", "mensaje"),
    [
        ("status 429 Too Many Requests", "Esperá unos minutos"),
        ("failed to request quick Tunnel: no such host", "Revisá tu conexión"),
        ("panic", "se cerró"),
    ],
)
def test_tunel_que_no_arranca(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, salida: str, mensaje: str
) -> None:
    avisos = _correr_tunel(tmp_path, monkeypatch, f"print({salida!r}, file=sys.stderr)")
    assert avisos[-1][0] == "error"
    assert mensaje in avisos[-1][1]
    assert salida in (tmp_path / "c" / "ultima-falla.txt").read_text(encoding="utf-8")


def test_tunel_prueba_el_otro_camino(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    guion = """
print("https://uno.trycloudflare.com", file=sys.stderr, flush=True)
if "http2" in sys.argv:
    print("Registered tunnel connection", file=sys.stderr, flush=True)
else:
    time.sleep(60)
"""
    avisos = _correr_tunel(tmp_path, monkeypatch, guion, 1.5)
    assert ("lista", "uno.trycloudflare.com") in avisos


def test_tunel_bloqueado_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    avisos = _correr_tunel(tmp_path, monkeypatch, "time.sleep(60)", 0.3)
    assert avisos[-1][0] == "error"
    assert "antivirus" in avisos[-1][1]
    assert "lista" not in {e for e, _ in avisos}


def test_descarga_con_curl_si_python_no_puede(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def sin_certificado(*_: Any, **__: Any) -> None:
        raise OSError("CERTIFICATE_VERIFY_FAILED")

    pedidos: list[list[str]] = []
    monkeypatch.setattr(sala_tunel.urllib.request, "urlopen", sin_certificado)
    monkeypatch.setattr(sala_tunel.shutil, "which", lambda _: "curl")
    monkeypatch.setattr(sala_tunel.subprocess, "run", lambda a, **_: pedidos.append(a))
    sala_tunel._bajar("https://x/y", tmp_path / "y", lambda _: None)
    assert pedidos[0][-1] == "https://x/y"
    assert "--insecure" not in pedidos[0]
    assert "-k" not in pedidos[0]


@pytest.mark.parametrize("falla", ["cortada", "http"])
def test_descarga_cortada_usa_curl(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, falla: str
) -> None:
    class Respuesta(io.BytesIO):
        headers: ClassVar = {"Content-Length": "100"}

        def read(self, n: int | None = -1) -> bytes:
            if falla == "http":
                raise http.client.IncompleteRead(b"")
            return super().read(n)

    pedidos: list[list[str]] = []
    monkeypatch.setattr(sala_tunel.urllib.request, "urlopen", lambda *_, **__: Respuesta(b"poco"))
    monkeypatch.setattr(sala_tunel.shutil, "which", lambda _: "curl")
    monkeypatch.setattr(sala_tunel.subprocess, "run", lambda a, **_: pedidos.append(a))
    sala_tunel._bajar("https://x/y", tmp_path / "y", lambda _: None)
    assert len(pedidos) == 1


def test_archivo_tomado_por_el_antivirus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_text("x", encoding="utf-8")
    original, veces = Path.replace, []

    def tomado(self: Path, destino: Path) -> Path:
        veces.append(1)
        if len(veces) < 3:
            raise PermissionError
        return original(self, destino)

    monkeypatch.setattr(Path, "replace", tomado)
    monkeypatch.setattr(sala_tunel.time, "sleep", lambda _: None)
    sala_tunel._acomodar(a, b)
    assert b.exists()
