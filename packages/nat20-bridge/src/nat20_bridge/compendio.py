"""Fichas del compendio: conjuros, objetos, monstruos, dotes y estados.

Cada ficha trae ``datos`` (pares etiqueta/valor ya en español) y ``secciones``
(bloques con título y texto, como las acciones de un monstruo) para que la
página las muestre sin saber de qué tipo son. Los datos salen de los campos
del motor; la descripción es la del contenido cargado (en inglés para el SRD,
en palabras propias para lo agregado de los libros)."""

from __future__ import annotations

import re
from typing import Any

from dnd5e_srd_data.descripciones import nombre_accion_es
from dnd5e_srd_data.listas_conjuros import clases_del_conjuro
from dnd5e_srd_data.loader import AssetLoader
from dnd5e_srd_data.nombres import nombres_es

from nat20_bridge.fichas import accion_en_espanol, en_espanol, limpiar, nombre

_ESCUELA = {
    "abj": "Abjuración",
    "con": "Conjuración",
    "div": "Adivinación",
    "enc": "Encantamiento",
    "evo": "Evocación",
    "ill": "Ilusión",
    "nec": "Nigromancia",
    "trs": "Transmutación",
}
_TIEMPO = {
    "action": "acción",
    "bonus": "acción adicional",
    "reaction": "reacción",
    "minute": "minuto",
    "hour": "hora",
    "special": "especial",
}
_ALCANCE = {"self": "personal", "touch": "toque", "any": "ilimitado", "spec": "especial"}
_DURACION = {
    "inst": "instantánea",
    "round": "ronda",
    "minute": "minuto",
    "hour": "hora",
    "day": "día",
    "disp": "hasta que se disipe",
    "dstr": "hasta que se destruya",
    "perm": "permanente",
    "spec": "especial",
}
_PLURAL = {
    "minuto": "minutos",
    "hora": "horas",
    "día": "días",
    "ronda": "rondas",
    "milla": "millas",
}
_TIPO_CRIATURA = {
    "aberration": "aberración",
    "beast": "bestia",
    "celestial": "celestial",
    "construct": "constructo",
    "dragon": "dragón",
    "elemental": "elemental",
    "fey": "feérico",
    "fiend": "infernal",
    "giant": "gigante",
    "humanoid": "humanoide",
    "monstrosity": "monstruosidad",
    "ooze": "cieno",
    "plant": "planta",
    "undead": "muerto viviente",
}
_TAMANO = {
    "tiny": "Diminuto",
    "small": "Pequeño",
    "medium": "Mediano",
    "large": "Grande",
    "huge": "Enorme",
    "gargantuan": "Gargantuesco",
}
_RAREZA = {
    "common": "común",
    "uncommon": "poco común",
    "rare": "raro",
    "very_rare": "muy raro",
    "legendary": "legendario",
    "artifact": "artefacto",
}
_TIPO_OBJETO = {
    "item": "equipo",
    "weapon": "arma",
    "armor": "armadura",
    "magic_item": "objeto mágico",
}
_CATEGORIA_ARMA = {
    "simple_melee": "sencilla cuerpo a cuerpo",
    "simple_ranged": "sencilla a distancia",
    "martial_melee": "marcial cuerpo a cuerpo",
    "martial_ranged": "marcial a distancia",
}
_PROPIEDAD = {
    "amm": "munición",
    "ammunition": "munición",
    "fin": "sutil",
    "finesse": "sutil",
    "hvy": "pesada",
    "heavy": "pesada",
    "lgt": "ligera",
    "light": "ligera",
    "lod": "recarga",
    "loading": "recarga",
    "rch": "alcance",
    "reach": "alcance",
    "thr": "arrojadiza",
    "thrown": "arrojadiza",
    "two": "a dos manos",
    "two_handed": "a dos manos",
    "ver": "versátil",
    "versatile": "versátil",
    "spc": "especial",
    "special": "especial",
    "mgc": "mágica",
    "sil": "plateada",
    "ada": "adamantina",
}
_CATEGORIA_DOTE = {
    "origin": "de origen",
    "general": "general",
    "fighting_style": "estilo de combate",
    "epic_boon": "don épico",
}
_TIPO_ACCION = {
    "action": "Acciones",
    "bonus_action": "Acciones adicionales",
    "reaction": "Reacciones",
    "legendary": "Acciones legendarias",
    "lair": "Acciones de guarida",
    "regional": "Efectos regionales",
    "special": "Rasgos",
}
_CAR = {
    "str": "Fue",
    "dex": "Des",
    "con": "Con",
    "int": "Int",
    "wis": "Sab",
    "cha": "Car",
}
_CLASES = {
    "artificer": "Artífice",
    "barbarian": "Bárbaro",
    "bard": "Bardo",
    "cleric": "Clérigo",
    "druid": "Druida",
    "fighter": "Guerrero",
    "monk": "Monje",
    "paladin": "Paladín",
    "ranger": "Explorador",
    "rogue": "Pícaro",
    "sorcerer": "Hechicero",
    "warlock": "Brujo",
    "wizard": "Mago",
}


_CORTADO = re.compile(r"@\w+\[[^\]]*$")
_REQUISITO = {"fighting-style": "rasgo Estilo de combate"}
_ALINEAMIENTO = {
    "lawful good": "legal bueno",
    "neutral good": "neutral bueno",
    "chaotic good": "caótico bueno",
    "lawful neutral": "legal neutral",
    "neutral": "neutral",
    "true neutral": "neutral",
    "chaotic neutral": "caótico neutral",
    "lawful evil": "legal malvado",
    "neutral evil": "neutral malvado",
    "chaotic evil": "caótico malvado",
    "unaligned": "sin alineamiento",
    "any alignment": "cualquier alineamiento",
    "any non-good alignment": "cualquier alineamiento no bueno",
    "any non-lawful alignment": "cualquier alineamiento no legal",
    "any chaotic alignment": "cualquier alineamiento caótico",
    "any evil alignment": "cualquier alineamiento malvado",
}


def _valor(x: Any) -> str:
    return str(getattr(x, "value", x))


def _dano(tipo: str) -> str:
    return nombres_es().get("damage_types", {}).get(tipo, tipo)


def _cantidad(n: int | None, unidad: str) -> str:
    if not n:
        return unidad
    return f"{n} {_PLURAL.get(unidad, unidad) if n != 1 else unidad}"


def _origen(prov: Any, slug: str = "") -> str:
    if slug.startswith("hb-"):
        return "tu contenido propio"
    url = str(getattr(prov, "source_url", "") or "")
    if url.startswith("libro:"):
        return url.removeprefix("libro:").strip()
    if getattr(prov, "license_tag", "") == "uso-personal":
        return "agregado a mano"
    versiones = sorted(getattr(prov, "srd_version", ()) or ())
    return "SRD " + " y ".join(versiones) if versiones else "SRD"


def _mod(valor: int) -> int:
    return (valor - 10) // 2


def _signo(n: int) -> str:
    return f"+{n}" if n >= 0 else str(n)


# ── conjuros ────────────────────────────────────────────────────────────────


def _tiempo(ct: Any) -> str:
    tiempo = _TIEMPO.get(_valor(ct.unit), _valor(ct.unit))
    if _valor(ct.unit) in ("minute", "hour"):
        tiempo = _cantidad(ct.value, tiempo)
    elif ct.value and ct.value > 1:
        tiempo = f"{ct.value} {tiempo}"
    return f"{tiempo} ({ct.condition})" if ct.condition else tiempo


def _alcance(r: Any) -> str:
    unidad = _valor(r.units)
    if unidad == "ft":
        alcance = f"{r.value} pies"
    elif unidad == "mi":
        alcance = _cantidad(r.value, "milla")
    else:
        alcance = _ALCANCE.get(unidad, unidad)
    return f"{alcance} ({r.special})" if r.special else alcance


def _duracion(d: Any) -> str:
    dur = _DURACION.get(_valor(d.units), _valor(d.units))
    if _valor(d.units) in ("round", "minute", "hour", "day"):
        dur = _cantidad(d.value, dur)
    return dur


def ficha_conjuro(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    sp = loader.get_spell(slug)
    if sp is None:
        return None
    nivel = "Truco" if sp.level == 0 else f"Nivel {sp.level}"
    escuela = _ESCUELA.get(_valor(sp.school), _valor(sp.school))
    dur = _duracion(sp.duration)
    if sp.concentration:
        dur = f"concentración, hasta {dur}"
    tiene = {_valor(c) for c in sp.components}
    componentes = [c for c in ("V", "S", "M") if c in tiene]
    comp = ", ".join(componentes)
    if sp.materials.value:
        comp += f" ({sp.materials.value})"
    clases = [_CLASES.get(c, c) for c in clases_del_conjuro(edicion, slug)]
    extras = [t for t, si in (("ritual", sp.ritual), ("concentración", sp.concentration)) if si]
    return {
        "tipo": "conjuro",
        "slug": slug,
        "nombre": nombre("spells", slug, sp.name),
        "subtitulo": f"{nivel} · {escuela}" + (f" ({', '.join(extras)})" if extras else ""),
        "datos": [
            ["Tiempo de lanzamiento", _tiempo(sp.casting_time)],
            ["Alcance", _alcance(sp.range)],
            ["Componentes", comp],
            ["Duración", dur],
            ["Clases", ", ".join(sorted(clases)) or "ninguna lista de clase"],
            ["Origen", _origen(sp.provenance, slug)],
        ],
        "descripcion": limpiar(en_espanol(loader, "spells", slug, sp.description), 4000),
    }


# ── objetos ─────────────────────────────────────────────────────────────────


def _datos_arma(it: Any) -> list[list[str]]:
    partes = [f"{p.dice} {_dano(p.damage_type)}" for p in it.damage_parts]
    datos = [
        ["Categoría", _CATEGORIA_ARMA.get(it.weapon_category, it.weapon_category)],
        ["Daño", " + ".join(partes)],
    ]
    if it.versatile_damage:
        datos.append(["A dos manos", it.versatile_damage.dice])
    rg = it.range
    if rg.kind == "ranged" or rg.long:
        datos.append(["Alcance", f"{rg.value or '-'}/{rg.long or '-'} pies"])
    props = sorted(_PROPIEDAD.get(_valor(p), _valor(p)) for p in it.properties)
    if props:
        datos.append(["Propiedades", ", ".join(props)])
    if it.magical_bonus:
        datos.append(["Bono mágico", f"+{it.magical_bonus}"])
    return datos


def _datos_armadura(it: Any) -> list[list[str]]:
    datos = []
    cat = getattr(it, "armor_category", None)
    nombres = {"light": "ligera", "medium": "intermedia", "heavy": "pesada", "shield": "escudo"}
    if cat:
        datos.append(["Categoría", nombres.get(_valor(cat), _valor(cat))])
    ca = getattr(it, "base_ac", None)
    if ca:
        tope = getattr(it, "dex_bonus_max", None)
        texto = str(ca)
        if _valor(cat) == "shield":
            texto = f"+{ca}"
        elif tope is None:
            texto += " + Des"
        elif tope:
            texto += f" + Des (máx. {tope})"
        datos.append(["CA", texto])
    fuerza = getattr(it, "strength_min", None)
    if fuerza:
        datos.append(["Fuerza mínima", str(fuerza)])
    if getattr(it, "stealth_disadvantage", False):
        datos.append(["Sigilo", "desventaja"])
    bono = getattr(it, "magical_bonus", 0)
    if bono:
        datos.append(["Bono mágico", f"+{bono}"])
    return datos


def ficha_objeto(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    it = loader.get_item(slug)
    if it is None:
        return None
    datos: list[list[str]] = []
    if it.item_kind == "weapon":
        datos += _datos_arma(it)
    elif it.item_kind == "armor":
        datos += _datos_armadura(it)
    rareza = _RAREZA.get(_valor(it.rarity), "")
    if rareza and (it.item_kind == "magic_item" or getattr(it, "magical", False)):
        datos.append(["Rareza", rareza])
    if it.requires_attunement:
        datos.append(
            [
                "Sintonía",
                re.sub(r"@\w+\[[^\]]*$", "", limpiar(it.attunement_constraint)).strip() or "sí",
            ]
        )
    if it.uses and it.uses.max:
        datos.append(["Cargas", str(it.uses.max)])
    if it.cost_gp:
        datos.append(["Precio", f"{it.cost_gp:g} po"])
    if it.weight:
        datos.append(["Peso", f"{it.weight:g} lb"])
    datos.append(["Origen", _origen(it.provenance, slug)])
    return {
        "tipo": "objeto",
        "slug": slug,
        "nombre": nombre("items", slug, it.name),
        "subtitulo": _TIPO_OBJETO.get(it.item_kind, it.item_kind).capitalize(),
        "datos": datos,
        "descripcion": limpiar(en_espanol(loader, "items", slug, it.description), 4000),
    }


# ── monstruos ───────────────────────────────────────────────────────────────


def vd(cr: float) -> str:
    return {0.125: "1/8", 0.25: "1/4", 0.5: "1/2"}.get(cr, f"{cr:g}")


def _ataque(m: Any, act: Any) -> tuple[str, str]:
    """Texto de [[/attack]] y [[/damage]] para un ataque del bloque."""
    atq = getattr(act, "attack", None)
    car = _valor(getattr(atq, "ability", "") or "str") or "str"
    mod = _mod(getattr(m.ability_scores, car, 10))
    bono = getattr(atq, "bonus", "") or ""
    extra = int(bono) if str(bono).lstrip("+-").isdigit() else 0
    golpe = mod + m.proficiency_bonus + extra
    tipo = _valor(getattr(getattr(atq, "type", None), "value", "") or "melee")
    alcance = getattr(getattr(act, "range", None), "value", None)
    clase = "cuerpo a cuerpo" if tipo == "melee" else "a distancia"
    texto = f"Ataque {clase}: {_signo(golpe)} al golpe"
    if alcance:
        texto += f", {'alcance' if tipo == 'melee' else 'distancia'} {alcance} pies"
    return texto, _danio(getattr(act, "damage", None), mod)


def _danio(dmg: Any, mod: int = 0) -> str:
    partes = []
    for i, p in enumerate(getattr(dmg, "parts", None) or ()):
        numero = getattr(p, "number", None)
        caras = getattr(p, "denomination", None)
        tipos = getattr(p, "types", None) or ()
        if not (numero and caras):
            continue
        dado = f"{numero}d{caras}"
        if i == 0 and mod:
            dado += _signo(mod)
        partes.append(f"{dado} {'/'.join(_dano(_valor(t)) for t in tipos)}".strip())
    return "Daño: " + " + ".join(partes) if partes else ""


def _salvacion(act: Any) -> str:
    sv = getattr(act, "save", None)
    if sv is None:
        return "salvación"
    habilidades = [_CAR.get(_valor(a), _valor(a)) for a in (getattr(sv, "ability", None) or ())]
    cd = getattr(getattr(sv, "dc", None), "formula", "") or ""
    texto = "/".join(habilidades) or "salvación"
    return f"CD {cd} {texto}" if cd else texto


_MARCA = re.compile(r"\[\[/(attack|damage|save|item)\s*([^\]]*)\]\](?:\{([^}]*)\})?")
_CONSULTA = re.compile(r"\[\[lookup\s+@([\w.]+)[^\]]*\]\]")
_NOMBRE = re.compile(r"\[\[lookup\s+@name[^\]]*\]\]")
# [[/damage 1d4 slashing average]]: un daño escrito en el texto, no el de la acción.
_DANIO_FIJO = re.compile(r"(\d+d\d+(?:\s*[+-]\s*\d+)?)\s+([a-z]+)\b")


def _consulta(m: Any, clave: str) -> str:
    if "legact" in clave and m.legendary_action_uses:
        return f"Puede hacer {m.legendary_action_uses} acciones legendarias por ronda."
    if "legres" in clave and m.legendary_resistance_uses:
        return f"{m.legendary_resistance_uses}/día"
    return ""


def _texto_accion(m: Any, accion: Any, loader: AssetLoader | None = None) -> str:
    act = next(iter(accion.activities), None)

    def reemplazar(x: re.Match[str]) -> str:
        cual, resto, etiqueta = x.group(1), x.group(2).strip(), x.group(3)
        if etiqueta:
            return etiqueta
        if cual == "item":
            return resto
        if act is None:
            return ""
        if cual == "attack":
            return _ataque(m, act)[0]
        if cual == "damage":
            fija = _DANIO_FIJO.match(resto)
            if fija:
                tipo = fija.group(2).lower()
                return f"{fija.group(1)} {nombre('damage_types', tipo, tipo)}"
            if getattr(act, "attack", None) is not None:
                return _ataque(m, act)[1]
            return _danio(getattr(act, "damage", None)).removeprefix("Daño: ")
        return _salvacion(act)

    original = accion_en_espanol(loader, m.slug, accion) if loader else accion.description
    texto = _MARCA.sub(reemplazar, original or "")
    quien = nombre("monsters", m.slug, m.name).lower()
    texto = _NOMBRE.sub(quien, texto)
    texto = _CONSULTA.sub(lambda x: _consulta(m, x.group(1)), texto)
    texto = texto.replace("{monster}", quien).replace("{creature}", quien).replace("{type}", quien)
    if "{size}" in texto:
        # "de tamaño {size} o más pequeña": un tamaño menos que el monstruo.
        orden = list(_TAMANO)
        i = orden.index(_valor(m.creature_size)) if _valor(m.creature_size) in orden else 1
        texto = texto.replace("{size}", _TAMANO[orden[max(0, i - 1)]].lower())
    # La traducción de 2014 repite el nombre en negrita al principio.
    texto = re.sub(r"^((?:\s*<[^>]+>)*)\s*\*\*[^*]+\*\*\s*", r"\1", texto)
    texto = texto.replace("**", "")
    return _prefijo(accion) + limpiar(texto, 1500).replace(". .", ".")


def _prefijo(accion: Any) -> str:
    partes = []
    if accion.recharge:
        partes.append(f"(Recarga {accion.recharge}) ")
    if accion.uses_per_day:
        partes.append(f"({accion.uses_per_day}/día) ")
    if accion.legendary_cost and accion.legendary_cost > 1:
        partes.append(f"(Cuesta {accion.legendary_cost} acciones) ")
    return "".join(partes)


def _velocidades(mov: Any) -> str:
    nombres = {"walk": "", "fly": "volar", "swim": "nadar", "climb": "trepar", "burrow": "excavar"}
    partes = []
    for clave, etiqueta in nombres.items():
        v = getattr(mov, clave, None)
        if v:
            partes.append(f"{etiqueta} {v} pies".strip())
    if getattr(mov, "hover", False):
        partes.append("flota")
    return ", ".join(partes) or "0 pies"


def _sentidos(s: Any) -> str:
    nombres = {
        "darkvision": "visión en la oscuridad",
        "blindsight": "vista ciega",
        "tremorsense": "sentir vibraciones",
        "truesight": "visión verdadera",
    }
    partes = [f"{t} {getattr(s, k)} pies" for k, t in nombres.items() if getattr(s, k, None)]
    if s.passive_perception:
        partes.append(f"Percepción pasiva {s.passive_perception}")
    return ", ".join(partes)


def ficha_monstruo(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    m = loader.get_monster(slug)
    if m is None:
        return None
    car = m.ability_scores
    tabla = " · ".join(
        f"{_CAR[k]} {getattr(car, k)} ({_signo(_mod(getattr(car, k)))})" for k in _CAR
    )
    salv = [
        f"{_CAR[k]} {_signo(int(v))}"
        for k, v in m.saving_throws.model_dump().items()
        if v is not None and k in _CAR
    ]
    hab = [
        f"{nombres_es().get('skills', {}).get(k, k)} {_signo(int(v))}"
        for k, v in m.skills.model_dump().items()
        if v is not None
    ]
    datos = [
        ["CA", str(m.ac or "-")],
        ["PG", f"{m.hp} ({m.hp_dice})" if m.hp_dice else str(m.hp)],
        ["Velocidad", _velocidades(m.movement)],
        ["Características", tabla],
        ["Salvaciones", ", ".join(salv)],
        ["Habilidades", ", ".join(hab)],
        ["Resistencias", ", ".join(_dano(x) for x in m.damage_resistances)],
        ["Inmunidades", ", ".join(_dano(x) for x in m.damage_immunities)],
        ["Vulnerabilidades", ", ".join(_dano(x) for x in m.damage_vulnerabilities)],
        [
            "Inmune a estados",
            ", ".join(nombres_es().get("conditions", {}).get(x, x) for x in m.condition_immunities),
        ],
        ["Sentidos", _sentidos(m.senses)],
        ["Idiomas", ", ".join(m.languages)],
        ["Desafío", f"{vd(m.cr)} (bono de competencia +{m.proficiency_bonus})"],
        ["Origen", _origen(m.provenance, slug)],
    ]
    if m.legendary_resistance_uses:
        datos.insert(-1, ["Resistencia legendaria", f"{m.legendary_resistance_uses}/día"])
    secciones = []
    grupos = (
        ("special", m.special_abilities),
        ("action", m.actions),
        ("legendary", m.legendary_actions),
        ("lair", m.lair_actions),
    )
    for clave, lista in grupos:
        for tipo in dict.fromkeys(_valor(a.kind) for a in lista):
            if clave in ("action", "special") and tipo not in ("action", "special"):
                titulo = _TIPO_ACCION.get(tipo, tipo)
            else:
                titulo = _TIPO_ACCION.get(clave, clave)
            filas = [
                {
                    "nombre": nombre_accion_es(
                        str(getattr(loader, "edition", "2024")), slug, a.name
                    )
                    or a.name,
                    "descripcion": _texto_accion(m, a, loader),
                }
                for a in lista
                if _valor(a.kind) == tipo
            ]
            secciones.append({"titulo": titulo, "filas": filas})
    tipo = _TIPO_CRIATURA.get(_valor(m.creature_type), _valor(m.creature_type))
    sub = f"{tipo.capitalize()} {_TAMANO.get(_valor(m.creature_size), '').lower()}"
    if m.alignment:
        sub += f", {_ALINEAMIENTO.get(m.alignment.lower(), m.alignment)}"
    return {
        "tipo": "monstruo",
        "slug": slug,
        "nombre": nombre("monsters", slug, m.name),
        "subtitulo": sub,
        "datos": [d for d in datos if d[1]],
        "secciones": _juntar(secciones),
        "descripcion": limpiar(en_espanol(loader, "monsters", slug, m.description), 2000),
    }


def _juntar(secciones: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Une secciones con el mismo título (rasgos y acciones vienen mezclados)."""
    por_titulo: dict[str, list[Any]] = {}
    for s in secciones:
        por_titulo.setdefault(s["titulo"], []).extend(s["filas"])
    orden = list(_TIPO_ACCION.values())
    return [
        {"titulo": t, "filas": f}
        for t, f in sorted(por_titulo.items(), key=lambda x: orden.index(x[0]))
        if f
    ]


# ── dotes y estados ─────────────────────────────────────────────────────────


def ficha_dote(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    f = loader.get_feat(slug)
    if f is None:
        return None
    requisitos = []
    for p in f.prerequisites:
        if p.level:
            requisitos.append(f"nivel {p.level}")
        requisitos += [_REQUISITO.get(x) or nombre("feats", x, x) for x in p.feats]
        if p.requirement:
            requisitos.append(p.requirement)
    categoria = _CATEGORIA_DOTE.get(_valor(f.category), _valor(f.category))
    datos = [
        ["Tipo", categoria],
        ["Requisito", ", ".join(requisitos) or "ninguno"],
        ["Origen", _origen(f.provenance, slug)],
    ]
    if f.repeatable:
        datos.insert(2, ["Repetible", "sí"])
    return {
        "tipo": "dote",
        "slug": slug,
        "nombre": nombre("feats", slug, f.name),
        "subtitulo": f"Dote {categoria}",
        "datos": datos,
        "descripcion": limpiar(en_espanol(loader, "feats", slug, f.description), 4000),
    }


def ficha_estado(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    c = loader.get_condition(slug)
    if c is None:
        return None
    return {
        "tipo": "estado",
        "slug": slug,
        "nombre": nombre("conditions", slug, c.name),
        "subtitulo": "Estado",
        "datos": [["Origen", _origen(c.provenance, slug)]],
        "descripcion": limpiar(en_espanol(loader, "conditions", slug, c.description), 4000),
    }


FICHAS_COMPENDIO = {
    "conjuro": ficha_conjuro,
    "objeto": ficha_objeto,
    "monstruo": ficha_monstruo,
    "dote": ficha_dote,
    "estado": ficha_estado,
}


def listas(loader: AssetLoader) -> dict[str, list[dict[str, Any]]]:
    """Lo que el catálogo de la interfaz no trae: monstruos y estados."""
    monstruos = []
    for slug in loader.list_slugs("monsters"):
        m = loader.get_monster(slug)
        if m is None:
            continue
        monstruos.append(
            {
                "slug": slug,
                "nombre": nombre("monsters", slug, m.name),
                "vd": vd(m.cr),
                "cr": m.cr,
                "tipo": _TIPO_CRIATURA.get(_valor(m.creature_type), _valor(m.creature_type)),
                "pg": m.hp,
                "ca": m.ac,
            }
        )
    estados = []
    for slug in loader.list_slugs("conditions"):
        c = loader.get_condition(slug)
        if c is not None:
            estados.append({"slug": slug, "nombre": nombre("conditions", slug, c.name)})
    return {"monstruos": monstruos, "estados": estados}
