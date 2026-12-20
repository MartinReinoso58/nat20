"""La interfaz web: página servida en "/", catálogo, elecciones, hoja y personajes."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nat20_bridge.app import create_app
from nat20_bridge.state import BridgeState


@pytest.fixture
def c2014(tmp_path: Path) -> TestClient:
    state = BridgeState(homebrew_path=tmp_path / "homebrew.json", default_edition="2014")
    return TestClient(create_app(state))


def test_sirve_la_pagina(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "Nat20" in r.text
    assert client.get("/app.js").status_code == 200
    # Las rutas /v1 siguen andando con la página montada en "/".
    assert client.get("/v1/health").status_code == 200


def test_catalogo_en_espanol(c2014: TestClient) -> None:
    cat = c2014.get("/v1/interfaz/catalogo").json()
    assert cat["edicion"] == "2014"
    clases = {c["slug"]: c for c in cat["clases"]}
    assert clases["fighter"]["nombre"] == "Guerrero"
    assert clases["fighter"]["nivel_subclase"] == 3
    assert any(s["slug"] == "champion" for s in clases["fighter"]["subclases"])
    assert "artificer" in clases
    assert any(h["nombre"] == "Atletismo" for h in cat["habilidades"])
    assert cat["armas"] and cat["armaduras"] and cat["conjuros"]


def test_elecciones_de_semielfo_picaro(c2014: TestClient) -> None:
    body = {"species_slug": "half-elf", "classes": {"rogue": 4}}
    r = c2014.post("/v1/interfaz/elecciones", json=body).json()
    titulos = [e["titulo"] for e in r["elecciones"]]
    assert "Semielfo: habilidades" in titulos
    assert any("pericia" in t for t in titulos)
    picaro = next(e for e in r["elecciones"] if e["titulo"] == "Pícaro: habilidades")
    assert picaro["cantidad"] == 4
    assert [m["id"] for m in r["mejoras"]] == ["asi:rogue:4"]
    assert r["puntos_raza"] == {"puntos": 2, "tope": 1, "fijos": {"cha": 2}}


def test_elecciones_media_dote_pide_caracteristica(c2014: TestClient) -> None:
    body = {
        "species_slug": "human",
        "classes": {"fighter": 4},
        "selected_choices": ["feat:fighter:4:resilient"],
    }
    r = c2014.post("/v1/interfaz/elecciones", json=body).json()
    assert any(e["id"] == "feat-ability:resilient" for e in r["elecciones"])


def test_hoja_con_bonos_y_ataques(c2014: TestClient) -> None:
    req = {
        "name": "Brom",
        "build": {
            "species_slug": "hill-dwarf",
            "classes": {"fighter": 5},
            "ability_scores": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8},
            "selected_choices": ["skill:athletics", "skill:perception", "defense"],
            "equipment": ["chain-mail", "longsword", "shield"],
        },
    }
    h = c2014.post("/v1/interfaz/hoja", json=req).json()
    assert h["member"]["ac"] == 19  # 16 cota + 2 escudo + 1 Defensa
    # Guerrero 5 con CON 15: 44, más la Dureza enana (+1 por nivel).
    assert h["member"]["hp_max"] == 49
    assert h["bono_competencia"] == 3
    atletismo = next(x for x in h["habilidades"] if x["slug"] == "athletics")
    assert atletismo["bono"] == 2 + 3 and atletismo["competente"]
    espada = h["ataques"][0]
    assert espada["bono"] == 5 and espada["danio"].startswith("1d8+2")
    assert any(r["nombre"] == "Ataque Adicional" for r in h["rasgos"])


def test_hoja_rechaza_construccion_invalida(c2014: TestClient) -> None:
    req = {
        "build": {"species_slug": "human", "classes": {"fighter": 2}, "subclass_slug": "champion"}
    }
    r = c2014.post("/v1/interfaz/hoja", json=req)
    assert r.status_code == 422


def test_personajes_guardar_leer_borrar(tmp_path: Path) -> None:
    state = BridgeState(homebrew_path=tmp_path / "homebrew.json")
    c = TestClient(create_app(state))
    nuevo = c.post(
        "/v1/personajes", json={"nombre": "Ana", "edicion": "2014", "datos": {"x": 1}}
    ).json()
    pid = nuevo["id"]
    assert c.get(f"/v1/personajes/{pid}").json()["datos"] == {"x": 1}
    c.put(f"/v1/personajes/{pid}", json={"nombre": "Ana B", "datos": {"x": 2}})
    assert c.get("/v1/personajes").json()["personajes"][0]["nombre"] == "Ana B"
    # Sobrevive a reiniciar el bridge.
    c2 = TestClient(create_app(BridgeState(homebrew_path=tmp_path / "homebrew.json")))
    assert c2.get(f"/v1/personajes/{pid}").json()["datos"] == {"x": 2}
    assert c2.delete(f"/v1/personajes/{pid}").status_code == 204
    assert c2.get(f"/v1/personajes/{pid}").status_code == 404
    assert c2.get("/v1/personajes/../etc").status_code == 404
