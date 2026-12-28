"""La aplicación que ven los amigos por internet: solo la partida.

Está cerrada por defecto: ``Portero`` rechaza todo lo que no traiga una sesión
de alguien de la campaña abierta, salvo la pantalla de entrada. De la interfaz
de Nat20 se publican únicamente las rutas de ``RUTAS_PRESTADAS``; lo que se
agregue a Nat20 más adelante no aparece acá hasta que se lo sume a esa lista.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, MutableMapping
from pathlib import Path
from typing import Any, Final, Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from nat20_bridge import fichas
from nat20_bridge.interfaz import PersonajeRequest, build_interfaz_router
from nat20_bridge.sala import Sala
from nat20_bridge.sala_datos import SalaError

WEB_DIR: Final = Path(__file__).parent / "web"
WEB_SALA: Final = Path(__file__).parent / "web_sala"
COOKIE: Final = "nat20_sala"
MAX_CUERPO: Final = 3 * 1024 * 1024

RUTAS_PRESTADAS: Final = {
    ("GET", "/v1/interfaz/catalogo"),
    ("GET", "/v1/interfaz/ficha/{tipo}/{slug}"),
    ("GET", "/v1/interfaz/compendio"),
    ("POST", "/v1/interfaz/elecciones"),
    ("POST", "/v1/interfaz/hoja"),
}
_PUBLICAS: Final = {
    ("GET", "/"),
    ("GET", "/sala.js"),
    ("GET", "/sala.css"),
    ("GET", "/estilo.css"),
    ("GET", "/icono.svg"),
    ("POST", "/sala/invitacion"),
    ("POST", "/sala/registrar"),
    ("POST", "/sala/entrar"),
    ("POST", "/sala/pase"),
}
_CABECERAS: Final = (
    (
        b"content-security-policy",
        b"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        b"object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    ),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (b"cache-control", b"no-cache"),
)
_LOCALES: Final = {"127.0.0.1", "localhost"}

_Mensaje = MutableMapping[str, Any]
_Recibir = Callable[[], Awaitable[_Mensaje]]
_Enviar = Callable[[_Mensaje], Awaitable[None]]


class Red:
    """Por qué direcciones se llega a la sala ahora."""

    def __init__(self, puerto: int = 0, url_nat20: str = "http://127.0.0.1:8020/") -> None:
        self.puerto = puerto
        self.url_nat20 = url_nat20
        self.host_publico = ""

    def valido(self, host: str) -> bool:
        return self.local(host) or (bool(self.host_publico) and host == self.host_publico)

    def local(self, host: str) -> bool:
        return host in {f"{h}:{self.puerto}" for h in _LOCALES}


async def _leer_cuerpo(recibir: _Recibir) -> bytes | None:
    """El cuerpo entero, o ``None`` si pasa el máximo."""
    partes: list[bytes] = []
    total = 0
    while True:
        m = await recibir()
        if m["type"] == "http.disconnect":
            return b""
        parte = m.get("body", b"")
        total += len(parte)
        if total > MAX_CUERPO:
            return None
        partes.append(parte)
        if not m.get("more_body"):
            return b"".join(partes)


class Portero:
    """Revisa cada pedido antes que nadie: de dónde viene, cuánto trae y quién es."""

    def __init__(self, app: Any, sala: Sala, red: Red) -> None:
        self.app = app
        self.sala = sala
        self.red = red

    def _revisar(self, request: Request) -> tuple[int, str] | None:
        host = request.headers.get("host", "")
        if not self.red.valido(host):
            return 403, "Dirección no permitida."
        if self.sala.abierta is None:
            return 503, "La partida está cerrada."
        origen = request.headers.get("origin")
        if request.method != "GET" and origen is not None and urlsplit(origen).netloc != host:
            return 403, "Pedido de otra página."
        if (request.method, request.url.path) in _PUBLICAS:
            return None
        uid = self.sala.quien(request.cookies.get(COOKIE, ""))
        if uid is None:
            return 401, "Entrá con tu usuario."
        request.state.uid = uid
        return None

    async def __call__(self, scope: Any, receive: _Recibir, send: _Enviar) -> None:
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            await send({"type": "websocket.close", "code": 1008})
            return

        async def enviar(m: _Mensaje) -> None:
            if m["type"] == "http.response.start":
                propias = {k for k, _ in _CABECERAS}
                m["headers"] = [
                    *(h for h in m.get("headers", []) if h[0].lower() not in propias),
                    *_CABECERAS,
                ]
            await send(m)

        request = Request(scope)
        falla = self._revisar(request)
        cuerpo: bytes | None = b""
        if falla is None and request.method not in ("GET", "HEAD"):
            cuerpo = await _leer_cuerpo(receive)
            if cuerpo is None:
                falla = (413, "Es demasiado grande.")
        if falla is not None:
            await self._rechazar(request, *falla)(scope, receive, enviar)
            return
        entregado = False

        async def recibir() -> _Mensaje:
            nonlocal entregado
            if entregado:
                return await receive()
            entregado = True
            return {"type": "http.request", "body": cuerpo, "more_body": False}

        fichas.EDICION.set(self.sala.state.edicion_fija or "2024")
        await self.app(scope, recibir, enviar)

    @staticmethod
    def _rechazar(request: Request, codigo: int, texto: str) -> Response:
        if codigo == 401 and request.url.path.startswith("/app/"):
            return Response(status_code=303, headers={"location": "/"})
        return JSONResponse({"detail": texto}, status_code=codigo)


class _Invitacion(BaseModel):
    codigo: str = Field(max_length=100)


class _Registro(_Invitacion):
    nombre: str = Field(max_length=100)
    clave: str = Field(max_length=300)


class _Entrada(BaseModel):
    nombre: str = Field(max_length=100)
    clave: str = Field(max_length=300)
    codigo: str = Field(default="", max_length=100)


class _Pase(BaseModel):
    pase: str = Field(max_length=100)


class _Clave(BaseModel):
    actual: str = Field(max_length=300)
    nueva: str = Field(max_length=300)


class _Texto(BaseModel):
    texto: str = Field(max_length=4000)


class _Tirada(BaseModel):
    dados: str = Field(max_length=100)
    motivo: str = Field(default="", max_length=200)
    modo: Literal["normal", "ventaja", "desventaja"] = "normal"
    secreta: bool = False


class _Elegir(BaseModel):
    pid: str = Field(max_length=32)


class _Mesa(BaseModel):
    pg: int | None = Field(default=None, ge=0, le=9999)
    pg_temp: int | None = Field(default=None, ge=0, le=9999)
    estados: str | None = Field(default=None, max_length=200)


class _Persona(BaseModel):
    uid: str = Field(max_length=32)


class _Notas(BaseModel):
    notas: str | None = Field(default=None, max_length=20000)
    notas_master: str | None = Field(default=None, max_length=20000)


def _origen(request: Request) -> str:
    """Quién pide, para los frenos: por el túnel lo dice Cloudflare."""
    return request.headers.get("cf-connecting-ip") or (
        request.client.host if request.client else "?"
    )


def _dar_sesion(request: Request, response: Response, token: str, red: Red) -> dict[str, bool]:
    response.set_cookie(
        COOKIE,
        token,
        max_age=12 * 3600,
        httponly=True,
        samesite="strict",
        # Por internet siempre es https; en la propia PC, http.
        secure=not red.local(request.headers.get("host", "")),
    )
    return {"ok": True}


def _rutas_entrada(app: FastAPI, sala: Sala, red: Red) -> None:
    @app.post("/sala/invitacion")
    async def invitacion(req: _Invitacion, request: Request) -> dict[str, Any]:
        return sala.ver_invitacion(req.codigo, _origen(request))

    @app.post("/sala/registrar")
    async def registrar(req: _Registro, request: Request, response: Response) -> dict[str, bool]:
        token = await sala.registrarse(req.codigo, req.nombre, req.clave, _origen(request))
        return _dar_sesion(request, response, token, red)

    @app.post("/sala/entrar")
    async def entrar(req: _Entrada, request: Request, response: Response) -> dict[str, bool]:
        token = await sala.entrar(req.nombre, req.clave, req.codigo, _origen(request))
        return _dar_sesion(request, response, token, red)

    @app.post("/sala/pase")
    async def pase(req: _Pase, request: Request, response: Response) -> dict[str, bool]:
        if not red.local(request.headers.get("host", "")):
            raise SalaError("Ese acceso es solo para la computadora que hostea.", 403)
        return _dar_sesion(request, response, sala.usar_pase(req.pase), red)

    @app.post("/sala/salir")
    async def salir(request: Request, response: Response) -> dict[str, bool]:
        sala.cerrar_sesion(request.cookies.get(COOKIE, ""))
        response.delete_cookie(COOKIE)
        return {"ok": True}

    @app.post("/sala/clave")
    async def clave(req: _Clave, request: Request, response: Response) -> dict[str, bool]:
        token = await sala.cambiar_clave(request.state.uid, req.actual, req.nueva)
        return _dar_sesion(request, response, token, red)


def _rutas_mesa(app: FastAPI, sala: Sala, red: Red) -> None:
    @app.get("/sala/estado")
    async def estado(request: Request, desde: int = 0, registro: int = 0) -> dict[str, Any]:
        uid = request.state.uid
        await sala.esperar(uid, desde)
        # Si cerraron mientras esperaba, ``campana`` contesta que está cerrada.
        if uid not in sala.campana["miembros"]:
            raise SalaError("Ya no estás en esta partida.", 401)
        cuerpo = sala.estado(uid, registro)
        cuerpo["url_nat20"] = red.url_nat20 if uid == sala.store.anfitrion else None
        return cuerpo

    @app.post("/sala/decir")
    async def decir(req: _Texto, request: Request) -> dict[str, bool]:
        sala.decir(request.state.uid, req.texto)
        return {"ok": True}

    @app.post("/sala/tirar")
    async def tirar(req: _Tirada, request: Request) -> dict[str, Any]:
        return sala.tirar(request.state.uid, req.dados, req.motivo, req.modo, req.secreta)

    @app.put("/sala/mesa")
    async def elegir(req: _Elegir, request: Request) -> dict[str, bool]:
        await sala.poner_en_mesa(request.state.uid, req.pid)
        return {"ok": True}

    @app.delete("/sala/mesa")
    async def levantarse(request: Request) -> dict[str, bool]:
        sala.quitar_de_mesa(request.state.uid)
        return {"ok": True}

    @app.patch("/sala/mesa/{de}")
    async def cambiar(de: str, req: _Mesa, request: Request) -> dict[str, bool]:
        sala.cambiar_mesa(request.state.uid, de, req.model_dump(exclude_none=True))
        return {"ok": True}

    @app.get("/sala/hoja/{de}")
    async def hoja(de: str, request: Request) -> dict[str, Any]:
        return await sala.hoja_de(request.state.uid, de)


def _rutas_master(app: FastAPI, sala: Sala) -> None:
    @app.put("/sala/notas")
    async def notas(req: _Notas, request: Request) -> dict[str, bool]:
        sala.solo_master(request.state.uid)
        sala.campana.update(req.model_dump(exclude_none=True))
        sala.store.guardar()
        sala.cambio()
        return {"ok": True}

    @app.post("/sala/master")
    async def master(req: _Persona, request: Request) -> dict[str, bool]:
        sala.solo_master(request.state.uid, o_anfitrion=True)
        sala.store.nombrar_master(sala.campana, req.uid)
        sala.cambio()
        return {"ok": True}

    @app.post("/sala/sacar")
    async def sacar(req: _Persona, request: Request) -> dict[str, bool]:
        sala.solo_master(request.state.uid, o_anfitrion=True)
        sala.store.sacar(sala.campana, req.uid)
        sala.echar(req.uid)
        return {"ok": True}


def _rutas_personajes(app: FastAPI, sala: Sala) -> None:
    """Las mismas rutas que usa la interfaz, pero cada uno ve solo los suyos."""

    @app.get("/v1/personajes")
    async def lista(request: Request, corta: bool = False) -> dict[str, Any]:
        filas = sala.lista_personajes(request.state.uid)
        if corta:  # la partida la pide seguido: sin las imágenes
            filas = [{k: v for k, v in f.items() if k != "retrato"} for f in filas]
        return {"personajes": filas}

    @app.get("/sala/retrato/{de}")
    async def retrato(de: str) -> Response:
        datos, tipo = sala.retrato(de)
        return Response(datos, media_type=tipo)

    @app.post("/v1/personajes")
    async def nuevo(req: PersonajeRequest, request: Request) -> dict[str, Any]:
        return await sala.guardar_personaje(request.state.uid, None, req.model_dump())

    @app.get("/v1/personajes/{pid}")
    async def leer(pid: str, request: Request) -> dict[str, Any]:
        return sala.leer_personaje(request.state.uid, pid)

    @app.put("/v1/personajes/{pid}")
    async def guardar(pid: str, req: PersonajeRequest, request: Request) -> dict[str, Any]:
        return await sala.guardar_personaje(request.state.uid, pid, req.model_dump())

    @app.delete("/v1/personajes/{pid}", status_code=204)
    async def borrar(pid: str, request: Request) -> None:
        sala.borrar_personaje(request.state.uid, pid)


def _rutas_prestadas(app: FastAPI, sala: Sala) -> None:
    for ruta in build_interfaz_router(sala.state).routes:
        if not isinstance(ruta, APIRoute):
            continue
        for metodo in ruta.methods or ():
            if (metodo, ruta.path) in RUTAS_PRESTADAS:
                app.add_api_route(ruta.path, ruta.endpoint, methods=[metodo])

    def modos() -> dict[str, Any]:
        return {"edicion": sala.campana["edicion"], "homebrew": False, "edicion_contenido": False}

    @app.get("/v1/modos")
    async def modos_get() -> dict[str, Any]:
        return modos()

    @app.put("/v1/modos")
    async def modos_put(request: Request) -> dict[str, Any]:
        try:
            pedida = json.loads(await request.body()).get("edicion")
        except (ValueError, AttributeError):
            pedida = None
        if pedida != sala.campana["edicion"]:
            raise SalaError(f"Esta campaña usa las reglas {sala.campana['edicion']}.")
        return modos()


def _rutas_paginas(app: FastAPI) -> None:
    def archivo(nombre: str) -> FileResponse:
        return FileResponse(WEB_SALA / nombre)

    @app.get("/")
    async def inicio() -> FileResponse:
        return archivo("sala.html")

    @app.get("/sala.js")
    async def js() -> FileResponse:
        return archivo("sala.js")

    @app.get("/sala.css")
    async def css() -> FileResponse:
        return archivo("sala.css")

    @app.get("/estilo.css")
    async def estilo() -> FileResponse:
        return FileResponse(WEB_DIR / "estilo.css")

    @app.get("/icono.svg")
    async def icono() -> FileResponse:
        return FileResponse(WEB_DIR / "icono.svg")

    @app.get("/app/en-partida.css")
    async def en_partida_css() -> FileResponse:
        return archivo("en-partida.css")

    @app.get("/app/")
    @app.get("/app/index.html")
    async def creador() -> HTMLResponse:
        """La interfaz de siempre, sin las partes que son del que hostea."""
        html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
        html = html.replace("</head>", '<link rel="stylesheet" href="en-partida.css">\n</head>')
        html = html.replace(
            '<nav class="nav">', '<nav class="nav">\n<a href="/">← Volver a la partida</a>', 1
        )
        return HTMLResponse(html)

    app.mount("/app", StaticFiles(directory=WEB_DIR), name="interfaz")


def error_de_sala(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, SalaError)
    return JSONResponse({"detail": exc.texto}, status_code=exc.codigo)


def crear_app_sala(sala: Sala, red: Red) -> Portero:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    app.add_exception_handler(SalaError, error_de_sala)
    _rutas_entrada(app, sala, red)
    _rutas_mesa(app, sala, red)
    _rutas_master(app, sala)
    _rutas_personajes(app, sala)
    _rutas_prestadas(app, sala)
    _rutas_paginas(app)
    return Portero(app, sala, red)


__all__ = ["COOKIE", "RUTAS_PRESTADAS", "Portero", "Red", "crear_app_sala", "error_de_sala"]
