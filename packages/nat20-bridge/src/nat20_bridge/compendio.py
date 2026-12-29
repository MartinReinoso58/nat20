"""Fichas del compendio: conjuros, objetos, monstruos, dotes y estados.

Cada ficha trae ``datos`` (pares etiqueta/valor ya en español) y ``secciones``
(bloques con título y texto, como las acciones de un monstruo) para que la
página las muestre sin saber de qué tipo son. Los datos salen de los campos
del motor; la descripción es la del contenido cargado (en inglés para el SRD,
en palabras propias para lo agregado de los libros)."""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any

from dnd5e_engine.rules.skills import SKILL_CODE_TO_SLUG
from dnd5e_srd_data.descripciones import nombre_accion_es
from dnd5e_srd_data.listas_conjuros import clases_del_conjuro, subclases_del_conjuro
from dnd5e_srd_data.loader import AssetLoader
from dnd5e_srd_data.nombres import nombres_es
from dnd5e_srd_data.traducciones import accion_propia, corregir, etiqueta_es, texto_es

from nat20_bridge.fichas import EDICION, accion_en_espanol, en_espanol, limpiar, nombre
from nat20_bridge.marcas import car_de_habilidad, marca, prueba, salvacion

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
    **{
        f"any{en}{fin}": f"cualquier alineamiento{es}"
        for en, es in {
            "": "",
            " non-good": " no bueno",
            " non-lawful": " no legal",
            " chaotic": " caótico",
            " evil": " malvado",
        }.items()
        for fin in ("", " alignment")
    },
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
    return f"{tiempo} ({texto_es(ct.condition)})" if ct.condition else tiempo


def _alcance(r: Any) -> str:
    unidad = _valor(r.units)
    if unidad == "ft":
        alcance = f"{r.value} pies" if r.value else "según el nivel"
    elif unidad == "mi":
        alcance = _cantidad(r.value, "milla")
    else:
        alcance = _ALCANCE.get(unidad, unidad)
    return f"{alcance} ({texto_es(r.special)})" if r.special else alcance


def _duracion(d: Any) -> str:
    dur = _DURACION.get(_valor(d.units), _valor(d.units))
    if _valor(d.units) in ("round", "minute", "hour", "day"):
        dur = _cantidad(d.value, dur)
    return dur


def _nombre_clase(loader: AssetLoader, slug: str) -> str:
    if slug in _CLASES:
        return _CLASES[slug]
    cls = loader.get_class(slug) or loader.get_subclass(slug)
    return cls.name if cls is not None else slug


def _subclases_del_conjuro(loader: AssetLoader, edicion: str, slug: str) -> list[list[str]]:
    """Qué subclases lo dan sin contarlo y cuáles lo suman a su lista."""
    filas = []
    dan, amplian = subclases_del_conjuro(edicion, slug)
    for titulo, slugs in (("Lo dan", dan), ("Lo suman a su lista", amplian)):
        subs = [(s, loader.get_subclass(s)) for s in slugs]
        nombres = sorted(nombre("subclasses", s, sub.name) for s, sub in subs if sub is not None)
        if nombres:
            filas.append([titulo, ", ".join(nombres)])
    return filas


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
        comp += f" ({texto_es(sp.materials.value)})"
    clases = [_nombre_clase(loader, c) for c in clases_del_conjuro(edicion, slug)]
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
            *_subclases_del_conjuro(loader, edicion, slug),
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
                re.sub(r"@\w+\[[^\]]*$", "", limpiar(texto_es(it.attunement_constraint))).strip()
                or "sí",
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


def _con_mods(formula: str, mod: int, mods: dict[str, int]) -> str:
    """La fórmula con ``@mod`` y ``@abilities.<car>.mod`` ya en números y las
    constantes sumadas: ``"2d4 + @mod -3"`` con +5 es ``"2d4+2"``."""
    texto = re.sub(r"@abilities\.(\w+)\.mod", lambda m: str(mods.get(m[1], 0)), formula)
    texto = texto.replace("@mod", str(mod)).replace(" ", "").replace("+-", "-").replace("--", "+")
    dados, fijo = "", 0
    for signo, termino in re.findall(r"([+-]?)(\d+d\d+|\d+)", texto):
        if "d" in termino:
            dados += (signo or "+" if dados else "") + termino
        else:
            fijo += -int(termino) if signo == "-" else int(termino)
    return f"{dados}{_signo(fijo) if fijo else ''}" if dados else str(fijo)


def numeros_de_ataque_2014(act: Any, mods: dict[str, int], pb: int) -> tuple[int, list[str]]:
    """Bonificador al golpe y dados de cada parte del daño de un ataque del
    perfil, con la misma cuenta que el motor: Destreza en los ataques a
    distancia sin característica propia y Fuerza en los demás; un ataque fijo
    no suma nada más; y el modificador va al primer dado de daño si ninguna
    parte ya lo trae."""
    car = _valor(act.attack.ability) or (
        "dex" if _valor(act.attack.type.value) == "ranged" else "str"
    )
    mod = mods.get(car, 0)
    fijo = int(_con_mods(act.attack.bonus or "0", mod, mods))
    partes = [
        p.custom.formula
        if p.custom.enabled
        else f"{p.number}d{p.denomination}" + (f"+{p.bonus}" if p.bonus else "")
        for p in act.damage.parts
        if p.custom.enabled or (p.number and p.denomination)
    ]
    primera = act.damage.parts[0] if act.damage.parts else None
    if (
        primera is not None
        and not primera.custom.enabled
        and act.damage.include_base
        and primera.number
        and not any("@mod" in p for p in partes)
    ):
        partes[0] += "+@mod"
    return fijo + (0 if act.attack.flat else mod + pb), [_con_mods(p, mod, mods) for p in partes]


def _ataque(m: Any, act: Any) -> tuple[str, str]:
    """Texto de [[/attack]] y [[/damage]] para un ataque del bloque."""
    atq = getattr(act, "attack", None)
    car = _valor(getattr(atq, "ability", "") or "str") or "str"
    mod = _mod(getattr(m.ability_scores, car, 10))
    bono = getattr(atq, "bonus", "") or ""
    extra = int(bono) if str(bono).lstrip("+-").isdigit() else 0
    golpe = mod + m.proficiency_bonus + extra
    danio = _danio(getattr(act, "damage", None), mod)
    if EDICION.get() == "2014" and getattr(act, "kind", "") == "attack":
        mods = {c: _mod(getattr(m.ability_scores, c)) for c in _CAR}
        golpe, dados = numeros_de_ataque_2014(act, mods, m.proficiency_bonus)
        tipos = [p.types for p in act.damage.parts if p.custom.enabled or p.number]
        danio = " + ".join(
            f"{dado} {'/'.join(_dano(_valor(t)) for t in ts)}".strip()
            for dado, ts in zip(dados, tipos, strict=True)
        )
        danio = f"Daño: {danio}" if danio else ""
    tipo = _valor(getattr(getattr(atq, "type", None), "value", "") or "melee")
    alcance = getattr(getattr(act, "range", None), "value", None)
    clase = "cuerpo a cuerpo" if tipo == "melee" else "a distancia"
    texto = f"Ataque {clase}: {_signo(golpe)} al golpe"
    if alcance:
        texto += f", {'alcance' if tipo == 'melee' else 'distancia'} {alcance} pies"
    return texto, danio


def _danio(dmg: Any, mod: int = 0) -> str:
    partes = []
    for i, p in enumerate(getattr(dmg, "parts", None) or ()):
        numero = getattr(p, "number", None)
        caras = getattr(p, "denomination", None)
        tipos = getattr(p, "types", None) or ()
        propia = getattr(p, "custom", None)
        if propia is not None and propia.enabled and str(propia.formula).isdigit():
            partes.append(f"{propia.formula} {'/'.join(_dano(_valor(t)) for t in tipos)}".strip())
            continue
        if not (numero and caras):
            continue
        dado = f"{numero}d{caras}"
        if i == 0 and mod:
            dado += _signo(mod)
        partes.append(f"{dado} {'/'.join(_dano(_valor(t)) for t in tipos)}".strip())
    return "Daño: " + " + ".join(partes) if partes else ""


def _cd(m: Any, dc: Any) -> str:
    """La CD de una actividad: un número escrito o la que sale del monstruo."""
    formula = str(getattr(dc, "formula", "") or "")
    if formula.isdigit():
        return formula
    calculo = _valor(getattr(dc, "calculation", "") or "")
    pasiva = re.match(r"@skills\.(\w+)\.passive", formula)
    if pasiva:
        return str(10 + _bono_habilidad(m, pasiva.group(1)))
    car = re.match(r"@abilities\.(\w+)\.dc", formula)
    if car or calculo in _CAR:
        valor = getattr(m.ability_scores, car.group(1) if car else calculo, 10)
        return str(8 + m.proficiency_bonus + _mod(valor))
    if "@prof" in formula:
        # Sin característica a la vista, las CD del bloque salen de Constitución.
        mod = _mod(m.ability_scores.con) if "@mod" in formula else 0
        return str(8 + m.proficiency_bonus + mod)
    return ""


def _bono_habilidad(m: Any, codigo: str) -> int:
    slug = SKILL_CODE_TO_SLUG.get(codigo, codigo)
    bono = m.skills.model_dump().get(slug)
    if bono is not None:
        return int(bono)
    return _mod(getattr(m.ability_scores, car_de_habilidad(slug), 10))


def _salvacion(m: Any, act: Any, larga: bool = False) -> str:
    sv = getattr(act, "save", None)
    if sv is None:
        return "salvación"
    cars = [_valor(a) for a in (sv.ability or ())]
    cd = _cd(m, getattr(sv, "dc", None))
    if larga:
        return salvacion(cars, cd)
    texto = "/".join(_CAR.get(c, c) for c in cars) or "salvación"
    return f"CD {cd} {texto}" if cd else texto


def _prueba(m: Any, act: Any, resto: str) -> str:
    """[[/check]]: lo que diga la marca y, si falta, lo de la actividad."""
    ck = getattr(act, "check", None)
    dado = dict(re.findall(r"(\w+)=(\S+)", resto))
    habilidades = [dado["skill"]] if "skill" in dado else list(getattr(ck, "associated", ()) or ())
    car = dado.get("ability") or _valor(getattr(ck, "ability", "") or "")
    cd = dado.get("dc", "")
    if not cd.isdigit():
        cd = _cd(m, SimpleNamespace(formula=cd) if cd else getattr(ck, "dc", None))
    return prueba(car, habilidades, cd)


def _curacion(m: Any, act: Any, resto: str) -> str:
    cura = getattr(act, "healing", None)
    numero, caras = getattr(cura, "number", None), getattr(cura, "denomination", None)
    bono = str(getattr(cura, "bonus", "") or "")
    car = re.match(r"@abilities\.(\w+)\.mod", bono)
    if car:
        bono = str(_mod(getattr(m.ability_scores, car.group(1), 10)))
    texto = f"{numero}d{caras}" if numero and caras else ""
    if bono.lstrip("+-").isdigit() and int(bono):
        texto += _signo(int(bono)) if texto else bono
    return f"{texto} puntos de golpe" + (" temporales" if "temp" in resto.split() else "")


_MARCA = re.compile(
    r"\[\[/(attack|damage|save|item|check|healing|heal)\b\s*([^\]]*)\]\](?:\{([^}]*)\})?"
)
_CONSULTA = re.compile(r"\[\[lookup\s+@([\w.]+)([^\]]*)\]\]")
_NOMBRE = re.compile(r"\[\[lookup\s+@name[^\]]*\]\]")
# [[/damage 1d4 slashing average]]: un daño escrito en el texto, no el de la acción.
_DANIO_FIJO = re.compile(
    r"(\d+d\d+(?:\s*[+-]\s*\d+)?)\s+(?:type=)?(?!average\b|extended\b)([a-z]+)\b"
)


_PLANTILLA = {
    "cone": "cono",
    "cube": "cubo",
    "cylinder": "cilindro",
    "line": "línea",
    "sphere": "esfera",
}
_OBJETIVO = {"creature": "criatura", "enemy": "enemigo", "ally": "aliado", "object": "objeto"}
_UNIDAD = {"ft": "pies", "minute": "minuto", "hour": "hora", "round": "asalto", "day": "día"}


def _campo(objeto: Any, ruta: str) -> Any:
    for parte in ruta.split("."):
        objeto = getattr(objeto, re.sub(r"([A-Z])", r"_\1", parte).lower(), None)
    return objeto


def _cd_conjuros(m: Any) -> str:
    """La CD de sus conjuros, con la característica que nombra el bloque."""
    for a in (*m.actions, *m.special_abilities, *m.legendary_actions):
        visto = re.search(r"(?:using|uses) (\w+) as (?:the|its) spellcasting", a.description or "")
        if visto:
            car = visto.group(1)[:3].lower()
            return str(8 + m.proficiency_bonus + _mod(getattr(m.ability_scores, car, 10)))
    return ""


def _consulta(m: Any, accion: Any, ruta: str, resto: str) -> str:  # noqa: C901
    """[[lookup @save.dc.value activity=...]]: un dato del bloque o de la acción."""
    clave = ruta.lower()
    if "legact" in clave and m.legendary_action_uses:
        return f"Puede hacer {m.legendary_action_uses} acciones legendarias por ronda."
    if "legres" in clave and m.legendary_resistance_uses:
        return f"{m.legendary_resistance_uses}/día"
    if ruta == "attributes.spell.dc":
        return _cd_conjuros(m)
    if ruta.startswith(("skills.", "abilities.")):
        return _cd(m, SimpleNamespace(formula=f"@{ruta}"))
    if ruta == "item.requirements":
        return "muere fuera de su plano"
    pedida = re.search(r"activity=(\w+)", resto)
    acto = next(
        (a for a in accion.activities if pedida is None or a.id == pedida.group(1)),
        next(iter(accion.activities), None),
    )
    if ruta.startswith("item.range."):
        alcance = getattr(acto, "range", None)
        valor = _campo(alcance, ruta.removeprefix("item.range."))
        return str(valor or getattr(alcance, "value", None) or "")
    if ruta in ("save.dc.value", "check.dc.value", "save.dc.formula", "check.dc.formula"):
        return _cd(m, _campo(acto, ruta.rsplit(".", 1)[0]))
    if ruta == "damage.onSave":
        return "Mitad" if "capitalize" in resto else "mitad"
    if ruta == "healing.formula":
        return _curacion(m, acto, "").removesuffix(" puntos de golpe")
    if ruta == "target.affects.labels.statblock":
        cuantas = str(_campo(acto, "target.affects.count") or "")
        tipo = _valor(_campo(acto, "target.affects.type") or "creature")
        return f"{'una' if cuantas == '1' else 'cada'} {_OBJETIVO.get(tipo, 'criatura')}"
    valor = _campo(acto, ruta)
    texto = "" if valor is None else _valor(valor)
    for tabla, final in ((_PLANTILLA, "template.type"), (_OBJETIVO, "affects.type")):
        if ruta.endswith(final):
            return tabla.get(texto, texto)
    if ruta.endswith("units"):
        return _UNIDAD.get(texto, texto)
    return limpiar(texto_es(texto))


def nombre_accion(edicion: str, monstruo: str, original: str) -> str:
    """El nombre de una acción o rasgo en español (o el original)."""
    suyo = accion_propia(original, monstruo)
    if suyo:
        return suyo
    es = nombre_accion_es(edicion, monstruo, original)
    return corregir(es) if es else accion_propia(original) or original


def _texto_accion(  # noqa: C901
    m: Any, accion: Any, loader: AssetLoader | None = None
) -> str:
    edicion = str(getattr(loader, "edition", "2024"))
    crudo = accion.description or ""

    def actividad(resto: str, campo: str) -> Any:
        """La que nombra la marca (``activity=...``) o la primera que sirve."""
        pedida = re.search(r"activity=(\w+)", resto)
        actos = list(accion.activities)
        for a in actos:
            if pedida and a.id == pedida.group(1):
                return a
        con_campo = [a for a in actos if getattr(a, campo, None)]
        if campo == "damage" and "extended" not in resto:
            con_campo = [a for a in con_campo if a.damage.parts] or con_campo
        return next(iter(con_campo or actos), None)

    def etiqueta_de(texto: str) -> str:
        es = nombre_accion_es(edicion, m.slug, texto)
        return corregir(es) if es else etiqueta_es(edicion, texto)

    def reemplazar(x: re.Match[str]) -> str:  # noqa: C901
        cual, resto, etiqueta = x.group(1), x.group(2).strip(), x.group(3)
        if etiqueta:
            return etiqueta_de(etiqueta)
        if cual == "item":
            if re.fullmatch(r"\.?mm\w+(\.\w+)*|\.\w+", resto):
                # Un identificador interno: el nombre está en el texto original.
                visto = re.search(r"\[\[/item " + re.escape(resto) + r"\]\]\{([^}]*)\}", crudo)
                return etiqueta_de(visto.group(1)) if visto else "Lanzamiento de conjuros"
            return etiqueta_de(re.sub(r"\s*activity=.*", "", resto))
        campo = {"attack": "attack", "damage": "damage", "save": "save", "check": "check"}
        act = actividad(resto, campo.get(cual, "healing"))
        if act is None:
            return ""
        if cual == "attack":
            return _ataque(m, act)[0]
        if cual == "damage":
            fija = _DANIO_FIJO.match(resto)
            if fija:
                tipo = fija.group(2).lower()
                return f"{fija.group(1)} {nombre('damage_types', tipo, tipo)}"
            if re.match(r"\d", resto):
                return marca("damage", resto) or ""
            if getattr(act, "attack", None) is not None:
                danio = _ataque(m, act)[1]
            else:
                danio = _danio(getattr(act, "damage", None))
            return danio if "extended" in resto else danio.removeprefix("Daño: ")
        if cual == "check":
            return _prueba(m, act, resto)
        if cual in ("heal", "healing"):
            return _curacion(m, act, resto)
        return _salvacion(m, act, larga="format=long" in resto)

    original = accion_en_espanol(loader, m.slug, accion) if loader else accion.description
    texto = _MARCA.sub(reemplazar, original or "")
    # "Golpe (solo forma de vampiro){Golpe}": la etiqueta repite el nombre.
    texto = re.sub(r"(?<=[\w)])\{[^{}]+\}", "", texto)
    quien = nombre("monsters", m.slug, m.name).lower()
    texto = _NOMBRE.sub(quien, texto)
    texto = _CONSULTA.sub(lambda x: _consulta(m, accion, x.group(1), x.group(2)), texto)
    texto = texto.replace("{monster}", quien).replace("{creature}", quien).replace("{type}", quien)
    if "{size}" in texto:
        # "de tamaño {size} o más pequeña": un tamaño menos que el monstruo.
        orden = list(_TAMANO)
        i = orden.index(_valor(m.creature_size)) if _valor(m.creature_size) in orden else 1
        texto = texto.replace("{size}", _TAMANO[orden[max(0, i - 1)]].lower())
    # La traducción de 2014 repite el nombre en negrita al principio.
    texto = re.sub(r"^((?:\s*<[^>]+>)*)\s*\*\*[^*]+\*\*\s*", r"\1", texto)
    texto = texto.replace("**", "")
    return _prefijo(accion) + _ordenar(limpiar(texto, 1500), quien)


# Nombres de monstruo que son femeninos (la traducción dice "el [[nombre]]").
_FEMENINOS = frozenset(
    {
        "alfombra",
        "araña",
        "armadura",
        "arpía",
        "avispa",
        "bestia",
        "broza",
        "bruja",
        "cabra",
        "comadreja",
        "dríada",
        "draña",
        "erinia",
        "esfinge",
        "espada",
        "estirge",
        "gárgola",
        "hidra",
        "hiena",
        "lagartija",
        "lamia",
        "lechuza",
        "mantícora",
        "marilith",
        "medusa",
        "momia",
        "mula",
        "musaraña",
        "naga",
        "orca",
        "pantera",
        "quimera",
        "rana",
        "rata",
        "saga",
        "salamandra",
        "serpiente",
        "sombra",
        "tarasca",
        "víbora",
        "yegua",
    }
)
_N = r"(\d+)[- ]pies"
_TIPOS_DANIO = (
    "ácido|contundente|frío|fuego|fuerza|relámpago|necrótico|"
    "perforante|veneno|psíquico|radiante|cortante|trueno"
)
#: La traducción respeta el orden del inglés ("un 90-pies cono"); acá se acomoda.
_ORDEN = (
    (r" \S+(?:/\S+)+ de daño del tipo elegido", " de daño del tipo elegido"),
    (rf"\b(\d+(?:d\d+)?(?:[+-]\d+)?) ({_TIPOS_DANIO}) de daño\b", r"\1 de daño \2"),
    (
        rf"\bun(?:a|\(a\))? {_N} de largo(?:,| y| por) {_N} de ancho (?:de )?línea",
        r"una línea de \1 pies de largo y \2 pies de ancho",
    ),
    (r"(una línea de [^.;]{5,45} de ancho) de línea", r"\1"),
    (rf"\bun(?:a|\(a\))? {_N}\.? cono", r"un cono de \1 pies"),
    (
        rf"\buna {_N} de radio, {_N} de altura cilindro centrada",
        r"un cilindro de \1 pies de radio y \2 pies de altura centrado",
    ),
    (r"\bun\(a\) 1-pies cubo del/de la objeto", "un cubo de 1 pie del objeto"),
    (
        r"\bun(?:a|\(a\)) (Grande|Mediana|Enorme|Pequeña) o más pequeña criatura",
        r"una criatura \1 o más pequeña",
    ),
    (r"\bun\(a\) (línea|criatura|esfera)", r"una \1"),
    (r"\bun\(a\) ", "un "),
    (r"\bel/la ", "el "),
    (r"\buna (humanoide|enemigo|aliado)\b", r"un \1"),
    (r"\bun criatura\b", "una criatura"),
    (r"(\d)-pies\b", r"\1 pies"),
    (r"\(\s+", "("),
    (r"\s+([.,;)])", r"\1"),
    (r"\.\s*(?=[,.](?:\s|$))", ""),
)


def _ordenar(texto: str, quien: str) -> str:
    """Artículos que concuerdan con el monstruo y frases en orden castellano."""
    n = re.escape(quien)
    if quien.split(" ")[0] in _FEMENINOS:
        cambios = {"el": "la", "un": "una", "del": "de la", "al": "a la", "este": "esta"}

        def articulo(m: re.Match[str]) -> str:
            nuevo = cambios[m.group(1).lower()]
            return nuevo.capitalize() if m.group(1)[0].isupper() else nuevo

        texto = re.sub(rf"\b(el|un|del|al|este)(?= {n}\b)", articulo, texto, flags=re.IGNORECASE)
    else:
        texto = re.sub(rf"\b([Dd]e|[Aa]) el (?={n}\b)", lambda m: m.group(1) + "l ", texto)
    for patron, cambio in _ORDEN:
        texto = re.sub(patron, cambio, texto)
    return texto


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
        ["Idiomas", ", ".join(texto_es(x) for x in m.languages)],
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
                    "nombre": nombre_accion(str(getattr(loader, "edition", "2024")), slug, a.name),
                    "descripcion": _texto_accion(m, a, loader),
                }
                for a in lista
                if _valor(a.kind) == tipo
            ]
            secciones.append({"titulo": titulo, "filas": filas})
    tipo = _TIPO_CRIATURA.get(_valor(m.creature_type), _valor(m.creature_type))
    sub = f"{tipo.capitalize()} {_TAMANO.get(_valor(m.creature_size), '').lower()}"
    if m.alignment:
        sub += f", {_ALINEAMIENTO.get(m.alignment.lower(), texto_es(m.alignment))}"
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
            requisitos.append(texto_es(p.requirement))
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
