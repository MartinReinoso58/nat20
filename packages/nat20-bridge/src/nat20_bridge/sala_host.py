"""El panel del que hostea: crear campañas, abrir la partida y cerrarla.

Estas rutas van en la aplicación de siempre y solo atienden a la propia PC:
se rechaza cualquier pedido con otra dirección o que venga de otra página web.
"""

from __future__ import annotations

import asyncio
import contextlib
import socket
from collections.abc import AsyncGenerator, Generator
from typing import Any, Literal
from urllib.parse import urlsplit

import uvicorn
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from nat20_bridge.sala import Sala
from nat20_bridge.sala_app import Red, crear_app_sala, error_de_sala
from nat20_bridge.sala_datos import SalaError
from nat20_bridge.sala_tunel import Tunel
from nat20_bridge.state import BridgeState

PUERTOS = range(8021, 8041)
_LOCALES = {"127.0.0.1", "localhost", "::1"}


class _Servidor(uvicorn.Server):
    """Un uvicorn dentro de otro: Ctrl+C lo sigue manejando el principal."""

    @contextlib.contextmanager
    def capture_signals(self) -> Generator[None, None, None]:
        yield


def _puerto_libre() -> socket.socket:
    for puerto in PUERTOS:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", puerto))
        except OSError:
            s.close()
            continue
        return s
    raise SalaError("No encontré un puerto libre en esta computadora. Reiniciala y probá de nuevo.")


class Anfitrion:
    def __init__(self, state: BridgeState) -> None:
        self.state = state
        self.sala = Sala(state)
        self.red = Red()
        self.conexion: dict[str, str] = {"estado": "cerrada", "error": ""}
        self.tunel: Tunel | None = None
        self._servidor: _Servidor | None = None
        self._tarea: asyncio.Task[None] | None = None

    async def abrir(self, cid: str, internet: bool, url_nat20: str) -> None:
        if self._tarea is not None:
            raise SalaError("Ya hay una partida abierta. Cerrala antes de abrir otra.")
        self.sala.store.campana(cid)
        enchufe = _puerto_libre()
        try:
            self.sala.activar(cid)
        except SalaError:
            enchufe.close()
            raise
        self.red = Red(enchufe.getsockname()[1], url_nat20)
        self._servidor = _Servidor(
            uvicorn.Config(
                crear_app_sala(self.sala, self.red),
                log_level="warning",
                access_log=False,
                server_header=False,
                proxy_headers=False,
                limit_concurrency=200,
                timeout_graceful_shutdown=3,
            )
        )
        self._tarea = asyncio.create_task(self._servidor.serve(sockets=[enchufe]))
        self.conexion = {"estado": "local", "error": ""}
        if internet:
            self.conectar()

    def conectar(self) -> None:
        """Abre (o vuelve a abrir) el camino por internet."""
        if self._tarea is None:
            raise SalaError("Primero abrí la partida.")
        if self.conexion["estado"] in ("bajando", "conectando", "lista"):
            return
        ciclo = asyncio.get_running_loop()
        tunel = Tunel(
            self.red.puerto,
            self.state.data_dir / "cloudflared",
            lambda estado, dato: _en_ciclo(ciclo, self._novedad, tunel, estado, dato),
        )
        self.tunel = tunel
        self.red.host_publico = ""
        self.conexion = {"estado": "conectando", "error": ""}
        tunel.abrir()

    def _novedad(self, tunel: Tunel, estado: str, dato: str) -> None:
        if tunel is not self.tunel:
            return  # uno viejo que se está cerrando
        self.red.host_publico = dato if estado == "lista" else ""
        self.conexion = {"estado": estado, "error": dato if estado == "error" else ""}
        if estado == "bajando" and dato:
            self.conexion["avance"] = dato

    async def cerrar(self) -> None:
        tunel, self.tunel = self.tunel, None
        servidor, tarea = self._servidor, self._tarea
        self.red.host_publico = ""
        self.conexion = {"estado": "cerrada", "error": ""}
        self.sala.desactivar()
        if tunel is not None:
            await asyncio.to_thread(tunel.cerrar)
        if servidor is not None and tarea is not None:
            servidor.should_exit = True
            await asyncio.wait([tarea], timeout=8)
        self._servidor = self._tarea = None

    def resumen(self) -> dict[str, Any]:
        store = self.sala.store
        yo = store.usuarios.get(store.anfitrion or "")
        return {
            "anfitrion": yo["nombre"] if yo else None,
            "abierta": self.sala.abierta,
            "conexion": self.conexion,
            "link": self._link(),
            "campanas": [self._campana(c) for c in store.campanas.values()],
        }

    def _link(self) -> str | None:
        if self.sala.abierta is None or not self.red.host_publico:
            return None
        return f"https://{self.red.host_publico}/#invitacion={self.sala.campana['invitacion']}"

    def _campana(self, c: dict[str, Any]) -> dict[str, Any]:
        store = self.sala.store
        gente = [
            {
                "uid": u,
                "nombre": store.usuarios[u]["nombre"],
                "rol": rol,
                "anfitrion": u == store.anfitrion,
                "conectado": self.sala.abierta == c["id"] and self.sala.conectado(u),
            }
            for u, rol in c["miembros"].items()
        ]
        return {"id": c["id"], "nombre": c["nombre"], "edicion": c["edicion"], "gente": gente}


def _en_ciclo(ciclo: asyncio.AbstractEventLoop, f: Any, *args: Any) -> None:
    with contextlib.suppress(RuntimeError):  # Nat20 se está cerrando
        ciclo.call_soon_threadsafe(f, *args)


def solo_esta_pc(request: Request) -> None:
    host = urlsplit(f"//{request.headers.get('host', '')}")
    origen = request.headers.get("origin")
    ajeno = origen is not None and urlsplit(origen).netloc != host.netloc
    if host.hostname not in _LOCALES or ajeno:
        raise HTTPException(status_code=403, detail="Solo desde la computadora que hostea.")


class _Nombre(BaseModel):
    nombre: str = Field(max_length=100)


class _Campana(_Nombre):
    edicion: Literal["2014", "2024"]


class _Abrir(BaseModel):
    campana: str
    internet: bool = True


def _rutas_campanas(router: APIRouter, a: Anfitrion) -> None:
    @router.get("/v1/sala")
    async def ver() -> dict[str, Any]:
        return a.resumen()

    @router.put("/v1/sala/anfitrion")
    async def nombre(req: _Nombre) -> dict[str, Any]:
        a.sala.store.nombrar_anfitrion(req.nombre)
        a.sala.cambio()
        return a.resumen()

    @router.post("/v1/sala/campanas")
    async def crear(req: _Campana) -> dict[str, Any]:
        a.sala.store.crear_campana(req.nombre, req.edicion)
        return a.resumen()

    @router.delete("/v1/sala/campanas/{cid}")
    async def borrar(cid: str) -> dict[str, Any]:
        if a.sala.abierta == cid:
            raise SalaError("Cerrá la partida antes de borrar la campaña.")
        a.sala.store.borrar_campana(cid)
        return a.resumen()


def _rutas_partida(router: APIRouter, a: Anfitrion) -> None:
    @router.post("/v1/sala/abrir")
    async def abrir(req: _Abrir, request: Request) -> dict[str, Any]:
        await a.abrir(req.campana, req.internet, str(request.base_url))
        return a.resumen()

    @router.post("/v1/sala/conectar")
    async def conectar() -> dict[str, Any]:
        a.conectar()
        return a.resumen()

    @router.post("/v1/sala/cerrar")
    async def cerrar() -> dict[str, Any]:
        await a.cerrar()
        return a.resumen()

    @router.post("/v1/sala/entrar")
    async def entrar() -> dict[str, str]:
        if a.sala.abierta is None:
            raise SalaError("Primero abrí la partida.")
        return {"url": f"http://127.0.0.1:{a.red.puerto}/#pase={a.sala.pase_anfitrion()}"}

    @router.post("/v1/sala/clave/{uid}")
    async def clave(uid: str) -> dict[str, str]:
        return {"clave": await a.sala.clave_provisoria(uid)}


def instalar_sala(app: FastAPI, state: BridgeState) -> None:
    """Suma el panel a la aplicación de siempre y cierra la partida con ella."""
    anfitrion = Anfitrion(state)
    de_antes = app.router.lifespan_context

    @contextlib.asynccontextmanager
    async def vida(quien: Any) -> AsyncGenerator[Any]:
        async with de_antes(quien) as datos:
            yield datos
        await anfitrion.cerrar()  # que el link no quede andando sin Nat20

    app.router.lifespan_context = vida
    app.add_exception_handler(SalaError, error_de_sala)
    app.include_router(build_sala_router(anfitrion))


def build_sala_router(anfitrion: Anfitrion) -> APIRouter:
    router = APIRouter(dependencies=[Depends(solo_esta_pc)])
    _rutas_campanas(router, anfitrion)
    _rutas_partida(router, anfitrion)
    return router


__all__ = ["Anfitrion", "build_sala_router", "instalar_sala"]
