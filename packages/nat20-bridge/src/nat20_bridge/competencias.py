"""Idiomas y herramientas para la hoja de la interfaz.

El motor no los usa en combate, así que no van en ``selected_choices``: la
interfaz los guarda aparte. Acá se arma qué da fijo la raza, la clase y el
trasfondo y qué queda para elegir, con nombres en español.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from dnd5e_srd_data.nombres import nombres_es

IDIOMAS_ESTANDAR = {
    "common": "Común",
    "dwarvish": "Enano",
    "elvish": "Élfico",
    "giant": "Gigante",
    "gnomish": "Gnomo",
    "goblin": "Goblin",
    "halfling": "Mediano",
    "orc": "Orco",
}
IDIOMAS_EXOTICOS = {
    "abyssal": "Abisal",
    "celestial": "Celestial",
    "draconic": "Dracónico",
    "deep": "Habla profunda",
    "infernal": "Infernal",
    "primordial": "Primordial",
    "sylvan": "Silvano",
    "undercommon": "Infracomún",
}
IDIOMAS_ESPECIALES = {
    "druidic": "Druídico",
    "cant": "Jerga de ladrones",
    "sign": "Lengua de signos común",
    "aquan": "Acuano",
    "auran": "Aurano",
    "ignan": "Ignano",
    "terran": "Terrano",
}
IDIOMAS = {**IDIOMAS_ESTANDAR, **IDIOMAS_EXOTICOS, **IDIOMAS_ESPECIALES}

HERRAMIENTAS_ARTESANO = {
    "alchemist": "Suministros de alquimista",
    "brewer": "Suministros de cervecero",
    "calligrapher": "Suministros de calígrafo",
    "carpenter": "Herramientas de carpintero",
    "cartographer": "Herramientas de cartógrafo",
    "cobbler": "Herramientas de zapatero",
    "cook": "Utensilios de cocinero",
    "glassblower": "Herramientas de soplador de vidrio",
    "jeweler": "Herramientas de joyero",
    "leatherworker": "Herramientas de peletero",
    "mason": "Herramientas de albañil",
    "painter": "Suministros de pintor",
    "potter": "Herramientas de alfarero",
    "smith": "Herramientas de herrero",
    "tinker": "Herramientas de hojalatero",
    "weaver": "Herramientas de tejedor",
    "woodcarver": "Herramientas de tallador",
}
JUEGOS = {
    "dice": "Dados",
    "chess": "Ajedrez de dragones",
    "card": "Naipes",
    "dragon": "Apuesta de los tres dragones",
}
INSTRUMENTOS = {
    "bagpipes": "Gaita",
    "drum": "Tambor",
    "dulcimer": "Dulcémele",
    "flute": "Flauta",
    "horn": "Cuerno",
    "lute": "Laúd",
    "lyre": "Lira",
    "panflute": "Flauta de pan",
    "shawm": "Chirimía",
    "viol": "Viola",
}
OTRAS = {
    "disg": "Útiles para disfrazarse",
    "forg": "Útiles para falsificar",
    "herb": "Útiles de herborista",
    "navg": "Herramientas de navegante",
    "pois": "Útiles de envenenador",
    "thief": "Herramientas de ladrón",
    "vehicle:land": "Vehículos terrestres",
    "vehicle:water": "Vehículos acuáticos",
}
_GRUPOS = {
    "art": ("Herramientas de artesano", HERRAMIENTAS_ARTESANO),
    "game": ("Juego", JUEGOS),
    "music": ("Instrumento musical", INSTRUMENTOS),
}


def _herramienta_clave(raw: str) -> str:
    """``tool:art:smith`` / ``art:smith`` / ``thief`` -> ``art:smith`` / ``thief``."""
    return raw.removeprefix("tool:")


def nombre_herramienta(clave: str) -> str:
    clave = _herramienta_clave(clave)
    grupo, _, cual = clave.partition(":")
    if grupo in _GRUPOS:
        titulo, tabla = _GRUPOS[grupo]
        if cual in ("", "*"):
            return f"{titulo} (a elección)"
        return tabla.get(cual, cual)
    return OTRAS.get(clave, clave)


def nombre_idioma(clave: str) -> str:
    return IDIOMAS.get(clave.split(":")[-1], clave.split(":")[-1].capitalize())


def opciones_herramienta(pool: Iterable[str]) -> list[dict[str, str]]:
    """Las herramientas de un pool (``tool:music:*``, ``tool:art:brewer``...)."""
    out: dict[str, str] = {}
    for raw in pool:
        clave = _herramienta_clave(raw)
        grupo, _, cual = clave.partition(":")
        if grupo in _GRUPOS and cual in ("", "*"):
            for k, v in _GRUPOS[grupo][1].items():
                out[f"{grupo}:{k}"] = v
        elif grupo in _GRUPOS:
            out[clave] = _GRUPOS[grupo][1].get(cual, cual)
        elif clave == "*":
            for g, (_, tabla) in _GRUPOS.items():
                out.update({f"{g}:{k}": v for k, v in tabla.items()})
            out.update(OTRAS)
        else:
            out[clave] = OTRAS.get(clave, clave)
    return [
        {"valor": f"herr:{k}", "nombre": v} for k, v in sorted(out.items(), key=lambda kv: kv[1])
    ]


def opciones_idioma(pool: Iterable[str], edicion: str) -> list[dict[str, str]]:
    claves: dict[str, str] = {}
    for raw in pool:
        partes = raw.removeprefix("languages:").split(":")
        if partes[-1] != "*":
            claves[partes[-1]] = nombre_idioma(partes[-1])
            continue
        grupo = partes[0] if len(partes) > 1 else "*"
        if grupo in ("standard", "*"):
            claves.update(IDIOMAS_ESTANDAR)
        if grupo in ("exotic", "*"):
            claves.update(IDIOMAS_EXOTICOS)
        if edicion == "2024" and grupo in ("standard", "*"):
            claves["sign"] = IDIOMAS_ESPECIALES["sign"]
    return [
        {"valor": f"idioma:{k}", "nombre": v}
        for k, v in sorted(claves.items(), key=lambda kv: kv[1])
    ]


_IDIOMAS_DESCRIPCION = re.compile(
    r"Idiomas?:\s*(\d+|uno|dos)\s+(?:a elecci[oó]n|de tu elecci[oó]n)", re.I
)
_PALABRAS = {"uno": 1, "dos": 2}


def idiomas_a_eleccion_en_texto(texto: str) -> int:
    """Trasfondos 2014 cargados a mano: "Idiomas: 2 a elección."."""
    m = _IDIOMAS_DESCRIPCION.search(texto or "")
    if m is None:
        return 0
    n = m.group(1).lower()
    return _PALABRAS.get(n) or int(n)


# Razas 2014 que saben Común y otros idiomas a elección (Mordenkainen, Tasha,
# Eberron, Strixhaven, humano variante, tabaxi de Volo).
_EXTRA_2014 = {
    "custom-lineage-tce": 1,
    "variant-human": 1,
    "owlin-scc": 1,
    "warforged-eberron": 1,
    "kalashtar-eberron": 1,
    "changeling-eberron": 2,
    "tabaxi-volo": 1,
}


def _idiomas_extra_2014(slug: str) -> int:
    if slug.endswith("-motm") or slug.startswith("mark-of-"):
        return 1
    return _EXTRA_2014.get(slug, 0)


def _traits(fuente: Any, nivel: int, restricciones: set[str]) -> Iterable[Any]:
    for entry in getattr(fuente, "advancement", ()):
        if entry.type.value != "Trait" or entry.level > nivel:
            continue
        if entry.class_restriction not in restricciones:
            continue
        yield entry


class _Armado:
    """Junta idiomas, herramientas y elecciones de una construcción."""

    def __init__(self, edicion: str) -> None:
        self.edicion = edicion
        self.idiomas: list[str] = []
        self.herramientas: list[str] = []
        self.elecciones: list[dict[str, Any]] = []

    def eleccion(
        self, id_: str, titulo: str, cantidad: int, opciones: list[dict[str, str]]
    ) -> None:
        if cantidad > 0 and opciones:
            self.elecciones.append(
                {
                    "id": id_,
                    "titulo": titulo,
                    "cantidad": cantidad,
                    "opciones": opciones,
                    "motor": False,
                }
            )

    def _eleccion_trait(self, id_: str, nombre: str, ch: dict[str, Any]) -> None:
        pool = ch.get("pool", ())
        n = int(ch.get("count", 1))
        if any(p.startswith("languages:") for p in pool):
            self.eleccion(
                f"{id_}:idioma", f"{nombre}: idiomas", n, opciones_idioma(pool, self.edicion)
            )
        elif pool and all(p.startswith("tool:") for p in pool):
            self.eleccion(f"{id_}:herr", f"{nombre}: herramientas", n, opciones_herramienta(pool))

    def traits(self, fuente: Any, nivel: int, restr: set[str], prefijo: str, nombre: str) -> None:
        for i, entry in enumerate(_traits(fuente, nivel, restr)):
            for g in entry.configuration.get("grants", ()):
                if g.startswith("languages:"):
                    self.idiomas.append(nombre_idioma(g))
                elif g.startswith("tool:"):
                    self.herramientas.append(nombre_herramienta(g))
            if entry.configuration.get("mode") == "expertise":
                continue
            for j, ch in enumerate(entry.configuration.get("choices", ())):
                self._eleccion_trait(f"{prefijo}:{i}:{j}", nombre, ch)

    def especie(self, species: Any, nivel_total: int) -> None:
        antes = len(self.idiomas)
        nombre = "Raza" if self.edicion == "2014" else "Especie"
        self.traits(species, nivel_total, {""}, "especie", nombre)
        if len(self.idiomas) == antes:
            self.idiomas.extend(nombre_idioma(x) for x in getattr(species, "languages", ()) or ())
        ya = any(
            e["id"].startswith("especie:") and e["id"].endswith(":idioma") for e in self.elecciones
        )
        extra = _idiomas_extra_2014(species.slug) if self.edicion == "2014" else 0
        if not ya and extra:
            titulo = "Raza: idiomas" if extra > 1 else "Raza: idioma"
            opciones = opciones_idioma(["languages:*"], self.edicion)
            self.eleccion("especie:extra:idioma", titulo, extra, opciones)

    def origen_2024(self) -> None:
        """PHB 2024: todo personaje sabe Común y dos idiomas estándar a elección."""
        self.idiomas.insert(0, IDIOMAS["common"])
        estandar = opciones_idioma(["languages:standard:*"], self.edicion)
        estandar = [o for o in estandar if o["valor"] != "idioma:common"]
        self.eleccion("origen:idioma", "Idiomas de origen", 2, estandar)

    def trasfondo(self, bg: Any) -> None:
        self.idiomas.extend(nombre_idioma(x) for x in bg.languages or ())
        n = idiomas_a_eleccion_en_texto(bg.description)
        opciones = opciones_idioma(["languages:*"], self.edicion)
        self.eleccion("trasfondo:idioma", "Trasfondo: idiomas", n, opciones)
        for k, raw in enumerate(bg.tool_proficiencies or ()):
            clave = _herramienta_clave(raw)
            if not clave.endswith("*"):
                self.herramientas.append(nombre_herramienta(clave))
                continue
            titulo = f"Trasfondo: {nombre_herramienta(clave).lower()}"
            self.eleccion(f"trasfondo:{k}:herr", titulo, 1, opciones_herramienta([clave]))


def competencias(
    loader: Any,
    edicion: str,
    species_slug: str,
    clases: dict[str, int],
    background_slug: str | None,
) -> dict[str, Any]:
    """Idiomas y herramientas fijos y las elecciones que quedan."""
    armado = _Armado(edicion)
    species = loader.get_species(species_slug) if species_slug else None
    if species is not None:
        armado.especie(species, sum(clases.values()) or 1)
    if edicion == "2024":
        armado.origen_2024()
    for idx, (slug, nivel) in enumerate(clases.items()):
        cls = loader.get_class(slug)
        if cls is None:
            continue
        restr = {"", "primary"} if idx == 0 else {"", "secondary"}
        nombre = nombres_es().get("classes", {}).get(slug) or cls.name
        armado.traits(cls, nivel, restr, f"clase:{slug}", nombre)
    bg = loader.get_background(background_slug) if background_slug else None
    if bg is not None:
        armado.trasfondo(bg)
    # No ofrecer lo que ya se sabe (Común de la raza en un idioma del trasfondo).
    sabidos = set(armado.idiomas) | set(armado.herramientas)
    for e in armado.elecciones:
        e["opciones"] = [o for o in e["opciones"] if o["nombre"] not in sabidos]
    armado.elecciones = [e for e in armado.elecciones if e["opciones"]]
    return {
        "idiomas": list(dict.fromkeys(armado.idiomas)),
        "herramientas": list(dict.fromkeys(armado.herramientas)),
        "elecciones": armado.elecciones,
    }


__all__ = ["competencias", "nombre_herramienta", "nombre_idioma"]
