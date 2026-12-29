"""Lee contenido propio escrito a mano en un archivo de texto (la *plantilla*).

Es el formato para quien tiene su clase o su raza en un documento y no quiere
saber nada de JSON. Cada cosa empieza con un título en MAYÚSCULAS
(``CLASE: Cartomante``), sigue con renglones ``Campo: valor`` y termina con la
descripción. ``web/plantillas/cartomante.txt`` es un ejemplo completo.

El archivo es de otra persona: acá solo se lee texto y se arman dicts. Nada de
adentro se ejecuta, y todo pasa después por el esquema del corpus
(``paquete.revisar``). Lo que no se entiende se avisa con el número de renglón.
"""

from __future__ import annotations

import copy
import difflib
import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, ClassVar

from dnd5e_engine.rules.character import FOUNDRY_WEAPON_ID_TO_SLUG
from dnd5e_engine.rules.skills import SKILL_CODE_TO_SLUG
from dnd5e_srd_data.ediciones import GETTERS, como_dict
from dnd5e_srd_data.listas_conjuros import cantidades_conjuros
from dnd5e_srd_data.loader import AssetLoader
from dnd5e_srd_data.nombres import nombres_es

from nat20_bridge.competencias import (
    HERRAMIENTAS_ARTESANO,
    IDIOMAS,
    INSTRUMENTOS,
    JUEGOS,
    OTRAS,
)
from nat20_bridge.fichas import EDICION
from nat20_bridge.fichas import nombre as nombre_es

# ── texto ───────────────────────────────────────────────────────────────────


def normal(texto: str) -> str:
    """Sin tildes, sin mayúsculas y con un solo espacio."""
    sin = "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"\s+", " ", sin).strip()


def slug_de(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normal(nombre)).strip("-")[:80]


_CAR = {
    "str": ("fuerza", "fue"),
    "dex": ("destreza", "des"),
    "con": ("constitucion", "con"),
    "int": ("inteligencia", "int"),
    "wis": ("sabiduria", "sab"),
    "cha": ("carisma", "car"),
}
_CARACTERISTICAS = {alias: code for code, aliases in _CAR.items() for alias in aliases}
_TAMANOS = {
    "diminuto": "tiny",
    "pequeno": "small",
    "mediano": "medium",
    "grande": "large",
    "enorme": "huge",
    "gargantuesco": "gargantuan",
}
_CRIATURAS = {
    "aberracion": "aberration",
    "bestia": "beast",
    "celestial": "celestial",
    "constructo": "construct",
    "automata": "construct",
    "dragon": "dragon",
    "elemental": "elemental",
    "feerico": "fey",
    "infernal": "fiend",
    "demonio": "fiend",
    "diablo": "fiend",
    "gigante": "giant",
    "humanoide": "humanoid",
    "monstruosidad": "monstrosity",
    "cieno": "ooze",
    "planta": "plant",
    "muerto viviente": "undead",
    "no muerto": "undead",
}
_ESCUELAS = {
    "abjuracion": "abj",
    "conjuracion": "con",
    "adivinacion": "div",
    "encantamiento": "enc",
    "evocacion": "evo",
    "ilusion": "ill",
    "ilusionismo": "ill",
    "nigromancia": "nec",
    "transmutacion": "trs",
}
_RAREZAS = {
    "comun": "common",
    "poco comun": "uncommon",
    "infrecuente": "uncommon",
    "raro": "rare",
    "rara": "rare",
    "muy raro": "very_rare",
    "muy rara": "very_rare",
    "legendario": "legendary",
    "legendaria": "legendary",
    "artefacto": "artifact",
}
_PROGRESIONES = {
    "completo": "full",
    "completa": "full",
    "medio": "half",
    "media": "half",
    "mitad": "half",
    "un tercio": "third",
    "tercio": "third",
    "pacto": "pact",
    "no": "none",
    "ninguno": "none",
}
_ARMADURAS = {
    "ligera": "lgt",
    "ligeras": "lgt",
    "intermedia": "med",
    "intermedias": "med",
    "media": "med",
    "medias": "med",
    "pesada": "hvy",
    "pesadas": "hvy",
    "escudo": "shl",
    "escudos": "shl",
}
_AREAS = {
    "esfera": "sphere",
    "cono": "cone",
    "cubo": "cube",
    "cilindro": "cylinder",
    "linea": "line",
}
_DESCANSOS = {
    "descanso corto": "sr",
    "corto": "sr",
    "descanso largo": "lr",
    "largo": "lr",
    "dia": "day",
    "amanecer": "dawn",
}
_ALIAS_DANO = {"rayo": "lightning", "electrico": "lightning", "psiquica": "psychic"}
_ALIAS_HABILIDAD = {
    "arcanos": "arc",
    "arcano": "arc",
    "trato animal": "ani",
    "manejo animal": "ani",
}
_NUMEROS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5}


def _por_nombre(tabla: dict[str, str]) -> dict[str, str]:
    return {normal(v): k for k, v in tabla.items()}


def _habilidades() -> dict[str, str]:
    codigo = {slug: code for code, slug in SKILL_CODE_TO_SLUG.items()}
    out = {normal(n): codigo[s] for s, n in nombres_es().get("skills", {}).items() if s in codigo}
    return {**out, **_ALIAS_HABILIDAD}


def _danos() -> dict[str, str]:
    return {**_por_nombre(nombres_es().get("damage_types", {})), **_ALIAS_DANO}


_HERRAMIENTAS: dict[str, str] = {
    **{normal(v): f"art:{k}" for k, v in HERRAMIENTAS_ARTESANO.items()},
    **{normal(v): f"game:{k}" for k, v in JUEGOS.items()},
    **{normal(v): f"music:{k}" for k, v in INSTRUMENTOS.items()},
    **{normal(v): k for k, v in OTRAS.items()},
    "un juego": "game:*",
    "un instrumento": "music:*",
    "un instrumento musical": "music:*",
    "unas herramientas de artesano": "art:*",
}

# ── bloques ─────────────────────────────────────────────────────────────────

_CATEGORIA = {
    "CLASE": "classes",
    "SUBCLASE": "subclasses",
    "RAZA": "species",
    "ESPECIE": "species",
    "TRASFONDO": "backgrounds",
    "DOTE": "feats",
    "CONJURO": "spells",
    "TRUCO": "spells",
    "OBJETO": "items",
    "ARMA": "items",
    "ARMADURA": "items",
    "MONSTRUO": "monsters",
}
_HIJOS = ("RASGO", "ACCION", "ACCION ADICIONAL", "REACCION", "ACCION LEGENDARIA")
_TITULO = re.compile(
    r"^[#*\s]*([A-ZÁÉÍÓÚÑ]{4,}(?: [A-ZÁÉÍÓÚÑ]{4,})?)"
    r"(?:[ ,(]+(?:de )?nivel (\d{1,3})\)?)?[*\s]*:[*\s]*(.*)$",
    re.I,
)
_CAMPO = re.compile(r"^[-•*\s]*([A-Za-zÁÉÍÓÚÑáéíóúñü ]{2,40}?)[*\s]*:[*\s]*(.*)$")

# Topes para que un archivo raro no trabe la lectura: lo que va antes de los dos
# puntos es corto, y un dato (no la descripción) también.
_MAX_CLAVE = 200
_MAX_DATO = 1000
_MAX_NOMBRE = 200

_COMUNES = {"descripcion", "reglas"}
_CAMPOS: dict[str, set[str]] = {
    "classes": {
        "dado de golpe", "caracteristica principal", "salvaciones", "armaduras", "armas",
        "herramientas", "habilidades", "conjuros", "lista de conjuros", "cuantos conjuros",
        "trucos", "nivel de subclase", "mejoras de caracteristica", "dinero inicial",
    },
    "subclasses": {"de la clase", "conjuros", "lista de conjuros", "cuantos conjuros", "trucos"},
    "species": {
        "tamano", "tipo", "velocidad", "vuelo", "nado", "trepar", "vision en la oscuridad",
        "caracteristicas", "idiomas", "habilidades", "resistencias", "armas", "herramientas",
    },
    "backgrounds": {"habilidades", "herramientas", "idiomas", "caracteristicas", "dote"},
    "feats": {"requisito", "nivel minimo", "repetible"},
    "spells": {
        "nivel", "escuela", "lanzamiento", "tiempo de lanzamiento", "alcance", "componentes",
        "duracion", "ritual", "clases", "ataque", "salvacion", "area", "cura",
        "a niveles superiores",
    },
    "items": {
        "base", "bono", "dano extra", "rareza", "sintonia", "peso", "precio", "ca",
        "bono a salvaciones", "bono a conjuros",
    },
    "monsters": {
        "tamano", "tipo", "alineamiento", "ca", "pg", "puntos de golpe", "velocidad", "vuelo",
        "nado", "trepar", "caracteristicas", "desafio", "salvaciones", "habilidades",
        "resistencias", "inmunidades", "vulnerabilidades", "inmunidad a estados",
        "vision en la oscuridad", "idiomas",
    },
    "rasgo": {"usos", "igual que"},
    "accion": {"ataque", "salvacion", "area", "recarga", "usos por dia", "costo"},
}  # fmt: skip

_MECANICA = (
    ("Ataque", "ataque"),
    ("Salvación", "salvacion"),
    ("Área", "area"),
    ("Cura", "cura"),
    ("A niveles superiores", "a niveles superiores"),
)


@dataclass
class Bloque:
    titulo: str
    nombre: str
    renglon: int
    nivel: int | None = None
    campos: dict[str, tuple[str, int]] = field(default_factory=dict)
    texto: list[str] = field(default_factory=list)
    hijos: list[Bloque] = field(default_factory=list)

    @property
    def categoria(self) -> str:
        if self.titulo in _CATEGORIA:
            return _CATEGORIA[self.titulo]
        return "rasgo" if self.titulo == "RASGO" else "accion"

    def valor(self, *claves: str) -> str | None:
        for clave in claves:
            if clave in self.campos and self.campos[clave][0]:
                return self.campos[clave][0]
        return None

    def renglon_de(self, *claves: str) -> int:
        return next((self.campos[c][1] for c in claves if c in self.campos), self.renglon)

    @property
    def descripcion(self) -> str:
        return re.sub(r"\n{3,}", "\n\n", "\n".join(self.texto)).strip()

    @property
    def descripcion_con_mecanica(self) -> str:
        """La descripción y, debajo, el ataque o la salvación tal como se
        escribieron: la ficha no los muestra por su lado."""
        lineas = [f"{t}: {v}" for t, k in _MECANICA if (v := self.valor(k))]
        return "\n\n".join(x for x in (self.descripcion, "\n".join(lineas)) if x)


@dataclass
class Entrada:
    """Una cosa leída del archivo, todavía sin pasar por el esquema."""

    category: str
    raw: dict[str, Any]
    edicion: str
    extra: dict[str, Any] = field(default_factory=dict)
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    #: Los rasgos se muestran dentro de su clase o raza, no sueltos.
    duenio: str | None = None


class PlantillaError(ValueError):
    """Algo del archivo no se entiende; el mensaje ya está en castellano."""


def _titulo(linea: str) -> tuple[str, int | None, str] | None:
    m = _TITULO.match(linea)
    if m is None:
        return None
    # Mayúsculas a propósito: "Clase: Mago" dentro de un texto no abre nada.
    if m.group(1) != m.group(1).upper():
        return None
    clave = normal(m.group(1)).upper()
    if clave not in _CATEGORIA and clave not in _HIJOS:
        return None
    return clave, int(m.group(2)) if m.group(2) else None, m.group(3).strip(" *")[:_MAX_NOMBRE]


def _campo(bloque: Bloque, linea: str, n: int, avisos: list[str]) -> bool:
    m = _CAMPO.match(linea)
    if m is None:
        return False
    clave = normal(m.group(1))
    conocidos = _CAMPOS[bloque.categoria] | _COMUNES
    if clave in conocidos and clave not in bloque.campos:
        if clave == "descripcion":
            bloque.campos[clave] = ("", n)
            bloque.texto.append(m.group(2).strip())
        else:
            dato = m.group(2).strip(" *")
            if len(dato) > _MAX_DATO:
                avisos.append(f"Renglón {n}: es demasiado largo y se cortó.")
            bloque.campos[clave] = (dato[:_MAX_DATO], n)
        return True
    if not any(bloque.texto):
        parecido = difflib.get_close_matches(clave, conocidos, n=1, cutoff=0.8)
        if parecido and clave not in conocidos:
            avisos.append(
                f"Renglón {n}: «{m.group(1).strip()}» no es un campo. "
                f"¿Quisiste poner «{parecido[0].capitalize()}»? Quedó como texto."
            )
    return False


def leer_bloques(texto: str) -> tuple[dict[str, str], list[Bloque], list[str]]:
    """El encabezado del archivo, sus bloques y los avisos de lectura."""
    cabeza: dict[str, str] = {}
    bloques: list[Bloque] = []
    avisos: list[str] = []
    actual: Bloque | None = None
    for n, cruda in enumerate(texto.splitlines(), 1):
        linea = " ".join(cruda.split())
        # Sin dos puntos cerca del principio no hay título ni dato que buscar.
        con_clave = ":" in linea[:_MAX_CLAVE]
        titulo = _titulo(linea) if con_clave else None
        if titulo is not None:
            clave, nivel, nombre = titulo
            nuevo = Bloque(clave, nombre, n, nivel)
            if clave in _CATEGORIA:
                bloques.append(nuevo)
            elif bloques:
                bloques[-1].hijos.append(nuevo)
            else:
                avisos.append(f"Renglón {n}: «{linea.strip()}» está suelto y no se usó.")
            actual = nuevo
        elif actual is None:
            m = _CAMPO.match(linea) if con_clave else None
            if m is not None:
                cabeza.setdefault(normal(m.group(1)), m.group(2).strip())
        elif not (con_clave and _campo(actual, linea, n, avisos)) and (linea or actual.texto):
            actual.texto.append(linea)
    return cabeza, bloques, avisos


# ── valores ─────────────────────────────────────────────────────────────────


def _lista(texto: str) -> list[str]:
    partes = re.split(r"[,;]| y (?!de )| e (?=i)", texto.strip(" ."))
    return [p.strip(" .") for p in partes if p.strip(" .")]


def _buscar(tabla: Mapping[str, str], texto: str, que: str) -> str:
    clave = normal(texto)
    if clave in tabla:
        return tabla[clave]
    parecidos = difflib.get_close_matches(clave, tabla, n=1, cutoff=0.7)
    pista = f" ¿Quisiste poner «{parecidos[0]}»?" if parecidos else ""
    raise PlantillaError(f"no conozco {que} «{texto}».{pista}")


def _entero(texto: str, que: str) -> int:
    m = re.search(r"-?\d+", texto)
    if m is None:
        raise PlantillaError(f"{que} tiene que ser un número, y dice «{texto}».")
    return int(m.group())


def _con_numeros_normales(texto: str) -> str:
    if re.search(r"\d{8}", texto):
        raise PlantillaError("tiene un número demasiado grande.")
    return texto


def _nivel_personaje(texto: str) -> int:
    n = _entero(texto, "El nivel")
    if not 1 <= n <= 20:
        raise PlantillaError("va de 1 a 20.")
    return n


def _si(texto: str | None) -> bool:
    return texto is not None and normal(texto) not in ("no", "")


def _cantidad(texto: str) -> int | None:
    m = re.match(r"\s*(\d+|un[oa]?|dos|tres|cuatro|cinco)\b", texto, re.I)
    if m is None:
        return None
    return int(m.group(1)) if m.group(1).isdecimal() else _NUMEROS[m.group(1).lower()]


_DADOS = re.compile(r"(\d{1,3})\s*d\s*(\d{1,3})(?:\s*([+-])\s*(\d{1,3}))?", re.I)


def _dados(texto: str) -> list[tuple[int, int, int, str]]:
    """Cada ``2d6+3 fuego`` del texto: cantidad, caras, suma y tipo de daño."""
    danos = _danos()
    out = []
    marcas = list(_DADOS.finditer(texto))
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        resto = normal(texto[m.end() : fin])
        tipo = next((danos[p] for p in re.findall(r"[a-zñ]+", resto) if p in danos), "")
        suma = int(m.group(4) or 0) * (-1 if m.group(3) == "-" else 1)
        out.append((int(m.group(1)), int(m.group(2)), suma, tipo))
    return out


def _parte(n: int, caras: int, suma: int, tipo: str, por_nivel: int | None) -> dict[str, Any]:
    escala = {"formula": "", "mode": "whole" if por_nivel else "", "number": por_nivel or None}
    return {
        "bonus": str(suma) if suma else "",
        "custom": {"enabled": False, "formula": ""},
        "denomination": caras,
        "number": n,
        "scaling": escala,
        "types": [tipo] if tipo else [],
    }


def _estado(texto: str) -> str | None:
    dicho = normal(texto)
    for slug, nombre in nombres_es().get("conditions", {}).items():
        raiz = re.sub(r"[oa]$", "", normal(nombre))
        if re.search(rf"\b{raiz}[oa]?\b", dicho):
            return str(slug)
    return None


# ── armado ──────────────────────────────────────────────────────────────────


def _trait(ident: str, grants: list[str], eleccion: tuple[int, list[str]] | None = None,
           restriccion: str = "") -> dict[str, Any]:  # fmt: skip
    choices = [{"count": eleccion[0], "pool": eleccion[1]}] if eleccion else []
    return {
        "id": ident,
        "type": "Trait",
        "level": 1,
        "class_restriction": restriccion,
        "configuration": {
            "allowReplacements": False,
            "choices": choices,
            "grants": grants,
            "mode": "default",
        },
        "value": {"chosen": []},
    }


def _mejora(
    ident: str, nivel: int, fijos: dict[str, int], puntos: int, tope: int
) -> dict[str, Any]:
    return {
        "id": ident,
        "type": "AbilityScoreImprovement",
        "level": nivel,
        "configuration": {
            "cap": tope,
            "fixed": {c: fijos.get(c, 0) for c in _CAR},
            "locked": [],
            "points": puntos,
        },
    }


def _nivel_conjuro(texto: str) -> int:
    if "truco" in normal(texto):
        return 0
    n = _entero(texto, "El nivel")
    if not 0 <= n <= 9:
        raise PlantillaError("va de 0 (truco) a 9.")
    return n


def _tiempo(texto: str) -> dict[str, Any]:
    t = normal(texto)
    unidad = next(
        (u for k, u in (("adicional", "bonus"), ("reaccion", "reaction"),
                        ("accion", "action"), ("minuto", "minute"), ("hora", "hour"))
         if k in t), None,
    )  # fmt: skip
    if unidad is None:
        raise PlantillaError("tiene que ser acción, acción adicional, reacción, minutos u horas.")
    return {"unit": unidad, "value": _cantidad(texto) or 1}


def _alcance(texto: str) -> dict[str, Any]:
    t = normal(texto)
    if "toque" in t:
        return {"units": "touch"}
    if "lanzador" in t or "personal" in t or "uno mismo" in t:
        return {"units": "self"}
    if "vista" in t or "ilimitado" in t:
        return {"units": "spec", "special": texto}
    return {"units": "mi" if "milla" in t else "ft", "value": _entero(texto, "El alcance")}


def _duracion(texto: str) -> dict[str, Any]:
    t = normal(texto)
    if "instantane" in t:
        return {"units": "inst"}
    if "disip" in t:
        return {"units": "disp"}
    for k, u in (("asalto", "round"), ("ronda", "round"), ("turno", "round"),
                 ("minuto", "minute"), ("hora", "hour"), ("dia", "day")):  # fmt: skip
        if k in t:
            m = re.search(r"\d+", t)
            return {"units": u, "value": int(m.group()) if m else 1}
    raise PlantillaError("tiene que ser instantánea, o decir asaltos, minutos, horas o días.")


def _dano_extra(texto: str) -> list[dict[str, str]]:
    dados = _dados(texto)
    if not dados or any(not d[3] for d in dados):
        raise PlantillaError("se escribe «1d6 fuego».")
    return [
        {"dice": f"{n}d{c}" + (f"{s:+d}" if s else ""), "damage_type": t} for n, c, s, t in dados
    ]


def _decimal(texto: str) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", texto)
    if m is None:
        raise PlantillaError(f"tiene que ser un número, y dice «{texto}».")
    return float(m.group().replace(",", "."))


def _puntajes(texto: str) -> dict[str, int]:
    out = {}
    for nombre, valor in re.findall(r"([A-Za-zñáéíóú]+)\s*:?\s*(\d+)", texto):
        out[_buscar(_CARACTERISTICAS, nombre, "la característica")] = int(valor)
    faltan = [c for c in _CAR if c not in out]
    if faltan:
        raise PlantillaError("van las seis: «Fue 10, Des 14, Con 12, Int 8, Sab 10, Car 6».")
    return out


def _puntos_de_golpe(texto: str) -> tuple[int, str]:
    dados = _DADOS.search(texto)
    solo = re.match(r"\s*(\d+)(?!\s*d)", texto, re.I)
    if solo is None and dados is None:
        raise PlantillaError("se escribe «22 (4d8+4)».")
    formula = re.sub(r"\s+", "", dados.group()).lower() if dados else ""
    if solo is not None:
        return int(solo.group(1)), formula or solo.group(1)
    assert dados is not None
    suma = int(dados.group(4) or 0) * (-1 if dados.group(3) == "-" else 1)
    media = int(dados.group(1)) * (int(dados.group(2)) + 1) // 2 + suma
    return max(1, media), formula


def _desafio(texto: str) -> float:
    m = re.search(r"(\d+)\s*/\s*(\d+)", texto)
    if m and int(m.group(2)):
        return int(m.group(1)) / int(m.group(2))
    return float(_entero(texto, "El desafío"))


def _bonos(tabla: Mapping[str, str]) -> Callable[[str], dict[str, int]]:
    def leer(texto: str) -> dict[str, int]:
        out = {}
        for parte in _lista(texto):
            m = re.match(r"(.+?)\s*([+-]?\d+)$", parte)
            if m is None:
                raise PlantillaError(f"a «{parte}» le falta el bono: «Sigilo +6».")
            out[_buscar(tabla, m.group(1), "eso")] = int(m.group(2))
        return out

    return leer


class Lector:
    """Convierte los bloques de un archivo en entradas del corpus."""

    def __init__(self, loaders: dict[str, AssetLoader], edicion: str) -> None:
        self._loaders = loaders
        self.edicion_por_defecto = edicion
        self.edicion = edicion
        self.entradas: list[Entrada] = []
        self.avisos: list[str] = []
        self._propios: dict[str, dict[str, str]] = {}
        self._indices: dict[tuple[str, str], dict[str, str]] = {}
        self._e = Entrada("", {}, edicion)
        self._actual = ""

    # -- contexto

    @property
    def loader(self) -> AssetLoader:
        return self._loaders["2014" if self.edicion == "2014" else "2024"]

    def _edicion_de(self, texto: str | None) -> str:
        if not texto:
            return self.edicion_por_defecto
        t = normal(texto)
        if "amba" in t or ("2014" in t and "2024" in t):
            return "ambas"
        for ed in ("2014", "2024"):
            if ed in t:
                return ed
        raise PlantillaError(f"«Reglas» tiene que ser 2014, 2024 o ambas, y dice «{texto}».")

    def _indice(self, categoria: str) -> dict[str, str]:
        """Nombre normalizado -> slug de lo que ya existe en estas reglas."""
        clave = (self.edicion, categoria)
        if clave not in self._indices:
            es = nombres_es().get(categoria, {})
            EDICION.set("2014" if self.edicion == "2014" else "2024")
            indice: dict[str, str] = {}
            for slug in self.loader.list_slugs(categoria):  # type: ignore[arg-type]
                doc = getattr(self.loader, GETTERS[categoria])(slug)
                if doc is None:
                    continue
                nombres = [nombre_es(categoria, slug, doc.name), es.get(slug, ""), doc.name]
                nombres.append(slug.replace("-", " "))
                # Lo cargado a mano se llama "Rapier (Estoque)".
                nombres += [*re.findall(r"\(([^)]*)\)", doc.name), doc.name.split(" (")[0]]
                for nombre in nombres:
                    if nombre:
                        indice.setdefault(normal(nombre), slug)
            self._indices[clave] = indice
        return self._indices[clave]

    def _slug(self, categoria: str, nombre: str, que: str) -> str:
        propios = self._propios.get(categoria, {})
        if normal(nombre) in propios:
            return propios[normal(nombre)]
        return _buscar(self._indice(categoria), nombre, que)

    def _procedencia(self) -> dict[str, Any]:
        version = {"2014": ["5.1"], "2024": ["5.2"]}.get(self.edicion, ["5.1", "5.2"])
        return {
            "source": "homebrew",
            "source_url": "nat20:archivo",
            "ingest_date": datetime.now(UTC).date().isoformat(),
            "ingest_version": "contenido-propio",
            "srd_version": version,
            "license_tag": "uso-personal",
        }

    def _base(self, b: Bloque, slug: str) -> dict[str, Any]:
        return {
            "slug": slug,
            "name": b.nombre,
            "description": b.descripcion,
            "provenance": self._procedencia(),
            "review": {},
        }

    def _leer(self, b: Bloque, claves: tuple[str, ...], leer: Callable[[str], Any],
              si_falta: Any = None, *, obligatorio: bool = False) -> Any:  # fmt: skip
        """El campo ya interpretado. Si está mal o falta, lo anota con su
        renglón y sigue: así se ven todos los errores juntos."""
        texto = b.valor(*claves)
        if texto is None:
            if obligatorio:
                self._e.errores.append(
                    f"Renglón {b.renglon}: a «{b.nombre}» le falta «{claves[0].capitalize()}»."
                )
            return si_falta
        try:
            return leer(_con_numeros_normales(texto))
        except PlantillaError as exc:
            campo = next(c for c in claves if b.campos.get(c, ("",))[0])
            self._e.errores.append(
                f"Renglón {b.renglon_de(*claves)}, «{campo.capitalize()}»: {exc}"
            )
            return si_falta

    # -- lectura de listas

    def _caracteristicas(self, texto: str) -> list[str]:
        return [_buscar(_CARACTERISTICAS, x, "la característica") for x in _lista(texto)]

    def _armas(self, texto: str) -> list[str]:
        out = []
        a_foundry = {v: k for k, v in FOUNDRY_WEAPON_ID_TO_SLUG.items()}
        for nombre in _lista(texto):
            n = re.sub(r"^armas? ", "", normal(nombre))
            if n in ("sencillas", "simples"):
                out.append("weapon:sim")
            elif n == "marciales":
                out.append("weapon:mar")
            elif n not in ("ninguna", "no"):
                slug = self._slug("items", nombre, "el arma")
                arma = self.loader.get_weapon(slug)
                if arma is None:
                    raise PlantillaError(f"«{nombre}» no es un arma.")
                grupo = "sim" if arma.weapon_category.startswith("simple") else "mar"
                out.append(f"weapon:{grupo}:{a_foundry.get(slug, slug)}")
        return out

    def _grants_de(
        self, tabla: dict[str, str], prefijo: str, que: str
    ) -> Callable[[str], list[str]]:
        def leer(texto: str) -> list[str]:
            if normal(texto) in ("no", "ninguna", "ninguno"):
                return []
            return [prefijo + _buscar(tabla, x, que) for x in _lista(texto)]

        return leer

    def _habilidades(self, texto: str) -> tuple[list[str], tuple[int, list[str]] | None]:
        """``Sigilo, Engaño`` son fijas; ``2 entre Sigilo, Engaño, Historia``
        y ``2 a elección`` las elige el jugador."""
        tabla = _habilidades()
        n = _cantidad(texto)
        if n is None:
            return [f"skills:{_buscar(tabla, x, 'la habilidad')}" for x in _lista(texto)], None
        m = re.search(r"\b(?:entre|de)\b:?\s*(.+)$", texto, re.I)
        if m is None or re.search(r"elecci[oó]n|cualquier", texto, re.I):
            return [], (n, ["skills:*"])
        pool = [f"skills:{_buscar(tabla, x, 'la habilidad')}" for x in _lista(m.group(1))]
        if len(pool) < n:
            raise PlantillaError(f"hay que elegir {n} y solo hay {len(pool)} para elegir.")
        return [], (n, pool)

    def _usos(self, texto: str) -> dict[str, Any]:
        m = re.match(r"(.+?)\s+(?:por|cada|al)\s+(.+)$", normal(texto).strip(" ."))
        if m is None:
            raise PlantillaError(
                "se escribe «2 por descanso largo», «Carisma por descanso corto» o "
                "«competencia por descanso largo»."
            )
        cuanto, cuando = m.group(1), re.sub(r"^un ", "", m.group(2))
        periodo = _buscar(_DESCANSOS, cuando, "el descanso")
        cuanto = re.sub(r"^(modificador de|bono de|bonificador (de|por)) ", "", cuanto)
        if cuanto.split()[0].isdecimal():
            maximo = str(int(cuanto.split()[0]))
        elif cuanto in _CARACTERISTICAS:
            maximo = f"max(1,@abilities.{_CARACTERISTICAS[cuanto]}.mod)"
        elif cuanto == "competencia":
            maximo = "@prof"
        elif cuanto == "nivel" and self._e.category == "classes":
            maximo = f"@classes.{self._actual}.levels"
        else:
            raise PlantillaError(f"no entiendo cuántos usos son «{cuanto}».")
        return {"max": maximo, "spent": 0, "recovery": [{"period": periodo, "type": "recoverAll"}]}

    # -- clases, subclases y razas

    def _rasgos(self, b: Bloque, slug: str, tipo: str) -> list[dict[str, Any]]:
        """Crea los rasgos del bloque y devuelve las referencias con su nivel."""
        refs = []
        vistos: set[str] = set()
        for hijo in b.hijos:
            if hijo.titulo != "RASGO":
                self._e.errores.append(
                    f"Renglón {hijo.renglon}: «{hijo.titulo.capitalize()}» solo va en un monstruo."
                )
                continue
            nivel = 0 if tipo == "species_trait" else hijo.nivel
            if nivel is None:
                self._e.errores.append(
                    f"Renglón {hijo.renglon}: falta el nivel. Se escribe "
                    f"«RASGO nivel 3: {hijo.nombre}»."
                )
                continue
            if not (tipo == "species_trait" or 1 <= nivel <= 20):
                self._e.errores.append(f"Renglón {hijo.renglon}: el nivel va de 1 a 20.")
                continue
            rasgo = self._rasgo(hijo, slug, tipo, vistos)
            if rasgo is not None:
                refs.append({"ref_type": "feature", "slug": rasgo, "level": nivel})
        return refs

    def _rasgo(self, hijo: Bloque, duenio: str, tipo: str, vistos: set[str]) -> str | None:
        igual = hijo.valor("igual que")
        if igual is None and normal(hijo.nombre) == "ataque adicional":
            igual = "Ataque adicional"  # el motor lo aplica solo si es el oficial
        if igual is not None:
            try:
                return "extra-attack" if normal(igual) == "ataque adicional" else (
                    _buscar(self._indice("features"), igual, "el rasgo oficial")
                )  # fmt: skip
            except PlantillaError as exc:
                self._e.errores.append(f"Renglón {hijo.renglon_de('igual que')}: {exc}")
                return None
        if not slug_de(hijo.nombre):
            self._e.errores.append(f"Renglón {hijo.renglon}: al rasgo le falta el nombre.")
            return None
        slug = f"{duenio}-{slug_de(hijo.nombre)}"
        if slug in vistos:  # el mismo rasgo que mejora en otro nivel
            slug = f"{slug}-{hijo.nivel or len(vistos)}"
        vistos.add(slug)
        raw = self._base(hijo, slug) | {
            "feature_type": tipo,
            "source_slug": duenio,
            "uses": self._leer(hijo, ("usos",), self._usos),
        }
        self.entradas.append(Entrada("features", raw, self.edicion, duenio=duenio))
        return slug

    def _lanzador(self, b: Bloque) -> dict[str, Any]:
        """``Conjuros: completo con Carisma``."""

        def leer(texto: str) -> dict[str, Any]:
            m = re.match(r"(.+?)(?: lanzador)?(?: con (\w+))?$", normal(texto).strip(" ."))
            if m is None:
                raise PlantillaError("se escribe «completo con Carisma».")
            prog = _buscar(_PROGRESIONES, m.group(1), "el tipo de lanzador")
            if prog == "none":
                return {"ability": "", "progression": "none"}
            if m.group(2) is None:
                raise PlantillaError("falta con qué característica: «completo con Carisma».")
            car = _buscar(_CARACTERISTICAS, m.group(2), "la característica")
            return {"ability": car, "progression": prog}

        nada = {"ability": "", "progression": "none"}
        bloque: dict[str, Any] = self._leer(b, ("conjuros",), leer, nada)
        return bloque

    _MODELO: ClassVar = {
        "full": "cleric",
        "half": "paladin",
        "third": "eldritch-knight",
        "pact": "warlock",
    }

    def _cuantos_conjuros(self, b: Bloque, prog: str) -> dict[str, Any]:
        """Las tablas de trucos y conjuros: copiadas de una clase oficial."""
        ed = "2014" if self.edicion == "2014" else "2024"
        tablas = cantidades_conjuros(ed)

        def modelo(texto: str) -> dict[str, Any]:
            clase = self._slug(
                "classes", re.sub(r"^como (el |la |un )?", "", normal(texto)), "la clase"
            )
            if clase not in tablas:
                raise PlantillaError(f"«{texto}» no lanza conjuros.")
            return dict(tablas[clase])

        def trucos(texto: str) -> list[int]:
            nums = [int(x) for x in re.findall(r"\d+", texto)]
            if len(nums) == 1:
                return nums * 20
            if len(nums) != 20:
                raise PlantillaError(f"va un número, o 20 (uno por nivel), y hay {len(nums)}.")
            return nums

        por_defecto = tablas.get(self._MODELO[prog]) or tablas["cleric"]
        tabla = self._leer(b, ("cuantos conjuros",), modelo) or dict(por_defecto)
        if b.valor("cuantos conjuros") is None:
            self._e.avisos.append(
                "No dice cuántos conjuros tiene. Le puse los de una clase parecida; para "
                "cambiarlo agregá, por ejemplo, «Cuántos conjuros: como Bardo»."
            )
        tabla.pop("lista", None)
        lista = self._leer(
            b, ("lista de conjuros",),
            lambda t: (
                None if normal(t) in ("propia", "la suya") else self._slug("classes", t, "la clase")
            ),
        )  # fmt: skip
        if lista:
            tabla["lista"] = lista
        tabla["trucos"] = self._leer(b, ("trucos",), trucos, tabla["trucos"])
        return {"conjuros": tabla}

    def _clase(self, b: Bloque, slug: str) -> dict[str, Any]:
        def dado(texto: str) -> str:
            caras = _entero(re.sub(r"^\s*1?\s*d", "", texto, flags=re.I), "El dado de golpe")
            if caras not in (6, 8, 10, 12):
                raise PlantillaError("tiene que ser d6, d8, d10 o d12.")
            return f"d{caras}"

        def niveles(texto: str) -> list[int]:
            return [int(x) for x in re.findall(r"\d+", texto) if 1 <= int(x) <= 20]

        salvaciones = self._leer(b, ("salvaciones",), self._caracteristicas, [], obligatorio=True)
        fijas, elegir = self._leer(b, ("habilidades",), self._habilidades, ([], None))
        armaduras = self._grants_de(_ARMADURAS, "armor:", "la armadura")
        herramientas = self._grants_de(_HERRAMIENTAS, "tool:", "la herramienta")
        magia = self._lanzador(b)
        if magia["progression"] != "none":
            self._e.extra = self._cuantos_conjuros(b, magia["progression"])
        nivel_sub = self._leer(b, ("nivel de subclase",), _nivel_personaje, 3)
        mejoras = self._leer(b, ("mejoras de caracteristica",), niveles, [4, 8, 12, 16, 19])
        principal = self._leer(b, ("caracteristica principal",), self._caracteristicas, [])
        avance = [
            {"id": "hbpuntosdegolpe", "type": "HitPoints", "title": "Hit Points"},
            _trait("hbarmaduras", self._leer(b, ("armaduras",), armaduras, [])),
            _trait("hbarmas", self._leer(b, ("armas",), self._armas, []), restriccion="primary"),
            _trait("hbherramientas", self._leer(b, ("herramientas",), herramientas, [])),
            _trait("hbsalvaciones", [f"saves:{c}" for c in salvaciones], restriccion="primary"),
            _trait("hbhabilidades", fijas, elegir, "primary"),
            {"id": "hbsubclase", "type": "Subclass", "level": nivel_sub, "title": "Subclase"},
            *(_mejora(f"hbmejora{n}", n, {}, 2, 2) for n in mejoras),
        ]
        return {
            "identifier": slug,
            "hit_die": self._leer(b, ("dado de golpe",), dado, "d8", obligatorio=True),
            "primary_ability": {"all": False, "value": principal},
            "spellcasting": magia,
            "saving_throws": salvaciones,
            "wealth": b.valor("dinero inicial") or "",
            "advancement": avance,
            "granted_features": self._rasgos(b, slug, "class_feature"),
        }

    def _subclase(self, b: Bloque, slug: str) -> dict[str, Any]:
        clase = self._leer(
            b,
            ("de la clase",),
            lambda t: self._slug("classes", t, "la clase"),
            "",
            obligatorio=True,
        )
        magia = self._lanzador(b)
        if magia["progression"] != "none":
            self._e.extra = self._cuantos_conjuros(b, magia["progression"])
        return {
            "identifier": slug,
            "class_identifier": clase,
            "spellcasting": magia,
            "granted_features": self._rasgos(b, slug, "subclass_feature"),
        }

    def _mejora_raza(self, texto: str) -> dict[str, Any]:
        """``+2 Carisma, +1 Destreza`` y ``+1 a 2 a elección``."""
        fijos: dict[str, int] = {}
        puntos, tope = 0, 1
        for parte in _lista(texto):
            m = re.match(r"\+?\s*(\d)\s*(?:a|en|de)?\s*(.+)$", normal(parte))
            if m is None:
                raise PlantillaError(f"no entiendo «{parte}». Se escribe «+2 Carisma».")
            suma, resto = int(m.group(1)), m.group(2)
            if "eleccion" in resto or "cualquier" in resto or resto.startswith("otra"):
                puntos += suma * (_cantidad(resto) or 1)
                tope = max(tope, suma)
            else:
                car = _buscar(_CARACTERISTICAS, resto, "la característica")
                fijos[car] = fijos.get(car, 0) + suma
        return _mejora("hbraza", 0, fijos, puntos, tope)

    def _movimiento(self, b: Bloque) -> dict[str, Any]:
        def pies(texto: str) -> int:
            return _entero(texto, "La velocidad")

        out = {"walk": self._leer(b, ("velocidad",), pies, 30)}
        for campo, clave in (("vuelo", "fly"), ("nado", "swim"), ("trepar", "climb")):
            valor = self._leer(b, (campo,), pies)
            if valor is not None:
                out[clave] = valor
        return out

    def _raza(self, b: Bloque, slug: str) -> dict[str, Any]:
        fijas, elegir = self._leer(b, ("habilidades",), self._habilidades, ([], None))
        dr = self._leer(b, ("resistencias",), self._grants_de(_danos(), "dr:", "el daño"), [])
        armas = self._leer(b, ("armas",), self._armas, [])
        herramientas = self._leer(
            b, ("herramientas",), self._grants_de(_HERRAMIENTAS, "tool:", "la herramienta"), []
        )
        idiomas, a_eleccion = self._leer(b, ("idiomas",), self._idiomas, (["common"], 0))
        avance = [
            {
                **_trait("hbcompetencias", [*fijas, *dr, *armas, *herramientas], elegir),
                "level": 0,
            }
        ]
        if a_eleccion:
            grants = [f"languages:standard:{i}" for i in idiomas]
            avance.append(
                {**_trait("hbidiomas", grants, (a_eleccion, ["languages:*"])), "level": 0}
            )
        mejora = self._leer(b, ("caracteristicas",), self._mejora_raza)
        if mejora is not None:
            avance.append(mejora)
            if self.edicion != "2014":
                self._e.avisos.append(
                    "En las reglas 2024 las características las sube el trasfondo, no la raza."
                )
        vision = self._leer(b, ("vision en la oscuridad",), lambda t: _entero(t, "La visión"))
        return {
            "creature_type": {
                "value": self._leer(
                    b,
                    ("tipo",),
                    lambda t: _buscar(_CRIATURAS, t, "el tipo de criatura"),
                    "humanoid",
                )
            },
            "size": self._leer(
                b, ("tamano",), lambda t: _buscar(_TAMANOS, t, "el tamaño"), "medium"
            ),
            "movement": self._movimiento(b),
            "senses": {"darkvision": vision},
            "languages": idiomas,
            "trait_grants": dr,
            "advancement": avance,
            "granted_features": self._rasgos(b, slug, "species_trait"),
        }

    def _idiomas(self, texto: str) -> tuple[list[str], int]:
        tabla = _por_nombre(IDIOMAS)
        fijos, a_eleccion = [], 0
        for parte in _lista(texto):
            if re.search(r"elecci[oó]n|cualquier|otro", parte, re.I):
                a_eleccion += _cantidad(parte) or 1
            else:
                fijos.append(_buscar(tabla, parte, "el idioma"))
        return fijos, a_eleccion

    # -- trasfondos y dotes

    def _trasfondo(self, b: Bloque, _slug: str) -> dict[str, Any]:
        fijas, elegir = self._leer(b, ("habilidades",), self._habilidades, ([], None))
        if elegir is not None:
            self._e.errores.append(
                f"Renglón {b.renglon_de('habilidades')}: las habilidades de un trasfondo son "
                "fijas. Poné cuáles da."
            )
        idiomas, a_eleccion = self._leer(b, ("idiomas",), self._idiomas, ([], 0))
        cars = self._leer(b, ("caracteristicas",), self._caracteristicas, [])
        dote = self._leer(b, ("dote",), lambda t: self._slug("feats", t, "la dote"), "")
        partes = [b.descripcion]
        partes += [f"{h.nombre}. {h.descripcion}" for h in b.hijos if h.titulo == "RASGO"]
        if a_eleccion:
            # La hoja lee de acá cuántos idiomas ofrecer (competencias.py).
            partes.append(f"Idiomas: {a_eleccion} a elección.")
        opciones = {"options": cars, "cap": 2 if cars else 0, "points": 3 if cars else 0}
        return {
            "description": "\n\n".join(p for p in partes if p),
            "ability_options": opciones,
            "skill_proficiencies": [s.removeprefix("skills:") for s in fijas],
            "tool_proficiencies": self._leer(
                b, ("herramientas",), self._grants_de(_HERRAMIENTAS, "", "la herramienta"), []
            ),
            "languages": idiomas,
            "starting_feat_slug": dote,
        }

    def _dote(self, b: Bloque, _slug: str) -> dict[str, Any]:
        nivel = self._leer(b, ("nivel minimo",), lambda t: _entero(t, "El nivel mínimo"))
        requisito = b.valor("requisito")
        pide = nivel is not None or requisito is not None
        partes = [b.descripcion]
        partes += [f"{h.nombre}. {h.descripcion}" for h in b.hijos if h.titulo == "RASGO"]
        return {
            "description": "\n\n".join(p for p in partes if p),
            "category": "general",
            "prerequisites": [{"level": nivel, "requirement": requisito or ""}] if pide else [],
            "repeatable": _si(b.valor("repetible")),
        }

    # -- conjuros

    def _actividad(self, molde: str, **cambios: Any) -> dict[str, Any]:
        """Una actividad con la forma que resuelve el motor, sacada de un
        conjuro del SRD y con sus números cambiados."""
        spell = self._loaders["2014"].get_spell(molde)
        assert spell is not None
        act = copy.deepcopy(como_dict(spell)["activities"][0])
        act.update({"effects": [], "applied_effects": [], "name": ""} | cambios)
        return dict(act)

    def _activacion(self, tipo: str) -> dict[str, Any]:
        return {"type": tipo, "value": None, "condition": ""}

    def _act_salvacion(
        self, texto: str, area: tuple[str, int] | None, activacion: str, efectos: list[Any],
        nombre: str, por_nivel: int | None = None,
    ) -> dict[str, Any]:  # fmt: skip
        """``Destreza, 8d6 fuego, mitad`` (y ``CD 13`` en un monstruo)."""
        primera = re.match(r"[a-zñ]+", normal(texto))
        car = _buscar(_CARACTERISTICAS, primera.group() if primera else texto, "la característica")
        partes = [_parte(*d, por_nivel) for d in _dados(texto)]
        if any(not p["types"] for p in partes):
            raise PlantillaError("falta el tipo de daño: «8d6 fuego».")
        cd = re.search(r"\bCD\s*(\d+)", texto, re.I)
        act = self._actividad(
            "fireball",
            activation=self._activacion(activacion),
            damage={"on_save": "half" if "mitad" in normal(texto) else "none", "parts": partes},
        )
        act["save"] = {
            "ability": [car],
            "dc": {"calculation": "", "formula": cd.group(1)}
            if cd
            else {"calculation": "spellcasting", "formula": ""},
        }
        if area is None:
            act["target"]["template"].update({"type": "", "size": "", "units": ""})
            act["target"]["affects"].update({"count": "1", "type": "creature"})
        else:
            act["target"]["template"].update({"type": area[0], "size": str(area[1])})
        estado = _estado(texto)
        if estado is not None:
            act["effects"] = [{"id": "hbestado00000000", "on_save": False}]
            efectos.append(
                {
                    "id": "hbestado00000000",
                    "name": nombre,
                    "statuses": [estado],
                    "disabled": True,
                    "transfer": False,
                }
            )
        return act

    def _area(self, texto: str) -> tuple[str, int]:
        forma = next((v for k, v in _AREAS.items() if k in normal(texto)), None)
        if forma is None:
            raise PlantillaError("se escribe «esfera de 20 pies», «cono de 15 pies»…")
        return forma, _entero(texto, "El tamaño del área")

    def _mecanica(self, b: Bloque, nivel: int, activacion: str) -> tuple[list[Any], list[Any]]:
        def suma(texto: str) -> int:
            dados = _dados(texto)
            if not dados:
                raise PlantillaError("se escribe «+1d6» (lo que suma por nivel de espacio).")
            return dados[0][0]

        por_nivel = 1 if nivel == 0 else self._leer(b, ("a niveles superiores",), suma)
        area = self._leer(b, ("area",), self._area)
        actividades: list[Any] = []
        efectos: list[Any] = []

        def ataque(texto: str) -> dict[str, Any]:
            dados = _dados(texto)
            if not dados or any(not d[3] for d in dados):
                raise PlantillaError("se escribe «a distancia, 1d10 fuego».")
            act = self._actividad("fire-bolt", activation=self._activacion(activacion))
            act["attack"]["type"]["value"] = "melee" if "cuerpo" in normal(texto) else "ranged"
            act["damage"]["parts"] = [_parte(*d, por_nivel) for d in dados]
            return act

        def salvacion(texto: str) -> dict[str, Any]:
            return self._act_salvacion(texto, area, activacion, efectos, b.nombre, por_nivel)

        def cura(texto: str) -> dict[str, Any]:
            dados = _dados(texto)
            if not dados:
                raise PlantillaError("se escribe «1d8».")
            act = self._actividad("cure-wounds", activation=self._activacion(activacion))
            n, caras, _, _ = dados[0]
            act["healing"].update(_parte(n, caras, 0, "", por_nivel) | {"types": ["healing"]})
            act["healing"]["bonus"] = "@mod"
            return act

        for campo, leer in (("ataque", ataque), ("salvacion", salvacion), ("cura", cura)):
            act = self._leer(b, (campo,), leer)
            if act is not None:
                actividades.append(act)
        return actividades, efectos

    def _conjuro(self, b: Bloque, _slug: str) -> dict[str, Any]:
        def clases(texto: str) -> list[str]:
            return [self._slug("classes", x, "la clase") for x in _lista(texto)]

        truco = b.titulo == "TRUCO"
        n = 0 if truco else self._leer(b, ("nivel",), _nivel_conjuro, 1, obligatorio=True)
        lanza = self._leer(
            b, ("lanzamiento", "tiempo de lanzamiento"), _tiempo, {"unit": "action", "value": 1}
        )
        dura = b.valor("duracion") or "instantánea"
        comp = b.valor("componentes") or "V, S"
        material = re.search(r"\(([^)]*)\)", comp)
        actividades, efectos = self._mecanica(b, n, lanza["unit"])
        self._e.extra = {"clases": self._leer(b, ("clases",), clases, [])}
        if b.valor("clases") is None:
            self._e.avisos.append("No dice de qué clases es: no va a salir en ninguna lista.")
        return {
            "description": b.descripcion_con_mecanica,
            "level": n,
            "school": self._leer(
                b,
                ("escuela",),
                lambda t: _buscar(_ESCUELAS, t, "la escuela"),
                "evo",
                obligatorio=True,
            ),
            "components": sorted(set(re.findall(r"[VSM]", re.sub(r"\([^)]*\)", "", comp).upper()))),
            "ritual": _si(b.valor("ritual")),
            "concentration": "concentra" in normal(dura),
            "casting_time": lanza,
            "range": self._leer(b, ("alcance",), _alcance, {"units": "self"}, obligatorio=True),
            "duration": self._leer(b, ("duracion",), _duracion, {"units": "inst"}),
            "materials": {"value": material.group(1) if material else ""},
            "activities": actividades,
            "passive_effects": efectos,
        }

    # -- objetos

    def _bonos_objeto(self, b: Bloque) -> list[dict[str, Any]]:
        cambios = []
        for campo, claves in (
            ("ca", ("system.attributes.ac.bonus",)),
            ("bono a salvaciones", ("system.bonuses.abilities.save",)),
            ("bono a conjuros", ("system.bonuses.msak.attack", "system.bonuses.rsak.attack",
                                 "system.bonuses.spell.dc")),
        ):  # fmt: skip
            n = self._leer(b, (campo,), lambda t: _entero(t, "El bono"))
            if n:
                cambios += [{"key": k, "mode": 2, "value": f"{n:+d}"} for k in claves]
        return cambios

    def _base_objeto(self, b: Bloque) -> dict[str, Any]:
        def base(texto: str) -> dict[str, Any]:
            item = self.loader.get_item(self._slug("items", texto, "el objeto"))
            if item is None:
                raise PlantillaError(f"no encontré «{texto}» en estas reglas.")
            return como_dict(item)

        necesita = b.titulo in ("ARMA", "ARMADURA")
        raw = self._leer(b, ("base",), base, None, obligatorio=necesita)
        if raw is None:
            raw = {"item_kind": "magic_item", "weight": 0, "cost_gp": None, "rarity": "common"}
        for propio in ("slug", "name", "description", "provenance", "review"):
            raw.pop(propio, None)
        espera = {"ARMA": "weapon", "ARMADURA": "armor"}.get(b.titulo)
        if espera and raw["item_kind"] not in (espera, "magic_item"):
            self._e.errores.append(
                f"Renglón {b.renglon_de('base')}: la base no es un {b.titulo.lower()}."
            )
        return dict(raw)

    def _objeto(self, b: Bloque, slug: str) -> dict[str, Any]:
        raw = self._base_objeto(b)
        bono = self._leer(b, ("bono",), lambda t: _entero(t, "El bono"), 0)
        if raw["item_kind"] in ("weapon", "armor"):
            raw["magical_bonus"] = max(raw.get("magical_bonus", 0), bono)
            raw["magical"] = raw.get("magical", False) or bono > 0 or b.valor("rareza") is not None
        elif bono:
            self._e.avisos.append("«Bono» solo cuenta en armas y armaduras (con «Base»).")

        dano = self._leer(b, ("dano extra",), _dano_extra)
        if dano and raw["item_kind"] == "weapon":
            raw["damage_parts"] = [*raw["damage_parts"], *dano]
        cambios = self._bonos_objeto(b)
        if cambios:
            efecto = {"id": slug_de(slug)[:16], "name": b.nombre, "changes": cambios}
            raw["passive_effects"] = [*raw.get("passive_effects", []), efecto]
        raw["rarity"] = self._leer(
            b, ("rareza",), lambda t: _buscar(_RAREZAS, t, "la rareza"), raw["rarity"]
        )
        raw["requires_attunement"] = _si(b.valor("sintonia"))
        raw["weight"] = self._leer(b, ("peso",), _decimal, raw["weight"])
        raw["cost_gp"] = self._leer(b, ("precio",), _decimal, raw["cost_gp"])
        return raw

    # -- monstruos

    def _accion(self, h: Bloque, slug: str, efectos: list[Any]) -> dict[str, Any]:
        tipo = {
            "RASGO": "special",
            "ACCION ADICIONAL": "bonus_action",
            "REACCION": "reaction",
            "ACCION LEGENDARIA": "legendary",
        }.get(h.titulo, "action")
        activa = {"bonus_action": "bonus", "reaction": "reaction"}.get(tipo, "action")

        def ataque(texto: str) -> dict[str, Any]:
            bono = re.search(r"\+\s*(\d+)", texto)
            dados = _dados(texto)
            if bono is None or not dados or any(not d[3] for d in dados):
                raise PlantillaError(
                    "se escribe «cuerpo a cuerpo +4, alcance 5 pies, 1d6+2 cortante»."
                )
            lejos = "distancia" in normal(texto)
            pies = re.search(r"(\d+)(?:/\d+)?\s*pies", texto)
            act = self._actividad("fire-bolt", activation=self._activacion(activa))
            act["attack"].update({"flat": True, "bonus": bono.group(1), "ability": ""})
            act["attack"]["type"] = {
                "value": "ranged" if lejos else "melee",
                "classification": "weapon",
            }
            act["damage"] = {"include_base": False, "parts": [_parte(*d, None) for d in dados]}
            act["range"] = {"units": "ft", "value": pies.group(1) if pies else "5"}
            return act

        area = self._leer(h, ("area",), self._area)

        def salvacion(texto: str) -> dict[str, Any]:
            if not re.search(r"\bCD\s*\d+", texto, re.I):
                raise PlantillaError("falta la CD: «Destreza CD 13, 3d6 fuego, mitad».")
            return self._act_salvacion(texto, area, activa, efectos, h.nombre)

        acts = [
            self._leer(h, ("ataque",), ataque),
            self._leer(h, ("salvacion",), salvacion),
        ]
        recarga = h.valor("recarga")
        return {
            "slug": slug,
            "name": h.nombre,
            "kind": tipo,
            "description": h.descripcion_con_mecanica,
            "activities": [a for a in acts if a is not None],
            "recharge": re.sub(r"[–—]", "-", recarga) if recarga else None,
            "legendary_cost": self._leer(h, ("costo",), lambda t: _entero(t, "El costo")),
            "uses_per_day": self._leer(h, ("usos por dia",), lambda t: _entero(t, "Los usos")),
        }

    def _monstruo(self, b: Bloque, _slug: str) -> dict[str, Any]:
        def cosas(tabla: dict[str, str], que: str) -> Callable[[str], list[str]]:
            return self._grants_de(tabla, "", que)

        cr = self._leer(b, ("desafio",), _desafio, 0.0, obligatorio=True)
        hp, formula = self._leer(
            b, ("pg", "puntos de golpe"), _puntos_de_golpe, (1, "1"), obligatorio=True
        )
        por_codigo = {n: SKILL_CODE_TO_SLUG[c] for n, c in _habilidades().items()}
        estados = _por_nombre(nombres_es().get("conditions", {}))
        efectos: list[Any] = []
        acciones = [
            self._accion(h, slug_de(h.nombre) or f"accion-{i}", efectos)
            for i, h in enumerate(b.hijos)
        ]
        if efectos:
            self._e.avisos.append(
                "Los estados que pone una acción de monstruo (asustado, derribado…) quedan "
                "escritos, pero el combate no los aplica solo."
            )
            for accion in acciones:
                for act in accion["activities"]:
                    act["effects"] = []
        vision = self._leer(b, ("vision en la oscuridad",), lambda t: _entero(t, "La visión"))
        dano = cosas(_danos(), "el daño")
        return {
            "creature_type": self._leer(
                b, ("tipo",), lambda t: _buscar(_CRIATURAS, t, "el tipo de criatura"), "monstrosity"
            ),
            "creature_size": self._leer(
                b, ("tamano",), lambda t: _buscar(_TAMANOS, t, "el tamaño"), "medium"
            ),
            "alignment": b.valor("alineamiento"),
            "ac": self._leer(b, ("ca",), lambda t: _entero(t, "La CA"), 10, obligatorio=True),
            "hp": hp,
            "hp_dice": formula,
            "ability_scores": self._leer(
                b, ("caracteristicas",), _puntajes, dict.fromkeys(_CAR, 10), obligatorio=True
            ),
            "movement": self._movimiento(b),
            "senses": {"darkvision": vision},
            "cr": cr,
            "proficiency_bonus": 2 + max(0, (int(cr) - 1) // 4),
            "saving_throws": self._leer(b, ("salvaciones",), _bonos(_CARACTERISTICAS), {}),
            "skills": self._leer(b, ("habilidades",), _bonos(por_codigo), {}),
            "damage_resistances": self._leer(b, ("resistencias",), dano, []),
            "damage_immunities": self._leer(b, ("inmunidades",), dano, []),
            "damage_vulnerabilities": self._leer(b, ("vulnerabilidades",), dano, []),
            "condition_immunities": self._leer(
                b, ("inmunidad a estados",), cosas(estados, "el estado"), []
            ),
            "languages": _lista(b.valor("idiomas") or ""),
            "actions": [a for a in acciones if a["kind"] not in ("special", "legendary")],
            "special_abilities": [a for a in acciones if a["kind"] == "special"],
            "legendary_actions": [a for a in acciones if a["kind"] == "legendary"],
        }

    # -- todo junto

    def leer(self, bloques: Iterable[Bloque]) -> None:
        armar: dict[str, Callable[[Bloque, str], dict[str, Any]]] = {
            "classes": self._clase,
            "subclasses": self._subclase,
            "species": self._raza,
            "backgrounds": self._trasfondo,
            "feats": self._dote,
            "spells": self._conjuro,
            "items": self._objeto,
            "monsters": self._monstruo,
        }
        bloques = list(bloques)
        usados: set[str] = set()
        repetidos: set[int] = set()
        slugs: list[str] = []
        # Primero los nombres: una subclase puede venir antes que su clase.
        for b in bloques:
            slug = f"hb-{slug_de(b.nombre)}"
            if slug in usados:  # una raza y una dote que se llaman igual
                slug += f"-{slug_de(b.titulo)}"
            slugs.append(slug)
            usados.add(slug)
            propios = self._propios.setdefault(b.categoria, {})
            if normal(b.nombre) in propios:
                repetidos.add(b.renglon)
            propios.setdefault(normal(b.nombre), slug)
        for b, slug in zip(bloques, slugs, strict=True):
            self._e = Entrada(b.categoria, {}, self.edicion_por_defecto)
            self.edicion = self.edicion_por_defecto
            self.edicion = self._leer(b, ("reglas",), self._edicion_de, self.edicion_por_defecto)
            self._e.edicion = self.edicion
            if not slug_de(b.nombre):
                self._e.errores.append(
                    f"Renglón {b.renglon}: falta el nombre después de «{b.titulo}:»."
                )
            if b.renglon in repetidos:
                self._e.errores.append(f"Renglón {b.renglon}: «{b.nombre}» está dos veces.")
            self._actual = slug
            propia = self._e
            datos = armar[b.categoria](b, slug)
            propia.raw = self._base(b, slug) | datos
            if not b.descripcion:
                propia.avisos.append("No tiene descripción.")
            self.entradas.append(propia)


def leer_plantilla(
    texto: str, loaders: dict[str, AssetLoader], edicion: str
) -> tuple[dict[str, str], list[Entrada], list[str]]:
    """Encabezado (nombre, autor), entradas y avisos generales del archivo."""
    cabeza, bloques, avisos = leer_bloques(texto)
    if not bloques:
        raise PlantillaError(
            "No encontré nada para cargar. Cada cosa tiene que empezar con su título en "
            "mayúsculas, por ejemplo «CLASE: Cartomante». Bajá el ejemplo para ver cómo va."
        )
    lector = Lector(loaders, edicion)
    lector.edicion_por_defecto = lector._edicion_de(cabeza.get("reglas"))
    lector.leer(bloques)
    return cabeza, lector.entradas, avisos


__all__ = ["Entrada", "PlantillaError", "leer_plantilla", "normal", "slug_de"]
