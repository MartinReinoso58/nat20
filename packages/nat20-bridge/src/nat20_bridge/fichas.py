"""Fichas de raza/especie, clase, subclase y trasfondo para el creador paso a
paso: lo que cada opción da, armado desde los datos (no desde texto de los
libros) más los rasgos con su descripción ya limpia del marcado de Foundry."""

from __future__ import annotations

import html
import re
from typing import Any

from dnd5e_engine.rules.character import FOUNDRY_WEAPON_ID_TO_SLUG, subclass_gate_level
from dnd5e_engine.rules.skills import SKILL_CODE_TO_SLUG
from dnd5e_srd_data.loader import AssetLoader
from dnd5e_srd_data.nombres import nombres_es

from nat20_bridge.competencias import (
    idiomas_a_eleccion_en_texto,
    nombre_herramienta,
    nombre_idioma,
)

_CAR = {
    "str": "Fuerza",
    "dex": "Destreza",
    "con": "Constitución",
    "int": "Inteligencia",
    "wis": "Sabiduría",
    "cha": "Carisma",
}
_TAMANO = {
    "tiny": "Diminuto",
    "sm": "Pequeño",
    "small": "Pequeño",
    "med": "Mediano",
    "medium": "Mediano",
    "lg": "Grande",
    "large": "Grande",
}
_MOVIMIENTO = {"climb": "trepar", "fly": "volar", "swim": "nadar", "burrow": "excavar"}
_ARMADURA = {"lgt": "ligeras", "med": "intermedias", "hvy": "pesadas", "shl": "escudos"}
_ARMAS = {"sim": "armas sencillas", "mar": "armas marciales"}
_PROGRESION = {
    "full": "lanzador completo",
    "half": "medio lanzador",
    "third": "un tercio de lanzador",
    "pact": "magia de pacto",
    "artificer": "medio lanzador (artífice)",
}

_EMBED = re.compile(r"@Embed\[[^\]]*\]")
_ENLACE = re.compile(r"@\w+\[[^\]]*\]\{([^}]*)\}")
_ENLACE_SOLO = re.compile(r"@\w+\[([^\]]*)\]")
_REFERENCIA = re.compile(r"&Reference\[([^\]}\s]*)[^\]}]*[\]}](?:\{([^}]*)\})?", re.IGNORECASE)
_CON_ETIQUETA = re.compile(r"\[\[[^\]]*\]\]\{([^}]*)\}")
_CONSULTA = re.compile(r"\[\[lookup[^\]]*\]\]\s?")
_FORMULA = re.compile(r"\[\[[^\]/]*@[^\]]*\]\]")
_HUECO = re.compile(r"\{(duration|range|monster|level|count)\}")
_TIRADA = re.compile(r"\[\[/\w+\s*([^\]]*)\]\](?:\{([^}]*)\})?")
_HTML = re.compile(r"<[^>]+>")


def limpiar(texto: str | None, largo: int = 900) -> str:
    """Quita el marcado de Foundry (@Embed, @UUID[...]{texto}, &Reference,
    [[/r 1d6]]) y el HTML, y corta en ``largo`` caracteres."""
    t = html.unescape(texto or "")
    t = _EMBED.sub("", t)
    t = _ENLACE.sub(r"\1", t)
    t = _ENLACE_SOLO.sub(lambda m: m.group(1).rsplit(".", 1)[-1], t)
    t = _REFERENCIA.sub(lambda m: m.group(2) or m.group(1).split("=")[-1], t)
    t = _TIRADA.sub(lambda m: m.group(2) or m.group(1), t)
    t = _CON_ETIQUETA.sub(r"\1", t)
    t = _CONSULTA.sub("", t)
    t = _FORMULA.sub("(según el nivel)", t)
    t = _HUECO.sub("…", t)
    t = _HTML.sub("", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if len(t) > largo:
        t = t[:largo].rsplit(" ", 1)[0] + "…"
    return t


# Especies y linajes del PHB 2024 que la traducción del SRD 5.1 no tiene.
NOMBRES_EXTRA = {
    "species": {
        "dwarf": "Enano",
        "elf-drow": "Elfo (drow)",
        "elf-high": "Elfo (alto elfo)",
        "elf-wood": "Elfo (elfo de los bosques)",
        "gnome-forest": "Gnomo (de los bosques)",
        "gnome-rock": "Gnomo (de las rocas)",
        "goliath": "Goliat",
        "halfling": "Mediano",
        "orc": "Orco",
        "tiefling-abyssal": "Tiefling (abisal)",
        "tiefling-chthonic": "Tiefling (ctónico)",
        "tiefling-infernal": "Tiefling (infernal)",
    },
    "backgrounds": {"sage": "Sabio", "soldier": "Soldado", "criminal": "Criminal"},
}


def nombre(grupo: str, slug: str, original: str) -> str:
    """Nombre en español si lo hay (traducción del SRD o la tabla de arriba)."""
    return (
        nombres_es().get(grupo, {}).get(slug) or NOMBRES_EXTRA.get(grupo, {}).get(slug) or original
    )


_nombre = nombre


def _habilidad(codigo_o_slug: str) -> str:
    slug = SKILL_CODE_TO_SLUG.get(codigo_o_slug, codigo_o_slug)
    return nombres_es().get("skills", {}).get(slug) or slug.replace("_", " ").capitalize()


def _rasgo(loader: AssetLoader, slug: str, nivel: int | None = None) -> dict[str, Any] | None:
    f = loader.get_feature(slug)
    if f is None:
        return None
    fila: dict[str, Any] = {
        "nombre": _nombre("features", slug, f.name),
        "descripcion": limpiar(f.description),
    }
    if nivel is not None:
        fila["nivel"] = max(nivel, 1)
    return fila


def _traits(doc: Any) -> tuple[list[str], list[tuple[int, list[str]]]]:
    grants: list[str] = list(getattr(doc, "trait_grants", None) or ())
    choices: list[tuple[int, list[str]]] = []
    for entry in getattr(doc, "advancement", ()):
        if entry.type.value != "Trait" or entry.level > 1:
            continue
        if entry.class_restriction not in ("", "primary"):
            continue
        grants += list(entry.configuration.get("grants", ()))
        for ch in entry.configuration.get("choices", ()):
            choices.append((int(ch.get("count", 1)), list(ch.get("pool", ()))))
    return grants, choices


def _competencias(grants: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {
        "salvaciones": [],
        "habilidades": [],
        "armaduras": [],
        "armas": [],
        "herramientas": [],
        "idiomas": [],
        "resistencias": [],
    }
    for g in grants:
        kind, _, rest = g.partition(":")
        if kind == "saves":
            out["salvaciones"].append(_CAR.get(rest, rest))
        elif kind == "skills":
            out["habilidades"].append(_habilidad(rest))
        elif kind == "armor":
            out["armaduras"].append(_ARMADURA.get(rest, rest))
        elif kind == "weapon":
            partes = rest.split(":")
            if len(partes) == 1:
                out["armas"].append(_ARMAS.get(partes[0], partes[0]))
            else:
                arma = FOUNDRY_WEAPON_ID_TO_SLUG.get(partes[-1], partes[-1])
                out["armas"].append(_nombre("items", arma, arma.replace("-", " ").capitalize()))
        elif kind == "tool":
            out["herramientas"].append(nombre_herramienta(g))
        elif kind == "languages":
            out["idiomas"].append(nombre_idioma(g))
        elif kind == "dr":
            dano = nombres_es().get("damage_types", {}).get(rest, rest)
            out["resistencias"].append(dano)
    return {k: list(dict.fromkeys(v)) for k, v in out.items()}


def _elecciones(choices: list[tuple[int, list[str]]]) -> list[str]:
    textos = []
    for n, pool in choices:
        if any(p.startswith("skills:") for p in pool):
            if "skills:*" in pool:
                textos.append(f"{n} habilidad{'es' if n > 1 else ''} a elección")
            else:
                nombres = ", ".join(_habilidad(p.split(":", 1)[1]) for p in pool)
                textos.append(f"{n} de: {nombres}")
        elif any(p.startswith("languages:") for p in pool):
            textos.append(f"{n} idioma{'s' if n > 1 else ''} a elección")
        elif any(p.startswith("tool:") for p in pool):
            textos.append(f"{n} herramienta{'s' if n > 1 else ''} a elección")
        elif any(p.startswith("dr:") for p in pool):
            textos.append("una resistencia a elección")
    return textos


def ficha_especie(loader: AssetLoader, slug: str) -> dict[str, Any] | None:
    sp = loader.get_species(slug)
    if sp is None:
        return None
    grants, choices = _traits(sp)
    asi = next(
        (a.configuration for a in sp.advancement if a.type.value == "AbilityScoreImprovement"),
        {},
    )
    fijos = {_CAR[k]: v for k, v in (asi.get("fixed") or {}).items() if v}
    movimiento = {
        _MOVIMIENTO[k]: v
        for k, v in sp.movement.model_dump().items()
        if k in _MOVIMIENTO and isinstance(v, int) and v
    }
    comp = _competencias(grants)
    idiomas = comp["idiomas"] or [nombre_idioma(x) for x in (sp.languages or ())]
    rasgos = [_rasgo(loader, g.slug) for g in sp.granted_features if g.level <= 1]
    return {
        "tipo": "especie",
        "slug": slug,
        "nombre": _nombre("species", slug, sp.name),
        "descripcion": limpiar(sp.description, 600),
        "tamano": _TAMANO.get(str(getattr(sp.size, "value", sp.size)), str(sp.size)),
        "velocidad": sp.movement.walk,
        "movimiento": movimiento,
        "vision_oscuridad": sp.senses.darkvision,
        "caracteristicas_fijas": fijos,
        "puntos": int(asi.get("points") or 0),
        "tope": int(asi.get("cap") or 0),
        "habilidades": comp["habilidades"],
        "resistencias": comp["resistencias"],
        "armas": comp["armas"],
        "herramientas": comp["herramientas"],
        "idiomas": idiomas,
        "a_eleccion": _elecciones(choices),
        "rasgos": [r for r in rasgos if r],
    }


def _rasgos_por_nivel(loader: AssetLoader, doc: Any) -> list[dict[str, Any]]:
    filas = [_rasgo(loader, g.slug, g.level) for g in doc.granted_features]
    out = [r for r in filas if r]
    out.sort(key=lambda r: r["nivel"])
    return out


def ficha_clase(loader: AssetLoader, slug: str) -> dict[str, Any] | None:
    cls = loader.get_class(slug)
    if cls is None:
        return None
    grants, choices = _traits(cls)
    comp = _competencias(grants)
    prog = str(getattr(cls.spellcasting.progression, "value", cls.spellcasting.progression))
    principal = getattr(cls, "primary_ability", None)
    valores = (
        principal.get("value", ())
        if isinstance(principal, dict)
        else getattr(principal, "value", ())
    )
    principales = [_CAR[c] for c in valores or () if c in _CAR]
    return {
        "tipo": "clase",
        "slug": slug,
        "nombre": _nombre("classes", slug, cls.name),
        "descripcion": limpiar(cls.description, 600),
        "dado_golpe": str(cls.hit_die),
        "caracteristica_principal": principales,
        "salvaciones": [_CAR.get(str(s), str(s)) for s in cls.saving_throws],
        "armaduras": comp["armaduras"],
        "armas": comp["armas"],
        "herramientas": comp["herramientas"],
        "a_eleccion": _elecciones(choices),
        "conjuros": (
            {
                "tipo": _PROGRESION.get(prog, prog),
                "caracteristica": _CAR.get(str(cls.spellcasting.ability), ""),
            }
            if prog != "none"
            else None
        ),
        "nivel_subclase": subclass_gate_level(cls),
        "rasgos": _rasgos_por_nivel(loader, cls),
    }


def ficha_subclase(loader: AssetLoader, slug: str) -> dict[str, Any] | None:
    sub = loader.get_subclass(slug)
    if sub is None:
        return None
    return {
        "tipo": "subclase",
        "slug": slug,
        "nombre": _nombre("subclasses", slug, sub.name),
        "descripcion": limpiar(sub.description, 600),
        "clase": sub.class_identifier,
        "rasgos": _rasgos_por_nivel(loader, sub),
    }


def ficha_trasfondo(loader: AssetLoader, slug: str) -> dict[str, Any] | None:
    bg = loader.get_background(slug)
    if bg is None:
        return None
    opciones = getattr(bg, "ability_options", None)
    mejora = None
    if opciones is not None and opciones.points:
        mejora = {
            "caracteristicas": [_CAR.get(str(c), str(c)) for c in opciones.options],
            "puntos": opciones.points,
            "tope": opciones.cap,
        }
    dote = None
    if bg.starting_feat_slug:
        feat = loader.get_feat(bg.starting_feat_slug)
        dote = {
            "nombre": _nombre("feats", bg.starting_feat_slug, feat.name if feat else ""),
            "descripcion": limpiar(feat.description if feat else "", 600),
        }
    return {
        "tipo": "trasfondo",
        "slug": slug,
        "nombre": _nombre("backgrounds", slug, bg.name),
        "descripcion": limpiar(bg.description, 700),
        "habilidades": [_habilidad(c) for c in bg.skill_proficiencies],
        "herramientas": [nombre_herramienta(t) for t in bg.tool_proficiencies or ()],
        "idiomas": [nombre_idioma(x) for x in bg.languages or ()],
        "idiomas_a_eleccion": idiomas_a_eleccion_en_texto(bg.description),
        "mejora": mejora,
        "dote": dote,
    }


FICHAS = {
    "especie": ficha_especie,
    "clase": ficha_clase,
    "subclase": ficha_subclase,
    "trasfondo": ficha_trasfondo,
}

__all__ = ["FICHAS", "limpiar"]
