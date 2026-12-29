from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import os
import random
import re
import secrets
import signal
import threading
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal

from dnd5e_engine import (
    CheckSpec,
    HitDicePool,
    configure_lib_loader,
    resolve_check,
    resolve_long_rest,
    resolve_short_rest,
    roll_dice_str,
)
from dnd5e_srd_data.ediciones import EditedAssetLoader
from dnd5e_srd_data.listas_conjuros import configurar_listas_propias
from dnd5e_srd_data.loader import (
    AssetLoader,
    BundledAssetLoader,
    MemoryAssetLoader,
    OverlayAssetLoader,
)
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from nat20_bridge import __version__, fichas
from nat20_bridge.ediciones import EdicionesStore, ModosStore
from nat20_bridge.homebrew import HomebrewStore
from nat20_bridge.interfaz import build_interfaz_router
from nat20_bridge.laboratorio import build_laboratorio_router
from nat20_bridge.models import (
    ABILITY_ALIASES,
    AbilityScoresModel,
    PartyValidateRequest,
    full_ability,
    resolve_seed,
    slugify,
)
from nat20_bridge.routes_combat import build_combat_router
from nat20_bridge.routes_contenido import build_contenido_router
from nat20_bridge.routes_content import build_content_router
from nat20_bridge.routes_propio import build_propio_router
from nat20_bridge.sala_host import instalar_sala
from nat20_bridge.sheet import derive_sheet
from nat20_bridge.state import BridgeState, ajustes_en_uso

#: Páginas de esta misma PC: localhost, 127.0.0.1 o [::1], en cualquier puerto.
ORIGEN_LOCAL = re.compile(r"https?://(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?")


def _do_roll(req: _RollRequest) -> dict[str, Any]:
    seed = resolve_seed(req.seed)
    try:
        total = roll_dice_str(req.dice, rng=random.Random(seed))
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail=f"invalid dice expression {req.dice!r}: {exc}"
        ) from exc
    return {"total": total, "dice": req.dice, "seed": seed}


def _check_summary(result: Any) -> str:
    label = result.skill or result.ability
    if result.dc is None:
        return f"{label} check: {result.roll_total}"
    outcome = "success" if result.success else "failure"
    return f"{label} check: {result.roll_total} vs DC {result.dc} -> {outcome}"


def _do_check(req: _CheckRequest) -> dict[str, Any]:
    seed = resolve_seed(req.seed)
    short_scores = req.ability_scores.model_dump(by_alias=True)
    ability_scores = {full: short_scores[short] for short, full in ABILITY_ALIASES.items()}
    spec = CheckSpec(
        kind=req.kind,
        ability_scores=ability_scores,
        proficient_skills=req.proficient_skills,
        proficient_saves=tuple(full_ability(s) for s in req.proficient_saves),
        proficiency_bonus=req.proficiency_bonus,
        skill=req.skill,
        ability=full_ability(req.ability) if req.ability else None,
        dc=req.dc,
        advantage=req.advantage,
        disadvantage=req.disadvantage,
        rng=random.Random(seed),
    )
    try:
        result = resolve_check(spec)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    body = dataclasses.asdict(result)
    body["seed"] = seed
    body["summary"] = _check_summary(result)
    return body


def _do_rest_short(req: _ShortRestRequest) -> dict[str, Any]:
    seed = resolve_seed(req.seed)
    pool = HitDicePool(
        hit_die_size=req.hit_die_size,
        dice_remaining=req.dice_remaining,
        dice_total=req.dice_total,
    )
    rng = random.Random(seed)
    try:
        outcome = resolve_short_rest(pool, req.dice_to_spend, req.con_modifier, rng=rng)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    hp_current = min(req.hp_current + outcome.healed, req.hp_max)
    return {
        "healed": outcome.healed,
        "dice_spent": outcome.dice_spent,
        "hp_current": hp_current,
        "dice_remaining": outcome.dice_remaining,
        "seed": seed,
    }


def _do_rest_long(req: _LongRestRequest) -> dict[str, Any]:
    seed = resolve_seed(req.seed)
    pool = HitDicePool(
        hit_die_size=req.hit_die_size,
        dice_remaining=req.dice_remaining,
        dice_total=req.dice_total,
    )
    outcome = resolve_long_rest(pool, req.hp_current, req.hp_max)
    return {
        "healed": outcome.healed,
        "dice_spent": outcome.dice_spent,
        "hp_current": outcome.hp_current,
        "dice_remaining": outcome.dice_remaining,
        "seed": seed,
    }


class _RollRequest(BaseModel):
    dice: str
    seed: int | None = None


class _CheckRequest(BaseModel):
    kind: Literal["skill", "ability", "saving_throw"]
    ability: str | None = None
    skill: str | None = None
    dc: int | None = None
    ability_scores: AbilityScoresModel = Field(default_factory=lambda: AbilityScoresModel())
    proficient_skills: tuple[str, ...] = ()
    proficient_saves: tuple[str, ...] = ()
    proficiency_bonus: int = 0
    advantage: bool = False
    disadvantage: bool = False
    seed: int | None = None


class _ShortRestRequest(BaseModel):
    hit_die_size: int
    dice_remaining: int
    dice_total: int
    dice_to_spend: int
    con_modifier: int
    hp_current: int
    hp_max: int
    seed: int | None = None


class _LongRestRequest(BaseModel):
    hit_die_size: int
    dice_remaining: int
    dice_total: int
    hp_current: int
    hp_max: int
    seed: int | None = None


WEB_DIR = Path(__file__).parent / "web"


def build_loader(
    store: HomebrewStore, ediciones: EdicionesStore, modos_store: ModosStore
) -> OverlayAssetLoader:
    """El loader que usa todo el bridge, según los modos prendidos.

    Capas, de abajo hacia arriba: el corpus oficial de la edición en juego;
    encima los cambios del modo edición (si está prendido); y al costado el
    contenido propio (modo homebrew), que nunca pisa lo oficial porque sus
    slugs empiezan con ``hb-``."""
    modos = modos_store.modos
    base: AssetLoader = BundledAssetLoader(edition=modos.edicion)  # type: ignore[arg-type]
    if modos.edicion_contenido:
        parches = ediciones.parches_activos(modos.edicion)
        if any(parches.values()):
            base = EditedAssetLoader(base=base, parches=parches)
    overlay = store.as_memory_loader(modos.edicion) if modos.homebrew else MemoryAssetLoader()
    return OverlayAssetLoader(base=base, overlay=overlay)


def _poner_listas_propias(store: HomebrewStore, modos: ModosStore) -> None:
    for edicion in ("2014", "2024"):
        propios = store.conjuros_propios(edicion) if modos.modos.homebrew else {}
        configurar_listas_propias(edicion, **propios)


def _solo_esta_pc(app: FastAPI) -> None:
    # Solo páginas de esta misma PC (la interfaz, la extensión de SillyTavern
    # en localhost) pueden usar Nat20 desde el navegador. Una página cualquiera
    # de internet no puede leer ni borrar personajes. Para sumar otro origen:
    # NAT20_ORIGENES="http://mi-pc:8000,http://otra:9000".
    extra = [o.strip() for o in os.environ.get("NAT20_ORIGENES", "").split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=extra,
        allow_origin_regex=ORIGEN_LOCAL.pattern,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def _solo_origenes_locales(request: Request, call_next: Any) -> Any:
        # El navegador manda «Origin» en los pedidos de otra página; si no es
        # de esta PC, no se atiende (aunque CORS no lo frene, como un formulario).
        origen = request.headers.get("origin")
        if (
            origen
            and origen != "null"
            and not ORIGEN_LOCAL.fullmatch(origen)
            and origen not in extra
        ):
            return JSONResponse({"detail": "Pedido de otra página: no permitido."}, status_code=403)
        return await call_next(request)


def huella() -> str:
    """Una marca de esta versión de Nat20 (código y páginas): si al abrir ya
    hay otro Nat20 corriendo con otra marca, es uno viejo."""
    global _HUELLA
    if _HUELLA is None:
        h = hashlib.sha256()
        raiz = Path(__file__).parent
        for archivo in sorted(raiz.rglob("*")):
            if archivo.is_file() and archivo.suffix in {".py", ".js", ".html", ".css", ".json"}:
                h.update(str(archivo.relative_to(raiz)).encode())
                h.update(archivo.read_bytes())
        _HUELLA = h.hexdigest()[:16]
    return _HUELLA


_HUELLA: str | None = None

#: El servidor en marcha (lo pone ``cli``): para cerrarlo con su apagado normal.
SERVIDOR: Any = None


def _cerrar() -> None:
    if SERVIDOR is not None:
        SERVIDOR.should_exit = True  # termina con código 0, también en Windows
    else:
        os.kill(os.getpid(), signal.SIGTERM)


def _ruta_apagar(app: FastAPI, state: BridgeState) -> None:
    """Para que un Nat20 nuevo cierre a uno viejo que quedó abierto. Pide la
    clave que se escribe al arrancar en la carpeta de datos: solo la conoce
    quien puede leer esa carpeta en esta PC."""

    @app.middleware("http")
    async def _sin_cache_vieja(request: Request, call_next: Any) -> Any:
        # Que el navegador pregunte siempre si la página cambió: tras instalar
        # una versión nueva no tiene que quedar mostrando la vieja.
        respuesta = await call_next(request)
        if not request.url.path.startswith("/v1/"):
            respuesta.headers.setdefault("Cache-Control", "no-cache")
        return respuesta

    clave = secrets.token_urlsafe(24)
    with contextlib.suppress(OSError):
        state.data_dir.mkdir(parents=True, exist_ok=True)
        (state.data_dir / ".clave-apagar").write_text(clave, encoding="utf-8")

    @app.post("/v1/apagar")
    def apagar(request: Request) -> dict[str, bool]:
        if not secrets.compare_digest(request.headers.get("x-nat20-clave", ""), clave):
            raise HTTPException(status_code=403, detail="Clave incorrecta.")
        threading.Timer(0.3, _cerrar).start()
        return {"ok": True}


def create_app(state: BridgeState) -> FastAPI:
    app = FastAPI(title="nat20-bridge", version=__version__)
    _solo_esta_pc(app)

    @app.middleware("http")
    async def _edicion_de_los_nombres(request: Request, call_next: Any) -> Any:
        # Los nombres en español dependen de las reglas activas (2014 o 2024).
        fichas.EDICION.set(str(getattr(state.loader, "edition", "2024")))
        return await call_next(request)

    # Homebrew overlay is installed ONCE here, at app creation, over the
    # engine's module-global lib loader singleton (`configure_lib_loader`).
    # `combat` routes (routes_combat.py) resolve monsters/spells/weapons
    # through this same overlay via `state.loader`; the homebrew
    # mutation routes call `state.refresh_loader()` to rebuild the overlay's
    # in-memory layer after an add/remove without restarting the process.
    store = HomebrewStore(state.homebrew_path)
    state.homebrew_store = store
    ediciones = EdicionesStore(state.data_dir / "ediciones.json")
    state.ediciones_store = ediciones
    modos_store = ModosStore(
        state.data_dir / "modos.json", edicion_por_defecto=state.default_edition
    )
    state.modos_store = modos_store

    def _refresh_loader() -> None:
        loader = build_loader(store, ediciones, modos_store)
        state.loader = loader
        configure_lib_loader(loader)
        _poner_listas_propias(store, modos_store)

    state.refresh_loader = _refresh_loader
    _refresh_loader()

    @app.get("/v1/health")
    def health() -> dict[str, str]:
        return {
            "bridge": __version__,
            "engine": version("dnd5e-engine"),
            "data": version("dnd5e-srd-data"),
            "huella": huella(),
        }

    _ruta_apagar(app, state)

    @app.post("/v1/party/validate")
    def party_validate(req: PartyValidateRequest) -> dict[str, Any]:
        entity_id = req.entity_id or f"char:{slugify(req.name)}"
        assert state.loader is not None
        try:
            member = derive_sheet(
                req.build.to_build_spec(),
                name=req.name,
                entity_id=entity_id,
                loader=state.loader,
                hp_current=req.hp_current,
                spells_known=req.spells_known,
                ajustes=ajustes_en_uso(state, req.ajustes),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        slots = ",".join(f"{lvl}:{count}" for lvl, count in member.spell_slots.items())
        summary = (
            f"{member.name} — lvl {member.character_level} {member.species_slug} "
            f"{member.class_slug}, HP {member.hp_current}/{member.hp_max}, "
            f"AC {member.ac}, slots {{{slots}}}"
        )
        # To-hit is computed per weapon when an attack resolves: the spec's
        # unset ``attack_bonus`` is a placeholder, not the character's bonus.
        return {"member": member.model_dump(exclude={"attack_bonus"}), "summary": summary}

    @app.post("/v1/roll")
    def roll(req: _RollRequest) -> dict[str, Any]:
        return _do_roll(req)

    @app.post("/v1/check")
    def check(req: _CheckRequest) -> dict[str, Any]:
        return _do_check(req)

    @app.post("/v1/rest/short")
    def rest_short(req: _ShortRestRequest) -> dict[str, Any]:
        return _do_rest_short(req)

    @app.post("/v1/rest/long")
    def rest_long(req: _LongRestRequest) -> dict[str, Any]:
        return _do_rest_long(req)

    app.include_router(build_combat_router(state))
    app.include_router(build_content_router(state))
    app.include_router(build_propio_router(state))
    app.include_router(build_contenido_router(state))
    app.include_router(build_interfaz_router(state))
    app.include_router(build_laboratorio_router(state))
    instalar_sala(app, state)
    # La interfaz (la web que abre el ícono del escritorio), en "/". Va al
    # final: las rutas /v1 de arriba se resuelven antes que estos archivos.
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="interfaz")

    return app
