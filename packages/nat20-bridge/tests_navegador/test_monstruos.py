"""Los monstruos pegan con los números de su ficha, en el laboratorio y en el mapa.

No hace falta navegador. Las pruebas masivas buscaban errores, no números
raros: por eso no vieron que todos los monstruos atacaban con +0.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from nat20_bridge import laboratorio
from nat20_bridge.acciones_mapa import acciones_de_monstruo
from nat20_bridge.app import create_app
from nat20_bridge.state import BridgeState

# Un guerrero de nivel 20: aguanta para que el monstruo ataque muchas veces.
AGUANTE = {
    "nombre": "Muñeco",
    "datos": {
        "build": {
            "species_slug": "human",
            "classes": {"fighter": 20},
            "ability_scores": {"str": 8, "dex": 10, "con": 15, "int": 12, "wis": 13, "cha": 14},
            "equipment": [],
        }
    },
}
# Del manual: monstruo -> (bonificador para impactar, daño mínimo y máximo sin crítico).
DEL_LIBRO = {
    "goblin": (4, 3, 8),
    "orc": (5, 4, 15),
    "ogre": (6, 6, 20),
    "wolf": (4, 4, 10),
    "skeleton": (4, 3, 8),
}


@pytest.fixture
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    eventos: list[Any] = []
    original = laboratorio.narrar

    def espiar(crudos: Any, nombres: Any) -> Any:
        eventos.extend(SimpleNamespace(**e) for e in crudos)
        return original(crudos, nombres)

    monkeypatch.setattr(laboratorio, "narrar", espiar)
    estado = BridgeState(homebrew_path=tmp_path / "h.json", default_edition="2014")
    with TestClient(create_app(estado)) as c:
        yield c, estado, eventos


def _pelear(c: TestClient, slug: str, turnos: int) -> None:
    r = c.post(
        "/v1/laboratorio/combate",
        json={"personajes": [AGUANTE], "monstruos": [{"slug": slug, "cantidad": 1}]},
    )
    if r.status_code == 422 and "summoned creature" in r.text:
        return  # solo entra por su conjuro
    assert r.status_code == 200, f"{slug}: {r.text}"
    cid, vista = r.json()["combate"], r.json()["vista"]
    for _ in range(turnos):
        if vista["terminado"]:
            break
        # El personaje no hace nada: solo interesa cómo pega el monstruo.
        ruta, cuerpo = ("auto", {})
        if vista["es_personaje"]:
            ruta, cuerpo = "accion", {"actor_id": vista["actual"], "intent_type": "pass"}
        r = c.post(f"/v1/laboratorio/combate/{cid}/{ruta}", json=cuerpo)
        assert r.status_code == 200, f"{slug}: {r.text}"
        vista = r.json()["vista"]
    c.post(f"/v1/laboratorio/combate/{cid}/terminar")


def esperados(m: Any) -> set[int]:
    """Los bonificadores para impactar que puede tener, según su ficha."""
    vd = float(m.cr if hasattr(m, "cr") else m.challenge_rating)
    comp = 2 + max(0, (math.ceil(vd) - 1) // 4)
    mod = {
        a: (getattr(m.ability_scores, a) - 10) // 2
        for a in ("str", "dex", "con", "int", "wis", "cha")
    }
    out: set[int] = set()
    for grupo in (
        getattr(m, g, None)
        for g in ("actions", "bonus_actions", "reactions", "legendary_actions", "special_abilities")
    ):
        for accion in grupo or []:
            for act in accion.activities or []:
                ataque = getattr(act, "attack", None)
                if ataque is None:
                    continue
                bono = ataque.bonus or ""
                de_carac = re.fullmatch(r"@abilities\.(\w+)\.mod", bono)
                extra = mod[de_carac[1]] if de_carac else int(bono or 0)
                if ataque.flat:  # el número de la ficha, tal cual
                    out.add(extra)
                elif ataque.ability == "none":  # competencia y lo que diga la ficha
                    out.add(comp + extra)
                else:
                    propia = ataque.ability if ataque.ability in mod else None
                    habil = [propia] if propia else ["str", "dex", m.spellcasting_ability]
                    out |= {comp + mod[h] + extra for h in habil if h}
    return out


@pytest.mark.parametrize("slug", DEL_LIBRO)
def test_laboratorio_pega_como_dice_el_manual(lab, slug):
    c, _, eventos = lab
    bono, minimo, maximo = DEL_LIBRO[slug]
    for _ in range(4):
        _pelear(c, slug, 24)
    tiros = [e for e in eventos if e.type == "attack_rolled" and e.attacker_id.startswith("mon:")]
    assert tiros
    assert {e.modifier for e in tiros} == {bono}
    danos, normal = [], False
    for e in eventos:
        if e.type == "attack_rolled":
            normal = e.is_hit and not e.is_crit
        elif e.type == "damage_applied" and normal and e.target_id.startswith("char:"):
            danos.append(e.amount)
    assert danos
    assert minimo <= min(danos), f"daño {min(danos)}: falta sumar la característica"
    assert max(danos) <= maximo


@pytest.mark.parametrize("slug", DEL_LIBRO)
def test_mapa_pega_como_dice_el_manual(lab, slug):
    _, estado, _ = lab
    bono, minimo, maximo = DEL_LIBRO[slug]
    a = next(x for x in acciones_de_monstruo(slug, estado.loader) if x["tipo"] == "ataque")
    dados, caras, suma = re.fullmatch(r"(\d+)d(\d+) *([+-] *\d+)?", a["danio"]).groups()
    extra = int((suma or "0").replace(" ", ""))
    assert a["bono"] == bono
    assert minimo <= int(dados) + extra
    assert int(dados) * int(caras) + extra <= maximo


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_mapa_todos_llevan_su_bonificador(lab, edicion):
    c, estado, _ = lab
    c.put("/v1/modos", json={"edicion": edicion})
    mal = {}
    for fila in c.get("/v1/laboratorio/monstruos").json():
        slug = fila["slug"]
        debe = esperados(estado.loader.get_monster(slug))
        for a in acciones_de_monstruo(slug, estado.loader):
            if a["tipo"] == "ataque" and a["bono"] not in debe:
                mal[f"{slug}: {a['nombre']}"] = (a["bono"], sorted(debe))
    assert not mal, f"{len(mal)}: {list(mal.items())[:30]}"


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_todos_los_monstruos_llevan_su_bonificador(lab, edicion):
    c, estado, eventos = lab
    c.put("/v1/modos", json={"edicion": edicion})
    mal: dict[str, Any] = {}
    con_ataque = 0
    for fila in c.get("/v1/laboratorio/monstruos").json():
        eventos.clear()
        _pelear(c, fila["slug"], 4)
        vistos = {
            e.modifier
            for e in eventos
            if e.type == "attack_rolled" and e.attacker_id.startswith("mon:")
        }
        con_ataque += bool(vistos)
        debe = esperados(estado.loader.get_monster(fila["slug"]))
        if vistos - debe:
            mal[fila["slug"]] = (sorted(vistos, key=str), sorted(debe))
    assert con_ataque > 200, f"solo {con_ataque} monstruos llegaron a atacar"
    assert not mal, f"{len(mal)} monstruos: {list(mal.items())[:30]}"


def cd_esperadas(m: Any) -> set[int]:
    """Las CD que pueden pedir sus acciones, según su ficha."""
    out: set[int] = set()
    mod = {
        a: (getattr(m.ability_scores, a) - 10) // 2
        for a in ("str", "dex", "con", "int", "wis", "cha")
    }
    for g in ("actions", "bonus_actions", "reactions", "legendary_actions", "special_abilities"):
        for accion in getattr(m, g, None) or []:
            for act in accion.activities or []:
                salv = getattr(act, "save", None)
                if salv is None:
                    continue
                # Con característica indicada, el número de la fórmula no cuenta.
                if salv.dc.calculation in mod:
                    out.add(8 + m.proficiency_bonus + mod[salv.dc.calculation])
                elif (salv.dc.formula or "").isdigit():
                    out.add(int(salv.dc.formula))
                elif (salv.dc.formula or "").replace(" ", "") == "8+@prof":
                    out.add(8 + m.proficiency_bonus)
                else:
                    out |= {8 + m.proficiency_bonus + x for x in mod.values()}
    if m.spellcasting_ability:
        out.add(8 + m.proficiency_bonus + mod[m.spellcasting_ability])
    return out


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_las_salvaciones_piden_la_cd_de_la_ficha(lab, edicion):
    c, estado, eventos = lab
    c.put("/v1/modos", json={"edicion": edicion})
    mal: dict[str, Any] = {}
    con_salvacion = 0
    for fila in c.get("/v1/laboratorio/monstruos").json():
        eventos.clear()
        _pelear(c, fila["slug"], 4)
        vistas = {
            e.dc for e in eventos if e.type == "save_rolled" and e.target_id.startswith("char:")
        }
        con_salvacion += bool(vistas)
        debe = cd_esperadas(estado.loader.get_monster(fila["slug"]))
        if vistas - debe:
            mal[fila["slug"]] = (sorted(vistas), sorted(debe))
    assert con_salvacion > 50
    assert not mal, f"{len(mal)} monstruos: {list(mal.items())[:30]}"


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_mapa_pide_la_cd_de_la_ficha(lab, edicion):
    c, estado, _ = lab
    c.put("/v1/modos", json={"edicion": edicion})
    mal = {}
    for fila in c.get("/v1/laboratorio/monstruos").json():
        slug = fila["slug"]
        debe = cd_esperadas(estado.loader.get_monster(slug))
        for a in acciones_de_monstruo(slug, estado.loader):
            if a["tipo"] == "salvacion" and a["cd"] not in debe:
                mal[f"{slug}: {a['nombre']}"] = (a["cd"], sorted(debe))
    assert not mal, f"{len(mal)}: {list(mal.items())[:30]}"
