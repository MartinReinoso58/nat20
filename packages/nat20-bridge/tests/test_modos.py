"""Modo homebrew (contenido propio), modo edición y selector de edición."""

from pathlib import Path

from fastapi.testclient import TestClient

from nat20_bridge.app import create_app
from nat20_bridge.homebrew import HomebrewStore
from nat20_bridge.state import BridgeState

_BROM = {
    "name": "Brom",
    "build": {
        "species_slug": "human",
        "class_slug": "fighter",
        "level": 3,
        "equipment": ["chain-mail", "longsword"],
    },
}


def _client(tmp_path: Path, edition: str = "2024") -> TestClient:
    return TestClient(
        create_app(BridgeState(homebrew_path=tmp_path / "homebrew.json", default_edition=edition))
    )


# ── Modos ───────────────────────────────────────────────────────────────────


def test_modos_por_defecto_y_se_guardan(tmp_path: Path) -> None:
    client = _client(tmp_path)
    body = client.get("/v1/modos").json()
    assert (body["edicion"], body["homebrew"], body["edicion_contenido"]) == ("2024", True, True)
    client.put("/v1/modos", json={"edicion": "2014", "homebrew": False})
    again = _client(tmp_path).get("/v1/modos").json()
    assert (again["edicion"], again["homebrew"]) == ("2014", False)


def test_edicion_desconocida_es_422(client: TestClient) -> None:
    assert client.put("/v1/modos", json={"edicion": "1989"}).status_code == 422


def test_cambiar_de_edicion_cambia_el_corpus(tmp_path: Path) -> None:
    client = _client(tmp_path)
    assert client.get("/v1/srd/monsters/goblin-warrior").status_code == 200
    client.put("/v1/modos", json={"edicion": "2014"})
    assert client.get("/v1/srd/monsters/goblin-warrior").status_code == 404
    assert client.get("/v1/srd/monsters/goblin").status_code == 200


def test_el_motor_sabe_que_juega_2014_con_contenido_propio(tmp_path: Path) -> None:
    from dnd5e_engine.lib_loader import current_edition

    _client(tmp_path, edition="2014")
    assert current_edition() == "2014"
    _client(tmp_path / "otro")
    assert current_edition() == "2024"


# ── Modo homebrew ───────────────────────────────────────────────────────────


def test_crear_desde_lo_oficial(client: TestClient) -> None:
    resp = client.post(
        "/v1/homebrew/monsters/desde/goblin-warrior",
        json={"nombre": "Goblin Jefe", "cambios": {"hp": 25, "ac": 16}},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["slug"] == "hb-goblin-jefe"
    assert resp.json()["creado_desde"] == "goblin-warrior"
    monster = client.get("/v1/srd/monsters/hb-goblin-jefe").json()
    assert (monster["name"], monster["hp"], monster["ac"]) == ("Goblin Jefe", 25, 16)
    assert monster["provenance"]["source"] == "homebrew"
    # El oficial no cambia.
    assert client.get("/v1/srd/monsters/goblin-warrior").json()["hp"] == 10


def test_crear_desde_algo_que_no_existe_es_404(client: TestClient) -> None:
    resp = client.post("/v1/homebrew/spells/desde/no-existe", json={"nombre": "X"})
    assert resp.status_code == 404


def test_crear_desde_con_cambio_invalido_es_422(client: TestClient) -> None:
    resp = client.post(
        "/v1/homebrew/monsters/desde/goblin-warrior",
        json={"nombre": "Roto", "cambios": {"hp": "muchos"}},
    )
    assert resp.status_code == 422


def test_editar_apagar_y_prender_contenido_propio(client: TestClient) -> None:
    client.post("/v1/homebrew/feats/desde/alert", json={"nombre": "Siempre Atento"})
    resp = client.patch("/v1/homebrew/hb-siempre-atento", json={"cambios": {"description": "Mío"}})
    assert resp.status_code == 200
    assert client.get("/v1/srd/feats/hb-siempre-atento").json()["description"] == "Mío"

    client.patch("/v1/homebrew/hb-siempre-atento", json={"activo": False})
    assert client.get("/v1/srd/feats/hb-siempre-atento").status_code == 404
    [fila] = client.get("/v1/homebrew/detalle").json()["entradas"]
    assert (fila["activo"], fila["en_uso"]) == (False, False)

    client.patch("/v1/homebrew/hb-siempre-atento", json={"activo": True})
    assert client.get("/v1/srd/feats/hb-siempre-atento").status_code == 200
    assert client.patch("/v1/homebrew/hb-nada", json={"activo": True}).status_code == 404


def test_apagar_el_modo_homebrew_oculta_todo_sin_borrar(client: TestClient) -> None:
    client.post("/v1/homebrew/monsters/desde/goblin-warrior", json={"nombre": "Goblin Jefe"})
    client.put("/v1/modos", json={"homebrew": False})
    assert client.get("/v1/srd/monsters/hb-goblin-jefe").status_code == 404
    assert client.get("/v1/modos").json()["contenido_propio"] == 1
    client.put("/v1/modos", json={"homebrew": True})
    assert client.get("/v1/srd/monsters/hb-goblin-jefe").status_code == 200


def test_contenido_propio_por_edicion(tmp_path: Path) -> None:
    client = _client(tmp_path)
    client.post(
        "/v1/homebrew/monsters/desde/goblin-warrior",
        json={"nombre": "Goblin 2024", "edicion": "2024"},
    )
    client.put("/v1/modos", json={"edicion": "2014"})
    assert client.get("/v1/srd/monsters/hb-goblin-2024").status_code == 404
    client.post(
        "/v1/homebrew/monsters/desde/goblin", json={"nombre": "Goblin Viejo", "edicion": "2014"}
    )
    assert client.get("/v1/srd/monsters/hb-goblin-viejo").status_code == 200
    client.patch("/v1/homebrew/hb-goblin-2024", json={"edicion": "ambas"})
    assert client.get("/v1/srd/monsters/hb-goblin-2024").status_code == 200
    assert client.patch("/v1/homebrew/hb-goblin-2024", json={"edicion": "3.5"}).status_code == 422


def test_monstruo_propio_pelea(client: TestClient) -> None:
    client.post(
        "/v1/homebrew/monsters/desde/goblin-warrior",
        json={"nombre": "Goblin Jefe", "cambios": {"hp": 33}},
    )
    resp = client.post(
        "/v1/combat", json={"seed": 3, "party": [_BROM], "monsters": ["hb-goblin-jefe"]}
    )
    assert resp.status_code == 200, resp.text
    view = client.get(f"/v1/combat/{resp.json()['combat_id']}").json()
    [row] = [r for r in view["order"] if r["entity_id"] == "mon:hb-goblin-jefe-1"]
    assert row["hp"] == 33


def test_archivo_viejo_de_homebrew_sigue_andando(tmp_path: Path) -> None:
    store = HomebrewStore(tmp_path / "homebrew.json")
    client = _client(tmp_path)
    raw = client.get("/v1/srd/items/longsword").json()
    raw["slug"] = "hb-vieja"
    store.add("items", raw)
    # Formato anterior: sin activo ni edicion.
    import json

    data = json.loads((tmp_path / "homebrew.json").read_text(encoding="utf-8"))
    data["hb-vieja"] = {"category": "items", "raw": data["hb-vieja"]["raw"]}
    (tmp_path / "homebrew.json").write_text(json.dumps(data))
    reloaded = HomebrewStore(tmp_path / "homebrew.json")
    assert reloaded.resumen("hb-vieja")["activo"] is True
    assert reloaded.resumen("hb-vieja")["edicion"] == "ambas"


# ── Modo edición: contenido oficial ─────────────────────────────────────────


def test_editar_un_monstruo_oficial_y_volver_al_libro(client: TestClient) -> None:
    resp = client.put(
        "/v1/ediciones/monsters/goblin-warrior", json={"cambios": {"hp": 20}, "nota": "mesa"}
    )
    assert resp.status_code == 200, resp.text
    assert client.get("/v1/srd/monsters/goblin-warrior").json()["hp"] == 20
    comparar = client.get("/v1/ediciones/monsters/goblin-warrior").json()
    assert (comparar["oficial"]["hp"], comparar["editada"]["hp"]) == (10, 20)

    # Los cambios se suman.
    client.put("/v1/ediciones/monsters/goblin-warrior", json={"cambios": {"ac": 17}})
    goblin = client.get("/v1/srd/monsters/goblin-warrior").json()
    assert (goblin["hp"], goblin["ac"]) == (20, 17)

    assert client.delete("/v1/ediciones/monsters/goblin-warrior").status_code == 204
    goblin = client.get("/v1/srd/monsters/goblin-warrior").json()
    assert (goblin["hp"], goblin["ac"]) == (10, 15)
    assert client.delete("/v1/ediciones/monsters/goblin-warrior").status_code == 404


def test_editar_mandando_la_entrada_entera(client: TestClient) -> None:
    entrada = client.get("/v1/srd/items/longsword").json()
    entrada["name"] = "Espada larga"
    resp = client.put("/v1/ediciones/items/longsword", json={"entrada": entrada})
    assert resp.status_code == 200
    assert resp.json()["parche"] == {"name": "Espada larga"}


def test_edicion_invalida_o_inexistente(client: TestClient) -> None:
    put = client.put
    assert (
        put("/v1/ediciones/monsters/goblin-warrior", json={"cambios": {"hp": "x"}}).status_code
        == 422
    )
    assert (
        put("/v1/ediciones/monsters/goblin-warrior", json={"cambios": {"slug": "y"}}).status_code
        == 422
    )
    assert put("/v1/ediciones/monsters/no-existe", json={"cambios": {"hp": 1}}).status_code == 404
    assert put("/v1/ediciones/nada/goblin", json={"cambios": {"hp": 1}}).status_code == 404
    assert put("/v1/ediciones/monsters/goblin-warrior", json={}).status_code == 422


def test_apagar_una_edicion_o_el_modo(client: TestClient) -> None:
    client.put("/v1/ediciones/monsters/goblin-warrior", json={"cambios": {"hp": 20}})
    client.patch("/v1/ediciones/monsters/goblin-warrior", json={"activo": False})
    assert client.get("/v1/srd/monsters/goblin-warrior").json()["hp"] == 10
    client.patch("/v1/ediciones/monsters/goblin-warrior", json={"activo": True})
    assert client.get("/v1/srd/monsters/goblin-warrior").json()["hp"] == 20
    client.put("/v1/modos", json={"edicion_contenido": False})
    assert client.get("/v1/srd/monsters/goblin-warrior").json()["hp"] == 10


def test_las_ediciones_son_por_edicion_de_reglas(tmp_path: Path) -> None:
    client = _client(tmp_path)
    client.put("/v1/modos", json={"edicion": "2014"})
    client.put("/v1/ediciones/monsters/goblin", json={"cambios": {"hp": 3}})
    assert client.get("/v1/srd/monsters/goblin").json()["hp"] == 3
    [fila] = client.get("/v1/ediciones").json()["ediciones"]
    assert fila["edicion"] == "2014"
    client.put("/v1/modos", json={"edicion": "2024"})
    assert client.get("/v1/ediciones?edicion=2024").json()["ediciones"] == []


def test_monstruo_oficial_editado_pelea_con_los_cambios(client: TestClient) -> None:
    client.put("/v1/ediciones/monsters/goblin-warrior", json={"cambios": {"hp": 44}})
    resp = client.post(
        "/v1/combat", json={"seed": 3, "party": [_BROM], "monsters": ["goblin-warrior"]}
    )
    view = client.get(f"/v1/combat/{resp.json()['combat_id']}").json()
    [row] = [r for r in view["order"] if r["entity_id"] == "mon:goblin-warrior-1"]
    assert row["hp"] == 44


def test_una_armadura_editada_la_ve_el_personaje(client: TestClient) -> None:
    client.put("/v1/ediciones/items/chain-mail", json={"cambios": {"base_ac": 18}})
    body = client.post("/v1/party/validate", json=_BROM).json()
    assert body["member"]["ac"] == 18


# ── Modo edición: personajes ────────────────────────────────────────────────


def test_ajustes_a_mano_del_personaje(client: TestClient) -> None:
    oficial = client.post("/v1/party/validate", json=_BROM).json()["member"]
    ajustado = client.post(
        "/v1/party/validate",
        json=_BROM
        | {
            "ajustes": {
                "hp_max": 50,
                "ac": 20,
                "base_speed": 40,
                "damage_resistances": ["fire"],
                "nota": "anillo de la campaña",
            }
        },
    ).json()["member"]
    assert (ajustado["hp_max"], ajustado["hp_current"], ajustado["ac"]) == (50, 50, 20)
    assert ajustado["base_speed"] == 40
    assert "fire" in ajustado["damage_resistances"]
    assert oficial["hp_max"] != 50


def test_ajustes_respetan_pg_actuales(client: TestClient) -> None:
    body = client.post(
        "/v1/party/validate", json=_BROM | {"hp_current": 7, "ajustes": {"hp_max": 50}}
    ).json()
    assert (body["member"]["hp_current"], body["member"]["hp_max"]) == (7, 50)


def test_ajustes_ignorados_con_el_modo_apagado(client: TestClient) -> None:
    client.put("/v1/modos", json={"edicion_contenido": False})
    body = client.post("/v1/party/validate", json=_BROM | {"ajustes": {"ac": 25}}).json()
    assert body["member"]["ac"] != 25


def test_ajustes_en_combate(client: TestClient) -> None:
    resp = client.post(
        "/v1/combat",
        json={
            "seed": 3,
            "party": [_BROM | {"ajustes": {"hp_max": 77}}],
            "monsters": ["goblin-warrior"],
        },
    )
    view = client.get(f"/v1/combat/{resp.json()['combat_id']}").json()
    [row] = [r for r in view["order"] if r["entity_id"] == "char:brom"]
    assert row["hp"] == 77


def test_ajustes_invalidos_son_422(client: TestClient) -> None:
    resp = client.post("/v1/party/validate", json=_BROM | {"ajustes": {"hp_max": 0}})
    assert resp.status_code == 422


def test_una_criatura_de_invocacion_sola_es_422(client: TestClient) -> None:
    resp = client.post(
        "/v1/combat", json={"seed": 1, "party": [_BROM], "monsters": ["giant-insect"]}
    )
    assert resp.status_code == 422
    assert "summoned" in resp.json()["detail"]
