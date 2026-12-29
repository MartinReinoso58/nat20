"""Las criaturas del Manual de Monstruos 2014 que no están en el SRD 5.1.

Los números de cada perfil están en ``monstruos_mm_numeros.json`` (uno por
línea) y los rasgos y acciones, con palabras propias, en ``monstruos_mm_*.txt``:

    ## Nombre = slug | English name
    D descripción
    G legact 3 / G legres 3          acciones y resistencias legendarias
    !clave [:: texto]                rasgo común de ``_COMUNES``
    T English|Español :: texto       rasgo (``RG n`` es Regeneración)
    N English|Español (5-6) :: texto acción sin números propios
    R, L                             lo mismo como reacción y acción legendaria
    A English|Español : +7 m5 2d6+4 slashing, 1d6 fire [& con12 2d6 poison half]
    S English|Español (5-6) : dex18 cone60 10d6 fire half :: texto
    LA, LS                           ataque y salvación como acción legendaria
    * Bite 1, Claw 2 [:: texto]      ataque múltiple (``or``: a elegir; ``any N``)

Entre paréntesis, tras el nombre: ``5-6`` es la recarga, ``1/d`` los usos por
día, ``sr`` que vuelve con un descanso y, en las legendarias, el coste.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from tools.contenido_2014.base import CANONICAL_2014, ROOT, _provenance, _review

MM = "Manual de Monstruos"
AQUI = Path(__file__).parent
MONSTERS = CANONICAL_2014 / "monsters"
TEXTOS = ROOT / "src" / "dnd5e_srd_data" / "textos_es.json"
DESCRIPCIONES = ROOT / "src" / "dnd5e_srd_data" / "descripciones_es.json"
_CAR = ("str", "dex", "con", "int", "wis", "cha")
_DANIO_ES = {
    "acid": "ácido",
    "bludgeoning": "contundente",
    "cold": "frío",
    "fire": "fuego",
    "force": "fuerza",
    "lightning": "relámpago",
    "necrotic": "necrótico",
    "piercing": "perforante",
    "poison": "veneno",
    "psychic": "psíquico",
    "radiant": "radiante",
    "slashing": "cortante",
    "thunder": "trueno",
}
_NUMERO_EN = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
_NUMERO_ES = {1: "uno", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco"}

#: clave -> (English, español, mecánica del motor, texto)
_COMUNES: dict[str, tuple[str, str, str | None, str]] = {
    "mr": (
        "Magic Resistance",
        "Resistencia mágica",
        "magic_resistance",
        "Tiene ventaja en las salvaciones contra conjuros y otros efectos mágicos.",
    ),
    "mw": ("Magic Weapons", "Armas mágicas", None, "Sus ataques con arma cuentan como mágicos."),
    "amph": ("Amphibious", "Anfibio", "amphibious", "Respira tanto en el aire como en el agua."),
    "incorp": (
        "Incorporeal Movement",
        "Movimiento incorpóreo",
        "incorporeal_movement",
        "Atraviesa criaturas y objetos como si fueran terreno difícil. Si termina el turno "
        "dentro de un objeto recibe 5 (1d10) de daño de fuerza.",
    ),
    "spider": (
        "Spider Climb",
        "Trepar cual arácnido",
        "spider_climb",
        "Trepa por superficies difíciles, incluso boca abajo por el techo, sin hacer pruebas.",
    ),
    "sun": (
        "Sunlight Sensitivity",
        "Sensibilidad a la luz solar",
        "sunlight_sensitivity",
        "Bajo la luz del sol tiene desventaja en las tiradas de ataque y en las pruebas de "
        "Sabiduría (Percepción) que dependan de la vista.",
    ),
    "pack": (
        "Pack Tactics",
        "Atacar en manada",
        "pack_tactics",
        "Tiene ventaja en los ataques contra una criatura si al menos un aliado suyo no "
        "incapacitado está a 5 pies o menos de ella.",
    ),
    "flyby": (
        "Flyby",
        "Pasar volando",
        "flyby",
        "No provoca ataques de oportunidad cuando sale volando del alcance de un enemigo.",
    ),
    "hold15": (
        "Hold Breath",
        "Aguantar la respiración",
        "hold_breath",
        "Aguanta la respiración hasta 15 minutos.",
    ),
    "smell": (
        "Keen Smell",
        "Olfato agudo",
        None,
        "Tiene ventaja en las pruebas de Sabiduría (Percepción) que dependan del olfato.",
    ),
    "hearsmell": (
        "Keen Hearing and Smell",
        "Oído y olfato agudos",
        None,
        "Tiene ventaja en las pruebas de Sabiduría (Percepción) que dependan del oído o del "
        "olfato.",
    ),
    "sightsmell": (
        "Keen Sight and Smell",
        "Vista y olfato agudos",
        None,
        "Tiene ventaja en las pruebas de Sabiduría (Percepción) que dependan de la vista o del "
        "olfato.",
    ),
    "keensight": (
        "Keen Sight",
        "Vista aguda",
        None,
        "Tiene ventaja en las pruebas de Sabiduría (Percepción) que dependan de la vista.",
    ),
    "siege": (
        "Siege Monster",
        "Monstruo de asedio",
        None,
        "Causa el doble de daño a objetos y estructuras.",
    ),
    "shadowstealth": (
        "Shadow Stealth",
        "Esconderse en las sombras",
        None,
        "Con luz tenue o en la oscuridad puede Esconderse como acción adicional.",
    ),
    "webwalker": (
        "Web Walker",
        "Caminar por telarañas",
        None,
        "Las telarañas y las redes no frenan su movimiento.",
    ),
    "devilsight": (
        "Devil's Sight",
        "Vista del diablo",
        None,
        "La oscuridad mágica no le impide usar su visión en la oscuridad.",
    ),
    "feydrow": (
        "Fey Ancestry",
        "Linaje feérico",
        None,
        "Tiene ventaja en las salvaciones para no quedar hechizado, y la magia no puede dormirlo.",
    ),
    "false": ("False Appearance", "Apariencia falsa", None, ""),
    "turnimm": (
        "Turn Immunity",
        "Inmunidad a expulsión",
        None,
        "Los efectos que expulsan muertos vivientes no le hacen nada.",
    ),
    "earthglide": (
        "Earth Glide",
        "Deslizarse por la tierra",
        None,
        "Excava por tierra y piedra que no sean mágicas ni estén trabajadas sin alterar el "
        "material que atraviesa.",
    ),
    "rampage": (
        "Rampage",
        "Rabia",
        None,
        "Cuando deja a una criatura en 0 puntos de golpe con un ataque cuerpo a cuerpo en su "
        "turno, puede moverse la mitad de su velocidad y dar un mordisco con su acción adicional.",
    ),
    "nimble": (
        "Nimble Escape",
        "Huida veloz",
        None,
        "En cada uno de sus turnos puede Destrabarse o Esconderse como acción adicional.",
    ),
    "otherworldly": (
        "Otherworldly Perception",
        "Percepción sobrenatural",
        None,
        "Nota a las criaturas invisibles o en el Plano Etéreo que estén a 30 pies o menos, y "
        "sabe dónde están si se mueven.",
    ),
    "slippery": (
        "Slippery",
        "Escurridizo",
        None,
        "Tiene ventaja en las pruebas de característica y en las salvaciones para librarse de un "
        "agarre.",
    ),
    "distress": (
        "Distress Spores",
        "Esporas de auxilio",
        None,
        "Cuando recibe daño, los demás micónidos a 240 pies o menos sienten su dolor.",
    ),
    "sunsick": (
        "Sun Sickness",
        "Intolerancia al sol",
        None,
        "Bajo la luz del sol tiene desventaja en pruebas de característica, tiradas de ataque y "
        "salvaciones. Muere si pasa más de 1 hora a pleno sol.",
    ),
    "axiomatic": (
        "Axiomatic Mind",
        "Mente axiomática",
        None,
        "Nadie puede obligarlo a actuar contra su naturaleza ni contra sus instrucciones.",
    ),
    "disintegrate": (
        "Disintegration",
        "Desintegración",
        None,
        "Al morir su cuerpo se vuelve polvo y solo quedan sus armas y lo que llevara.",
    ),
    "aggressive": (
        "Aggressive",
        "Agresivo",
        None,
        "Con una acción adicional se mueve hasta su velocidad hacia una criatura hostil que vea.",
    ),
    "bloodfrenzy": (
        "Blood Frenzy",
        "Frenesí sangriento",
        None,
        "Tiene ventaja en los ataques cuerpo a cuerpo contra quien no conserve todos sus puntos "
        "de golpe.",
    ),
    "limamph": (
        "Limited Amphibiousness",
        "Parcialmente anfibio",
        None,
        "Respira en el aire y en el agua, pero se ahoga si no se sumerge al menos una vez cada "
        "4 horas.",
    ),
    "shark": (
        "Shark Telepathy",
        "Telepatía con tiburones",
        None,
        "Da órdenes por telepatía a cualquier tiburón a 120 pies o menos.",
    ),
    "slaadshape": (
        "Shapechanger",
        "Cambiaformas",
        None,
        "Con una acción toma la forma de un humanoide Mediano o Pequeño, o vuelve a la suya. "
        "Aparte del tamaño, su perfil no cambia. El equipo no se transforma y al morir recupera "
        "su forma verdadera.",
    ),
    "fearfire": (
        "Fear of Fire",
        "Miedo al fuego",
        None,
        "Si recibe daño de fuego, tiene desventaja en las tiradas de ataque y en las pruebas de "
        "característica hasta el final de su próximo turno.",
    ),
    "snow": (
        "Snow Camouflage",
        "Camuflarse en la nieve",
        None,
        "Tiene ventaja en las pruebas de Destreza (Sigilo) para esconderse en terreno nevado.",
    ),
    "teleport": (
        "Teleport",
        "Teletransporte",
        None,
        "Se teletransporta, con el equipo que lleve, a un espacio libre que vea a 60 pies o menos.",
    ),
}


def slug_de(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nombre.lower().replace("'", "")).strip("-")


def _mods(num: dict[str, Any]) -> dict[str, int]:
    return {c: (v - 10) // 2 for c, v in zip(_CAR, num["car"], strict=True)}


def _competencia(vd: float) -> int:
    return 2 + max(0, (int(-(-vd // 1)) - 1) // 4)


def _partes(texto: str) -> list[tuple[int, int, int, list[str]]]:
    """``2d6+4 slashing, 1d6 fire`` -> (dados, caras, suma, tipos); ``=1`` es fijo."""
    salida = []
    for trozo in texto.split(","):
        m = re.fullmatch(r"(?:(\d+)d(\d+)([+-]\d+)?|=(\d+)) ([a-z/]+)", trozo.strip())
        if m is None:
            raise ValueError(f"daño ilegible: {trozo!r}")
        tipos = m[5].split("/")
        if unknown := set(tipos) - set(_DANIO_ES):
            raise ValueError(f"tipo de daño desconocido: {unknown}")
        salida.append((int(m[1] or 0), int(m[2] or 0), int(m[3] or m[4] or 0), tipos))
    return salida


def _bloque(parte: tuple[int, int, int, list[str]], suma: str) -> dict[str, Any]:
    dados, caras, fijo, tipos = parte
    if not dados:
        return {"custom": {"enabled": True, "formula": str(fijo)}, "types": tipos}
    return {"number": dados, "denomination": caras, "bonus": suma, "types": tipos}


def _escrito(parte: tuple[int, int, int, list[str]]) -> str:
    """``13 (2d8 + 4) de daño perforante``."""
    dados, caras, fijo, tipos = parte
    tipo = "/".join(_DANIO_ES[t] for t in tipos)
    de = "" if tipo.endswith(("ante", "ente", "ótico", "íquico")) else "de "
    if not dados:
        return f"{fijo} de daño {de}{tipo}"
    signo = f" {'+' if fijo > 0 else '-'} {abs(fijo)}" if fijo else ""
    media = max(1, dados * (caras + 1) // 2 + fijo)
    return f"{media} ({dados}d{caras}{signo}) de daño {de}{tipo}"


def _salvacion(texto: str, ident: str) -> tuple[dict[str, Any], str]:
    """``dex18 cone60 10d6 fire half`` -> la actividad y la frase que la explica."""
    m = re.fullmatch(
        r"(str|dex|con|int|wis|cha)(\d+)(?: (cone|line|rad|one)(\d+)(?:x(\d+))?(?:@(\d+))?)?"
        r" (.+?) (half|none)",
        texto.strip(),
    )
    if m is None:
        raise ValueError(f"salvación ilegible: {texto!r}")
    car, cd, forma, tam, ancho, lejos, danio, exito = m.groups()
    partes = _partes(danio)
    act: dict[str, Any] = {
        "kind": "save",
        "id": ident,
        "activation": {"type": "action", "value": 1},
        "save": {"ability": [car], "dc": {"calculation": "", "formula": cd}},
        "damage": {
            "on_save": exito,
            "parts": [_bloque(p, str(p[2]) if p[2] else "") for p in partes],
        },
        "range": {"units": "self"},
        "target": {"affects": {"type": "creature"}},
    }
    nombre = {
        "str": "Fuerza",
        "dex": "Destreza",
        "con": "Constitución",
        "int": "Inteligencia",
        "wis": "Sabiduría",
        "cha": "Carisma",
    }[car]
    if forma in (None, "one"):
        act["range"] = {"units": "ft", "value": tam or "5"}
        act["target"]["affects"]["count"] = "1"
        quien = f"Una criatura que vea a {tam} pies o menos"
    else:
        tipo = {"cone": "cone", "line": "line", "rad": "radius"}[forma]
        act["target"]["template"] = {"type": tipo, "size": tam, "units": "ft"}
        if ancho:
            act["target"]["template"]["width"] = ancho
        if lejos:
            act["range"] = {"units": "ft", "value": lejos}
            act["target"]["template"]["type"] = "sphere"
        donde = {
            "cone": f"en un cono de {tam} pies",
            "line": f"en una línea de {tam} pies de largo y {ancho} de ancho",
            "rad": f"en una esfera de {tam} pies de radio" if lejos else f"a {tam} pies o menos",
        }[forma]
        quien = f"Cada criatura {donde}"
    total = " y ".join(_escrito(p) for p in partes)
    fin = "o la mitad si la supera" if exito == "half" else "y nada si la supera"
    return act, (
        f"{quien} hace una salvación de {nombre} CD {cd}: recibe {total} si la falla, {fin}."
    )


def _ataque(texto: str, num: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """``+7 mr5/20/60 1d6+4 piercing, 1d6 fire [@int] [spell] [v1d8+4] [R1d6+3]``."""
    cuerpo, _, extra = texto.partition("&")
    m = re.fullmatch(
        r"([+-]\d+) (mr|m|r)([\d/]+) (.+?)((?: (?:@\w+|spell|v\S+|R\S+))*)", cuerpo.strip()
    )
    if m is None:
        raise ValueError(f"ataque ilegible: {texto!r}")
    golpe, modo, alcances, danio, marcas = int(m[1]), m[2], m[3].split("/"), m[4], m[5].split()
    partes = _partes(danio)
    conjuro = "spell" in marcas
    mods, pb = _mods(num), _competencia(num["vd"])
    dados, _, suma, _ = partes[0]
    pedida = next((x[1:] for x in marcas if x.startswith("@")), None)
    orden = ["dex", "str"] if modo == "r" else ["str", "dex"]
    # La característica cuyo modificador ya da el daño y el golpe del libro.
    car = pedida or min(
        orden, key=lambda c: (mods[c] != suma if dados else False, mods[c] + pb != golpe)
    )
    sobra = golpe - pb - mods[car]
    con_mod = bool(dados) and not (suma == 0 and mods[car])
    resto = suma - mods[car] if con_mod else 0
    bloques = [_bloque(partes[0], str(resto) if resto else "")]
    bloques += [_bloque(p, str(p[2]) if p[2] else "") for p in partes[1:]]
    acts: list[dict[str, Any]] = [
        {
            "kind": "attack",
            "id": "dnd5eactivity000",
            "activation": {"type": "action", "value": 1},
            "attack": {
                "ability": car,
                "bonus": str(sobra) if sobra else "",
                "type": {
                    "classification": "spell" if conjuro else "weapon",
                    "value": "ranged" if modo == "r" else "melee",
                },
            },
            "damage": {"include_base": con_mod, "parts": bloques},
            "range": {"units": "ft", "value": alcances[1] if modo == "mr" else alcances[0]},
        }
    ]
    if modo == "m" or len(alcances) == 1:
        frase = "[[/attack extended]]. [[/damage extended]]."
    else:
        clase = "a distancia" if modo == "r" else "cuerpo a cuerpo o a distancia"
        cerca = f"alcance {alcances[0]} pies o " if modo == "mr" else ""
        lejos = "/".join(alcances[-2:])
        frase = (
            f"Ataque {clase}: {golpe:+d} al golpe, {cerca}distancia {lejos} pies. "
            "[[/damage extended]]."
        )
    dos_manos = next((x[1:] for x in marcas if x.startswith("v")), None)
    if dos_manos:
        v = _partes(f"{dos_manos} {'/'.join(partes[0][3])}")[0]
        frase += f" Si la usa a dos manos cuerpo a cuerpo, el primer daño es {_escrito(v)}."
    if extra:
        acts.append(_salvacion(extra, "dnd5eactivity100")[0])
        acts[-1]["range"] = {"units": "ft", "value": alcances[0]}
    return acts, frase


def _multiataque(texto: str, es: dict[str, str]) -> tuple[str, str]:
    """El texto en inglés que lee el motor y el español que se muestra."""
    cuerpo, _, nota = (x.strip() for x in texto.partition("::"))

    def lista(trozo: str) -> list[tuple[str, int]]:
        return [(p.rsplit(" ", 1)[0].strip(), int(p.rsplit(" ", 1)[1])) for p in trozo.split(",")]

    def frase(pares: list[tuple[str, int]]) -> tuple[str, str]:
        total = sum(n for _, n in pares)
        for nombre, _ in pares:
            if nombre not in es:
                raise ValueError(f"el ataque múltiple nombra {nombre!r}, que no existe")
        if len(pares) == 1:
            nombre = pares[0][0]
            plural = "attacks" if total > 1 else "attack"
            hechos = f"{_NUMERO_ES[total]} ataques" if total > 1 else "un ataque"
            return (
                f"{_NUMERO_EN[total]} [[/item {nombre}]] {plural}",
                f"{hechos} de {es[nombre]}",
            )
        ingles = " and ".join(f"{_NUMERO_EN[n]} with its [[/item {a}]]" for a, n in pares)
        espanol = " y ".join(f"{_NUMERO_ES[n]} de {es[a]}" for a, n in pares)
        return (
            f"{_NUMERO_EN[total]} attacks: {ingles}",
            f"{_NUMERO_ES[total]} ataques: {espanol}",
        )

    if cuerpo.startswith("any "):
        _, cuantos, nombres = cuerpo.split(" ", 2)
        dos = [x.strip() for x in nombres.split("/")]
        en = (
            f"Makes {_NUMERO_EN[int(cuantos)]} attacks, using "
            + " or ".join(f"[[/item {x}]]" for x in dos)
            + " in any combination."
        )
        return en + (f" {nota}" if nota else ""), nota
    if cuerpo.startswith("or "):
        frases = [frase(lista(x)) for x in cuerpo[3:].split(" / ")]
        en = "Makes " + " or ".join(f[0] for f in frases) + "."
        propia = nota or "Hace " + " o ".join(f[1] for f in frases) + "."
        return en + (f" {nota}" if nota else ""), propia
    ingles, espanol = frase(lista(cuerpo))
    cola = f" {nota}" if nota else ""
    return f"Makes {ingles}.{cola}", f"Hace {espanol}.{cola}"


def _nombre(texto: str) -> tuple[str, str, dict[str, Any]]:
    """``Mind Blast|Descarga mental (5-6)`` -> nombres y recarga, usos o coste."""
    m = re.fullmatch(r"(.+?)\|(.+?)(?: \((\d-\d|\d|\d/d|sr)\))?(?: =(\w+))?", texto.strip())
    if m is None:
        raise ValueError(f"nombre ilegible: {texto!r}")
    datos: dict[str, Any] = {}
    if m[3] and m[3].endswith("/d"):
        datos["uses_per_day"] = int(m[3][0])
    elif m[3] == "sr":
        datos["descanso"] = True
    elif m[3]:
        datos["marca"] = m[3]
    if m[4]:
        datos["mechanic"] = m[4]
    return m[1], m[2], datos


def leer(texto: str) -> list[dict[str, Any]]:
    """Las fichas del fichero, cada una con sus líneas."""
    fichas: list[dict[str, Any]] = []
    for linea in texto.splitlines():
        if m := re.fullmatch(r"## (.+?) = (\S+) \| (.+)", linea):
            fichas.append({"es": m[1], "slug": m[2], "name": m[3], "lineas": []})
        elif linea.strip():
            fichas[-1]["lineas"].append(linea)
    return fichas


def documento(
    ficha: dict[str, Any], num: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, str], dict[str, str]]:
    """El perfil, los nombres de acciones en español y los textos traducidos."""
    nombres: dict[str, str] = {}
    textos: dict[str, str] = {}
    listas: dict[str, list[dict[str, Any]]] = {"T": [], "A": [], "L": []}
    doc: dict[str, Any] = {}

    def poner(donde: str, en: str, es: str, kind: str, texto: str, **mas: Any) -> None:
        nombres[en] = es
        if mas.pop("descanso", False):
            texto = f"{texto} Vuelve a poder usarlo tras un descanso corto o largo."
        marca = mas.pop("marca", None)
        if marca:
            mas["legendary_cost" if kind == "legendary" else "recharge"] = (
                int(marca) if kind == "legendary" else marca
            )
        if kind == "legendary":
            mas.setdefault("legendary_cost", 1)
        listas[donde].append(
            {"slug": slug_de(en), "name": en, "kind": kind, "description": texto} | mas
        )

    multi: str | None = None
    for linea in ficha["lineas"]:
        clave, _, resto = linea.partition(" ")
        if clave == "*":
            multi = resto
            continue
        cabeza, _, texto = (x.strip() for x in resto.partition("::"))
        if clave.startswith("!"):
            en, es, mecanica, comun = _COMUNES[clave[1:]]
            cuerpo = texto or comun
            if not cuerpo:
                raise ValueError(f"{ficha['slug']}: {clave} necesita texto")
            accion = clave == "!teleport"
            poner(
                "A" if accion else "T",
                en,
                es,
                "action" if accion else "special",
                cuerpo,
                mechanic=mecanica,
            )
        elif clave == "D":
            doc["description"] = resto
        elif clave == "G":
            cual, n = resto.split()
            doc[f"legendary_{'action' if cual == 'legact' else 'resistance'}_uses"] = int(n)
            if cual == "legres":
                poner(
                    "T",
                    "Legendary Resistance",
                    "Resistencia legendaria",
                    "special",
                    "Cuando falla una salvación puede decidir superarla.",
                    uses_per_day=int(n),
                    mechanic="legendary_resistance",
                )
        elif clave == "RG":
            poner(
                "T",
                "Regeneration",
                "Regeneración",
                "special",
                texto,
                mechanic="regeneration",
                activities=[
                    {
                        "kind": "heal",
                        "id": "dnd5eactivity000",
                        "activation": {"type": "turnStart"},
                        "healing": {
                            "custom": {"enabled": True, "formula": cabeza},
                            "types": ["healing"],
                        },
                    }
                ],
            )
        elif clave in ("T", "N", "R", "L"):
            en, es, datos = _nombre(cabeza)
            kind = {"T": "special", "N": "action", "R": "reaction", "L": "legendary"}[clave]
            poner({"T": "T", "N": "A", "R": "T", "L": "L"}[clave], en, es, kind, texto, **datos)
        elif clave in ("A", "S", "LA", "LS"):
            titulo, _, tecnica = cabeza.partition(" : ")
            en, es, datos = _nombre(titulo)
            if clave.endswith("A"):
                actos, frase = _ataque(tecnica, num)
            else:
                acto, frase = _salvacion(tecnica, "dnd5eactivity000")
                actos = [acto]
            legendaria = clave.startswith("L")
            poner(
                "L" if legendaria else "A",
                en,
                es,
                "legendary" if legendaria else "action",
                f"{frase} {texto}".strip(),
                activities=actos,
                **datos,
            )
        else:
            raise ValueError(f"{ficha['slug']}: línea desconocida {linea!r}")
    if multi:
        en_texto, es_texto = _multiataque(multi, nombres)
        textos[en_texto] = es_texto
        listas["A"].insert(
            0,
            {
                "slug": "multiattack",
                "name": "Multiattack",
                "kind": "action",
                "description": en_texto,
                "activities": [
                    {
                        "kind": "utility",
                        "id": "dnd5eactivity000",
                        "activation": {"type": "action", "value": 1},
                    }
                ],
            },
        )
    doc |= {
        "slug": ficha["slug"],
        "name": ficha["name"],
        "creature_type": num["tipo"],
        "creature_size": num["tamano"],
        "alignment": num["alineamiento"],
        "ac": num["ca"],
        "hp": num["pg"],
        "hp_dice": num["dados"],
        "ability_scores": dict(zip(_CAR, num["car"], strict=True)),
        "movement": num["mov"],
        "senses": num["sentidos"],
        "cr": num["vd"],
        "proficiency_bonus": _competencia(num["vd"]),
        "saving_throws": num["salvaciones"],
        "skills": num["habilidades"],
        "damage_resistances": num["resiste"],
        "damage_immunities": num["inmune"],
        "damage_vulnerabilities": num["vulnerable"],
        "condition_immunities": num["estados"],
        "languages": num["idiomas"],
        "special_abilities": listas["T"],
        "actions": listas["A"],
        "legendary_actions": listas["L"],
        "provenance": _provenance(MM),
        "review": _review(MM),
    }
    return doc, nombres, textos


def _guardar_textos(
    monstruos: dict[str, str], acciones: dict[str, dict[str, str]], textos: dict[str, str]
) -> None:
    """Los nombres y los ataques múltiples en español, en ``textos_es.json``."""
    datos = json.loads(TEXTOS.read_text(encoding="utf-8"))
    oficiales = json.loads(DESCRIPCIONES.read_text(encoding="utf-8"))["2014"][
        "monster_action_names"
    ]
    nombres = datos["nombres"]["2014"].setdefault("monsters", {})
    nombres.update(monstruos)
    datos["nombres"]["2014"]["monsters"] = dict(sorted(nombres.items()))
    for slug, por_nombre in acciones.items():
        for en, es in por_nombre.items():
            clave = re.sub(r"[^a-z0-9]+", " ", en.lower()).strip()
            general = oficiales.get(clave) or datos["acciones"].setdefault(clave, es)
            if general.lower() != es.lower():
                datos["acciones"][f"{slug}|{clave}"] = es
    datos["acciones"] = dict(sorted(datos["acciones"].items()))
    datos["textos"].update(textos)
    TEXTOS.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def fichas() -> list[dict[str, Any]]:
    return [
        f
        for p in sorted(AQUI.glob("monstruos_mm_[0-9].txt"))
        for f in leer(p.read_text(encoding="utf-8"))
    ]


def escribir_monstruos() -> list[Path]:
    from dnd5e_srd_data.schema.monster import Monster

    numeros = {
        n["slug"]: n
        for n in json.loads((AQUI / "monstruos_mm_numeros.json").read_text(encoding="utf-8"))
    }
    escritos: list[Path] = []
    nombres: dict[str, str] = {}
    acciones: dict[str, dict[str, str]] = {}
    textos: dict[str, str] = {}
    for ficha in fichas():
        slug = ficha["slug"]
        path = MONSTERS / f"{slug}.json"
        if path.exists():
            previo = json.loads(path.read_text(encoding="utf-8"))
            if (previo.get("provenance") or {}).get("source") != "homebrew":
                raise ValueError(f"{slug} pisaría un monstruo del SRD")
        doc, suyas, propios = documento(ficha, numeros[slug])
        monster = Monster.model_validate(doc)
        path.write_text(
            json.dumps(monster.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        nombres[slug] = ficha["es"]
        acciones[slug] = suyas
        textos |= propios
        escritos.append(path)
    _guardar_textos(nombres, acciones, textos)
    return escritos


def main() -> None:
    print(f"[monstruos-mm-2014] {len(escribir_monstruos())} criaturas escritas")


if __name__ == "__main__":
    main()
