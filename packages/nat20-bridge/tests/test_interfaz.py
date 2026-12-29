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


def test_humano_variante_sabio_idiomas_y_habilidad(c2014: TestClient) -> None:
    body = {"species_slug": "variant-human", "classes": {"bard": 3}, "background_slug": "sage"}
    r = c2014.post("/v1/interfaz/elecciones", json=body).json()
    por_id = {e["id"]: e for e in r["elecciones"]}
    # Una habilidad a elección del humano variante.
    assert any(
        e["titulo"].endswith(": habilidades") and e["cantidad"] == 1 for e in por_id.values()
    )
    # El trasfondo no ofrece Común, que ya sabe por la raza.
    idiomas = por_id["trasfondo:idioma"]
    assert idiomas["cantidad"] == 2
    assert "idioma:common" not in {o["valor"] for o in idiomas["opciones"]}
    assert r["competencias"]["idiomas"] == ["Común"]


def _elecciones(c: TestClient, raza: str, trasfondo: str | None = None) -> dict[str, dict]:
    body = {"species_slug": raza, "classes": {"wizard": 1}, "background_slug": trasfondo}
    r = c.post("/v1/interfaz/elecciones", json=body).json()
    ids = [e["id"] for e in r["elecciones"]]
    assert len(ids) == len(set(ids))
    return {e["id"]: e for e in r["elecciones"]} | {"competencias": r["competencias"]}


def test_elecciones_de_raza_2014_que_van_al_motor(c2014: TestClient) -> None:
    liebren = _elecciones(c2014, "harengon-motm")["especie:tamano"]
    assert [o["valor"] for o in liebren["opciones"]] == ["size:medium", "size:small"]
    assert "especie:tamano" not in _elecciones(c2014, "human")
    casos = {
        "harengon-motm": "especie:tamano",
        "custom-lineage-tce": "especie:variable",
        "hobgoblin-eberron": ":arma",
        "githyanki-motm": ":arma",
    }
    for raza, fin in casos.items():
        e = next(e for k, e in _elecciones(c2014, raza).items() if k.endswith(fin))
        assert e["motor"] is True
        # El motor acepta cada opción que se ofrece.
        for o in e["opciones"]:
            build = {
                "species_slug": raza,
                "classes": {"wizard": 1},
                "selected_choices": [o["valor"]],
            }
            r = c2014.post("/v1/interfaz/hoja", json={"build": build})
            assert r.status_code == 200, (raza, o, r.text)


def test_herramientas_e_idiomas_de_raza_2014(c2014: TestClient) -> None:
    for raza, n in {
        "mountain-dwarf": 3,
        "duergar-scag": 3,
        "satyr-moot": 10,
        "mark-of-making-eberron": 17,
    }.items():
        herr = [e for k, e in _elecciones(c2014, raza).items() if k.endswith(":herr")]
        assert [len(e["opciones"]) for e in herr] == [n], raza
    for marca in ("finding", "healing", "hospitality", "scribing", "shadow", "warding"):
        assert "especie:extra:idioma" not in _elecciones(c2014, f"mark-of-{marca}-eberron")
    for marca in ("handling", "making", "passage", "sentinel", "detection", "storm"):
        assert "especie:extra:idioma" in _elecciones(c2014, f"mark-of-{marca}-eberron")
    extra = _elecciones(c2014, "mark-of-storm-eberron")["competencias"]["conjuros_extra"]
    assert "fog-cloud" in extra
    assert len(extra) == 9


def test_elecciones_de_trasfondo_2014(c2014: TestClient) -> None:
    cazador = _elecciones(c2014, "human", "urban-bounty-hunter")
    assert cazador["trasfondo:hab:0"]["cantidad"] == 2
    assert len(cazador["trasfondo:hab:0"]["opciones"]) == 4
    assert cazador["trasfondo:hab:0"]["motor"] is True
    # Mismo id que antes: la herramienta ya guardada sigue elegida.
    assert "herr:thief" in {o["valor"] for o in cazador["trasfondo:0:herr"]["opciones"]}
    casas = _elecciones(c2014, "human", "house-agent")["trasfondo:casa"]["opciones"]
    assert len(casas) == 13
    lyrandar = next(o for o in casas if "Lyrandar" in o["nombre"])
    assert "navegante, vehículos aéreos y vehículos acuáticos" in lyrandar["nombre"]
    gremio = _elecciones(c2014, "human", "guild-artisan")["trasfondo:0:herr"]
    valores = {o["valor"] for o in gremio["opciones"]}
    assert {"herr:navg", "herr:art:smith", "idioma:elvish"} <= valores
    assert "idioma:common" not in valores
    ficha = c2014.get("/v1/interfaz/ficha/trasfondo/cloistered-scholar").json()
    assert ficha["habilidades"][0] == "Historia"
    assert "Naturaleza" in ficha["habilidades"][1]
    assert "10 piezas de oro" in ficha["descripcion"]
    tamano = c2014.get("/v1/interfaz/ficha/especie/harengon-motm").json()["tamano"]
    assert tamano == "Mediano o Pequeño, a elección"


def test_hoja_iniciativa_armaduras_y_conjuros(c2014: TestClient) -> None:
    body = {
        "build": {
            "species_slug": "human",
            "classes": {"bard": 3},
            "selected_choices": ["skill:acrobatics", "skill:athletics", "skill:arcana"],
        }
    }
    h = c2014.post("/v1/interfaz/hoja", json=body).json()
    des = next(c["mod"] for c in h["caracteristicas"] if c["slug"] == "dex")
    # Aprendiz de todo (bardo 2): medio bono de competencia a la iniciativa.
    assert h["iniciativa"] == des + 1
    assert h["armaduras"] == ["light"]
    bardo = h["conjuros_clase"][0]
    assert bardo["modo"] == "conocidos" and bardo["cantidad"] == 6 and bardo["trucos"] == 2


def test_trasfondo_2024_fija_la_lista_del_iniciado(client: TestClient) -> None:
    body = {"species_slug": "human", "classes": {"cleric": 1}, "background_slug": "acolyte"}
    r = client.post("/v1/interfaz/elecciones", json=body).json()
    ini = r["iniciados"]
    assert ini[0]["origen"] == "trasfondo"
    assert [lista["clase"] for lista in ini[0]["listas"]] == ["cleric"]
    assert any(e["id"] == "origen:idioma" and e["cantidad"] == 2 for e in r["elecciones"])


@pytest.mark.parametrize("clase", ["barbarian", "fighter", "paladin", "ranger", "rogue"])
def test_maestria_2024_no_es_una_eleccion_de_competencia(client: TestClient, clase: str) -> None:
    body = {"species_slug": "dwarf", "classes": {clase: 1}, "background_slug": "sage"}
    r = client.post("/v1/interfaz/elecciones", json=body).json()
    assert not [e["id"] for e in r["elecciones"] if e["id"].endswith(":arma")]
    ficha = client.get(f"/v1/interfaz/ficha/clase/{clase}").json()
    assert any(x.startswith("maestría con") for x in ficha["a_eleccion"])


def test_fichas_del_creador(c2014: TestClient, client: TestClient) -> None:
    enano = c2014.get("/v1/interfaz/ficha/especie/hill-dwarf").json()
    assert enano["nombre"] == "Enano de las colinas"
    assert enano["velocidad"] == 25 and enano["vision_oscuridad"] == 60
    assert enano["caracteristicas_fijas"] == {"Constitución": 2, "Sabiduría": 1}
    guerrero = c2014.get("/v1/interfaz/ficha/clase/fighter").json()
    assert guerrero["dado_golpe"] == "d10"
    assert "pesadas" in guerrero["armaduras"]
    assert guerrero["rasgos"][0]["nivel"] == 1
    sabio = client.get("/v1/interfaz/ficha/trasfondo/sage").json()
    assert sabio["nombre"] == "Sabio" and sabio["mejora"]["puntos"] == 3
    # Sin marcado de Foundry en lo que se muestra.
    texto = str(client.get("/v1/interfaz/ficha/clase/fighter").json())
    assert "@Embed" not in texto and "&Reference" not in texto
    assert c2014.get("/v1/interfaz/ficha/clase/nada").status_code == 404
    assert c2014.get("/v1/interfaz/ficha/otra/fighter").status_code == 404
    assert c2014.get("/creador.js").status_code == 200


def test_compendio_listas_y_fichas(c2014: TestClient) -> None:
    extra = c2014.get("/v1/interfaz/compendio").json()
    goblin = next(m for m in extra["monstruos"] if m["slug"] == "goblin")
    assert goblin["vd"] == "1/4" and goblin["tipo"] == "humanoide"
    assert any(e["nombre"] == "Agarrado" for e in extra["estados"])

    bola = c2014.get("/v1/interfaz/ficha/conjuro/fireball").json()
    datos = dict(bola["datos"])
    assert bola["subtitulo"].startswith("Nivel 3")
    assert datos["Alcance"] == "150 pies"
    assert datos["Componentes"].startswith("V, S, M")
    assert "Mago" in datos["Clases"]

    dragon = c2014.get("/v1/interfaz/ficha/monstruo/adult-red-dragon").json()
    texto = " ".join(f["descripcion"] for s in dragon["secciones"] for f in s["filas"])
    assert "[[" not in texto and "{" not in texto and "@" not in texto
    mordisco = next(f for s in dragon["secciones"] for f in s["filas"] if f["nombre"] == "Mordisco")
    assert mordisco["descripcion"].startswith("Ataque cuerpo a cuerpo: +14 al golpe")
    assert "2d10+8 perforante" in mordisco["descripcion"]

    espada = dict(c2014.get("/v1/interfaz/ficha/objeto/longsword").json()["datos"])
    assert espada["Daño"] == "1d8 cortante" and espada["A dos manos"] == "1d10"
    dote = c2014.get("/v1/interfaz/ficha/dote/war-caster").json()
    assert dict(dote["datos"])["Requisito"]
    assert c2014.get("/v1/interfaz/ficha/estado/grappled").status_code == 200
    assert c2014.get("/v1/interfaz/ficha/monstruo/no-existe").status_code == 404
    assert c2014.get("/v1/interfaz/ficha/cualquiera/goblin").status_code == 404


def test_compendio_ve_contenido_propio_y_cambios(c2014: TestClient) -> None:
    r = c2014.post(
        "/v1/homebrew/monsters/desde/goblin",
        json={"nombre": "Goblin Jefe", "cambios": {"hp": 25}, "edicion": "2014"},
    )
    assert r.status_code == 200, r.text
    c2014.put("/v1/modos", json={"homebrew": True, "edicion_contenido": True})
    slugs = {m["slug"] for m in c2014.get("/v1/interfaz/compendio").json()["monstruos"]}
    assert "hb-goblin-jefe" in slugs
    jefe = c2014.get("/v1/interfaz/ficha/monstruo/hb-goblin-jefe").json()
    assert dict(jefe["datos"])["PG"].startswith("25")
    assert dict(jefe["datos"])["Origen"] == "tu contenido propio"

    c2014.put("/v1/ediciones/monsters/orc", json={"cambios": {"hp": 30}})
    assert dict(c2014.get("/v1/interfaz/ficha/monstruo/orc").json()["datos"])["PG"].startswith("30")
    c2014.put("/v1/modos", json={"edicion_contenido": False})
    assert dict(c2014.get("/v1/interfaz/ficha/monstruo/orc").json()["datos"])["PG"].startswith("15")


def test_iniciado_de_strixhaven_en_pantalla(c2014: TestClient) -> None:
    build = {
        "species_slug": "hill-dwarf",
        "classes": {"fighter": 4},
        "background_slug": "lorehold-student",
        "ability_scores": {"str": 15, "dex": 12, "con": 14, "int": 10, "wis": 12, "cha": 8},
        "selected_choices": ["feat:fighter:4:strixhaven-initiate-prismari"],
    }
    inis = {
        i["id"]: i for i in c2014.post("/v1/interfaz/elecciones", json=build).json()["iniciados"]
    }
    assert set(inis) == {"strixhaven:lorehold", "strixhaven:prismari"}
    lore = inis["strixhaven:lorehold"]["listas"][0]
    assert {t["slug"] for t in lore["trucos"]} == {"light", "sacred-flame", "thaumaturgy"}
    nivel1 = {s["slug"] for s in lore["nivel1"]}
    assert "bless" in nivel1 and "magic-missile" in nivel1 and "hunters-mark" not in nivel1
    build["selected_choices"] += [
        "strixhaven-initiate:lorehold:wis:light,sacred-flame:bless",
        "strixhaven-initiate:prismari:cha:fire-bolt,ray-of-frost:thunderwave",
    ]
    hoja = c2014.post("/v1/interfaz/hoja", json={"name": "x", "build": build}).json()
    assert hoja["conjuros_de_dotes"]["bless"] == "wis"
    assert hoja["conjuros_de_dotes"]["fire-bolt"] == "cha"


def test_multiclase_con_subclase_en_cada_clase(c2014: TestClient) -> None:
    build = {
        "species_slug": "human",
        "classes": {"fighter": 3, "rogue": 3},
        "subclass_slug": "battle-master",
        "extra_subclass_slugs": ["arcane-trickster"],
        "ability_scores": {"str": 15, "dex": 14, "con": 13, "int": 14, "wis": 10, "cha": 8},
    }
    hoja = c2014.post("/v1/interfaz/hoja", json={"name": "x", "build": build})
    assert hoja.status_code == 200, hoja.text
    datos = hoja.json()
    rasgos = {r["slug"] for r in datos["rasgos"]}
    assert "arcane-trickster-spellcasting" in rasgos
    assert any("superiority" in s for s in rasgos)
    lanzadores = {cc["clase"]: cc for cc in datos["conjuros_clase"]}
    assert lanzadores["rogue"]["caracteristica"] == "int"
    # El laboratorio la recibe igual: una subclase extra antes de su nivel se descarta.
    build["classes"] = {"fighter": 3, "rogue": 2}
    assert c2014.post("/v1/interfaz/hoja", json={"name": "x", "build": build}).status_code == 422


def test_descripciones_del_srd_en_espanol(c2014: TestClient, client: TestClient) -> None:
    bola = c2014.get("/v1/interfaz/ficha/conjuro/fireball").json()["descripcion"]
    assert bola.startswith("Una ráfaga brillante") and "8d6" in bola
    assert "\n" in bola  # cada párrafo en su renglón
    estado = c2014.get("/v1/interfaz/ficha/estado/grappled").json()["descripcion"]
    assert "velocidad" in estado
    # 2024: texto y nombres del SRD 5.2.1 en español.
    oleada = client.get("/v1/interfaz/ficha/clase/fighter").json()
    assert any(r["nombre"] == "Oleada de acción" for r in oleada["rasgos"])
    jefe = client.get("/v1/interfaz/ficha/monstruo/goblin-boss").json()
    filas = {f["nombre"]: f["descripcion"] for s in jefe["secciones"] for f in s["filas"]}
    assert "Cimitarra" in filas["Ataque múltiple"]
    # Lo que se cambia a mano se respeta (no se pisa con la traducción).
    r = c2014.put(
        "/v1/ediciones/spells/fireball",
        json={"cambios": {"description": "Texto propio de la mesa."}},
    )
    assert r.status_code == 200, r.text
    texto = c2014.get("/v1/interfaz/ficha/conjuro/fireball").json()["descripcion"]
    assert texto == "Texto propio de la mesa."


def test_imagen_del_personaje(tmp_path: Path) -> None:
    c = TestClient(create_app(BridgeState(homebrew_path=tmp_path / "homebrew.json")))
    img = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ=="
    pid = c.post("/v1/personajes", json={"nombre": "Ana", "retrato": img}).json()["id"]
    assert c.get(f"/v1/personajes/{pid}").json()["retrato"] == img
    assert c.get("/v1/personajes").json()["personajes"][0]["retrato"] == img
    # Solo imágenes, y no gigantes.
    malo = {"nombre": "Ana", "retrato": "javascript:alert(1)"}
    assert c.put(f"/v1/personajes/{pid}", json=malo).status_code == 422
    grande = {"nombre": "Ana", "retrato": "data:image/png;base64," + "A" * 500_000}
    assert c.put(f"/v1/personajes/{pid}", json=grande).status_code == 422
    # Quitarla.
    c.put(f"/v1/personajes/{pid}", json={"nombre": "Ana", "retrato": None})
    assert c.get(f"/v1/personajes/{pid}").json()["retrato"] is None


def test_catalogo_equipo_por_tipo_y_conjuros_por_libro(c2014: TestClient) -> None:
    cat = c2014.get("/v1/interfaz/catalogo").json()
    por_slug = {o["slug"]: o for o in cat["objetos"]}
    assert por_slug["longsword"]["categoria"] == "martial_melee"
    assert por_slug["plate-armor"]["categoria"] == "heavy"
    assert por_slug["shield"]["categoria"] == "shield"
    assert all(o["rareza"] for o in cat["objetos"] if o["magico"])
    libros = {s["slug"]: s["libro"] for s in cat["conjuros"]}
    assert libros["fireball"] == "Manual del Jugador"
    assert libros["toll-the-dead"] == "Guía de Xanathar para todo"


def test_consulta_maniobras_opciones_y_reglas(c2014: TestClient) -> None:
    comp = c2014.get("/v1/interfaz/compendio").json()
    tipos = {o["tipo"] for o in comp["opciones"]}
    assert {"Maniobra", "Invocación sobrenatural", "Metamagia"} <= tipos
    derribo = next(o for o in comp["opciones"] if o["nombre"] == "Derribo")
    ficha = c2014.get(f"/v1/interfaz/ficha/opcion/{derribo['slug']}").json()
    assert "derribado" in ficha["descripcion"]
    invocacion = next(o for o in comp["opciones"] if o["tipo"] == "Invocación sobrenatural")
    assert c2014.get(f"/v1/interfaz/ficha/opcion/{invocacion['slug']}").json()["descripcion"]
    assert {r["slug"] for r in comp["reglas"]} >= {"combate", "acciones", "descansos"}
    agot = c2014.get("/v1/interfaz/ficha/regla/agotamiento").json()
    assert "velocidad a la mitad" in agot["secciones"][0]["filas"][0]["descripcion"]
    assert c2014.get("/v1/interfaz/ficha/regla/nada").status_code == 404


def test_castigo_marcador_repetido_queda_marcado(tmp_path: Path) -> None:
    from nat20_bridge.app import create_app
    from nat20_bridge.state import BridgeState

    c = TestClient(
        create_app(BridgeState(homebrew_path=tmp_path / "h.json", default_edition="2014"))
    )
    conj = {f["slug"]: f for f in c.get("/v1/interfaz/catalogo").json()["conjuros"]}
    assert conj["shining-smite"]["repetido"] is True
    assert conj["branding-smite"]["repetido"] is False


def test_armadura_sin_competencia_en_la_hoja(tmp_path: Path) -> None:
    from nat20_bridge.app import create_app
    from nat20_bridge.state import BridgeState

    c = TestClient(
        create_app(BridgeState(homebrew_path=tmp_path / "h.json", default_edition="2014"))
    )
    build = {"species_slug": "human", "classes": {"wizard": 1}, "equipment": ["plate-armor"]}
    assert c.post("/v1/interfaz/hoja", json={"build": build}).json()["member"]["untrained_armor"]


def test_subclases_2014_con_sus_elecciones_y_conjuros(c2014: TestClient) -> None:
    """Las maniobras, el terreno… se eligen al crear, y la hoja suma los
    conjuros que da la subclase."""
    build = {
        "species_slug": "human",
        "classes": {"druid": 5, "fighter": 7},
        "subclass_slug": "circle-of-the-land",
        "extra_subclass_slugs": ["battle-master"],
        "ability_scores": {"str": 13, "wis": 15},
        "selected_choices": ["circle-of-the-land-swamp", "maneuver-trip-attack"],
    }
    elecciones = c2014.post("/v1/interfaz/elecciones", json=build).json()["elecciones"]
    cantidades = {e["titulo"].rsplit(": ", 1)[-1]: e["cantidad"] for e in elecciones}
    assert cantidades["terreno"] == 1
    assert cantidades["maniobras"] == 5
    r = c2014.post("/v1/interfaz/hoja", json={"build": build})
    assert r.status_code == 200, r.text
    assert set(r.json()["conjuros_de_dotes"]) == {
        "acid-arrow",
        "darkness",
        "water-walk",
        "stinking-cloud",
    }
    ficha = c2014.get("/v1/interfaz/ficha/opcion/maneuver-trip-attack").json()
    assert ficha["nombre"] == "Derribo"
    datos = dict(c2014.get("/v1/interfaz/ficha/conjuro/fireball").json()["datos"])
    assert "Dominio de la Luz" in datos["Lo dan"]
    assert "Genio" in datos["Lo suman a su lista"]


def _cliente_2014(tmp_path: Path) -> TestClient:
    from nat20_bridge.app import create_app
    from nat20_bridge.state import BridgeState

    return TestClient(
        create_app(BridgeState(homebrew_path=tmp_path / "h.json", default_edition="2014"))
    )


def test_segunda_tanda_de_reglas_en_la_interfaz(tmp_path: Path) -> None:
    c = _cliente_2014(tmp_path)
    brujo = {"species_slug": "human", "classes": {"warlock": 5}, "subclass_slug": "the-fiend"}
    el = c.post("/v1/interfaz/elecciones", json=brujo).json()["elecciones"]
    ops = next(e for e in el if e["id"] == "clase:warlock:opcionales")
    assert ops["opcional"] is True and ops["opciones"]
    inv = next(e for e in el if e["titulo"].endswith("invocaciones sobrenaturales"))
    paso = next(o for o in inv["opciones"] if o["valor"] == "ascendant-step")
    assert paso["cumple"] is False and paso["requisito"]
    cc = c.post("/v1/interfaz/hoja", json={"build": brujo}).json()["conjuros_clase"][0]
    assert "burning-hands" in cc["ampliada"]
    vida = {"species_slug": "human", "classes": {"cleric": 3}, "subclass_slug": "life-domain"}
    cc = c.post("/v1/interfaz/hoja", json={"build": vida}).json()["conjuros_clase"][0]
    assert "bless" in cc["de_subclase"]
    liebre = {"species_slug": "harengon-motm", "classes": {"fighter": 5}}
    liebre["ability_scores"] = {"str": 10, "dex": 14, "con": 10, "int": 10, "wis": 10, "cha": 10}
    assert c.post("/v1/interfaz/hoja", json={"build": liebre}).json()["iniciativa"] == 5
