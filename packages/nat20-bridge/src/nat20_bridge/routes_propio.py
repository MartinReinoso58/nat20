"""Rutas de los modos: edición de reglas en juego, modo homebrew (contenido
propio) y modo edición (cambios sobre el contenido oficial).

Todo cambio llama a ``state.refresh_loader()``: el motor y las lecturas de
``/v1/srd/...`` ven el resultado enseguida, sin reiniciar. Conviene cambiar
modos entre combates: un combate que ya empezó no se recalcula.
"""

from __future__ import annotations

from typing import Any

from dnd5e_srd_data.ediciones import (
    GETTERS,
    EdicionInvalidaError,
    como_dict,
    diferencias,
    editar,
)
from dnd5e_srd_data.loader import BundledAssetLoader
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from nat20_bridge.ediciones import (
    CATEGORIAS_EDITABLES,
    EdicionesStore,
    EdicionNoEncontradaError,
    ModosStore,
)
from nat20_bridge.errores_es import error_es
from nat20_bridge.homebrew import (
    HOMEBREW_CATEGORIES,
    HomebrewNotFoundError,
    HomebrewStore,
    HomebrewValidationError,
)
from nat20_bridge.state import BridgeState


class _ModosRequest(BaseModel):
    edicion: str | None = None
    homebrew: bool | None = None
    edicion_contenido: bool | None = None


class _CrearDesdeRequest(BaseModel):
    nombre: str
    cambios: dict[str, Any] = Field(default_factory=dict)
    edicion: str = "ambas"
    slug: str | None = None


class _HomebrewPatchRequest(BaseModel):
    cambios: dict[str, Any] | None = None
    activo: bool | None = None
    edicion: str | None = None


class _EdicionRequest(BaseModel):
    """``cambios``: solo los campos que cambian (``None`` borra un campo).
    ``entrada``: alternativa a ``cambios``, la entrada entera ya editada (por
    ejemplo, la que devuelve ``GET /v1/srd/...`` con algunos valores
    cambiados); se guarda solo la diferencia con la oficial."""

    cambios: dict[str, Any] | None = None
    entrada: dict[str, Any] | None = None
    nota: str | None = None
    reemplazar: bool = False
    edicion: str | None = None


class _ActivoRequest(BaseModel):
    activo: bool
    edicion: str | None = None


def _modos(state: BridgeState) -> ModosStore:
    assert state.modos_store is not None
    return state.modos_store


def _homebrew(state: BridgeState) -> HomebrewStore:
    assert state.homebrew_store is not None
    return state.homebrew_store


def _ediciones(state: BridgeState) -> EdicionesStore:
    assert state.ediciones_store is not None
    return state.ediciones_store


def _refresh(state: BridgeState) -> None:
    assert state.refresh_loader is not None
    state.refresh_loader()


def _modos_body(state: BridgeState) -> dict[str, Any]:
    m = _modos(state).modos
    hb = _homebrew(state)
    return {
        "edicion": m.edicion,
        "homebrew": m.homebrew,
        "edicion_contenido": m.edicion_contenido,
        "contenido_propio": len(hb.entries()),
        "contenido_propio_en_uso": (
            sum(1 for slug in hb.entries() if hb.visible(slug, m.edicion)) if m.homebrew else 0
        ),
        "ediciones": len(_ediciones(state).listar(m.edicion)),
    }


def _oficial(edicion: str) -> BundledAssetLoader:
    return BundledAssetLoader(edition=edicion)  # type: ignore[arg-type]


def _check_homebrew_category(category: str) -> str:
    if category not in HOMEBREW_CATEGORIES:
        raise HTTPException(status_code=404, detail=f"categoría desconocida: {category!r}")
    return category


def _check_editable(category: str) -> str:
    if category not in CATEGORIAS_EDITABLES:
        raise HTTPException(
            status_code=404, detail=f"categoría que no se puede editar: {category!r}"
        )
    return category


def _modos_get(state: BridgeState) -> dict[str, Any]:
    return _modos_body(state)


def _modos_put(state: BridgeState, req: _ModosRequest) -> dict[str, Any]:
    if state.edicion_fija is not None and req.edicion not in (None, state.edicion_fija):
        raise HTTPException(
            status_code=409,
            detail=f"Hay una partida online abierta con las reglas {state.edicion_fija}. "
            "Cerrala para cambiar de reglas.",
        )
    try:
        _modos(state).cambiar(
            edicion=req.edicion,
            homebrew=req.homebrew,
            edicion_contenido=req.edicion_contenido,
        )
    except EdicionInvalidaError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    _refresh(state)
    return _modos_body(state)


def _homebrew_detalle(state: BridgeState) -> dict[str, Any]:
    hb = _homebrew(state)
    edicion = _modos(state).modos.edicion
    filas = []
    for slug in sorted(hb.entries()):
        fila = hb.resumen(slug)
        fila["en_uso"] = _modos(state).modos.homebrew and hb.visible(slug, edicion)
        filas.append(fila)
    return {"entradas": filas}


def _homebrew_entrada(state: BridgeState, slug: str) -> dict[str, Any]:
    entry = _homebrew(state).get(slug)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"no hay contenido propio {slug!r}")
    return {**_homebrew(state).resumen(slug), "raw": entry["raw"]}


def _homebrew_crear_desde(
    state: BridgeState, category: str, slug_origen: str, req: _CrearDesdeRequest
) -> dict[str, Any]:
    checked = _check_homebrew_category(category)
    assert state.loader is not None
    try:
        slug = _homebrew(state).crear_desde(
            checked,  # type: ignore[arg-type]
            slug_origen,
            loader=state.loader,
            nombre=req.nombre,
            cambios=req.cambios,
            edicion=req.edicion,
            slug=req.slug,
        )
    except HomebrewNotFoundError as exc:
        raise HTTPException(
            status_code=404, detail=f"no existe {category} {slug_origen!r} para copiar"
        ) from exc
    except HomebrewValidationError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    _refresh(state)
    return _homebrew(state).resumen(slug)


def _homebrew_patch(state: BridgeState, slug: str, req: _HomebrewPatchRequest) -> dict[str, Any]:
    hb = _homebrew(state)
    try:
        if req.cambios:
            hb.update(slug, req.cambios)
        resumen = hb.set_meta(slug, activo=req.activo, edicion=req.edicion)
    except HomebrewNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"no hay contenido propio {slug!r}") from exc
    except HomebrewValidationError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    _refresh(state)
    return resumen


def _ediciones_list(state: BridgeState, edicion: str | None = None) -> dict[str, Any]:
    return {"ediciones": _ediciones(state).listar(edicion)}


def _ediciones_comparar(
    state: BridgeState, category: str, slug: str, edicion: str | None = None
) -> dict[str, Any]:
    """La entrada oficial, la editada y lo guardado, para mostrarlas lado a lado."""
    checked = _check_editable(category)
    ed = edicion or _modos(state).modos.edicion
    try:
        guardada = _ediciones(state).get(ed, checked, slug)
    except EdicionInvalidaError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    oficial = getattr(_oficial(ed), GETTERS[checked])(slug)
    if oficial is None:
        raise HTTPException(status_code=404, detail=f"no existe {category} {slug!r}")
    editada = editar(checked, oficial, guardada["parche"]) if guardada else oficial
    return {
        "edicion": ed,
        "category": checked,
        "slug": slug,
        "guardada": guardada,
        "oficial": como_dict(oficial),
        "editada": como_dict(editada),
    }


def _ediciones_put(
    state: BridgeState, category: str, slug: str, req: _EdicionRequest
) -> dict[str, Any]:
    checked = _check_editable(category)
    ed = req.edicion or _modos(state).modos.edicion
    if (req.cambios is None) == (req.entrada is None):
        raise HTTPException(status_code=422, detail="mandá 'cambios' o 'entrada' (uno solo)")
    try:
        oficial_loader = _oficial(ed)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    cambios = req.cambios
    reemplazar = req.reemplazar
    if req.entrada is not None:
        oficial = getattr(oficial_loader, GETTERS[checked])(slug)
        if oficial is None:
            raise HTTPException(status_code=404, detail=f"no existe {category} {slug!r}")
        cambios = diferencias(como_dict(oficial), {**req.entrada, "slug": slug})
        reemplazar = True
    assert cambios is not None
    try:
        fila = _ediciones(state).guardar(
            ed,
            checked,
            slug,
            cambios,
            loader_oficial=oficial_loader,
            nota=req.nota,
            reemplazar=reemplazar,
        )
    except EdicionNoEncontradaError as exc:
        raise HTTPException(status_code=404, detail=f"no existe {category} {slug!r}") from exc
    except EdicionInvalidaError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    _refresh(state)
    return fila


def _ediciones_activo(
    state: BridgeState, category: str, slug: str, req: _ActivoRequest
) -> dict[str, Any]:
    checked = _check_editable(category)
    ed = req.edicion or _modos(state).modos.edicion
    try:
        fila = _ediciones(state).set_activo(ed, checked, slug, req.activo)
    except EdicionNoEncontradaError as exc:
        raise HTTPException(status_code=404, detail=f"no hay edición de {slug!r}") from exc
    except EdicionInvalidaError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    _refresh(state)
    return fila


def _ediciones_delete(
    state: BridgeState, category: str, slug: str, edicion: str | None = None
) -> None:
    checked = _check_editable(category)
    ed = edicion or _modos(state).modos.edicion
    try:
        quitada = _ediciones(state).quitar(ed, checked, slug)
    except EdicionInvalidaError as exc:
        raise HTTPException(status_code=422, detail=error_es(exc)) from exc
    if not quitada:
        raise HTTPException(status_code=404, detail=f"no hay edición de {slug!r}")
    _refresh(state)


def _rutas_modos_y_homebrew(router: APIRouter, state: BridgeState) -> None:
    @router.get("/v1/modos")
    def modos_get() -> dict[str, Any]:
        return _modos_get(state)

    @router.put("/v1/modos")
    def modos_put(req: _ModosRequest) -> dict[str, Any]:
        return _modos_put(state, req)

    @router.get("/v1/homebrew/detalle")
    def homebrew_detalle() -> dict[str, Any]:
        return _homebrew_detalle(state)

    @router.get("/v1/homebrew/entrada/{slug}")
    def homebrew_entrada(slug: str) -> dict[str, Any]:
        return _homebrew_entrada(state, slug)

    @router.post("/v1/homebrew/{category}/desde/{slug_origen}")
    def homebrew_crear_desde(
        category: str, slug_origen: str, req: _CrearDesdeRequest
    ) -> dict[str, Any]:
        return _homebrew_crear_desde(state, category, slug_origen, req)

    @router.patch("/v1/homebrew/{slug}")
    def homebrew_patch(slug: str, req: _HomebrewPatchRequest) -> dict[str, Any]:
        return _homebrew_patch(state, slug, req)


def _rutas_ediciones(router: APIRouter, state: BridgeState) -> None:
    @router.get("/v1/ediciones")
    def ediciones_list(edicion: str | None = None) -> dict[str, Any]:
        return _ediciones_list(state, edicion)

    @router.get("/v1/ediciones/{category}/{slug}")
    def ediciones_comparar(category: str, slug: str, edicion: str | None = None) -> dict[str, Any]:
        return _ediciones_comparar(state, category, slug, edicion)

    @router.put("/v1/ediciones/{category}/{slug}")
    def ediciones_put(category: str, slug: str, req: _EdicionRequest) -> dict[str, Any]:
        return _ediciones_put(state, category, slug, req)

    @router.patch("/v1/ediciones/{category}/{slug}")
    def ediciones_activo(category: str, slug: str, req: _ActivoRequest) -> dict[str, Any]:
        return _ediciones_activo(state, category, slug, req)

    @router.delete("/v1/ediciones/{category}/{slug}", status_code=204)
    def ediciones_delete(category: str, slug: str, edicion: str | None = None) -> None:
        _ediciones_delete(state, category, slug, edicion)


def build_propio_router(state: BridgeState) -> APIRouter:
    router = APIRouter()
    _rutas_modos_y_homebrew(router, state)
    _rutas_ediciones(router, state)
    return router


__all__ = ["build_propio_router"]
