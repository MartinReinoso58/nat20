"""Toda elección obligatoria se puede completar y el motor acepta lo elegido."""

from __future__ import annotations

import pytest

PUNTAJES = {"str": 15, "dex": 14, "con": 13, "int": 14, "wis": 13, "cha": 14}
NIVELES = (1, 2, 3, 4, 7, 11, 16, 20)


def _elegir(motor, build):
    """Elige lo primero que se puede en cada una; dos vueltas por las que dependen."""
    elegido: list[str] = []
    faltan: list[str] = []
    for _ in range(4):
        r = motor.post("/v1/interfaz/elecciones", json=build | {"selected_choices": elegido})
        assert r.status_code == 200, r.text
        usados: set[str] = set()
        nuevo: list[str] = []
        faltan = []
        for e in r.json()["elecciones"]:
            raros = [o["nombre"] for o in e["opciones"] if not o["nombre"].strip(" *?")]
            if raros:
                faltan.append(f"{e['titulo']}: opciones sin nombre {raros}")
            if e.get("opcional"):
                continue
            # La pericia necesita competencia: no se prueba acá.
            pueden = [
                o["valor"]
                for o in e["opciones"]
                if o["valor"] not in usados and o.get("cumple", True)
            ][: e["cantidad"]]
            usados |= set(pueden)
            if len(pueden) < e["cantidad"]:
                faltan.append(f"{e['titulo']}: {len(pueden)} de {e['cantidad']}")
            if e.get("motor") is not False:
                nuevo += [v for v in pueden if not v.startswith("expertise:")]
        if nuevo == elegido:
            break
        elegido = nuevo
    return elegido, faltan


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_las_elecciones_se_pueden_completar(motor, edicion):
    motor.put("/v1/modos", json={"edicion": edicion})
    cat = motor.get("/v1/interfaz/catalogo").json()
    mal = {}
    especies = [e["slug"] for e in cat["especies"]]
    fondos = [t["slug"] for t in cat["trasfondos"]]
    casos = []
    for c in cat["clases"]:
        subs = [s["slug"] for s in c["subclases"]] or [None]
        minimo = c.get("nivel_subclase") or 3
        for i, n in enumerate(NIVELES):
            casos.append((c["slug"], n, subs[i % len(subs)] if n >= minimo else None))
        casos += [(c["slug"], 20, s) for s in subs]
    for i in range(max(len(casos), len(especies), len(fondos))):
        clase, nivel, sub = casos[i % len(casos)]
        build = {
            "species_slug": especies[i % len(especies)],
            "background_slug": fondos[i % len(fondos)],
            "classes": {clase: nivel},
            "subclass_slug": sub,
            "ability_scores": PUNTAJES,
            "equipment": [],
        }
        elegido, faltan = _elegir(motor, build)
        r = motor.post(
            "/v1/interfaz/hoja", json={"name": "X", "build": build | {"selected_choices": elegido}}
        )
        if r.status_code != 200:
            faltan.append(r.text[:150])
        if faltan:
            mal[f"{clase} {nivel} {sub} {build['species_slug']} {build['background_slug']}"] = (
                faltan
            )
    assert not mal, f"{len(mal)}: {list(mal.items())[:8]}"
