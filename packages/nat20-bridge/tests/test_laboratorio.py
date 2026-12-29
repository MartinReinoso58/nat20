"""El laboratorio de pruebas: simulaciones repetidas y combate a la vista."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from nat20_bridge.app import create_app
from nat20_bridge.narrar_es import narrar
from nat20_bridge.state import BridgeState

GUERRERO: dict[str, Any] = {
    "nombre": "Tordek",
    "datos": {
        "build": {
            "species_slug": "hill-dwarf",
            "classes": {"fighter": 5},
            "subclass_slug": "champion",
            "background_slug": "soldier",
            "ability_scores": {"str": 16, "dex": 12, "con": 14, "int": 10, "wis": 10, "cha": 8},
            "equipment": ["longsword", "chain-mail", "shield"],
            "attuned_items": [],
        },
        "_tokens": ["skill:acrobatics", "skill:history", "defense"],
        "conjuros": [],
    },
}
MAGA: dict[str, Any] = {
    "nombre": "Merlina",
    "datos": {
        "build": {
            "species_slug": "high-elf",
            "classes": {"wizard": 5},
            "background_slug": "sage",
            "ability_scores": {"str": 8, "dex": 14, "con": 14, "int": 16, "wis": 12, "cha": 10},
            "equipment": ["quarterstaff"],
            "attuned_items": [],
        },
        "_tokens": ["skill:arcana", "skill:investigation"],
        "conjuros": ["fire-bolt", "magic-missile", "shield", "fireball"],
    },
}


@pytest.fixture
def lab(tmp_path: Path) -> TestClient:
    state = BridgeState(homebrew_path=tmp_path / "homebrew.json", default_edition="2014")
    return TestClient(create_app(state))


def test_lista_de_monstruos(lab: TestClient) -> None:
    filas = lab.get("/v1/laboratorio/monstruos").json()
    goblin = next(f for f in filas if f["slug"] == "goblin")
    assert goblin["vd"] == "1/4"
    assert goblin["pg"] > 0 and goblin["ca"] > 0


def test_simular_da_estadisticas(lab: TestClient) -> None:
    body = {
        "personajes": [GUERRERO, MAGA],
        "monstruos": [{"slug": "goblin", "cantidad": 3}],
        "veces": 10,
        "semilla": 7,
    }
    r = lab.post("/v1/laboratorio/simular", json=body)
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["veces"] == 10
    assert res["victorias"] + res["derrotas"] + res["sin_terminar"] == pytest.approx(100)
    assert res["victorias"] > 50
    # Termina apenas cae un bando: no llega al tope de rondas.
    assert res["rondas_max"] < 15
    pjs = {p["nombre"]: p for p in res["personajes"]}
    assert pjs["Tordek"]["danio_total"] > 0
    assert pjs["Merlina"]["danio_total"] > 0
    # Misma semilla, mismo resultado.
    assert lab.post("/v1/laboratorio/simular", json=body).json()["victorias"] == res["victorias"]


def test_simular_rechaza_monstruo_desconocido(lab: TestClient) -> None:
    body = {"personajes": [GUERRERO], "monstruos": [{"slug": "no-existe", "cantidad": 1}]}
    assert lab.post("/v1/laboratorio/simular", json=body).status_code in (404, 422)


def test_combate_a_la_vista(lab: TestClient) -> None:
    body = {
        "personajes": [GUERRERO, MAGA],
        "monstruos": [{"slug": "goblin", "cantidad": 2}],
        "semilla": 3,
    }
    r = lab.post("/v1/laboratorio/combate", json=body)
    assert r.status_code == 200, r.text
    cid = r.json()["combate"]
    v = r.json()["vista"]
    assert len(v["orden"]) == 4
    assert lab.get(f"/v1/laboratorio/combate/{cid}").status_code == 200
    textos: list[str] = []
    for _ in range(80):
        paso = lab.post(f"/v1/laboratorio/combate/{cid}/auto").json()
        textos += paso["narracion"]
        actual = paso["vista"]["actual"]
        caido = next((f for f in paso["vista"]["orden"] if f["id"] == actual), {})
        # Nunca queda el turno en una criatura muerta.
        assert paso["vista"]["terminado"] or not caido.get("muerto")
        if paso["vista"]["terminado"]:
            break
    assert paso["vista"]["terminado"]
    # La maga usa su truco en vez del bastón.
    assert any("Merlina lanza" in t for t in textos)
    assert all(" moves " not in t and " attacks " not in t for t in textos)
    fin = lab.post(f"/v1/laboratorio/combate/{cid}/terminar").json()
    assert fin["resultado"] in ("victory", "defeat_tpk", "forced")
    assert lab.get(f"/v1/laboratorio/combate/{cid}").status_code == 404


def test_accion_imposible_avisa(lab: TestClient) -> None:
    body = {"personajes": [GUERRERO], "monstruos": [{"slug": "goblin", "cantidad": 1}]}
    cid = lab.post("/v1/laboratorio/combate", json=body).json()["combate"]
    r = lab.post(
        f"/v1/laboratorio/combate/{cid}/accion",
        json={"actor_id": "char:p0", "intent_type": "cast_spell", "spell_id": "fireball"},
    )
    # El motor la rechaza (409) o la anota como intento fallido.
    assert r.status_code == 409 or r.json()["fallo"]


def test_combate_inexistente(lab: TestClient) -> None:
    assert lab.get("/v1/laboratorio/combate/lab999").status_code == 404
    assert lab.post("/v1/laboratorio/combate/lab999/auto").status_code == 404


def test_narracion_en_espanol() -> None:
    nombres = {"a": "Ana", "b": "Orco"}
    lineas = narrar(
        [
            {"type": "turn_started", "actor_id": "a", "round": 1},
            {"type": "damage_applied", "target_id": "b", "amount": 4, "damage_type": "fire"},
        ],
        nombres,
    )
    assert lineas and all("fire" not in t for t in lineas)


def test_acercarse_al_objetivo(lab: TestClient) -> None:
    body = {
        "personajes": [GUERRERO],
        "monstruos": [{"slug": "goblin", "cantidad": 1}],
        "semilla": 2,
    }
    r = lab.post("/v1/laboratorio/combate", json=body).json()
    cid = r["combate"]
    for _ in range(4):
        if r["vista"]["es_personaje"]:
            break
        r = lab.post(f"/v1/laboratorio/combate/{cid}/auto").json()
    assert r["vista"]["es_personaje"]
    yo = r["vista"]["actual"]
    goblin = next(f for f in r["vista"]["orden"] if f["bando"] == "enemigo")

    def distancia(v: dict[str, Any]) -> int:
        celdas = {f["id"]: f["celda"] for f in v["orden"]}
        (ax, ay), (bx, by) = (map(int, celdas[i].split(",")) for i in (yo, goblin["id"]))
        return max(abs(ax - bx), abs(ay - by))

    antes = distancia(r["vista"])
    paso = lab.post(
        f"/v1/laboratorio/combate/{cid}/acercarse",
        json={"actor_id": yo, "target_id": goblin["id"]},
    ).json()
    if antes > 1:
        assert distancia(paso["vista"]) < antes
        assert paso["fallo"] == "" or distancia(paso["vista"]) >= 1


def test_la_simulacion_gasta_recursos(lab: TestClient) -> None:
    barbaro = {
        "nombre": "Conan",
        "datos": {
            "build": {
                "species_slug": "human",
                "classes": {"barbarian": 3},
                "ability_scores": {"str": 16, "dex": 14, "con": 16, "int": 8, "wis": 10, "cha": 8},
                "equipment": ["greataxe"],
                "attuned_items": [],
            },
            "_tokens": [],
            "conjuros": [],
        },
    }
    body = {
        "personajes": [GUERRERO, MAGA, barbaro],
        "monstruos": [{"slug": "ogre", "cantidad": 2}],
        "veces": 6,
        "semilla": 3,
    }
    res = lab.post("/v1/laboratorio/simular", json=body).json()
    pjs = {p["nombre"]: p for p in res["personajes"]}
    gastos = {p: {r["nombre"]: r["por_pelea"] for r in pjs[p]["recursos"]} for p in pjs}
    # Furia una sola vez por pelea (dura toda la pelea), Oleada de acción una.
    assert gastos["Conan"]["Furia"] == 1.0
    assert gastos["Tordek"]["Oleada de acción"] == 1.0
    assert any("espacio de conjuro" in r for r in gastos["Merlina"])


def _con(datos: dict[str, Any], nombre: str = "Raro") -> dict[str, Any]:
    import copy

    pj = copy.deepcopy(GUERRERO)
    pj["nombre"] = nombre
    pj["datos"].update(datos)
    return pj


@pytest.mark.parametrize(
    ("cambio", "texto"),
    [
        ({"build": {**GUERRERO["datos"]["build"], "species_slug": None}}, "falta la raza"),
        ({"build": {**GUERRERO["datos"]["build"], "species_slug": "no-existe"}}, "Raro"),
        (
            {"build": {**GUERRERO["datos"]["build"], "equipment": ["chain-mail", "plate-armor"]}},
            "Raro",
        ),
        ({"build": {}}, "Raro"),
        ({"hp_tiradas": {"fighter": [None, None]}}, None),
    ],
)
def test_un_personaje_raro_no_tumba_el_laboratorio(
    lab: TestClient, cambio: dict[str, Any], texto: str | None
) -> None:
    body = {"personajes": [_con(cambio)], "monstruos": [{"slug": "goblin"}], "veces": 2}
    r = lab.post("/v1/laboratorio/simular", json=body)
    assert r.status_code in (200, 422), r.text
    if r.status_code == 422:
        assert "Raro" in r.json()["detail"] and "Abrilo" in r.json()["detail"]
    if texto and r.status_code == 422:
        assert texto in r.json()["detail"]


def test_ajuste_imposible_se_ignora_en_el_laboratorio(lab: TestClient) -> None:
    pj = _con({"ajustes": {"ac": 45, "hp_max": 0, "base_speed": 30}})
    for ruta in ("/v1/laboratorio/simular", "/v1/laboratorio/combate"):
        r = lab.post(ruta, json={"personajes": [pj], "monstruos": [{"slug": "goblin"}], "veces": 2})
        assert r.status_code == 200, r.text


def test_las_invocadas_no_se_ofrecen_y_avisan_en_espanol(lab: TestClient) -> None:
    slugs = {f["slug"] for f in lab.get("/v1/laboratorio/monstruos").json()}
    assert "goblin" in slugs and "aberrant-spirit" not in slugs
    body = {"personajes": [GUERRERO], "monstruos": [{"slug": "aberrant-spirit"}], "veces": 1}
    r = lab.post("/v1/laboratorio/simular", json=body)
    assert r.status_code == 422 and "conjuro que la invoca" in r.json()["detail"]


def test_grupo_caido_sin_muertos_cuenta_como_derrota(lab: TestClient) -> None:
    maga = {
        **MAGA,
        "datos": {**MAGA["datos"], "build": {**MAGA["datos"]["build"], "classes": {"wizard": 1}}},
    }
    body = {
        "personajes": [maga],
        "monstruos": [{"slug": "ogre", "cantidad": 3}],
        "veces": 10,
        "semilla": 2,
    }
    res = lab.post("/v1/laboratorio/simular", json=body).json()
    assert res["derrotas"] == 100 and res["sin_terminar"] == 0
