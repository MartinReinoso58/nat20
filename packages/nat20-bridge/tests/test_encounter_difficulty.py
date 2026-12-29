from fastapi.testclient import TestClient


def test_encounter_difficulty_2014_by_cr(client: TestClient) -> None:
    resp = client.post(
        "/v1/encounter/difficulty",
        json={
            "party_levels": [1, 1, 1, 1],
            "monsters": [0.25, 0.25, 0.25, 0.25],
            "edition": "2014",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["difficulty"] == "deadly"
    assert body["difficulty_es"] == "mortal"
    assert body["adjusted_xp"] == 400


def test_encounter_difficulty_2024_by_slug(client: TestClient) -> None:
    resp = client.post(
        "/v1/encounter/difficulty",
        json={"party_levels": [1, 1, 1, 1], "monsters": ["goblin-warrior"], "edition": "2024"},
    )
    assert resp.status_code == 200
    assert resp.json()["difficulty"] == "low"


def test_encounter_difficulty_errors(client: TestClient) -> None:
    unknown = client.post(
        "/v1/encounter/difficulty", json={"party_levels": [1], "monsters": ["nope"]}
    )
    assert unknown.status_code == 404
    bad = client.post("/v1/encounter/difficulty", json={"party_levels": [], "monsters": [1]})
    assert bad.status_code == 422


def test_spanish_names(client: TestClient) -> None:
    resp = client.get("/v1/nombres-es/spells")
    assert resp.status_code == 200
    assert resp.json()["fireball"] == "Bola de fuego"
    assert client.get("/v1/nombres-es").json()["conditions"]["prone"] == "Derribado"
    assert client.get("/v1/nombres-es/nada").status_code == 404
