"""Rutas de la interfaz de Nat20 (la web local que abre el ícono del escritorio).

La interfaz es una página sin compilar (``nat20_bridge/web``) que el bridge sirve
en ``/``. Estas rutas le dan lo que la API general no trae armado:

* ``GET /v1/interfaz/catalogo``: especies, clases (con sus subclases),
  trasfondos, dotes, armas, armaduras, objetos y conjuros de la edición en
  juego, con nombre en español cuando lo hay.
* ``POST /v1/interfaz/elecciones``: para una construcción, qué tiene que elegir
  el jugador (habilidades, pericia, estilo de combate, mejoras de
  característica o dotes, puntos de raza…) y cuántas opciones en cada caso.
* ``POST /v1/interfaz/hoja``: la hoja completa (la del motor más bonos de
  habilidades y salvaciones, ataques con arma y rasgos con nombre).
* ``/v1/personajes``: los personajes guardados (``personajes.json`` en la
  carpeta de datos).

No agrega reglas: las cuentas las hace el motor (``derive_sheet``). Lo único
que se calcula acá es lo que la hoja muestra y el motor resuelve recién al
atacar (el bono de ataque de cada arma), para verlo antes de jugar.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dnd5e_engine import derive_sheet as derivar_hoja
from dnd5e_engine.build_spec import _half_feat_options
from dnd5e_engine.rules.character import ability_score_improvement, subclass_gate_level
from dnd5e_engine.rules.skills import SKILL_ABILITIES, SKILL_CODE_TO_SLUG
from dnd5e_srd_data.loader import AssetLoader
from dnd5e_srd_data.nombres import nombres_es
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from nat20_bridge.models import AjustesPersonaje, BuildRequest, slugify
from nat20_bridge.sheet import derive_sheet
from nat20_bridge.state import BridgeState, ajustes_en_uso

CARACTERISTICAS: tuple[str, ...] = ("str", "dex", "con", "int", "wis", "cha")
_LARGO = {
    "str": "strength",
    "dex": "dexterity",
    "con": "constitution",
    "int": "intelligence",
    "wis": "wisdom",
    "cha": "charisma",
}
_CORTO = {v: k for k, v in _LARGO.items()}


# --------------------------------------------------------------------------- nombres


def _nombre(grupo: str, slug: str, nombre: str) -> str:
    return nombres_es().get(grupo, {}).get(slug) or nombre


def _nombre_habilidad(slug: str) -> str:
    return nombres_es().get("skills", {}).get(slug, slug.replace("_", " ").capitalize())


def _nombre_caracteristica(codigo: str) -> str:
    return nombres_es().get("abilities", {}).get(codigo, codigo.upper())


def _loader(state: BridgeState) -> AssetLoader:
    assert state.loader is not None
    return state.loader


def _edicion(state: BridgeState) -> str:
    assert state.modos_store is not None
    return str(state.modos_store.modos.edicion)


# --------------------------------------------------------------------------- catálogo


def _ordenar(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(filas, key=lambda f: str(f["nombre"]).lower())


def _catalogo_clases(loader: AssetLoader) -> list[dict[str, Any]]:
    subclases: dict[str, list[dict[str, str]]] = {}
    for slug in loader.list_slugs("subclasses"):
        sub = loader.get_subclass(slug)
        if sub is None:
            continue
        subclases.setdefault(sub.class_identifier, []).append(
            {"slug": slug, "nombre": _nombre("subclasses", slug, sub.name)}
        )
    filas = []
    for slug in loader.list_slugs("classes"):
        cls = loader.get_class(slug)
        if cls is None:
            continue
        filas.append(
            {
                "slug": slug,
                "nombre": _nombre("classes", slug, cls.name),
                "dado_golpe": str(cls.hit_die),
                "salvaciones": [str(s) for s in cls.saving_throws],
                "lanzador": str(cls.spellcasting.progression) != "none",
                "nivel_subclase": subclass_gate_level(cls),
                "subclases": _ordenar(subclases.get(slug, [])),
            }
        )
    return _ordenar(filas)


def _catalogo_simple(loader: AssetLoader, categoria: str, getter: str) -> list[dict[str, Any]]:
    filas = []
    for slug in loader.list_slugs(categoria):  # type: ignore[arg-type]
        entrada = getattr(loader, getter)(slug)
        if entrada is not None:
            filas.append({"slug": slug, "nombre": _nombre(categoria, slug, entrada.name)})
    return _ordenar(filas)


def _catalogo_objetos(loader: AssetLoader) -> dict[str, list[dict[str, Any]]]:
    armas, armaduras, objetos = [], [], []
    for slug in loader.list_slugs("items"):
        item = loader.get_item(slug)
        if item is None:
            continue
        fila: dict[str, Any] = {
            "slug": slug,
            "nombre": _nombre("items", slug, item.name),
            "tipo": item.item_kind,
            "sintonia": bool(item.requires_attunement),
            "magico": bool(getattr(item, "magical", False)) or item.item_kind == "magic_item",
        }
        if item.item_kind == "weapon":
            armas.append(fila)
        elif item.item_kind == "armor":
            fila["categoria"] = getattr(item, "armor_category", None)
            armaduras.append(fila)
        objetos.append(fila)
    return {
        "armas": _ordenar(armas),
        "armaduras": _ordenar(armaduras),
        "objetos": _ordenar(objetos),
    }


def _catalogo_conjuros(loader: AssetLoader) -> list[dict[str, Any]]:
    filas = []
    for slug in loader.list_slugs("spells"):
        sp = loader.get_spell(slug)
        if sp is None:
            continue
        filas.append(
            {
                "slug": slug,
                "nombre": _nombre("spells", slug, sp.name),
                "nivel": sp.level,
                "escuela": str(sp.school),
                "concentracion": bool(sp.concentration),
                "ritual": bool(sp.ritual),
            }
        )
    return sorted(filas, key=lambda f: (f["nivel"], f["nombre"].lower()))


def _catalogo_dotes(loader: AssetLoader) -> list[dict[str, Any]]:
    """Las dotes con lo que la página necesita para no ofrecer una que el motor
    rechaza: nivel mínimo (los dones épicos piden nivel 19), dotes o rasgos
    previos y el requisito escrito (DES 13, Mediano…)."""
    filas = []
    for fila in _catalogo_simple(loader, "feats", "get_feat"):
        feat = loader.get_feat(fila["slug"])
        assert feat is not None
        categoria = str(getattr(feat.category, "value", feat.category))
        niveles = [p.level for p in feat.prerequisites if p.level is not None]
        if categoria == "epic_boon":
            niveles.append(19)
        filas.append(
            {
                **fila,
                "categoria": categoria,
                "repetible": bool(feat.repeatable),
                "nivel_minimo": max(niveles, default=0),
                "requiere": sorted({f for p in feat.prerequisites for f in p.feats}),
                "requisito": ", ".join(p.requirement for p in feat.prerequisites if p.requirement),
            }
        )
    return filas


def catalogo(state: BridgeState) -> dict[str, Any]:
    loader = _loader(state)
    return {
        "edicion": _edicion(state),
        "especies": _catalogo_simple(loader, "species", "get_species"),
        "clases": _catalogo_clases(loader),
        "trasfondos": _catalogo_simple(loader, "backgrounds", "get_background"),
        "dotes": _catalogo_dotes(loader),
        "conjuros": _catalogo_conjuros(loader),
        "habilidades": [
            {
                "slug": s,
                "nombre": _nombre_habilidad(s),
                "caracteristica": _CORTO[SKILL_ABILITIES[s]],
            }
            for s in sorted(SKILL_ABILITIES, key=_nombre_habilidad)
        ],
        "caracteristicas": [
            {"slug": c, "nombre": _nombre_caracteristica(c)} for c in CARACTERISTICAS
        ],
        **_catalogo_objetos(loader),
    }


# --------------------------------------------------------------------------- elecciones


def _opciones_habilidades(pool: Iterable[str]) -> list[dict[str, str]]:
    slugs: list[str] = []
    for token in pool:
        kind, _, rest = token.partition(":")
        if kind != "skills":
            continue
        if rest == "*":
            slugs.extend(SKILL_CODE_TO_SLUG.values())
        elif rest in SKILL_CODE_TO_SLUG:
            slugs.append(SKILL_CODE_TO_SLUG[rest])
    unicos = sorted(dict.fromkeys(slugs), key=_nombre_habilidad)
    return [{"valor": f"skill:{s}", "nombre": _nombre_habilidad(s)} for s in unicos]


def _eleccion(
    id_: str, titulo: str, cantidad: int, opciones: list[dict[str, Any]], **extra: Any
) -> dict[str, Any]:
    return {"id": id_, "titulo": titulo, "cantidad": cantidad, "opciones": opciones, **extra}


def _trait_elecciones(
    fuente: Any, nivel: int, restricciones: set[str], prefijo: str, nombre_fuente: str
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i, entry in enumerate(fuente.advancement):
        if entry.type.value != "Trait" or entry.level > nivel:
            continue
        if entry.class_restriction not in restricciones:
            continue
        modo = entry.configuration.get("mode", "default")
        for j, choice in enumerate(entry.configuration.get("choices", ())):
            pool = choice.get("pool", ())
            count = int(choice.get("count", 1))
            base = f"{prefijo}:{i}:{j}"
            if any(p.startswith("dr:") for p in pool):
                opciones = [
                    {"valor": p, "nombre": _nombre("damage_types", p[3:], p[3:])}
                    for p in pool
                    if p.startswith("dr:")
                ]
                out.append(_eleccion(base, f"{nombre_fuente}: resistencia", count, opciones))
                continue
            opciones = _opciones_habilidades(pool)
            if not opciones:
                continue  # idiomas y herramientas: la hoja no los usa todavía
            if modo == "expertise":
                for o in opciones:
                    o["valor"] = "expertise:" + o["valor"].removeprefix("skill:")
                titulo = f"{nombre_fuente} (nivel {max(entry.level, 1)}): pericia"
            else:
                titulo = f"{nombre_fuente}: habilidades"
            out.append(_eleccion(base, titulo, count, opciones, tipo="habilidad"))
    return out


def _pool_elecciones(
    fuente: Any, nivel: int, prefijo: str, nombre_fuente: str, loader: AssetLoader
) -> list[dict[str, Any]]:
    out = []
    for i, choice in enumerate(fuente.feature_choices):
        cantidad = sum(step.count for step in choice.schedule if step.level <= nivel)
        if cantidad <= 0 or not choice.pool:
            continue
        opciones = []
        for opt in choice.pool:
            entrada = (
                loader.get_feat(opt.slug)
                if opt.ref_type == "feat"
                else loader.get_feature(opt.slug)
            )
            nombre = entrada.name if entrada is not None else opt.slug
            grupo = "feats" if opt.ref_type == "feat" else "features"
            opciones.append({"valor": opt.slug, "nombre": _nombre(grupo, opt.slug, nombre)})
        titulo = _titulo_pool(choice.restriction_subtype, nombre_fuente)
        out.append(_eleccion(f"{prefijo}:pool:{i}", titulo, cantidad, opciones))
    return out


_SUBTIPOS = {
    "fightingStyle": "estilo de combate",
    "eldritchInvocation": "invocaciones sobrenaturales",
    "metamagic": "metamagia",
    "maneuver": "maniobras",
    "pact": "don del pacto",
    "infusion": "infusiones",
    "rune": "runas",
    "arcaneShot": "disparos arcanos",
    "elementalDiscipline": "disciplinas elementales",
}


def _titulo_pool(subtipo: str, nombre_fuente: str) -> str:
    return f"{nombre_fuente}: {_SUBTIPOS.get(subtipo, subtipo or 'elección')}"


def _mejoras(
    spec: BuildRequest, loader: AssetLoader, clases: dict[str, int]
) -> list[dict[str, Any]]:
    out = []
    for slug, nivel in clases.items():
        cls = loader.get_class(slug)
        if cls is None:
            continue
        nombre = _nombre("classes", slug, cls.name)
        for lvl in range(1, nivel + 1):
            entry = ability_score_improvement(cls, lvl)
            if entry is None:
                continue
            out.append(
                {
                    "id": f"asi:{slug}:{lvl}",
                    "tipo": "mejora",
                    "titulo": f"{nombre} nivel {lvl}: mejora de característica o dote",
                    "clase": slug,
                    "nivel": lvl,
                    # Nivel de personaje más alto con el que pudo tomarla
                    # (como lo cuenta el motor para los requisitos de nivel).
                    "nivel_personaje": sum(clases.values()) - (nivel - lvl),
                    "puntos": int(entry.configuration.get("points") or 2),
                    "tope": int(entry.configuration.get("cap") or 2),
                }
            )
    return out


def _puntos_raza(species: Any) -> dict[str, Any] | None:
    puntos, tope = 0, 0
    fijos: dict[str, int] = {}
    for entry in species.advancement:
        if entry.type.value != "AbilityScoreImprovement":
            continue
        cfg = entry.configuration or {}
        puntos += int(cfg.get("points") or 0)
        tope = max(tope, int(cfg.get("cap") or 0))
        for code, n in (cfg.get("fixed") or {}).items():
            if n:
                fijos[code] = fijos.get(code, 0) + int(n)
    return {"puntos": puntos, "tope": tope or 1, "fijos": fijos}


def _clases(build: BuildRequest) -> dict[str, int]:
    if build.classes:
        return dict(build.classes)
    if build.class_slug:
        return {build.class_slug: build.level or 1}
    return {}


def _feats_elegidos(tokens: Iterable[str]) -> list[str]:
    feats = []
    for t in tokens:
        if t.startswith("feat:") and t.count(":") == 3:
            feats.append(t.rsplit(":", 1)[1])
        elif t.startswith("species-feat:"):
            feats.append(t.split(":", 1)[1])
    return feats


def _elecciones_especie(
    loader: AssetLoader, build: BuildRequest, nivel_total: int, edicion: str
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    species = loader.get_species(build.species_slug)
    if species is None:
        return [], None
    nombre = _nombre("species", species.slug, species.name)
    lista = _trait_elecciones(species, nivel_total, {""}, "especie", nombre)
    lista += _pool_elecciones(species, nivel_total, "especie", nombre, loader)
    if edicion != "2014":
        return lista, None
    if species.slug in ("variant-human", "custom-lineage-tce"):
        dotes = catalogo_dotes(loader)
        lista.append(_eleccion("species-feat", f"{nombre}: dote", 1, dotes, tipo="dote"))
    return lista, _puntos_raza(species)


def _elecciones_clases(
    loader: AssetLoader, build: BuildRequest, clases: dict[str, int]
) -> list[dict[str, Any]]:
    lista: list[dict[str, Any]] = []
    for idx, (slug, nivel) in enumerate(clases.items()):
        cls = loader.get_class(slug)
        if cls is None:
            continue
        nombre = _nombre("classes", slug, cls.name)
        restr = {"", "primary"} if idx == 0 else {"", "secondary"}
        lista += _trait_elecciones(cls, nivel, restr, f"clase:{slug}", nombre)
        lista += _pool_elecciones(cls, nivel, f"clase:{slug}", nombre, loader)
    sub = loader.get_subclass(build.subclass_slug) if build.subclass_slug else None
    if sub is not None and sub.class_identifier in clases:
        nivel = clases[sub.class_identifier]
        nombre = _nombre("subclasses", sub.slug, sub.name)
        lista += _trait_elecciones(sub, nivel, {""}, f"subclase:{sub.slug}", nombre)
        lista += _pool_elecciones(sub, nivel, f"subclase:{sub.slug}", nombre, loader)
    return lista


def _trasfondo_2024(loader: AssetLoader, slug: str | None) -> dict[str, Any] | None:
    bg = loader.get_background(slug) if slug else None
    if bg is None or not bg.ability_options.points:
        return None
    return {
        "opciones": [str(o) for o in bg.ability_options.options],
        "puntos": bg.ability_options.points,
        "tope": bg.ability_options.cap,
    }


def _medias_dotes_2014(loader: AssetLoader, tokens: Iterable[str]) -> list[dict[str, Any]]:
    """A qué característica va el +1 de una media dote cuando la dote deja elegir."""
    lista = []
    for slug in dict.fromkeys(_feats_elegidos(tokens)):
        feat = loader.get_feat(slug)
        opciones = _half_feat_options(feat.description) if feat is not None else ()
        if feat is None or len(opciones) < 2:
            continue
        valores = [
            {
                "valor": f"feat-ability:{slug}:{_CORTO[o]}",
                "nombre": _nombre_caracteristica(_CORTO[o]),
            }
            for o in opciones
        ]
        titulo = f"{_nombre('feats', slug, feat.name)}: +1 a"
        lista.append(_eleccion(f"feat-ability:{slug}", titulo, 1, valores))
    return lista


def elecciones(state: BridgeState, build: BuildRequest) -> dict[str, Any]:
    """Todo lo que el jugador elige para esta construcción, en orden de hoja."""
    loader = _loader(state)
    edicion = _edicion(state)
    clases = _clases(build)
    lista, raza = _elecciones_especie(loader, build, sum(clases.values()) or 1, edicion)
    lista += _elecciones_clases(loader, build, clases)
    if edicion == "2014":
        lista += _medias_dotes_2014(loader, build.selected_choices)
    return {
        "edicion": edicion,
        "elecciones": lista,
        "mejoras": _mejoras(build, loader, clases),
        "puntos_raza": raza,
        "trasfondo": _trasfondo_2024(loader, build.background_slug) if edicion == "2024" else None,
        # La dote que da el trasfondo (2024): ninguna elección puede repetirla.
        "dotes_fijas": _dote_trasfondo(loader, build.background_slug),
    }


def _dote_trasfondo(loader: AssetLoader, slug: str | None) -> list[str]:
    bg = loader.get_background(slug) if slug else None
    return [bg.starting_feat_slug] if bg is not None and bg.starting_feat_slug else []


def catalogo_dotes(loader: AssetLoader) -> list[dict[str, Any]]:
    """Las dotes que se pueden tomar en nivel 1 (humano variante, linaje
    personalizado): sin dones épicos ni dotes que pidan nivel o dotes previas."""
    return [
        {"valor": f"species-feat:{f['slug']}", "nombre": f["nombre"]}
        for f in _catalogo_dotes(loader)
        if f["categoria"] != "epic_boon" and f["nivel_minimo"] <= 1 and not f["requiere"]
    ]


# --------------------------------------------------------------------------- hoja


def _mod(valor: int) -> int:
    return (valor - 10) // 2


def _ataques(member: Any, loader: AssetLoader, pb: int) -> list[dict[str, Any]]:
    mods = {c: _mod(getattr(member, _LARGO[c])) for c in CARACTERISTICAS}
    profs = set(member.weapon_proficiencies)
    out = []
    for slug in member.equipment:
        item = loader.get_item(slug)
        if item is None or item.item_kind != "weapon":
            continue
        props = set(getattr(item, "properties", ()) or ())
        rango = getattr(item, "range", None)
        a_distancia = rango is not None and getattr(rango, "kind", "melee") == "ranged"
        if "finesse" in props:
            car = "dex" if mods["dex"] > mods["str"] else "str"
        else:
            car = "dex" if a_distancia else "str"
        categoria = getattr(item, "weapon_category", None)
        competente = slug in profs or (categoria is not None and str(categoria) in profs)
        magia = int(getattr(item, "magical_bonus", 0) or 0)
        sintonia_ok = not item.requires_attunement or slug in member.attuned_items
        if not sintonia_ok:
            magia = 0
        bono = mods[car] + (pb if competente else 0) + magia
        partes = []
        for i, parte in enumerate(getattr(item, "damage_parts", None) or ()):
            tipo = str(parte.damage_type)
            extra = "" if i else _signo(mods[car] + magia)
            partes.append(f"{parte.dice}{extra} {_nombre('damage_types', tipo, tipo)}")
        out.append(
            {
                "slug": slug,
                "nombre": _nombre("items", slug, item.name),
                "bono": bono,
                "danio": " + ".join(partes),
                "caracteristica": car,
                "competente": competente,
                "propiedades": sorted(props),
            }
        )
    return out


def _signo(n: int) -> str:
    return f"+{n}" if n > 0 else (str(n) if n < 0 else "")


def _nombre_rasgo(loader: AssetLoader, slug: str) -> dict[str, str]:
    f = loader.get_feature(slug)
    if f is None:
        return {"slug": slug, "nombre": slug, "descripcion": ""}
    return {
        "slug": slug,
        "nombre": _nombre("features", slug, f.name),
        "descripcion": (f.description or "")[:1500],
    }


def _nombre_dote(loader: AssetLoader, slug: str) -> dict[str, str]:
    f = loader.get_feat(slug)
    if f is None:
        return {"slug": slug, "nombre": slug, "descripcion": ""}
    return {
        "slug": slug,
        "nombre": _nombre("feats", slug, f.name),
        "descripcion": (f.description or "")[:1500],
    }


class HojaRequest(BaseModel):
    name: str = "Sin nombre"
    build: BuildRequest
    spells_known: list[str] | None = None
    hp_current: int | None = None
    ajustes: AjustesPersonaje | None = None


def hoja(state: BridgeState, req: HojaRequest) -> dict[str, Any]:
    loader = _loader(state)
    try:
        spec = req.build.to_build_spec()
        derivada = derivar_hoja(spec, loader=loader)
        member = derive_sheet(
            spec,
            name=req.name,
            entity_id=f"char:{slugify(req.name) or 'pj'}",
            loader=loader,
            hp_current=req.hp_current,
            spells_known=req.spells_known,
            ajustes=ajustes_en_uso(state, req.ajustes),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    pb = derivada.proficiency_bonus
    mods = {c: _mod(getattr(member, _LARGO[c])) for c in CARACTERISTICAS}
    salvaciones = [
        {
            "slug": c,
            "nombre": _nombre_caracteristica(c),
            "bono": mods[c] + (pb if c in member.save_proficiencies else 0),
            "competente": c in member.save_proficiencies,
        }
        for c in CARACTERISTICAS
    ]
    habilidades = []
    for s in sorted(SKILL_ABILITIES, key=_nombre_habilidad):
        car = _CORTO[SKILL_ABILITIES[s]]
        competente = s in member.skill_proficiencies
        pericia = s in member.skill_expertise
        extra = pb * 2 if pericia else pb if competente else 0
        if not competente and derivada.jack_of_all_trades:
            extra = pb // 2
        habilidades.append(
            {
                "slug": s,
                "nombre": _nombre_habilidad(s),
                "caracteristica": car,
                "bono": mods[car] + extra,
                "competente": competente,
                "pericia": pericia,
            }
        )
    return {
        "member": member.model_dump(mode="json", exclude={"attack_bonus"}),
        "edicion": _edicion(state),
        "bono_competencia": pb,
        "caracteristicas": [
            {
                "slug": c,
                "nombre": _nombre_caracteristica(c),
                "valor": getattr(member, _LARGO[c]),
                "mod": mods[c],
            }
            for c in CARACTERISTICAS
        ],
        "salvaciones": salvaciones,
        "habilidades": habilidades,
        "percepcion_pasiva": derivada.passive_perception,
        "iniciativa": mods["dex"],
        "ataques": _ataques(member, loader, pb),
        "rasgos": [_nombre_rasgo(loader, s) for s in derivada.features],
        "dotes": [_nombre_dote(loader, s) for s in derivada.feats],
        "dados_golpe": {str(k): v for k, v in derivada.hit_dice.items()},
        "desventaja_sigilo": derivada.stealth_disadvantage,
        "ataques_extra": derivada.extra_attack_count,
        "modo_ca": str(derivada.ac_calc_mode),
    }


# --------------------------------------------------------------------------- personajes


class PersonajesStore:
    """Los personajes armados en la interfaz, en un JSON de la carpeta de datos."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._datos: dict[str, dict[str, Any]] = {}
        if path.exists():
            try:
                leido = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                leido = {}
            if isinstance(leido, dict):
                self._datos = {k: v for k, v in leido.items() if isinstance(v, dict)}

    def _guardar(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(self._datos, fh, ensure_ascii=False, indent=2)
        Path(tmp).replace(self.path)

    def lista(self) -> list[dict[str, Any]]:
        filas = [
            {
                "id": pid,
                "nombre": p.get("nombre", "Sin nombre"),
                "edicion": p.get("edicion"),
                "resumen": p.get("resumen", ""),
                "actualizado": p.get("actualizado", ""),
            }
            for pid, p in self._datos.items()
        ]
        return sorted(filas, key=lambda f: f["actualizado"], reverse=True)

    def leer(self, pid: str) -> dict[str, Any] | None:
        return self._datos.get(pid)

    def guardar(self, pid: str | None, datos: dict[str, Any]) -> dict[str, Any]:
        pid = pid or secrets.token_hex(6)
        datos = {**datos, "id": pid, "actualizado": datetime.now(UTC).isoformat()}
        self._datos[pid] = datos
        self._guardar()
        return datos

    def borrar(self, pid: str) -> bool:
        if self._datos.pop(pid, None) is None:
            return False
        self._guardar()
        return True


class PersonajeRequest(BaseModel):
    """Un personaje como lo guarda la interfaz. ``build`` y ``elecciones`` se
    guardan tal cual; el bridge no los interpreta al guardar."""

    nombre: str = "Sin nombre"
    edicion: str | None = None
    resumen: str = ""
    datos: dict[str, Any] = Field(default_factory=dict)


_ID = re.compile(r"^[a-z0-9]{1,32}$")


def _check_id(pid: str) -> str:
    if not _ID.match(pid):
        raise HTTPException(status_code=404, detail="personaje desconocido")
    return pid


def build_interfaz_router(state: BridgeState) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/interfaz/catalogo")
    def ruta_catalogo() -> dict[str, Any]:
        return catalogo(state)

    @router.post("/v1/interfaz/elecciones")
    def ruta_elecciones(build: BuildRequest) -> dict[str, Any]:
        return elecciones(state, build)

    @router.post("/v1/interfaz/hoja")
    def ruta_hoja(req: HojaRequest) -> dict[str, Any]:
        return hoja(state, req)

    _rutas_personajes(router, PersonajesStore(state.data_dir / "personajes.json"))
    return router


def _rutas_personajes(router: APIRouter, personajes: PersonajesStore) -> None:
    @router.get("/v1/personajes")
    def ruta_personajes() -> dict[str, Any]:
        return {"personajes": personajes.lista()}

    @router.post("/v1/personajes")
    def ruta_personaje_nuevo(req: PersonajeRequest) -> dict[str, Any]:
        return personajes.guardar(None, req.model_dump())

    @router.get("/v1/personajes/{pid}")
    def ruta_personaje(pid: str) -> dict[str, Any]:
        p = personajes.leer(_check_id(pid))
        if p is None:
            raise HTTPException(status_code=404, detail="personaje desconocido")
        return p

    @router.put("/v1/personajes/{pid}")
    def ruta_personaje_guardar(pid: str, req: PersonajeRequest) -> dict[str, Any]:
        return personajes.guardar(_check_id(pid), req.model_dump())

    @router.delete("/v1/personajes/{pid}", status_code=204)
    def ruta_personaje_borrar(pid: str) -> None:
        if not personajes.borrar(_check_id(pid)):
            raise HTTPException(status_code=404, detail="personaje desconocido")


__all__ = ["PersonajesStore", "build_interfaz_router", "catalogo", "elecciones", "hoja"]
