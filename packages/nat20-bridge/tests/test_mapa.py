"""El mapa de combate: geometría pura y reglas en la partida online."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from nat20_bridge import mapa as geo
from tests.test_sala import PJ, Mundo, _estado, _uid

PNG = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

# ── geometría ───────────────────────────────────────────────────────────────


def test_las_paredes_tapan_la_vista_y_el_vidrio_no() -> None:
    pared = [{"tipo": "pared", "x1": 3, "y1": 0, "x2": 3, "y2": 10}]
    vidrio = [{"tipo": "vidrio", "x1": 3, "y1": 0, "x2": 3, "y2": 10}]
    ojo = [(1.5, 1.5)]
    assert (5, 1) not in geo.visibles(ojo, 10, 10, pared)
    assert (2, 1) in geo.visibles(ojo, 10, 10, pared)
    assert (5, 1) in geo.visibles(ojo, 10, 10, vidrio)
    # El vidrio no deja pasar.
    assert not geo.libre((1.5, 1.5), (5.5, 1.5), geo.segmentos(vidrio, "paso"))


def test_puerta_abierta_deja_ver_y_pasar() -> None:
    puerta = {"tipo": "puerta", "x1": 3, "y1": 0, "x2": 3, "y2": 10, "abierta": False}
    assert not geo.libre((1.5, 1.5), (5.5, 1.5), geo.segmentos([puerta], "vista"))
    puerta["abierta"] = True
    assert geo.libre((1.5, 1.5), (5.5, 1.5), geo.segmentos([puerta], "vista"))


def test_la_niebla_acorta_la_vista() -> None:
    vistas = geo.visibles([(0.5, 0.5)], 20, 1, [], alcance=6)
    assert (6, 0) in vistas
    assert (8, 0) not in vistas


def test_distancias_de_5e() -> None:
    a = {"x": 0, "y": 0, "tam": 1}
    b = {"x": 3, "y": 2, "tam": 1}
    assert geo.pies_entre(a, b) == 15  # la diagonal cuenta 5
    grande = {"x": 1, "y": 0, "tam": 2}
    assert geo.pies_entre(a, grande) == 5


def test_areas() -> None:
    bola = geo.area("circulo", (0, 0), (10, 10), 4, 1, 20, 20)
    assert (10, 10) in bola and (13, 10) in bola and (15, 10) not in bola
    cono = geo.area("cono", (0.5, 5.5), (10.5, 5.5), 3, 1, 20, 20)
    assert (2, 5) in cono and (3, 4) in cono and (1, 3) not in cono and (5, 5) not in cono
    linea = geo.area("linea", (0.5, 0.5), (10.5, 0.5), 6, 1, 20, 20)
    assert (6, 0) in linea and (7, 0) not in linea and (3, 1) not in linea
    cubo = geo.area("cubo", (0, 0), (5, 5), 2, 1, 20, 20)
    assert cubo == {(4, 4), (5, 4), (4, 5), (5, 5)}


def test_el_area_no_pasa_paredes() -> None:
    pared = [{"tipo": "pared", "x1": 12, "y1": 0, "x2": 12, "y2": 20}]
    bola = geo.area("circulo", (0, 0), (10, 10), 4, 1, 20, 20)
    efecto = geo.con_efecto(bola, (10, 10), pared)
    assert (11, 10) in efecto and (13, 10) not in efecto


# ── en la partida ───────────────────────────────────────────────────────────


def _con_personaje(m: Mundo, nombre: str) -> tuple[TestClient, str]:
    c = m.jugador(nombre)
    pid = c.post("/v1/personajes", json=PJ | {"nombre": nombre}).json()["id"]
    assert c.put("/sala/mesa", json={"pid": pid}).status_code == 200
    return c, _uid(c)


def _mapa(c: TestClient) -> dict[str, Any]:
    return _estado(c)["mapa"]


@pytest.fixture
def mesa(tmp_path: Path) -> tuple[Mundo, TestClient, TestClient, str]:
    m = Mundo(tmp_path)
    dm = m.anfitrion()
    jugador, uid = _con_personaje(m, "Ana")
    return m, dm, jugador, uid


def test_paredes_invisibles_no_se_ven_pero_frenan(
    mesa: tuple[Mundo, TestClient, TestClient, str],
) -> None:
    _m, dm, jug, uid = mesa
    r = dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 1, "y": 1})
    assert r.status_code == 200, r.text
    fid = r.json()["id"]
    assert (
        dm.post(
            "/sala/mapa/paredes", json={"tipo": "invisible", "x1": 3, "y1": 0, "x2": 3, "y2": 20}
        ).status_code
        == 200
    )
    assert (
        dm.post(
            "/sala/mapa/paredes", json={"tipo": "pared", "x1": 0, "y1": 5, "x2": 3, "y2": 5}
        ).status_code
        == 200
    )
    # El máster ve las dos; el jugador solo la común.
    assert len(_mapa(dm)["paredes"]) == 2
    assert [p["tipo"] for p in _mapa(jug)["paredes"]] == ["pared"]
    # Y no puede pasar.
    r = jug.patch(f"/sala/mapa/fichas/{fid}", json={"x": 5, "y": 1})
    assert r.status_code == 409 and "impide" in r.json()["detail"]
    assert jug.patch(f"/sala/mapa/fichas/{fid}", json={"x": 2, "y": 2}).status_code == 200


def test_enemigos_detras_de_la_pared_no_le_llegan_al_jugador(
    mesa: tuple[Mundo, TestClient, TestClient, str],
) -> None:
    _m, dm, jug, uid = mesa
    dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 1, "y": 1})
    dm.post("/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": 6, "y": 1})
    dm.post(
        "/sala/mapa/fichas",
        json={"tipo": "otro", "nombre": "Trampa", "x": 2, "y": 2, "oculto": True},
    )
    assert len(_mapa(jug)["fichas"]) == 2  # el goblin se ve, la trampa oculta no
    dm.post("/sala/mapa/paredes", json={"tipo": "pared", "x1": 4, "y1": 0, "x2": 4, "y2": 20})
    nombres = [f["nombre"] for f in _mapa(jug)["fichas"]]
    assert nombres == ["Ana"]
    assert len(_mapa(dm)["fichas"]) == 3
    # Los PG del enemigo no le llegan al jugador: solo cómo está.
    dm.delete(f"/sala/mapa/paredes/{_mapa(dm)['paredes'][0]['id']}")
    goblin = next(f for f in _mapa(jug)["fichas"] if f["tipo"] == "monstruo")
    assert goblin["pg"] is None and goblin["salud"] == "Sin heridas"
    assert _mapa(jug)["vision"] is not None


def test_turnos_y_movimiento(mesa: tuple[Mundo, TestClient, TestClient, str]) -> None:
    _m, dm, jug, uid = mesa
    fid = dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 0, "y": 0}).json()["id"]
    dm.post("/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": 15, "y": 0})
    assert jug.post("/sala/mapa/combate").status_code == 403  # lo empieza el máster
    assert dm.post("/sala/mapa/combate").status_code == 200
    estado = _mapa(dm)
    turno = estado["combate"]["turno_de"]
    if turno != fid:
        assert jug.patch(f"/sala/mapa/fichas/{fid}", json={"x": 1, "y": 0}).status_code == 409
        assert dm.post("/sala/mapa/combate/turno").status_code == 200
    assert _mapa(dm)["combate"]["turno_de"] == fid
    # 30 pies de velocidad: 6 casillas, no 7.
    assert jug.patch(f"/sala/mapa/fichas/{fid}", json={"x": 7, "y": 0}).status_code == 409
    assert jug.patch(f"/sala/mapa/fichas/{fid}", json={"x": 6, "y": 0}).json()["pies"] == 30
    assert jug.post(f"/sala/mapa/fichas/{fid}/correr").status_code == 200
    assert jug.patch(f"/sala/mapa/fichas/{fid}", json={"x": 12, "y": 0}).status_code == 200
    assert jug.post("/sala/mapa/combate/turno").status_code == 200


def test_atacar_desde_la_botonera(mesa: tuple[Mundo, TestClient, TestClient, str]) -> None:
    _m, dm, jug, uid = mesa
    fid = dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 0, "y": 0}).json()["id"]
    gob = dm.post(
        "/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": 1, "y": 0}
    ).json()["id"]
    acciones = jug.get(f"/sala/mapa/fichas/{fid}/acciones").json()["acciones"]
    espada = next(a for a in acciones if a["id"] == "arma:longsword")
    assert (
        espada["tipo"] == "ataque" and espada["bono"] == 5
    )  # humano 2014: Fuerza 16 (+3) y competencia +2
    golpes = 0
    for _ in range(30):
        r = jug.post(
            f"/sala/mapa/fichas/{fid}/actuar", json={"accion": espada["id"], "objetivos": [gob]}
        )
        assert r.status_code == 200, r.text
        golpes += "pega" in r.json()["lineas"][0]
    assert golpes > 0
    goblin = next(f for f in _mapa(dm)["fichas"] if f["id"] == gob)
    assert goblin["pg"] == 0
    # El registro lo cuenta.
    assert any(f["tipo"] == "accion" for f in _estado(jug)["registro"])
    # Lejos no llega.
    lejos = dm.post(
        "/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": 10, "y": 0}
    ).json()["id"]
    r = jug.post(
        f"/sala/mapa/fichas/{fid}/actuar", json={"accion": espada["id"], "objetivos": [lejos]}
    )
    assert r.status_code == 409 and "alcance" in r.json()["detail"]


def test_conjuro_de_area_marca_la_zona(
    mesa: tuple[Mundo, TestClient, TestClient, str], tmp_path: Path
) -> None:
    _m, dm, jug, uid = mesa
    mago = PJ | {
        "nombre": "Merlina",
        "datos": {
            "build": {**PJ["datos"]["build"], "classes": {"wizard": 5}},  # type: ignore[index]
            "conjuros": ["fireball", "fire-bolt"],
        },
    }
    pid = jug.post("/v1/personajes", json=mago).json()["id"]
    assert jug.put("/sala/mesa", json={"pid": pid}).status_code == 200
    fid = dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 0, "y": 0}).json()["id"]
    for x in (10, 11):
        dm.post("/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": x, "y": 10})
    acciones = {a["id"]: a for a in jug.get(f"/sala/mapa/fichas/{fid}/acciones").json()["acciones"]}
    bola = acciones["conjuro:fireball"]
    assert bola["area"] == {"forma": "circulo", "pies": 20, "ancho": 5}
    assert bola["tipo"] == "salvacion" and bola["salvacion"] == "dex"
    assert acciones["conjuro:fire-bolt"]["danio"].startswith("2d10")  # truco de nivel 5
    r = jug.post(
        f"/sala/mapa/fichas/{fid}/actuar",
        json={"accion": "conjuro:fireball", "punto": {"x": 11, "y": 10.5}},
    )
    assert r.status_code == 200, r.text
    assert len(r.json()["lineas"]) == 2
    zonas = _mapa(jug)["zonas"]
    assert len(zonas) == 1 and zonas[0]["forma"] == "circulo"


def test_clima_imagen_y_permisos(mesa: tuple[Mundo, TestClient, TestClient, str]) -> None:
    _m, dm, jug, _ = mesa
    assert jug.put("/sala/mapa/clima", json={"tipo": "niebla"}).status_code == 403
    assert dm.put("/sala/mapa/clima", json={"tipo": "niebla"}).status_code == 200
    assert _mapa(jug)["clima"]["vision"] == 30
    assert dm.put("/sala/mapa/imagen", json={"imagen": PNG}).status_code == 200
    assert jug.get("/sala/mapa/imagen").status_code == 200
    assert (
        dm.put("/sala/mapa/imagen", json={"imagen": "data:text/html;base64,PGI+"}).status_code
        == 422
    )
    assert (
        jug.post(
            "/sala/mapa/paredes", json={"tipo": "pared", "x1": 0, "y1": 0, "x2": 1, "y2": 0}
        ).status_code
        == 403
    )
    assert dm.patch("/sala/mapa", json={"cols": 12, "filas": 8}).status_code == 200
    assert (_mapa(jug)["cols"], _mapa(jug)["filas"]) == (12, 8)


def test_solo_paginas_de_esta_pc(tmp_path: Path) -> None:
    from nat20_bridge.app import create_app
    from nat20_bridge.state import BridgeState

    app = create_app(BridgeState(homebrew_path=tmp_path / "hb.json"))
    c = TestClient(app, base_url="http://127.0.0.1:8020")
    ajena = c.get("/v1/personajes", headers={"origin": "https://pagina-cualquiera.example"})
    assert ajena.status_code == 403
    assert "access-control-allow-origin" not in ajena.headers
    borrar = c.delete("/v1/personajes/x", headers={"origin": "https://pagina-cualquiera.example"})
    assert borrar.status_code == 403
    # La interfaz misma y SillyTavern en localhost, sí.
    for origen in ("http://127.0.0.1:8020", "http://localhost:8000"):
        r = c.get("/v1/personajes", headers={"origin": origen})
        assert r.status_code == 200
        assert r.headers["access-control-allow-origin"] == origen
    assert c.get("/v1/personajes").status_code == 200  # sin Origin (curl, pruebas)


def test_arreglos_del_hilo_de_pruebas(mesa: tuple[Mundo, TestClient, TestClient, str]) -> None:
    _m, dm, jug, uid = mesa
    dm.post("/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": 6, "y": 1})
    oculto = dm.post(
        "/sala/mapa/fichas",
        json={"tipo": "otro", "nombre": "Emboscada", "x": 9, "y": 9, "oculto": True},
    ).json()["id"]
    # 26: sin ficha no ve enemigos.
    assert [f["tipo"] for f in _mapa(jug)["fichas"]] == []
    fid = dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 1, "y": 1}).json()["id"]
    assert jug.delete(f"/sala/mapa/fichas/{fid}").status_code == 403
    # 27: el registro no nombra a la ficha oculta para el jugador.
    assert dm.post("/sala/mapa/combate").status_code == 200
    textos = " ".join(f.get("texto", "") for f in _estado(jug)["registro"])
    assert "Emboscada" not in textos
    assert "Emboscada" in " ".join(f.get("texto", "") for f in _estado(dm)["registro"])
    # 28: una ficha nueva entra al orden.
    nuevo = dm.post(
        "/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": 3, "y": 8}
    ).json()["id"]
    assert nuevo in _mapa(dm)["combate"]["orden"]
    # 29: si se saca la que tiene el turno, la siguiente arranca con 0 pies movidos.
    turno = _mapa(dm)["combate"]["turno_de"]
    dm.delete(f"/sala/mapa/fichas/{turno}")
    sigue = _mapa(dm)["combate"]["turno_de"]
    assert next(f for f in _mapa(dm)["fichas"] if f["id"] == sigue)["movido"] == 0
    # Al levantarse de la mesa, su ficha sale del mapa.
    if fid != turno:
        assert jug.delete("/sala/mesa").status_code == 200
        assert all(f["id"] != fid for f in _mapa(dm)["fichas"])
    assert oculto in {f["id"] for f in _mapa(dm)["fichas"]} or oculto == turno


def test_alcances_y_proyectil(mesa: tuple[Mundo, TestClient, TestClient, str]) -> None:
    _m, dm, jug, uid = mesa
    mago = PJ | {
        "nombre": "Merlina",
        "datos": {
            "build": {
                **PJ["datos"]["build"],
                "classes": {"wizard": 3},
                "equipment": ["longbow", "javelin", "glaive"],
            },  # type: ignore[index]
            "conjuros": ["magic-missile"],
        },
    }
    pid = jug.post("/v1/personajes", json=mago).json()["id"]
    jug.put("/sala/mesa", json={"pid": pid})
    fid = dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 0, "y": 0}).json()["id"]
    gob = dm.post(
        "/sala/mapa/fichas", json={"tipo": "otro", "nombre": "Muñeco", "pg": 200, "x": 4, "y": 0}
    ).json()["id"]
    acciones = {a["id"]: a for a in jug.get(f"/sala/mapa/fichas/{fid}/acciones").json()["acciones"]}
    assert acciones["arma:longbow"]["alcance"] == 150
    assert acciones["arma:javelin"]["alcance"] == 30
    assert acciones["arma:glaive"]["alcance"] == 10
    r = jug.post(
        f"/sala/mapa/fichas/{fid}/actuar",
        json={"accion": "conjuro:magic-missile", "objetivos": [gob, gob]},
    )
    assert r.status_code == 200, r.text
    assert len(r.json()["lineas"]) == 1  # el mismo blanco repetido cuenta una vez
    pg = next(f for f in _mapa(dm)["fichas"] if f["id"] == gob)["pg"]
    assert 200 - 15 <= pg <= 200 - 6  # tres dardos de 1d4+1


def test_un_area_no_delata_a_los_ocultos(mesa: tuple[Mundo, TestClient, TestClient, str]) -> None:
    _m, dm, jug, uid = mesa
    mago = PJ | {
        "nombre": "Zoe",
        "datos": {
            "build": {**PJ["datos"]["build"], "classes": {"wizard": 5}},
            "conjuros": ["fireball"],
        },
    }  # type: ignore[index]
    fid = dm.post("/sala/mapa/fichas", json={"tipo": "pj", "de": uid, "x": 0, "y": 0}).json()["id"]
    jug.put("/sala/mesa", json={"pid": jug.post("/v1/personajes", json=mago).json()["id"]})
    assert next(f for f in _mapa(dm)["fichas"] if f["id"] == fid)["nombre"] == "Zoe"
    dm.post(
        "/sala/mapa/fichas",
        json={"tipo": "otro", "nombre": "Emboscada", "x": 10, "y": 10, "oculto": True},
    )
    dm.post("/sala/mapa/fichas", json={"tipo": "monstruo", "slug": "goblin", "x": 11, "y": 10})
    r = jug.post(
        f"/sala/mapa/fichas/{fid}/actuar",
        json={"accion": "conjuro:fireball", "punto": {"x": 11, "y": 10.5}},
    )
    assert r.status_code == 200, r.text
    assert "Emboscada" not in str(r.json())
    assert "Emboscada" not in str(_estado(jug)["registro"])
    assert "Emboscada" in str(_estado(dm)["registro"])


@pytest.mark.parametrize(
    ("edicion", "slug", "accion", "bono", "cd"),
    [
        ("2014", "horned-devil", "Arrojar llama", 7, None),
        ("2014", "lich", "Toque paralizante", 12, None),
        ("2014", "swarm-of-bats", "Mordiscos", 4, None),
        ("2014", "cat", "Garras", 0, None),
        ("2024", "violet-fungus", "Toque putrefacto", 2, None),
        ("2024", "adult-blue-dragon", "Aliento de relámpago", None, 19),
        ("2024", "rust-monster", "Antenas", None, 11),
    ],
)
def test_bono_y_cd_de_monstruos_como_el_motor(
    tmp_path: Path, edicion: str, slug: str, accion: str, bono: int | None, cd: int | None
) -> None:
    from nat20_bridge.acciones_mapa import acciones_de_monstruo
    from nat20_bridge.app import create_app
    from nat20_bridge.state import BridgeState

    st = BridgeState(homebrew_path=tmp_path / "h.json", default_edition=edicion)
    create_app(st)
    assert st.loader is not None
    a = next(x for x in acciones_de_monstruo(slug, st.loader) if x["nombre"] == accion)
    assert a.get("bono") == bono and a.get("cd") == cd
