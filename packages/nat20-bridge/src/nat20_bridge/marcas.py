"""Las marcas de reglas de Foundry dentro de una descripción, en castellano.

``[[/check ability=int skill=inv]]`` -> "prueba de Inteligencia (Investigación)",
``[[/save ability=wis dc=15]]`` -> "tirada de salvación de Sabiduría CD 15",
``[[/damage 2d4 type=fire]]`` -> "2d4 fuego", etc. Acá van las que se entienden
solas; las que dependen de la acción de un monstruo las resuelve
``compendio.py``."""

from __future__ import annotations

import re
from collections.abc import Iterable

from dnd5e_engine.rules.skills import SKILL_ABILITIES, SKILL_CODE_TO_SLUG
from dnd5e_srd_data.nombres import nombres_es

CARACTERISTICA = {
    "str": "Fuerza",
    "dex": "Destreza",
    "con": "Constitución",
    "int": "Inteligencia",
    "wis": "Sabiduría",
    "cha": "Carisma",
}
_HERRAMIENTA = {"thief": "herramientas de ladrón"}
_MONEDA = {"gp": "po", "sp": "pp", "cp": "pc", "ep": "pe", "pp": "ppt"}


def car_de_habilidad(codigo: str) -> str:
    """La característica (``str``) de una habilidad (``ath`` o ``athletics``)."""
    return SKILL_ABILITIES.get(SKILL_CODE_TO_SLUG.get(codigo, codigo), "strength")[:3]


def prueba(car: str, habilidades: Iterable[str], cd: str = "") -> str:
    """ "prueba de Fuerza (Atletismo) CD 14"; con varias habilidades, "o"."""
    partes = []
    for h in habilidades:
        slug = SKILL_CODE_TO_SLUG.get(h, h)
        nombre = nombres_es().get("skills", {}).get(slug, slug)
        partes.append(f"{CARACTERISTICA[car or car_de_habilidad(h)]} ({nombre})")
    texto = " o ".join(partes) or CARACTERISTICA.get(car, "característica")
    return f"prueba de {texto}" + (f" CD {cd}" if cd else "")


def salvacion(cars: Iterable[str], cd: str = "") -> str:
    texto = " o ".join(CARACTERISTICA.get(c, c) for c in cars)
    return f"tirada de salvación de {texto}" + (f" CD {cd}" if cd else "")


def marca(tipo: str, resto: str) -> str | None:
    """El texto de ``[[/tipo resto]]`` (``None`` si no se reconoce)."""
    pares = dict(re.findall(r"(\w+)=(\S+)", resto))
    sueltas = re.sub(r"\w+=\S+", " ", resto).split()
    numero = next((x for x in [pares.get("dc", ""), *sueltas] if x.isdigit()), "")
    if tipo in ("check", "skill"):
        habilidades = [x for x in [pares.get("skill", ""), *sueltas] if x in SKILL_CODE_TO_SLUG]
        car = pares.get("ability") or next((x for x in sueltas if x in CARACTERISTICA), "")
        return prueba(car, habilidades, numero) if habilidades or car else "prueba"
    if tipo == "save":
        cars = [x for x in [pares.get("ability", ""), *sueltas] if x in CARACTERISTICA]
        return salvacion(cars, numero) if cars else "tirada de salvación"
    if tipo == "tool":
        cual = next((_HERRAMIENTA[x] for x in sueltas if x in _HERRAMIENTA), "herramientas")
        car = next((x for x in sueltas if x in CARACTERISTICA), "dex")
        return f"prueba de {CARACTERISTICA[car]} ({cual})" + (f" CD {numero}" if numero else "")
    if tipo == "award":
        return re.sub(r"(\d+)\s*([gsce]p|pp)\b", lambda m: f"{m[1]} {_MONEDA[m[2]]}", resto).strip()
    if tipo in ("damage", "r", "gmr", "roll"):
        # "1d8 # Hours" y "1d5cs>@item...": la parte que sigue es para Foundry.
        formula = re.split(r"#|cs[<>=]", resto)[0]
        formula = formula.replace("(@item.level + 2)d", "(nivel del espacio + 2)d")
        tipos = nombres_es().get("damage_types", {})
        palabras = []
        for x in re.sub(r"\w+=\S+", " ", formula).split():
            if x in ("average", "extended", "healing", "temp"):
                continue
            palabras.append(tipos.get(x, x))
        return " ".join(palabras)
    if tipo == "attack":
        return ""
    return None


#: Lo que sobra cuando la traducción ya decía "prueba de" o "tirada".
_REPETIDO = (
    (re.compile(r"\b(prueba|tirada)( exitosa)?( de)? (prueba de [A-ZÁÉÍÓÚ])"), r"\4"),
    (re.compile(r"\b(prueba de [A-ZÁÉÍÓÚ]\w+ \([^)]*\)(?: CD \d+)?) tirada\b"), r"\1"),
    (re.compile(r"\btirada de salvación( de)? (tirada de salvación de)"), r"\2"),
    (re.compile(r"\b(tirada de salvación de [A-ZÁÉÍÓÚ]\w+) tirada de salvación"), r"\1"),
    (re.compile(r"\b(pruebas) de prueba de "), r"\1 de "),
    (re.compile(r"\b[Pp]rueba de (prueba de)"), r"\1"),
)


def sin_repetir(texto: str) -> str:
    for patron, cambio in _REPETIDO:
        texto = patron.sub(cambio, texto)
    return texto
