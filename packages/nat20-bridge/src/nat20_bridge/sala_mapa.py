"""El mapa de combate de una partida online.

Todo se decide en el servidor: quién mueve qué, qué ve cada uno (las paredes
invisibles y los enemigos fuera de la vista no salen de acá), los dados y el
daño. Cada pedido dice qué ficha actúa (``fid``) y se revisa que sea de quien
lo pide o que lo pida el máster.

Lo guardado va en ``campana["mapa"]``; la imagen, aparte, en
``<carpeta de datos>/mapas/``.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import math
import re
import secrets
from typing import TYPE_CHECKING, Any, Final

from nat20_bridge import mapa as geo
from nat20_bridge.acciones_mapa import (
    acciones_de_monstruo,
    acciones_de_personaje,
    salvacion_de_monstruo,
)
from nat20_bridge.fichas import nombre as nombre_es
from nat20_bridge.sala import tirar
from nat20_bridge.sala_datos import SalaError

if TYPE_CHECKING:
    from nat20_bridge.sala import Sala

MAX_IMAGEN: Final = 2_500_000
_IMAGEN: Final = re.compile(r"^data:(image/(?:png|jpeg|webp));base64,", re.ASCII)
_COLORES: Final = (
    "#b33a3a",
    "#3a6db3",
    "#3a9a52",
    "#a0662b",
    "#7a4fb0",
    "#2b8f8f",
    "#b0408a",
    "#6b6b6b",
)
_CAR_ES: Final = {
    "str": "Fuerza",
    "dex": "Destreza",
    "con": "Constitución",
    "int": "Inteligencia",
    "wis": "Sabiduría",
    "cha": "Carisma",
}


def mapa_vacio() -> dict[str, Any]:
    return {
        "img": "",
        "tipo_img": "",
        "cols": 30,
        "filas": 20,
        "pies": 5,
        "fichas": {},
        "paredes": [],
        "zonas": [],
        "clima": {"tipo": "despejado", "vision": 0},
        "combate": {"activo": False, "orden": [], "turno": 0, "ronda": 0},
        "sig": 1,
    }


def _salud(pg: int, pg_max: int) -> str:
    """Lo que ven los jugadores de un enemigo: cómo está, sin números."""
    if pg <= 0:
        return "Caído"
    if pg_max <= 0 or pg >= pg_max:
        return "Sin heridas"
    return "Herido" if pg * 2 > pg_max else "Muy herido"


class MapaSala:
    def __init__(self, sala: Sala) -> None:
        self.sala = sala
        self._cache_vista: dict[tuple[Any, ...], set[tuple[int, int]]] = {}
        self._cache_zonas: dict[tuple[Any, ...], set[tuple[int, int]]] = {}

    # ── lo básico ──────────────────────────────────────────────────────────

    @property
    def m(self) -> dict[str, Any]:
        c = self.sala.campana
        if "mapa" not in c:
            c["mapa"] = mapa_vacio()
        return c["mapa"]

    def _guardar(self) -> None:
        self._cache_vista.clear()
        self.sala.store.guardar()
        self.sala.cambio()

    def _id(self, letra: str) -> str:
        m = self.m
        m["sig"] = int(m.get("sig", 1)) + 1
        return f"{letra}{m['sig']}"

    def _ficha(self, fid: str) -> dict[str, Any]:
        f = self.m["fichas"].get(fid)
        if f is None:
            raise SalaError("Esa ficha ya no está en el mapa.", 404)
        return f

    def _es_suya(self, uid: str, f: dict[str, Any]) -> bool:
        return self.sala.es_master(uid) or (bool(f.get("de")) and f["de"] == uid)

    def _suya_o_master(self, uid: str, f: dict[str, Any]) -> None:
        if not self._es_suya(uid, f):
            raise SalaError("Esa ficha no es tuya.", 403)

    def _dentro(self, x: int, y: int, tam: int = 1) -> None:
        m = self.m
        if not (x >= 0 and y >= 0 and x + tam <= m["cols"] and y + tam <= m["filas"]):
            raise SalaError("Eso queda fuera del mapa.", 422)

    def _pjs(self) -> dict[str, dict[str, Any]]:
        return self.sala.campana["mesa"]

    def _vida(self, f: dict[str, Any]) -> tuple[int, int, int]:
        """PG, PG máximos y CA. Los de un personaje salen de la mesa (es lo mismo
        que se ve en el panel de la partida)."""
        if f["tipo"] == "pj":
            p = self._pjs().get(f["de"]) or {}
            return int(p.get("pg", 0)), int(p.get("pg_max", 0)), int(p.get("ca", 10))
        return int(f.get("pg", 0)), int(f.get("pg_max", 0)), int(f.get("ca", 10))

    def _cambiar_pg(self, f: dict[str, Any], delta: int) -> tuple[int, int]:
        """Suma o resta PG (los temporales absorben primero). Devuelve (antes, después)."""
        if f["tipo"] == "pj":
            p = self._pjs().get(f["de"])
            if p is None:
                return 0, 0
            antes = p["pg"]
            if delta < 0 and p.get("pg_temp"):
                absorbe = min(p["pg_temp"], -delta)
                p["pg_temp"] -= absorbe
                delta += absorbe
            p["pg"] = max(0, min(p["pg_max"], p["pg"] + delta))
            return antes, p["pg"]
        antes = f.get("pg", 0)
        f["pg"] = max(0, min(f.get("pg_max", 0), antes + delta))
        return antes, f["pg"]

    # ── configurar (máster) ────────────────────────────────────────────────

    def subir_imagen(self, uid: str, imagen: str) -> None:
        self.sala.solo_master(uid)
        tipo = _IMAGEN.match(imagen)
        if tipo is None:
            raise SalaError("El mapa tiene que ser una imagen PNG, JPG o WEBP.", 422)
        try:
            datos = base64.b64decode(imagen[tipo.end() :], validate=True)
        except binascii.Error as exc:
            raise SalaError("Esa imagen no se puede abrir.", 422) from exc
        if len(datos) > MAX_IMAGEN:
            raise SalaError("La imagen es muy grande (máximo 2,5 MB).", 413)
        carpeta = self.sala.state.data_dir / "mapas"
        carpeta.mkdir(parents=True, exist_ok=True)
        huella = hashlib.sha256(datos).hexdigest()[:16]
        (carpeta / f"{self.sala.campana['id']}.img").write_bytes(datos)
        self.m["img"], self.m["tipo_img"] = huella, tipo.group(1)
        self._guardar()

    def imagen(self) -> tuple[bytes, str]:
        if not self.m.get("img"):
            raise SalaError("Este mapa no tiene imagen.", 404)
        archivo = self.sala.state.data_dir / "mapas" / f"{self.sala.campana['id']}.img"
        if not archivo.exists():
            raise SalaError("Este mapa no tiene imagen.", 404)
        return archivo.read_bytes(), self.m["tipo_img"]

    def configurar(self, uid: str, cambios: dict[str, Any]) -> None:
        self.sala.solo_master(uid)
        m = self.m
        for k in ("cols", "filas"):
            if k in cambios:
                m[k] = max(5, min(geo.MAX_LADO, int(cambios[k])))
        if cambios.get("quitar_imagen"):
            m["img"] = ""
        # Lo que quedó afuera al achicar, se acomoda al borde.
        for f in m["fichas"].values():
            t = f.get("tam", 1)
            f["x"] = max(0, min(f["x"], m["cols"] - t))
            f["y"] = max(0, min(f["y"], m["filas"] - t))
        m["paredes"] = [
            p
            for p in m["paredes"]
            if max(p["x1"], p["x2"]) <= m["cols"] and max(p["y1"], p["y2"]) <= m["filas"]
        ]
        self._guardar()

    def clima(self, uid: str, tipo: str, vision: int | None) -> None:
        self.sala.solo_master(uid)
        if tipo not in geo.CLIMAS:
            raise SalaError("Ese clima no existe.", 422)
        defecto = geo.CLIMAS[tipo][1]
        self.m["clima"] = {
            "tipo": tipo,
            "vision": max(0, min(1000, defecto if vision is None else vision)),
        }
        self.sala.store.anotar(
            self.sala.campana, uid, "mapa", texto=f"Clima: {geo.CLIMAS[tipo][0]}."
        )
        self._guardar()

    def poner_pared(self, uid: str, pared: dict[str, Any]) -> str:
        self.sala.solo_master(uid)
        m = self.m
        if len(m["paredes"]) >= geo.MAX_PAREDES:
            raise SalaError("Hay demasiadas paredes en este mapa.", 422)
        if pared["tipo"] not in geo.PAREDES:
            raise SalaError("Ese tipo de pared no existe.", 422)
        x1, y1, x2, y2 = (int(pared[k]) for k in ("x1", "y1", "x2", "y2"))
        if (x1, y1) == (x2, y2):
            raise SalaError("La pared tiene que ir de un punto a otro.", 422)
        for x, y in ((x1, y1), (x2, y2)):
            if not (0 <= x <= m["cols"] and 0 <= y <= m["filas"]):
                raise SalaError("La pared se sale del mapa.", 422)
        nueva = {"id": self._id("p"), "tipo": pared["tipo"], "x1": x1, "y1": y1, "x2": x2, "y2": y2}
        if nueva["tipo"] == "puerta":
            nueva["abierta"] = False
        m["paredes"].append(nueva)
        self._guardar()
        return nueva["id"]

    def quitar_pared(self, uid: str, pid: str) -> None:
        self.sala.solo_master(uid)
        antes = len(self.m["paredes"])
        self.m["paredes"] = [p for p in self.m["paredes"] if p["id"] != pid]
        if len(self.m["paredes"]) == antes:
            raise SalaError("Esa pared ya no está.", 404)
        self._guardar()

    def borrar_paredes(self, uid: str) -> None:
        self.sala.solo_master(uid)
        self.m["paredes"] = []
        self._guardar()

    def puerta(self, uid: str, pid: str) -> None:
        """Abre o cierra una puerta. Un jugador, solo si tiene una ficha al lado."""
        p = next((p for p in self.m["paredes"] if p["id"] == pid and p["tipo"] == "puerta"), None)
        if p is None:
            raise SalaError("Esa puerta ya no está.", 404)
        if not self.sala.es_master(uid):
            medio = ((p["x1"] + p["x2"]) / 2, (p["y1"] + p["y2"]) / 2)
            cerca = any(
                f.get("de") == uid
                and min(
                    math.hypot(x + 0.5 - medio[0], y + 0.5 - medio[1]) for x, y in geo.casillas(f)
                )
                <= 1.6
                for f in self.m["fichas"].values()
            )
            if not cerca:
                raise SalaError("Tenés que estar al lado de la puerta.", 403)
        p["abierta"] = not p.get("abierta")
        self._guardar()

    # ── fichas ─────────────────────────────────────────────────────────────

    def _ficha_pj(self, uid: str, de: str, x: int, y: int) -> dict[str, Any]:
        if de != uid and not self.sala.es_master(uid):
            raise SalaError("Solo podés poner tu propio personaje.", 403)
        p = self._pjs().get(de)
        if p is None or not p.get("listo"):
            raise SalaError("Ese jugador todavía no eligió un personaje armado.", 409)
        if any(f["tipo"] == "pj" and f["de"] == de for f in self.m["fichas"].values()):
            raise SalaError("Ese personaje ya está en el mapa.", 409)
        self._dentro(x, y)
        return {
            "tipo": "pj",
            "de": de,
            "nombre": p["nombre"],
            "tam": 1,
            "vel": int(p.get("velocidad", 30) or 30),
        }

    def poner_ficha(self, uid: str, datos: dict[str, Any]) -> str:
        m = self.m
        master = self.sala.es_master(uid)
        if len(m["fichas"]) >= geo.MAX_FICHAS:
            raise SalaError("Hay demasiadas fichas en este mapa.", 422)
        tipo = datos.get("tipo", "pj")
        x, y = int(datos.get("x", 0)), int(datos.get("y", 0))
        if tipo == "pj":
            ficha = self._ficha_pj(uid, str(datos.get("de") or uid), x, y)
        elif tipo == "monstruo":
            if not master:
                raise SalaError("Los monstruos los pone el máster.", 403)
            loader = self.sala.state.loader
            assert loader is not None
            mon = loader.get_monster(str(datos.get("slug", "")))
            if mon is None:
                raise SalaError("No encontré ese monstruo.", 404)
            tam = geo.TAMANOS.get(str(getattr(mon.creature_size, "value", mon.creature_size)), 1)
            self._dentro(x, y, tam)
            iguales = sum(1 for f in m["fichas"].values() if f.get("slug") == mon.slug)
            nombre = nombre_es("monsters", mon.slug, mon.name)
            ficha = {
                "tipo": "monstruo",
                "de": "",
                "slug": mon.slug,
                "nombre": f"{nombre} {iguales + 1}" if iguales else nombre,
                "tam": tam,
                "pg": mon.hp,
                "pg_max": mon.hp,
                "ca": mon.ac,
                "vel": int(mon.movement.walk or 30),
                "des": (int(mon.ability_scores.dex) - 10) // 2,
            }
        else:
            if not master:
                raise SalaError("Eso lo pone el máster.", 403)
            tam = max(1, min(4, int(datos.get("tam", 1))))
            self._dentro(x, y, tam)
            pg = max(0, min(9999, int(datos.get("pg", 10))))
            ficha = {
                "tipo": "otro",
                "de": "",
                "nombre": str(datos.get("nombre") or "Ficha")[:40],
                "tam": tam,
                "pg": pg,
                "pg_max": pg,
                "ca": max(0, min(40, int(datos.get("ca", 10)))),
                "vel": 30,
            }
        fid = self._id("f")
        ficha |= {
            "id": fid,
            "x": x,
            "y": y,
            "oculto": bool(datos.get("oculto")) and master,
            "estados": "",
            "movido": 0,
            "color": _COLORES[len(m["fichas"]) % len(_COLORES)],
        }
        m["fichas"][fid] = ficha
        if m["combate"]["activo"]:
            self._sumar_al_orden(uid, ficha)
        self._guardar()
        return fid

    def quitar_ficha(self, uid: str, fid: str) -> None:
        # Solo el máster: un jugador que saca su ficha no puede quedar mirando todo.
        self.sala.solo_master(uid)
        self._ficha(fid)
        self._sacar(fid)
        self._guardar()

    def renombrar(self, uid: str, nombre: str) -> None:
        """Cambió de personaje: su ficha toma el nombre nuevo."""
        for f in (self.sala.campana.get("mapa") or {}).get("fichas", {}).values():
            if f["tipo"] == "pj" and f.get("de") == uid:
                f["nombre"] = nombre

    def quitar_de(self, uid: str) -> None:
        """Se levantó de la mesa o lo sacaron: su personaje sale del mapa."""
        if "mapa" not in self.sala.campana:
            return
        fids = [
            f["id"] for f in self.m["fichas"].values() if f["tipo"] == "pj" and f.get("de") == uid
        ]
        for fid in fids:
            self._sacar(fid)
        if fids:
            self._guardar()

    def _sacar(self, fid: str) -> None:
        del self.m["fichas"][fid]
        c = self.m["combate"]
        if fid not in c["orden"]:
            return
        i = c["orden"].index(fid)
        tenia_turno = i == c["turno"]
        c["orden"].remove(fid)
        if i < c["turno"]:
            c["turno"] -= 1
        c["turno"] = c["turno"] % len(c["orden"]) if c["orden"] else 0
        if tenia_turno and c["orden"]:
            sigue = self.m["fichas"][c["orden"][c["turno"]]]
            sigue["movido"], sigue["corre"] = 0, False

    def _bono_iniciativa(self, f: dict[str, Any]) -> int:
        if f["tipo"] == "pj":
            return int((self._pjs().get(f["de"]) or {}).get("iniciativa", 0))
        return int(f.get("des", 0))

    def _sumar_al_orden(self, uid: str, f: dict[str, Any]) -> None:
        """Una ficha que llega con el combate empezado tira iniciativa y entra en su lugar."""
        m, c = self.m, self.m["combate"]
        f["iniciativa"] = tirar(f"1d20{self._bono_iniciativa(f):+d}")["total"]
        f["movido"], f["corre"] = 0, False
        i = 0
        while (
            i < len(c["orden"])
            and int(m["fichas"][c["orden"][i]].get("iniciativa", 0)) >= f["iniciativa"]
        ):
            i += 1
        c["orden"].insert(i, f["id"])
        if i <= c["turno"] and len(c["orden"]) > 1:
            c["turno"] += 1
        texto = f"{f['nombre']} entra al combate con iniciativa {f['iniciativa']}."
        self.sala.store.anotar(
            self.sala.campana, uid, "mapa", texto=texto, secreta=bool(f.get("oculto"))
        )

    def cambiar_ficha(self, uid: str, fid: str, cambios: dict[str, Any]) -> None:
        """Cosas del máster: ocultar, PG, CA, nombre, tamaño y estados."""
        f = self._ficha(fid)
        master = self.sala.es_master(uid)
        if "estados" in cambios:
            self._suya_o_master(uid, f)
            f["estados"] = str(cambios["estados"])[:120]
        if not master and set(cambios) - {"estados"}:
            raise SalaError("Eso lo cambia el máster.", 403)
        if "oculto" in cambios:
            f["oculto"] = bool(cambios["oculto"])
        if "nombre" in cambios and f["tipo"] != "pj":
            f["nombre"] = str(cambios["nombre"])[:40] or f["nombre"]
        if "pg" in cambios:
            if f["tipo"] == "pj":
                self.sala.cambiar_mesa(uid, f["de"], {"pg": int(cambios["pg"])})
            else:
                f["pg"] = max(0, min(f.get("pg_max", 0), int(cambios["pg"])))
        if "ca" in cambios and f["tipo"] != "pj":
            f["ca"] = max(0, min(40, int(cambios["ca"])))
        self._guardar()

    def mover(self, uid: str, fid: str, x: int, y: int) -> dict[str, Any]:
        f = self._ficha(fid)
        self._suya_o_master(uid, f)
        master = self.sala.es_master(uid)
        self._dentro(x, y, f.get("tam", 1))
        c = self.m["combate"]
        if c["activo"] and not master and c["orden"] and c["orden"][c["turno"]] != fid:
            raise SalaError("Todavía no es tu turno.", 409)
        destino = dict(f, x=x, y=y)
        distancia = geo.pies_entre_casillas((f["x"], f["y"]), (x, y), self.m["pies"])
        if not master:
            segs = geo.segmentos(self.m["paredes"], "paso")
            if not geo.libre(geo.centro(f), geo.centro(destino), segs):
                raise SalaError("Algo te impide pasar por ahí.", 409)
            if c["activo"]:
                queda = f.get("vel", 30) * (2 if f.get("corre") else 1) - f.get("movido", 0)
                if distancia > queda:
                    raise SalaError(
                        f"No llegás: te quedan {max(0, queda)} pies de movimiento.", 409
                    )
        f["x"], f["y"] = x, y
        if c["activo"]:
            f["movido"] = f.get("movido", 0) + distancia
        self._guardar()
        return {"pies": distancia}

    def correr(self, uid: str, fid: str) -> None:
        """Carrera: duplica el movimiento de este turno."""
        f = self._ficha(fid)
        self._suya_o_master(uid, f)
        f["corre"] = True
        self.sala.store.anotar(
            self.sala.campana, uid, "mapa", texto=f"{f['nombre']} usa la acción de Carrera."
        )
        self._guardar()

    # ── combate por turnos ─────────────────────────────────────────────────

    def empezar_combate(self, uid: str) -> None:
        self.sala.solo_master(uid)
        m = self.m
        if not m["fichas"]:
            raise SalaError("Primero poné fichas en el mapa.", 409)
        tiradas = []
        for f in m["fichas"].values():
            bono = self._bono_iniciativa(f)
            t = tirar(f"1d20{bono:+d}")
            f["iniciativa"] = t["total"]
            f["movido"], f["corre"] = 0, False
            tiradas.append((t["total"], bono, f["id"]))
        tiradas.sort(key=lambda x: (-x[0], -x[1], secrets.randbelow(1000)))
        m["combate"] = {
            "activo": True,
            "orden": [fid for _, _, fid in tiradas],
            "turno": 0,
            "ronda": 1,
        }

        # Los jugadores no se enteran de las fichas ocultas: el máster ve la lista entera.
        def lista(con_ocultas: bool) -> str:
            return ", ".join(
                f"{m['fichas'][fid]['nombre']} {total}"
                for total, _, fid in tiradas
                if con_ocultas or not m["fichas"][fid].get("oculto")
            )

        texto = "¡Empieza el combate! Iniciativa: {}."
        self.sala.store.anotar(self.sala.campana, uid, "mapa", texto=texto.format(lista(False)))
        if any(f.get("oculto") for f in m["fichas"].values()):
            self.sala.store.anotar(
                self.sala.campana, uid, "mapa", texto=texto.format(lista(True)), secreta=True
            )
        self._guardar()

    def pasar_turno(self, uid: str) -> None:
        m, c = self.m, self.m["combate"]
        if not c["activo"] or not c["orden"]:
            raise SalaError("No hay un combate en marcha.", 409)
        actual = m["fichas"].get(c["orden"][c["turno"]])
        if not self.sala.es_master(uid) and (actual is None or actual.get("de") != uid):
            raise SalaError("Solo pasa el turno quien lo tiene (o el máster).", 403)
        c["turno"] += 1
        if c["turno"] >= len(c["orden"]):
            c["turno"], c["ronda"] = 0, c["ronda"] + 1
        nuevo = m["fichas"][c["orden"][c["turno"]]]
        nuevo["movido"], nuevo["corre"] = 0, False
        # Las marcas que dejó quien empieza su turno se borran (duran hasta su próximo turno).
        m["zonas"] = [z for z in m["zonas"] if z.get("por") != nuevo["id"] or z.get("fija")]
        self.sala.store.anotar(
            self.sala.campana,
            uid,
            "mapa",
            texto=f"Ronda {c['ronda']}: turno de {nuevo['nombre']}.",
            secreta=bool(nuevo.get("oculto")),
        )
        self._guardar()

    def terminar_combate(self, uid: str) -> None:
        self.sala.solo_master(uid)
        self.m["combate"] = {"activo": False, "orden": [], "turno": 0, "ronda": 0}
        self.m["zonas"] = [z for z in self.m["zonas"] if z.get("fija")]
        self.sala.store.anotar(self.sala.campana, uid, "mapa", texto="Terminó el combate.")
        self._guardar()

    # ── zonas marcadas ─────────────────────────────────────────────────────

    def marcar(self, uid: str, z: dict[str, Any]) -> str:
        """Marca un área a mano (el máster, o un jugador desde su ficha)."""
        m = self.m
        if len(m["zonas"]) >= geo.MAX_ZONAS:
            raise SalaError("Hay demasiadas marcas: borrá alguna.", 422)
        if z.get("forma") not in ("circulo", "cubo", "cono", "linea"):
            raise SalaError("Esa forma no existe.", 422)
        por = z.get("por") or ""
        if por:
            self._suya_o_master(uid, self._ficha(por))
        elif not self.sala.es_master(uid):
            raise SalaError("Elegí desde qué ficha marcás.", 422)
        zid = self._id("z")
        m["zonas"].append(
            {
                "id": zid,
                "forma": z["forma"],
                "ox": float(z.get("ox", 0)),
                "oy": float(z.get("oy", 0)),
                "dx": float(z.get("dx", 0)),
                "dy": float(z.get("dy", 0)),
                "pies": max(5, min(500, int(z.get("pies", 20)))),
                "ancho": max(5, min(100, int(z.get("ancho", 5)))),
                "nombre": str(z.get("nombre") or "")[:40],
                "por": por,
                "uid": uid,
                "fija": bool(z.get("fija")) and self.sala.es_master(uid),
                "color": str(z.get("color") or "#d9822b")[:9]
                if re.fullmatch(r"#[0-9a-fA-F]{6}", str(z.get("color") or ""))
                else "#d9822b",
            }
        )
        self._guardar()
        return zid

    def borrar_zona(self, uid: str, zid: str) -> None:
        z = next((z for z in self.m["zonas"] if z["id"] == zid), None)
        if z is None:
            raise SalaError("Esa marca ya no está.", 404)
        if z["uid"] != uid and not self.sala.es_master(uid):
            raise SalaError("Esa marca la puso otro.", 403)
        self.m["zonas"].remove(z)
        self._guardar()

    def _celdas_zona(self, z: dict[str, Any]) -> set[tuple[int, int]]:
        m = self.m
        clave = (
            "zona",
            z["id"],
            z["forma"],
            z["ox"],
            z["oy"],
            z["dx"],
            z["dy"],
            z["pies"],
            z["ancho"],
            m["cols"],
            m["filas"],
            self._huella_paredes(),
        )
        if clave not in self._cache_zonas:
            if len(self._cache_zonas) > 200:
                self._cache_zonas.clear()
            self._cache_zonas[clave] = self._calcular_zona(z)
        return self._cache_zonas[clave]

    def _calcular_zona(self, z: dict[str, Any]) -> set[tuple[int, int]]:
        m = self.m
        lado = m["pies"]
        forma = z["forma"]
        tam = z["pies"] / lado
        celdas = geo.area(
            forma,
            (z["ox"], z["oy"]),
            (z["dx"], z["dy"]),
            tam,
            z["ancho"] / lado,
            m["cols"],
            m["filas"],
        )
        desde = (z["dx"], z["dy"]) if forma in ("circulo", "cubo") else (z["ox"], z["oy"])
        return geo.con_efecto(celdas, desde, m["paredes"])

    # ── lo que ve cada uno ─────────────────────────────────────────────────

    def _alcance_vision(self) -> float:
        v = int(self.m["clima"].get("vision", 0) or 0)
        return v / self.m["pies"] if v else 0

    def _vistas(self, uid: str) -> set[tuple[int, int]] | None:
        """Casillas que ve un jugador (con todas sus fichas). ``None``: ve todo."""
        if self.sala.es_master(uid):
            return None
        mias = [f for f in self.m["fichas"].values() if f.get("de") == uid]
        if not mias:
            return set()  # sin ficha en el mapa no ve nada (salvo a los otros personajes)
        m = self.m
        ojos = [geo.centro(f) for f in mias]
        clave = (tuple(ojos), m["cols"], m["filas"], self._alcance_vision(), self._huella_paredes())
        if clave not in self._cache_vista:
            if len(self._cache_vista) > 64:
                self._cache_vista.clear()
            self._cache_vista[clave] = geo.visibles(
                ojos, m["cols"], m["filas"], m["paredes"], self._alcance_vision()
            )
        return self._cache_vista[clave]

    def _huella_paredes(self) -> tuple[Any, ...]:
        return tuple((p["id"], bool(p.get("abierta"))) for p in self.m["paredes"])

    def estado(self, uid: str) -> dict[str, Any]:
        m = self.m
        master = self.sala.es_master(uid)
        vistas = self._vistas(uid)

        def se_ve(f: dict[str, Any]) -> bool:
            if master or f.get("de") == uid:
                return True
            if f.get("oculto"):
                return False
            if f["tipo"] == "pj":
                return True  # los compañeros siempre se ubican entre ellos
            return vistas is None or any(c in vistas for c in geo.casillas(f))

        fichas = []
        for f in m["fichas"].values():
            if not se_ve(f):
                continue
            pg, pg_max, ca = self._vida(f)
            propia = master or f.get("de") == uid or f["tipo"] == "pj"
            fichas.append(
                {
                    "id": f["id"],
                    "tipo": f["tipo"],
                    "de": f.get("de", ""),
                    "nombre": (self._pjs().get(f["de"]) or {}).get("nombre", f["nombre"])
                    if f["tipo"] == "pj"
                    else f["nombre"],
                    "x": f["x"],
                    "y": f["y"],
                    "tam": f.get("tam", 1),
                    "color": f.get("color"),
                    "estados": f.get("estados", ""),
                    "oculto": bool(f.get("oculto")),
                    "mia": self._es_suya(uid, f),
                    "pg": pg if propia else None,
                    "pg_max": pg_max if propia else None,
                    "ca": ca if propia else None,
                    "salud": _salud(pg, pg_max),
                    "vel": f.get("vel", 30),
                    "movido": f.get("movido", 0),
                    "corre": bool(f.get("corre")),
                    "slug": f.get("slug", "") if master else "",
                    "retrato": (self._pjs().get(f["de"]) or {}).get("retrato", "")
                    if f["tipo"] == "pj"
                    else "",
                }
            )
        ids = {f["id"] for f in fichas}
        c = m["combate"]
        paredes = [p for p in m["paredes"] if master or p["tipo"] not in geo.OCULTAS]
        zonas = []
        for z in m["zonas"]:
            celdas = sorted(self._celdas_zona(z))
            zonas.append(
                {
                    k: z[k]
                    for k in (
                        "id",
                        "forma",
                        "ox",
                        "oy",
                        "dx",
                        "dy",
                        "pies",
                        "ancho",
                        "nombre",
                        "color",
                        "fija",
                    )
                }
                | {"mia": z["uid"] == uid or master, "celdas": celdas}
            )
        return {
            "img": m["img"],
            "cols": m["cols"],
            "filas": m["filas"],
            "pies": m["pies"],
            "clima": m["clima"] | {"nombre": geo.CLIMAS.get(m["clima"]["tipo"], ("", 0))[0]},
            "paredes": paredes,
            "fichas": fichas,
            "zonas": zonas,
            "combate": {
                "activo": c["activo"],
                "ronda": c["ronda"],
                "orden": [fid for fid in c["orden"] if fid in ids],
                "turno_de": c["orden"][c["turno"]] if c["activo"] and c["orden"] else None,
            },
            "vision": geo.mascara(vistas, m["cols"], m["filas"]) if vistas is not None else None,
        }

    # ── acciones (la botonera) ─────────────────────────────────────────────

    async def acciones(self, uid: str, fid: str) -> list[dict[str, Any]]:
        f = self._ficha(fid)
        self._suya_o_master(uid, f)
        loader = self.sala.state.loader
        assert loader is not None
        if f["tipo"] == "monstruo":
            return acciones_de_monstruo(f["slug"], loader)
        if f["tipo"] != "pj":
            return []
        p = self._pjs().get(f["de"])
        if p is None:
            return []
        datos = self.sala.leer_personaje(f["de"], p["pid"])
        h = await asyncio.to_thread(self.sala._calcular, datos)
        if h is None:
            return []
        nivel = sum(
            int(v)
            for v in ((datos.get("datos") or {}).get("build") or {}).get("classes", {}).values()
        )
        conjuros = list((datos.get("datos") or {}).get("conjuros") or [])
        return acciones_de_personaje(h, conjuros, loader, nivel)

    def _salvacion(self, f: dict[str, Any], car: str, hojas: dict[str, dict[str, Any]]) -> int:
        if f["tipo"] == "monstruo":
            loader = self.sala.state.loader
            assert loader is not None
            return salvacion_de_monstruo(f["slug"], car, loader)
        h = hojas.get(f["de"])
        if h:
            for s in h.get("salvaciones", []):
                if s.get("slug") == car:
                    return int(s.get("bono", 0))
        return 0

    async def actuar(
        self,
        uid: str,
        fid: str,
        accion_id: str,
        objetivos: list[str],
        punto: dict[str, float] | None,
    ) -> dict[str, Any]:
        """Resuelve una acción de la botonera: tira en el servidor y aplica el daño."""
        f = self._ficha(fid)
        self._suya_o_master(uid, f)
        c = self.m["combate"]
        if (
            c["activo"]
            and not self.sala.es_master(uid)
            and c["orden"]
            and c["orden"][c["turno"]] != fid
        ):
            raise SalaError("Todavía no es tu turno.", 409)
        if not self.sala.es_master(uid) and self._vida(f)[0] <= 0:
            raise SalaError(f"{f['nombre']} está caído: con 0 PG no puede actuar.", 409)
        lista = await self.acciones(uid, fid)
        accion = next((a for a in lista if a["id"] == accion_id), None)
        if accion is None:
            raise SalaError("Esa acción no está en la hoja.", 404)
        zona_id = None
        if accion.get("area"):
            zona_id, blancos = self._blancos_area(uid, f, accion, punto)
        else:
            blancos = self._blancos_elegidos(uid, f, accion, objetivos)
        hojas = await self._hojas_para_salvar(accion, blancos)
        lineas = self._resolver(accion, blancos, hojas)
        # Lo que les pasa a las fichas ocultas lo ve solo el máster.
        a_la_vista = [g for g in blancos if not g.get("oculto")]
        publicas = [li for g, li in zip(blancos, lineas, strict=False) if not g.get("oculto")]
        if not blancos:
            publicas = lineas
        ocultas = [li for g, li in zip(blancos, lineas, strict=False) if g.get("oculto")]
        en_area = f" ({len(a_la_vista)} en el área)" if accion.get("area") else ""
        texto = f"{f['nombre']} usa {accion['nombre']}{en_area}."
        campana = self.sala.campana
        # Si quien actúa está oculto, todo queda entre el máster y nadie más.
        secreta = bool(f.get("oculto"))
        self.sala.store.anotar(
            campana,
            uid,
            "accion",
            texto=texto,
            lineas=publicas,
            personaje=f["nombre"],
            secreta=secreta,
        )
        if ocultas:
            self.sala.store.anotar(
                campana,
                uid,
                "accion",
                texto=f"{f['nombre']} usa {accion['nombre']} (fichas ocultas).",
                lineas=ocultas,
                personaje=f["nombre"],
                secreta=True,
                solo_master=True,
            )
        self._guardar()
        ve_todo = self.sala.es_master(uid)
        return {"texto": texto, "lineas": lineas if ve_todo else publicas, "zona": zona_id}

    def _blancos_area(
        self, uid: str, f: dict[str, Any], accion: dict[str, Any], punto: dict[str, float] | None
    ) -> tuple[str, list[dict[str, Any]]]:
        m, area = self.m, accion["area"]
        alcance = accion.get("alcance") or 0
        if punto is None:
            raise SalaError("Elegí en el mapa dónde va el área.", 422)
        px, py = float(punto["x"]), float(punto["y"])
        if not (0 <= px <= m["cols"] and 0 <= py <= m["filas"]):
            raise SalaError("Eso queda fuera del mapa.", 422)
        # Cono y línea salen de quien lanza; las demás áreas se ponen a distancia.
        desde_si = area["forma"] in ("cono", "linea") or alcance == 0
        if not desde_si and not self.sala.es_master(uid):
            if geo.pies_a_punto(f, (px, py), m["pies"]) > alcance:
                raise SalaError(f"Está demasiado lejos: el alcance es de {alcance} pies.", 409)
            if not geo.libre(geo.centro(f), (px, py), geo.segmentos(m["paredes"], "vista")):
                raise SalaError("No ves ese lugar.", 409)
        ox, oy = geo.centro(f)
        zona_id = self.marcar(
            uid,
            {
                "forma": area["forma"],
                "ox": ox,
                "oy": oy,
                "dx": px,
                "dy": py,
                "pies": area["pies"],
                "ancho": area.get("ancho", 5),
                "nombre": accion["nombre"],
                "por": f["id"],
            },
        )
        z = next(z for z in m["zonas"] if z["id"] == zona_id)
        celdas = self._celdas_zona(z)
        sin_mi = area["forma"] in ("cono", "linea")
        blancos = [
            g
            for g in m["fichas"].values()
            if any(cc in celdas for cc in geo.casillas(g)) and not (sin_mi and g["id"] == f["id"])
        ]
        return zona_id, blancos

    def _blancos_elegidos(
        self, uid: str, f: dict[str, Any], accion: dict[str, Any], objetivos: list[str]
    ) -> list[dict[str, Any]]:
        if not objetivos:
            raise SalaError("Elegí a quién va dirigida.", 422)
        blancos = [self._ficha(o) for o in dict.fromkeys(objetivos[:10])]
        if self.sala.es_master(uid):
            return blancos
        m = self.m
        alcance = max(int(accion.get("alcance") or 0), 5)
        for g in blancos:
            if g["id"] == f["id"]:
                continue
            if g.get("oculto") or not geo.ve_a(f, g, m["paredes"], self._alcance_vision()):
                raise SalaError(f"No ves a {g['nombre']}.", 409)
            lejos = geo.pies_entre(f, g, m["pies"])
            if lejos > alcance:
                raise SalaError(
                    f"{g['nombre']} está a {lejos} pies y el alcance es de {alcance}.", 409
                )
        return blancos

    async def _hojas_para_salvar(
        self, accion: dict[str, Any], blancos: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        """Las hojas de los personajes que tienen que tirar una salvación."""
        hojas: dict[str, dict[str, Any]] = {}
        if accion["tipo"] != "salvacion":
            return hojas
        for g in blancos:
            p = self._pjs().get(g.get("de", "")) if g["tipo"] == "pj" else None
            if p and g["de"] not in hojas:
                datos = self.sala.leer_personaje(g["de"], p["pid"])
                h = await asyncio.to_thread(self.sala._calcular, datos)
                if h:
                    hojas[g["de"]] = h
        return hojas

    def _resolver(
        self,
        accion: dict[str, Any],
        blancos: list[dict[str, Any]],
        hojas: dict[str, dict[str, Any]],
    ) -> list[str]:
        tipo = accion["tipo"]
        danio = accion.get("danio") or ""
        # En un área, el daño se tira una sola vez para todos (como en la mesa).
        comun = tirar(danio)["total"] if danio and tipo == "salvacion" else 0
        lineas = []
        for g in blancos:
            if tipo == "ataque":
                lineas.append(self._atacar(accion, g))
            elif tipo == "salvacion":
                lineas.append(self._salvar(accion, g, hojas, comun))
            elif tipo == "danio":
                lineas.append(self._daniar(g, self._danio_directo(accion, blancos, g), accion))
            elif tipo == "cura":
                antes, despues = self._cambiar_pg(g, tirar(danio)["total"])
                lineas.append(f"{g['nombre']}: recupera {despues - antes} PG.")
        return lineas or ["No hay nadie en el área."]

    @staticmethod
    def _danio_directo(
        accion: dict[str, Any], blancos: list[dict[str, Any]], g: dict[str, Any]
    ) -> int:
        """Proyectil mágico: los dardos se reparten entre los blancos y cada uno tira aparte."""
        dardos = int(accion.get("dardos") or 1)
        mios = dardos // len(blancos) + (1 if blancos.index(g) < dardos % len(blancos) else 0)
        return sum(tirar(accion["danio"])["total"] for _ in range(max(1, mios)))

    def _daniar(
        self, g: dict[str, Any], total: int, accion: dict[str, Any], antes_txt: str = ""
    ) -> str:
        antes, despues = self._cambiar_pg(g, -total)
        cae = " Cae." if antes > 0 and despues == 0 else ""
        return f"{g['nombre']}: {antes_txt}{total} de daño {accion.get('tipo_danio') or ''}.{cae}"

    def _atacar(self, accion: dict[str, Any], g: dict[str, Any]) -> str:
        ca = self._vida(g)[2]
        t = tirar(f"1d20{int(accion['bono']):+d}")
        natural = t["detalle"][0]["caras"][0]
        critico = natural == 20
        if natural == 1 or (not critico and t["total"] < ca):
            return f"{g['nombre']}: {t['total']} contra CA {ca} → falla."
        danio = accion.get("danio") or ""
        total = tirar(danio)["total"] if danio else 0
        if critico and danio:
            # Crítico: los dados de daño se tiran dos veces.
            total += tirar("+".join(re.findall(r"\d+d\d+", danio)) or "0")["total"]
        aviso = "¡CRÍTICO! pega, " if critico else "pega, "
        return self._daniar(g, total, accion, f"{t['total']} contra CA {ca} → {aviso}")

    def _salvar(
        self,
        accion: dict[str, Any],
        g: dict[str, Any],
        hojas: dict[str, dict[str, Any]],
        comun: int,
    ) -> str:
        car = accion.get("salvacion", "dex")
        t = tirar(f"1d20{self._salvacion(g, car, hojas):+d}")
        cd = int(accion.get("cd", 10))
        salva = t["total"] >= cd
        texto = f"salvación de {_CAR_ES.get(car, car)} {t['total']} contra CD {cd} → "
        texto += "se salva" if salva else "no se salva"
        total = (comun // 2 if accion.get("mitad") else 0) if salva else comun
        if not accion.get("danio"):
            return f"{g['nombre']}: {texto}."
        return self._daniar(g, total, accion, f"{texto}, ")


__all__ = ["MapaSala", "mapa_vacio"]
