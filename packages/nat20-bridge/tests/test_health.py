from importlib.metadata import version

from fastapi.testclient import TestClient


def test_health_reports_versions(client: TestClient) -> None:
    resp = client.get("/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"bridge", "engine", "data", "huella"}
    assert len(body.pop("huella")) == 16
    assert body == {
        "bridge": version("nat20-bridge"),
        "engine": version("dnd5e-engine"),
        "data": version("dnd5e-srd-data"),
    }


def test_apagar_pide_la_clave(client: TestClient) -> None:
    assert client.post("/v1/apagar").status_code == 403
    assert client.post("/v1/apagar", headers={"x-nat20-clave": "mal"}).status_code == 403


def test_las_paginas_no_quedan_viejas_en_el_navegador(client: TestClient) -> None:
    r = client.get("/app.js")
    assert r.headers.get("cache-control") == "no-cache"
    assert "cache-control" not in client.get("/v1/health").headers
