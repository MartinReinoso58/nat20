"""Rutas para cargar contenido propio desde un archivo y guardarlo en uno.

* ``POST /v1/contenido/revisar``: qué trae el archivo, sin guardar nada.
* ``POST /v1/contenido/cargar``: lo guarda (se vuelve a revisar entero: lo que
  mandó la página no se da por bueno).
* ``POST /v1/contenido/exportar``: el paquete para compartir.

El archivo viaja en base64 dentro del JSON: puede ser un Word, y así no hace
falta una dependencia más para subir archivos.
"""

from __future__ import annotations

import base64
import binascii
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from nat20_bridge.homebrew import HomebrewStore
from nat20_bridge.paquete import (
    MAX_BYTES,
    PaqueteError,
    Revision,
    cargar,
    estado,
    exportar,
    revisar,
)
from nat20_bridge.plantilla import Entrada
from nat20_bridge.state import BridgeState


class _ArchivoRequest(BaseModel):
    nombre: str = Field(default="", max_length=300)
    contenido: str = Field(max_length=MAX_BYTES * 4 // 3 + 8)
    reemplazar: bool = False


class _ExportarRequest(BaseModel):
    slugs: list[str] | None = None
    nombre: str = Field(default="Mi contenido", max_length=120)
    autor: str = Field(default="", max_length=120)


def _store(state: BridgeState) -> HomebrewStore:
    assert state.homebrew_store is not None
    return state.homebrew_store


def _revisar(state: BridgeState, req: _ArchivoRequest) -> Revision:
    assert state.modos_store is not None
    try:
        datos = base64.b64decode(req.contenido, validate=True)
        return revisar(req.nombre, datos, _store(state), str(state.modos_store.modos.edicion))
    except binascii.Error as exc:
        raise HTTPException(status_code=422, detail="El archivo llegó cortado.") from exc
    except PaqueteError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _fila(e: Entrada, rasgos: list[Entrada], store: HomebrewStore) -> dict[str, Any]:
    raw = e.raw
    situacion = estado(e, store)
    if situacion == "igual" and any(estado(r, store) != "igual" for r in rasgos):
        situacion = "distinta"
    return {
        "slug": raw.get("slug"),
        "nombre": str(raw.get("name") or "(sin nombre)"),
        "categoria": e.category,
        "edicion": e.edicion,
        "descripcion": str(raw.get("description") or "")[:300],
        "rasgos": [str(r.raw.get("name")) for r in rasgos],
        "estado": situacion,
        "errores": e.errores + [x for r in rasgos for x in r.errores],
        "avisos": e.avisos + [x for r in rasgos for x in r.avisos],
    }


def _resumen(state: BridgeState, rev: Revision) -> dict[str, Any]:
    store = _store(state)
    duenios = {str(e.raw.get("slug")) for e in rev.entradas if e.duenio is None}
    rasgos: dict[str, list[Entrada]] = {}
    sueltas = []
    for e in rev.entradas:
        if e.duenio is not None and e.duenio in duenios:
            rasgos.setdefault(str(e.duenio), []).append(e)
        else:
            sueltas.append(e)
    return {
        "nombre": rev.nombre,
        "autor": rev.autor,
        "avisos": rev.avisos,
        "entradas": [_fila(e, rasgos.get(str(e.raw.get("slug")), []), store) for e in sueltas],
    }


def _cargar(state: BridgeState, req: _ArchivoRequest) -> dict[str, Any]:
    rev = _revisar(state, req)
    hecho = cargar(rev, _store(state), reemplazar=req.reemplazar)
    if hecho["cargadas"]:
        assert state.modos_store is not None
        # Quien carga algo lo quiere usar: apagado, no aparecería en ningún lado.
        state.modos_store.cambiar(homebrew=True)
    assert state.refresh_loader is not None
    state.refresh_loader()
    return {**hecho, "con_errores": len({e.duenio or id(e) for e in rev.entradas if e.errores})}


def build_contenido_router(state: BridgeState) -> APIRouter:
    router = APIRouter()

    @router.post("/v1/contenido/revisar")
    def contenido_revisar(req: _ArchivoRequest) -> dict[str, Any]:
        return _resumen(state, _revisar(state, req))

    @router.post("/v1/contenido/cargar")
    def contenido_cargar(req: _ArchivoRequest) -> dict[str, Any]:
        return _cargar(state, req)

    @router.post("/v1/contenido/exportar")
    def contenido_exportar(req: _ExportarRequest) -> dict[str, Any]:
        try:
            return exportar(_store(state), req.slugs, nombre=req.nombre, autor=req.autor)
        except PaqueteError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return router


__all__ = ["build_contenido_router"]
