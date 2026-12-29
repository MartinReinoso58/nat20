"""Fichas de raza/especie, clase, subclase y trasfondo para el creador paso a
paso: lo que cada opción da, armado desde los datos (no desde texto de los
libros) más los rasgos con su descripción ya limpia del marcado de Foundry."""

from __future__ import annotations

import html
import re
from contextvars import ContextVar
from functools import cache
from typing import Any

from dnd5e_engine.rules.character import FOUNDRY_WEAPON_ID_TO_SLUG, subclass_gate_level
from dnd5e_engine.rules.skills import SKILL_CODE_TO_SLUG
from dnd5e_srd_data.descripciones import (
    accion_es,
    descripcion_es,
    descripciones_es,
    explicacion_es,
)
from dnd5e_srd_data.loader import AssetLoader, BundledAssetLoader
from dnd5e_srd_data.nombres import nombres_es
from dnd5e_srd_data.traducciones import (
    corregir,
    etiqueta_es,
    nombre_propio,
    termino_es,
    texto_es,
)

from nat20_bridge.competencias import (
    idiomas_a_eleccion_en_texto,
    nombre_herramienta,
    nombre_idioma,
    nombres_a_eleccion,
    tamanos_a_eleccion,
)
from nat20_bridge.marcas import marca, sin_repetir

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

#: Las reglas del pedido en curso (lo pone el middleware de ``app.py``): los
#: nombres de 2024 siguen la traducción del SRD 5.2.1 ("Oleada de acción").
EDICION: ContextVar[str] = ContextVar("edicion_nombres", default="2014")

_EMBED = re.compile(r"@Embed\[[^\]]*\]")
_ENLACE = re.compile(r"@\w+\[[^\]]*\]\{([^}]*)\}")
_ENLACE_SOLO = re.compile(r"@\w+\[([^\]]*)\]")
_REFERENCIA = re.compile(
    r"&Reference\[([^\]}]*?)(?:\s+apply=\w+)?\s*[\]}](?:\{([^}]*)\})?", re.IGNORECASE
)
_CON_ETIQUETA = re.compile(r"\[\[[^\]]*\]\]\{([^}]*)\}")
_CONSULTA = re.compile(r"\[\[lookup[^\]]*\]\]\s?")
_FORMULA = re.compile(r"\[\[[^\]/]*@[^\]]*\]\]")
_HUECO = re.compile(r"\{(duration|range|monster|level|count)\}")
_TIRADA = re.compile(r"\[\[/(\w+)\s*([^\]]*)\]\](?:\{([^}]*)\})?")
# "(actualmente [[lookup @scale.monk.die]])": depende del personaje.
_ACTUAL = re.compile(
    r"\s*\([Aa]ctualmente,?\s*\[\[lookup[^\]]*\]\]\)|;\s*actualmente,?\s*\[\[lookup[^\]]*\]\]"
    r"|<p>(?:(?!</p>).)*?:(?:\s|</?\w+>)*\[\[lookup[^\]]*\]\](?:\s|</(?!p>)\w+>)*</p>"
)
_HTML = re.compile(r"<[^>]+>")


# Avisos para quien usa Foundry ("esta actividad ya aplica el efecto...") y
# créditos de imágenes que acá no se muestran.
_NOTA_FOUNDRY = re.compile(
    r"<section[^>]*secret[^>]*>(?:(?!</section>).)*?(?:Notas? de Foundry|Foundry Note)"
    r"(?:(?!</section>).)*</section>"
    r"|<p[^>]*>[\s*]*(?:<\w+[^>]*>[\s*]*)*Notas? de Fo?undry(?:(?!</p>).)*</p>"
    r"|<section[^>]*fvtt advice[^>]*>(?:(?!</section>).)*Foundry(?:(?!</section>).)*</section>"
    r"|<p[^>]*>[\s*]*(?:<\w+[^>]*>[\s*]*)*Puedes arrastrar tus? elecci(?:(?!</p>).)*</p>"
    r"|<p><em>(?:Además, (?:se recomienda ir eliminando|la guía de precios)|El precio se ha"
    r" calculado)(?:(?!</p>).)*</p>"
    r"|<ul>\s*<li>\s*<em>Token artwork by(?:(?!</ul>).)*</ul>",
    re.IGNORECASE | re.DOTALL,
)

_FIN_CELDA = re.compile(r"</t[dh]>", re.I)
_FIN_BLOQUE = re.compile(r"</(?:p|li|h[1-6]|tr|div|blockquote|section)>|<br\s*/?>", re.I)


def _etiqueta(texto: str) -> str:
    return etiqueta_es(EDICION.get(), texto)


def _tirada(m: re.Match[str]) -> str:
    if m.group(3):
        return _etiqueta(m.group(3))
    texto = marca(m.group(1), m.group(2))
    return _etiqueta(m.group(2)) if texto is None else texto


def _referencia(m: re.Match[str]) -> str:
    regla = m.group(1).split("=")[-1]
    return m.group(2) or termino_es(regla) or regla


def limpiar(texto: str | None, largo: int = 900) -> str:
    """Quita el marcado de Foundry (@Embed, @UUID[...]{texto}, &Reference,
    [[/r 1d6]]) y el HTML, y corta en ``largo`` caracteres."""
    t = html.unescape(texto or "")
    t = _NOTA_FOUNDRY.sub("", t)
    t = _EMBED.sub("", t)
    t = _ENLACE.sub(lambda m: _etiqueta(m.group(1)), t)
    t = _ENLACE_SOLO.sub(lambda m: m.group(1).rsplit(".", 1)[-1], t)
    t = _REFERENCIA.sub(_referencia, t)
    t = _ACTUAL.sub("", t)
    t = _TIRADA.sub(_tirada, t)
    t = _CON_ETIQUETA.sub(r"\1", t)
    t = _CONSULTA.sub("", t)
    t = _FORMULA.sub("(según el nivel)", t)
    t = _HUECO.sub("…", t)
    # Párrafos, listas y tablas: cada bloque en su renglón, celdas separadas.
    t = _FIN_CELDA.sub(" · ", t)
    t = _FIN_BLOQUE.sub("\n", t)
    t = _HTML.sub("", t)
    t = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", t)
    t = re.sub(r"[ \t]*· *(?=\n|$)", "", t)
    t = re.sub(r"[ \t]*\n[ \t]*", "\n", t)
    t = re.sub(r"\n+· ", ": ", t)
    t = re.sub(r"(\w) +([.,;])(?=\s|$)", r"\1\2", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    t = sin_repetir(t)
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


@cache
def _oficial(edicion: str) -> BundledAssetLoader:
    return BundledAssetLoader(edition="2014" if edicion == "2014" else "2024")


_LECTORES = {
    "spells": ("get_spell",),
    "items": ("get_item", "get_weapon", "get_armor"),
    "monsters": ("get_monster",),
    "classes": ("get_class",),
    "subclasses": ("get_subclass",),
    "species": ("get_species",),
    "features": ("get_feature",),
    "backgrounds": ("get_background",),
    "feats": ("get_feat",),
    "conditions": ("get_condition",),
}


def _original(edicion: str, grupo: str, slug: str) -> Any:
    oficial = _oficial(edicion)
    for lector in _LECTORES.get(grupo, ()):
        doc = getattr(oficial, lector)(slug)
        if doc is not None:
            return doc
    return None


def en_espanol(loader: AssetLoader, grupo: str, slug: str, texto: str | None) -> str:
    """La descripción del SRD en español, si hay traducción y nadie la cambió
    (con el modo edición o el contenido propio se respeta lo que se escribió)."""
    edicion = str(getattr(loader, "edition", "2024"))
    larga = explicacion_es(edicion, grupo, slug)
    if larga:
        doc = _original(edicion, grupo, slug)
        if doc is not None and (getattr(doc, "description", "") or "") == (texto or ""):
            if grupo != "classes":
                return larga
            # Las clases del SRD traen sus datos de juego: van detrás.
            return f"{larga}\n\n{corregir(descripcion_es(edicion, grupo, slug) or '')}".strip()
    es = descripcion_es(edicion, grupo, slug)
    if texto_es(texto) != (texto or ""):
        return texto_es(texto)
    if not es:
        return texto or ""
    doc = _original(edicion, grupo, slug)
    if doc is None or (getattr(doc, "description", "") or "") != (texto or ""):
        return texto or ""
    return corregir(es)


def accion_en_espanol(loader: AssetLoader, monstruo: str, accion: Any) -> str:
    """Lo mismo para una acción o rasgo de un monstruo del SRD."""
    texto = accion.description or ""
    propio = texto_es(texto)
    if propio != texto:
        return propio
    edicion = str(getattr(loader, "edition", "2024"))
    es = accion_es(edicion, monstruo, accion.name)
    original = _original(edicion, "monsters", monstruo)
    if not es or original is None or original.provenance.source == "homebrew":
        return texto  # lo cargado de los libros ya viene en español
    generica = "|" not in _clave_accion(edicion, monstruo, accion.name)
    if generica and (accion.name.lower() == "multiattack" or not _mismos_numeros(es, texto)):
        # 2014: la traducción es un rasgo genérico por nombre; solo sirve si
        # trae los mismos números que el de este monstruo (alcance, CD, daño).
        # Ataque múltiple cambia de monstruo a monstruo aunque no tenga cifras.
        return texto
    for clave in (
        "special_abilities",
        "actions",
        "legendary_actions",
        "reactions",
        "bonus_actions",
    ):
        for otra in getattr(original, clave, None) or ():
            if otra.name == accion.name and (otra.description or "") == texto:
                return corregir(es)
    return texto


def _clave_accion(edicion: str, monstruo: str, nombre_accion: str) -> str:
    clave = re.sub(r"[^a-z0-9]+", " ", nombre_accion.lower()).strip()
    grupo = descripciones_es().get(edicion, {}).get("monster_actions", {})
    return f"{monstruo}|{clave}" if f"{monstruo}|{clave}" in grupo else clave


def _mismos_numeros(es: str, en: str) -> bool:
    numeros = re.compile(r"\d+")
    return set(numeros.findall(limpiar(es, 99999))) <= set(numeros.findall(limpiar(en, 99999)))


@cache
def _nombres_oficiales(grupo: str, slug: str) -> frozenset[str]:
    """Cómo puede venir escrito el nombre original sin que nadie lo haya
    cambiado: el de los datos (en cualquiera de las dos reglas) o el slug."""
    docs = (_original(e, grupo, slug) for e in ("2014", "2024"))
    nombres = {str(d.name).lower() for d in docs if d is not None}
    return frozenset(nombres | {"", slug, slug.replace("-", " ")} if nombres else ())


def nombre(grupo: str, slug: str, original: str) -> str:
    """Nombre en español si lo hay (tabla propia, traducción del SRD o la de
    arriba). Si alguien le cambió el nombre a la entrada, se respeta."""
    oficiales = _nombres_oficiales(grupo, slug)
    if oficiales and original.lower() not in oficiales:
        return original
    corregido = nombre_propio(EDICION.get(), grupo, slug)
    if corregido:
        return corregido
    if EDICION.get() == "2024":
        propio = NOMBRES_EXTRA.get(grupo, {}).get(slug) or descripcion_es(
            "2024", f"{grupo}_names", slug
        )
        if propio:
            return propio
    return (
        nombres_es().get(grupo, {}).get(slug) or NOMBRES_EXTRA.get(grupo, {}).get(slug) or original
    )


_nombre = nombre

#: Efectos que arma el motor con nombre propio (no son una entrada).
_EFECTOS_ES = {
    "dispelling-evil-and-good": "Disipar el bien y el mal",
    "grappled": "Agarrado",
    "hexblades-curse": "Maldición del filo maléfico",
    "menacing-attack": "Ataque amenazador",
    "sentinel": "Centinela",
    "slayers-prey": "Presa del cazador de monstruos",
    "surprised": "Sorprendido",
    "turned": "Expulsado",
    "vow-of-enmity": "Voto de enemistad",
    "wild-shape": "Forma salvaje",
    "opportunity-attack": "Ataque de oportunidad",
}


def nombre_libre(texto: str) -> str:
    """El nombre en español de algo que solo viene nombrado (un efecto, una
    reacción, un recurso), sin decir de qué tipo es."""
    texto = texto.rsplit(":", 1)[-1]
    slug = re.sub(r"[^a-z0-9]+", "-", re.sub("['’]", "", texto.lower())).strip("-")
    if slug in _EFECTOS_ES:
        return _EFECTOS_ES[slug]
    for grupo in ("features", "spells", "conditions", "items", "feats"):
        doc = _original(EDICION.get(), grupo, slug)
        if doc is not None:
            es = nombre(grupo, slug, str(doc.name))
            return es[:1].upper() + es[1:]
    suelto = etiqueta_es(EDICION.get(), slug.replace("-", " "))
    return suelto[:1].upper() + suelto[1:] if suelto != slug.replace("-", " ") else texto


def _habilidad(codigo_o_slug: str) -> str:
    slug = SKILL_CODE_TO_SLUG.get(codigo_o_slug, codigo_o_slug)
    return nombres_es().get("skills", {}).get(slug) or slug.replace("_", " ").capitalize()


def _rasgo(loader: AssetLoader, slug: str, nivel: int | None = None) -> dict[str, Any] | None:
    f = loader.get_feature(slug)
    if f is None:
        return None
    fila: dict[str, Any] = {
        "nombre": _nombre("features", slug, f.name),
        "descripcion": limpiar(en_espanol(loader, "features", slug, f.description), 4000),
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
        maestria = entry.configuration.get("mode") == "mastery"
        for ch in entry.configuration.get("choices", ()):
            pool = ["mastery"] if maestria else list(ch.get("pool", ()))
            choices.append((int(ch.get("count", 1)), pool))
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
        if pool == ["mastery"]:
            textos.append(f"maestría con {n} armas a elección")
        elif any(p.startswith("weapon:") for p in pool):
            cosa = "arma o herramienta" if "tool:*" in pool else "armas marciales"
            textos.append(f"{n} {cosa} a elección")
        elif any(p.startswith("skills:") for p in pool):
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


def _tamano(loader: AssetLoader, sp: Any) -> str:
    opciones = tamanos_a_eleccion(sp) if getattr(loader, "edition", "2024") == "2014" else []
    if opciones:
        return f"{' o '.join(o['nombre'] for o in opciones)}, a elección"
    return _TAMANO.get(str(getattr(sp.size, "value", sp.size)), str(sp.size))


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
        "descripcion": limpiar(en_espanol(loader, "species", slug, sp.description), 4000),
        "tamano": _tamano(loader, sp),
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
    out = []
    for g in doc.granted_features:
        fila = _rasgo(loader, g.slug, g.level)
        if fila is None:
            continue
        if g.optional:  # Tasha: solo los tiene quien los elige.
            fila["nombre"] += " · opcional"
            fila["opcional"] = True
        out.append(fila)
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
        "descripcion": limpiar(en_espanol(loader, "classes", slug, cls.description), 9000),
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
        "descripcion": limpiar(en_espanol(loader, "subclasses", slug, sub.description), 4000),
        "clase": sub.class_identifier,
        "rasgos": _rasgos_por_nivel(loader, sub),
    }


def _de_habilidad(eleccion: dict[str, Any]) -> bool:
    return any(p.startswith("skills:") for p in eleccion.get("pool", ()))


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
            "descripcion": limpiar(
                en_espanol(
                    loader, "feats", bg.starting_feat_slug, feat.description if feat else ""
                ),
                4000,
            ),
        }
    return {
        "tipo": "trasfondo",
        "slug": slug,
        "nombre": _nombre("backgrounds", slug, bg.name),
        "descripcion": limpiar(en_espanol(loader, "backgrounds", slug, bg.description), 4000),
        "habilidades": [_habilidad(c) for c in bg.skill_proficiencies]
        + [nombres_a_eleccion(ch) for ch in bg.proficiency_choices if _de_habilidad(ch)],
        "herramientas": [nombre_herramienta(t) for t in bg.tool_proficiencies or ()]
        + [nombres_a_eleccion(ch) for ch in bg.proficiency_choices if not _de_habilidad(ch)],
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
