"""La sala de una partida online: quién está conectado, permisos, dados y chat.

La PC del que hostea corre dos aplicaciones distintas:

* la de siempre (``app.py``), que solo atiende a esa misma PC;
* la de la sala (``sala_app.py``), en otro puerto, que es la única a la que
  llega internet y publica una lista corta de rutas.

``Sala`` es lo que comparten. Sus métodos corren todos en el mismo hilo.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import re
import secrets
import time
from collections import Counter, deque
from typing import TYPE_CHECKING, Any, Final

from fastapi import HTTPException

from nat20_bridge import fichas
from nat20_bridge.interfaz import HojaRequest, PersonajesStore, hoja
from nat20_bridge.laboratorio import PersonajeLab, peticion_personaje
from nat20_bridge.sala_datos import (
    MAX_PERSONAS,
    SalaError,
    SalaStore,
    ahora,
    cifrar_clave,
    clave_correcta,
    revisar_clave,
)

if TYPE_CHECKING:
    from nat20_bridge.state import BridgeState

#: Segundos que se deja abierto un pedido de novedades si no hay ninguna.
ESPERA: Final = 20.0
DURACION_SESION: Final = 12 * 3600.0
MAX_PERSONAJES: Final = 20
MAX_ESPERAS_POR_PERSONA: Final = 6

_IMAGEN = re.compile(r"^data:(image/(?:png|jpeg|webp|gif));base64,", re.ASCII)
_TERMINO = re.compile(r"([+-]?)(?:(\d{0,3})d(\d{1,4})|(\d{1,4}))")


def tirar(dados: str, modo: str = "normal") -> dict[str, Any]:
    """Tira ``2d6+3`` y parecidos; los dados salen en el servidor, así nadie
    los puede arreglar. ``modo`` (ventaja/desventaja) vale para un d20."""
    texto = re.sub(r"\s*([+-])\s*", r"\1", dados.lower().strip())
    terminos = list(_TERMINO.finditer(texto))
    armado = "".join(m.group(0) for m in terminos)
    if not terminos or armado != texto or len(terminos) > 10:
        raise SalaError("No entendí esos dados. Escribilos así: 1d20+5 o 2d6+3.", 422)
    if any(not m.group(1) for m in terminos[1:]):
        raise SalaError("Falta un + o un - entre los dados.", 422)
    azar = secrets.SystemRandom()
    total = 0
    detalle: list[dict[str, Any]] = []
    for m in terminos:
        signo = -1 if m.group(1) == "-" else 1
        if m.group(4) is not None:
            total += signo * int(m.group(4))
            detalle.append({"fijo": signo * int(m.group(4))})
            continue
        cantidad, caras = int(m.group(2) or 1), int(m.group(3))
        if not 1 <= cantidad <= 100 or not 2 <= caras <= 1000:
            raise SalaError("Son hasta 100 dados por vez, de 2 a 1000 caras.", 422)
        salieron = [azar.randint(1, caras) for _ in range(cantidad)]
        fila: dict[str, Any] = {"dado": f"{cantidad}d{caras}", "signo": signo, "caras": salieron}
        if modo != "normal" and cantidad == 1 and caras == 20:
            otro = azar.randint(1, caras)
            queda = max(salieron[0], otro) if modo == "ventaja" else min(salieron[0], otro)
            fila["descartado"] = salieron[0] + otro - queda
            salieron[0] = queda
            fila["modo"] = modo
        total += signo * sum(salieron)
        detalle.append(fila)
    return {"dados": texto, "total": total, "detalle": detalle}


class Frenos:
    """Cuántas veces se hizo algo hace poco (contra quien prueba contraseñas)."""

    def __init__(self) -> None:
        self._veces: dict[str, deque[float]] = {}

    def _vigentes(self, clave: str, ventana: float) -> deque[float]:
        cola = self._veces.get(clave) or deque()
        limite = time.monotonic() - ventana
        while cola and cola[0] < limite:
            cola.popleft()
        return cola

    def revisar(self, clave: str, maximo: int, ventana: float) -> None:
        if len(self._vigentes(clave, ventana)) >= maximo:
            raise SalaError("Demasiados intentos seguidos. Esperá un rato y probá de nuevo.", 429)

    def sumar(self, clave: str, ventana: float) -> None:
        if len(self._veces) > 5000:
            self._veces.clear()
        cola = self._vigentes(clave, ventana)
        cola.append(time.monotonic())
        self._veces[clave] = cola

    def contar(self, clave: str, maximo: int, ventana: float) -> None:
        self.revisar(clave, maximo, ventana)
        self.sumar(clave, ventana)

    def olvidar(self, clave: str) -> None:
        self._veces.pop(clave, None)


class Sala:
    def __init__(self, state: BridgeState) -> None:
        self.state = state
        self.store = SalaStore(state.data_dir / "sala.json")
        self.abierta: str | None = None
        self.frenos = Frenos()
        self.version = 1
        self._sesiones: dict[str, tuple[str, float]] = {}
        self._pases: dict[str, float] = {}
        self._esperando: set[asyncio.Future[None]] = set()
        self._activos: Counter[str] = Counter()
        self._visto: dict[str, float] = {}
        self._personajes: dict[str, PersonajesStore] = {}
        self._cifrando = 0
        from nat20_bridge.sala_mapa import MapaSala  # aquí: sala_mapa usa ``tirar`` de este módulo

        self.mapa = MapaSala(self)

    # ── abrir y cerrar ───────────────────────────────────────────────────────

    def activar(self, cid: str) -> dict[str, Any]:
        """Deja una campaña abierta, con sus reglas, para que entre su gente."""
        c = self.store.campana(cid)
        if self.abierta is not None:
            raise SalaError("Ya hay una partida abierta. Cerrala antes de abrir otra.")
        assert self.state.modos_store is not None
        assert self.state.refresh_loader is not None
        if self.state.modos_store.modos.edicion != c["edicion"]:
            self.state.modos_store.cambiar(edicion=c["edicion"])
            self.state.refresh_loader()
        self.state.edicion_fija = c["edicion"]
        self.abierta = cid
        self.cambio()
        return c

    def desactivar(self) -> None:
        self.abierta = None
        self.state.edicion_fija = None
        self._sesiones.clear()
        self._pases.clear()
        self._visto.clear()
        self.cambio()

    @property
    def campana(self) -> dict[str, Any]:
        if self.abierta is None:
            raise SalaError("La partida está cerrada.", 503)
        return self.store.campana(self.abierta)

    # ── novedades y presencia ────────────────────────────────────────────────

    def cambio(self) -> None:
        self.version += 1
        for f in self._esperando:
            if not f.done():
                f.set_result(None)

    async def esperar(self, uid: str, desde: int) -> None:
        """Vuelve cuando haya algo más nuevo que ``desde`` (o tras ``ESPERA``)."""
        if self._activos[uid] >= MAX_ESPERAS_POR_PERSONA:
            raise SalaError("Tenés la partida abierta en demasiadas pestañas.", 429)
        estaba = self.conectado(uid)
        self._activos[uid] += 1
        self._visto[uid] = time.monotonic()
        if not estaba:
            self.cambio()
        futuro: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._esperando.add(futuro)
        try:
            if self.version == desde:
                await asyncio.wait([futuro], timeout=ESPERA)
        finally:
            self._esperando.discard(futuro)
            self._activos[uid] -= 1
            self._visto[uid] = time.monotonic()

    def conectado(self, uid: str) -> bool:
        return self._activos[uid] > 0 or time.monotonic() - self._visto.get(uid, -1e9) < 8

    # ── sesiones ─────────────────────────────────────────────────────────────

    @staticmethod
    def _huella(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def abrir_sesion(self, uid: str) -> str:
        vencidas = [h for h, (_, v) in self._sesiones.items() if v < time.monotonic()]
        for h in vencidas:
            del self._sesiones[h]
        token = secrets.token_urlsafe(32)
        self._sesiones[self._huella(token)] = (uid, time.monotonic() + DURACION_SESION)
        return token

    def quien(self, token: str) -> str | None:
        """El usuario de esa sesión, si sigue en la campaña abierta."""
        uid, vence = self._sesiones.get(self._huella(token), ("", 0.0))
        if self.abierta is None or vence < time.monotonic():
            return None
        return uid if uid in self.campana["miembros"] else None

    def cerrar_sesion(self, token: str) -> None:
        self._sesiones.pop(self._huella(token), None)

    def echar(self, uid: str) -> None:
        self._sesiones = {h: s for h, s in self._sesiones.items() if s[0] != uid}
        self._visto.pop(uid, None)
        self.cambio()

    def pase_anfitrion(self) -> str:
        """Un pase de un solo uso para que el que hostea entre sin contraseña."""
        pase = secrets.token_urlsafe(24)
        self._pases = {self._huella(pase): time.monotonic() + 60}
        return pase

    def usar_pase(self, pase: str) -> str:
        vence = self._pases.pop(self._huella(pase), 0.0)
        if vence < time.monotonic() or self.store.anfitrion is None:
            raise SalaError("Ese acceso ya venció. Volvé a tocar «Entrar a la partida».", 401)
        return self.abrir_sesion(self.store.anfitrion)

    def _con_invitacion(self, codigo: str) -> dict[str, Any]:
        c = self.campana
        if not secrets.compare_digest(codigo.encode(), c["invitacion"].encode()):
            raise SalaError("Esta invitación ya no sirve. Pedí el link nuevo.", 403)
        return c

    def ver_invitacion(self, codigo: str, origen: str) -> dict[str, Any]:
        self.frenos.revisar(f"inv:{origen}", 20, 600)
        try:
            c = self._con_invitacion(codigo)
        except SalaError:
            self.frenos.sumar(f"inv:{origen}", 600)
            raise
        return {
            "campana": c["nombre"],
            "edicion": c["edicion"],
            "lugares": MAX_PERSONAS - len(c["miembros"]),
        }

    async def _scrypt(self, funcion: Any, *args: Any) -> Any:
        # Cada cálculo usa 16 MB y bastante procesador: pocos a la vez.
        if self._cifrando >= 4:
            raise SalaError("Hay mucha gente entrando a la vez. Probá en unos segundos.", 429)
        self._cifrando += 1
        try:
            return await asyncio.to_thread(funcion, *args)
        finally:
            self._cifrando -= 1

    async def registrarse(self, codigo: str, nombre: str, clave: str, origen: str) -> str:
        self.frenos.contar(f"alta:{origen}", 15, 600)
        self.store.revisar_lugar(self._con_invitacion(codigo))
        revisar_clave(clave)
        cifrada = await self._scrypt(cifrar_clave, clave)
        # Otra vez: pudo entrar alguien (o cambiar la invitación) mientras tanto.
        u = self.store.registrar(self._con_invitacion(codigo), nombre, cifrada)
        self.cambio()
        return self.abrir_sesion(u["id"])

    async def entrar(self, nombre: str, clave: str, codigo: str, origen: str) -> str:
        cuenta = f"cuenta:{nombre.casefold()[:40]}"
        self.frenos.contar(f"entrar:{origen}", 20, 600)
        self.frenos.contar(cuenta, 30, 600)
        u = self.store.buscar_usuario(nombre)
        guardada = u["clave"] if u else None
        if not await self._scrypt(clave_correcta, clave[:200], guardada) or u is None:
            raise SalaError("El usuario o la contraseña no coinciden.", 401)
        if self.store.usuarios[u["id"]]["clave"] != guardada:
            raise SalaError("La contraseña cambió recién. Probá con la nueva.", 401)
        if u["id"] not in self.campana["miembros"]:
            self.store.sumar(self._con_invitacion(codigo), u["id"])
            self.cambio()
        self.frenos.olvidar(f"entrar:{origen}")
        self.frenos.olvidar(cuenta)
        return self.abrir_sesion(u["id"])

    async def clave_provisoria(self, uid: str) -> str:
        """Para quien se la olvidó: el que hostea le pasa una nueva."""
        if uid not in self.store.usuarios or uid == self.store.anfitrion:
            raise SalaError("No encontré a esa persona.", 404)
        clave = secrets.token_hex(5)
        self.store.usuarios[uid]["clave"] = await self._scrypt(cifrar_clave, clave)
        self.store.guardar()
        self.echar(uid)
        return clave

    async def cambiar_clave(self, uid: str, actual: str, nueva: str) -> str:
        if uid == self.store.anfitrion:
            raise SalaError("Quien hostea entra desde su computadora, sin contraseña.")
        self.frenos.contar(f"cambio:{uid}", 10, 600)
        revisar_clave(nueva)
        if not await self._scrypt(clave_correcta, actual[:200], self.store.usuarios[uid]["clave"]):
            raise SalaError("La contraseña actual no coincide.", 403)
        self.store.usuarios[uid]["clave"] = await self._scrypt(cifrar_clave, nueva)
        self.store.guardar()
        self.echar(uid)
        return self.abrir_sesion(uid)

    # ── permisos ─────────────────────────────────────────────────────────────

    def es_master(self, uid: str) -> bool:
        return bool(self.campana["miembros"].get(uid) == "master")

    def solo_master(self, uid: str, *, o_anfitrion: bool = False) -> None:
        if not self.es_master(uid) and not (o_anfitrion and uid == self.store.anfitrion):
            raise SalaError("Eso lo puede hacer solo el máster.", 403)

    def propio_o_master(self, uid: str, de: str) -> None:
        if de not in self.campana["miembros"]:
            raise SalaError("Esa persona no está en la campaña.", 404)
        if uid != de and not self.es_master(uid):
            raise SalaError("Solo podés cambiar lo de tu personaje.", 403)

    # ── personajes ───────────────────────────────────────────────────────────

    def personajes(self, uid: str) -> PersonajesStore:
        if uid == self.store.anfitrion:
            # Los del que hostea son los de su Nat20: se leen de nuevo cada vez,
            # porque los escribe la otra aplicación.
            return PersonajesStore(self.state.data_dir / "personajes.json")
        if uid not in self._personajes:
            carpeta = self.state.data_dir / "sala_personajes"
            self._personajes[uid] = PersonajesStore(carpeta / f"{uid}.json")
        return self._personajes[uid]

    def lista_personajes(self, uid: str) -> list[dict[str, Any]]:
        """Los de las reglas de esta campaña (los otros no se pueden usar acá)."""
        ed = self.campana["edicion"]
        return [p for p in self.personajes(uid).lista() if p["edicion"] == ed]

    def leer_personaje(self, uid: str, pid: str) -> dict[str, Any]:
        p = self.personajes(uid).leer(pid)
        if p is None or p.get("edicion") != self.campana["edicion"]:
            raise SalaError("No encontré ese personaje.", 404)
        return p

    async def guardar_personaje(
        self, uid: str, pid: str | None, datos: dict[str, Any]
    ) -> dict[str, Any]:
        if uid == self.store.anfitrion:
            raise SalaError("Tus personajes se editan desde tu Nat20.", 403)
        if datos.get("edicion") != self.campana["edicion"]:
            raise SalaError(f"Esta campaña usa las reglas {self.campana['edicion']}.")
        guardados = self.personajes(uid)
        if pid is not None:
            self.leer_personaje(uid, pid)
        elif len(guardados.lista()) >= MAX_PERSONAJES:
            raise SalaError(f"Se guardan hasta {MAX_PERSONAJES} personajes por persona.")
        p = guardados.guardar(pid, datos)
        en_mesa = self.campana["mesa"].get(uid)
        if en_mesa and en_mesa["pid"] == p["id"]:
            await self.poner_en_mesa(uid, p["id"])
        return p

    def borrar_personaje(self, uid: str, pid: str) -> None:
        if uid == self.store.anfitrion:
            raise SalaError("Tus personajes se editan desde tu Nat20.", 403)
        self.leer_personaje(uid, pid)
        self.personajes(uid).borrar(pid)
        if (self.campana["mesa"].get(uid) or {}).get("pid") == pid:
            self.quitar_de_mesa(uid)

    def _calcular(self, p: dict[str, Any]) -> dict[str, Any] | None:
        """La hoja del motor, o ``None`` si el personaje está a medio armar."""
        fichas.EDICION.set(self.state.edicion_fija or "2024")
        assert self.state.loader is not None
        try:
            ficha = PersonajeLab(nombre=p["nombre"], datos=p.get("datos") or {})
            pedido = peticion_personaje(ficha, self.state.loader, 0)
            return hoja(
                self.state,
                HojaRequest(
                    name=pedido.name,
                    build=pedido.build,
                    spells_known=pedido.spells_known,
                    ajustes=pedido.ajustes,
                ),
            )
        except (HTTPException, ValueError, KeyError, TypeError, AttributeError):
            return None

    async def poner_en_mesa(self, uid: str, pid: str) -> None:
        cid = self.campana["id"]
        p = self.leer_personaje(uid, pid)
        h = await asyncio.to_thread(self._calcular, p)
        if h is None:
            datos: dict[str, Any] = {"listo": False, "pg_max": 0}
        else:
            datos = {
                "listo": True,
                "pg_max": h["member"]["hp_max"],
                "ca": h["member"]["ac"],
                "iniciativa": h["iniciativa"],
                "percepcion": h["percepcion_pasiva"],
                "velocidad": int(h["member"].get("base_speed") or 30),
            }
        c = self.campana
        if c["id"] != cid or uid not in c["miembros"]:
            raise SalaError("La partida cambió. Actualizá la página.")
        antes = c["mesa"].get(uid)
        if antes and antes["pid"] == pid and antes["listo"]:
            # Sube de nivel o cambia algo: el daño que ya tenía se mantiene.
            danio = antes["pg_max"] - antes["pg"]
            datos["pg"] = max(0, datos["pg_max"] - danio)
            datos["pg_temp"], datos["estados"] = antes["pg_temp"], antes["estados"]
        else:
            datos |= {"pg": datos["pg_max"], "pg_temp": 0, "estados": ""}
        c["mesa"][uid] = {
            "pid": pid,
            "nombre": str(p["nombre"])[:60],
            "resumen": str(p.get("resumen") or "")[:120],
            # Solo la huella: la imagen se pide una vez, con ``retrato``.
            "retrato": self._huella(p["retrato"])[:12] if p.get("retrato") else "",
            **datos,
        }
        self.mapa.renombrar(uid, str(p["nombre"])[:60])
        self.store.guardar()
        self.cambio()

    def quitar_de_mesa(self, uid: str) -> None:
        self.mapa.quitar_de(uid)
        if self.campana["mesa"].pop(uid, None) is not None:
            self.store.guardar()
            self.cambio()

    def cambiar_mesa(self, uid: str, de: str, cambios: dict[str, Any]) -> None:
        self.propio_o_master(uid, de)
        m = self.campana["mesa"].get(de)
        if m is None:
            raise SalaError("Todavía no eligió personaje.", 404)
        m.update(cambios)
        m["pg"] = max(0, min(m["pg"], m["pg_max"]))
        self.store.guardar()
        self.cambio()

    async def hoja_de(self, uid: str, de: str) -> dict[str, Any]:
        self.propio_o_master(uid, de)
        m = self.campana["mesa"].get(de)
        if m is None:
            raise SalaError("Todavía no eligió personaje.", 404)
        h = await asyncio.to_thread(self._calcular, self.leer_personaje(de, m["pid"]))
        if h is None:
            raise SalaError("Ese personaje está a medio armar.", 409)
        campos = ("caracteristicas", "salvaciones", "habilidades", "ataques", "iniciativa")
        return {"nombre": m["nombre"], **{k: h[k] for k in campos}}

    def retrato(self, de: str) -> tuple[bytes, str]:
        m = self.campana["mesa"].get(de)
        imagen = (self.leer_personaje(de, m["pid"]).get("retrato") if m else None) or ""
        tipo = _IMAGEN.match(imagen)
        if tipo is None:
            raise SalaError("No tiene imagen.", 404)
        try:
            return base64.b64decode(imagen[tipo.end() :], validate=True), tipo.group(1)
        except binascii.Error as exc:
            raise SalaError("Esa imagen no se puede abrir.", 404) from exc

    # ── chat y dados ─────────────────────────────────────────────────────────

    def decir(self, uid: str, texto: str) -> None:
        self.frenos.contar(f"hablar:{uid}", 25, 10)
        limpio = texto.strip()[:1000]
        if not limpio:
            raise SalaError("El mensaje está vacío.", 422)
        self.store.anotar(self.campana, uid, "chat", texto=limpio)
        self.cambio()

    def tirar(self, uid: str, dados: str, motivo: str, modo: str, secreta: bool) -> dict[str, Any]:
        self.frenos.contar(f"hablar:{uid}", 25, 10)
        tirada = tirar(dados, modo)
        personaje = (self.campana["mesa"].get(uid) or {}).get("nombre", "")
        fila = self.store.anotar(
            self.campana,
            uid,
            "tirada",
            motivo=motivo.strip()[:80],
            personaje=personaje,
            secreta=secreta,
            **tirada,
        )
        self.cambio()
        return fila

    # ── lo que ve cada uno ───────────────────────────────────────────────────

    def _registro(self, uid: str, desde: int) -> list[dict[str, Any]]:
        master = self.es_master(uid)
        return [
            f
            for f in self.campana["registro"][-200:]
            if f["id"] > desde
            and (master or ((f["uid"] == uid or not f.get("secreta")) and not f.get("solo_master")))
        ]

    def estado(self, uid: str, registro_desde: int = 0) -> dict[str, Any]:
        c = self.campana
        master = self.es_master(uid)
        gente = [
            {
                "uid": u,
                "nombre": self.store.usuarios[u]["nombre"],
                "rol": rol,
                "anfitrion": u == self.store.anfitrion,
                "conectado": self.conectado(u),
                "personaje": c["mesa"].get(u),
            }
            for u, rol in c["miembros"].items()
        ]
        return {
            "version": self.version,
            "hora": ahora(),
            "yo": uid,
            "soy_master": master,
            "soy_anfitrion": uid == self.store.anfitrion,
            "maximo": MAX_PERSONAS,
            "campana": {"id": c["id"], "nombre": c["nombre"], "edicion": c["edicion"]},
            "gente": gente,
            "notas": c["notas"],
            "notas_master": c["notas_master"] if master else None,
            "registro": self._registro(uid, registro_desde),
            "mapa": self.mapa.estado(uid),
        }


__all__ = ["Sala", "tirar"]
