"""Contenido propio en un archivo: revisarlo, cargarlo y guardarlo para compartir.

Acepta dos formas:

* el **paquete** de Nat20 (``.json``), lo que escribe ``exportar``: las entradas
  completas, para pasarle a otra persona lo que uno creó;
* la **plantilla** de texto (``.txt``, ``.md`` o Word ``.docx``), que se escribe
  a mano (ver ``plantilla.py``).

El archivo es de otra persona, así que se trata como datos: nunca se ejecuta
nada, hay topes de tamaño, todo pasa por el esquema del corpus y además se arma
un personaje de prueba con cada clase y raza. Lo que falla no se carga y se
explica en castellano; lo demás sí.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import PurePath
from typing import Any
from xml.etree import ElementTree as ET  # nosec B405 - ver _texto_docx

from dnd5e_srd_data.ediciones import GETTERS
from dnd5e_srd_data.loader import AssetLoader, BundledAssetLoader, OverlayAssetLoader
from pydantic import ValidationError

from nat20_bridge.errores_es import error_es
from nat20_bridge.homebrew import (
    EDICIONES_HOMEBREW,
    HOMEBREW_CATEGORIES,
    HomebrewStore,
    HomebrewValidationError,
    armar_loader,
    validar_extra,
)
from nat20_bridge.models import BuildRequest
from nat20_bridge.plantilla import Entrada, PlantillaError, leer_plantilla
from nat20_bridge.sheet import derive_sheet

FORMATO = "nat20-contenido"
VERSION = 1

MAX_BYTES = 5 * 1024 * 1024
MAX_ENTRADAS = 3000
_MAX_NUMERO = 1_000_000
# Dados imposibles (999999999d6) colgarían una tirada.
_DADOS_ENORMES = re.compile(r"\d{4}\s{0,5}[dD]\s{0,5}\d|\d\s{0,5}[dD]\s{0,5}\d{4}")
# Las cuentas del corpus («max(1,@abilities.cha.mod)») son cortas y no usan más
# que esto; el motor las lee sin ejecutarlas, pero una kilométrica lo traba.
_CUENTAS = frozenset({"max", "formula", "bonus", "dice", "size", "count"})
_USOS = re.compile(r"(?:@[A-Za-z][\w.-]*|max|min|floor|ceil|\d+|[\s+*/(),-])*+")
_SLUG = re.compile(r"hb-[a-z0-9]+(?:-[a-z0-9]+)*")
_SLUG_AJENO = re.compile(r"[a-z0-9-]{1,200}")
_NOMBRES_CATEGORIA = {
    "species": "raza",
    "classes": "clase",
    "subclasses": "subclase",
    "backgrounds": "trasfondo",
    "feats": "dote",
    "spells": "conjuro",
    "items": "objeto",
    "monsters": "monstruo",
    "features": "rasgo",
}
_DE_REF = {"feature": "features", "feat": "feats", "spell": "spells", "equipment": "items"}


class PaqueteError(ValueError):
    """El archivo entero no sirve; el mensaje ya está en castellano."""


@dataclass
class Revision:
    """Lo que trae un archivo, ya revisado. ``entradas`` incluye las que tienen
    errores: se muestran, pero no se cargan."""

    nombre: str
    autor: str = ""
    entradas: list[Entrada] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def sanas(self) -> list[Entrada]:
        return [e for e in self.entradas if not e.errores]


# ── leer el archivo ─────────────────────────────────────────────────────────


def _texto(datos: bytes) -> str:
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            return datos.decode(codificacion)
        except UnicodeDecodeError:
            continue
    return datos.decode("latin-1")


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _texto_docx(datos: bytes) -> str:
    """Los párrafos de un Word, uno por renglón, sin formato."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > MAX_BYTES * 4:
                raise PaqueteError("El documento de Word es demasiado grande.")
            xml = z.read(info)
        # Un Word no declara entidades; si las trae, no es un Word normal.
        if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
            raise PaqueteError("El documento de Word trae algo raro adentro y no lo abrí.")
        raiz = ET.fromstring(xml)  # nosec B314
    except (zipfile.BadZipFile, KeyError, ET.ParseError, RuntimeError, NotImplementedError) as exc:
        raise PaqueteError("No pude abrir el documento de Word. ¿Está dañado?") from exc
    # Una sola pasada: hay párrafos adentro de otros (cuadros de texto).
    partes: list[str] = []
    for nodo in raiz.iter():
        if nodo.tag == f"{_W}t":
            partes.append(nodo.text or "")
        elif nodo.tag in (f"{_W}p", f"{_W}br"):
            partes.append("\n")
        elif nodo.tag == f"{_W}tab":
            partes.append(" ")
    return "".join(partes)


def _numeros_y_textos(valor: Any, nivel: int = 0) -> Iterator[Any]:
    if nivel > 40:
        raise PaqueteError("El archivo tiene demasiados niveles, uno adentro de otro.")
    if isinstance(valor, dict):
        for v in valor.values():
            yield from _numeros_y_textos(v, nivel + 1)
    elif isinstance(valor, list):
        for v in valor:
            yield from _numeros_y_textos(v, nivel + 1)
    else:
        yield valor


def _exagerado(raw: Any) -> bool:
    for v in _numeros_y_textos(raw):
        if isinstance(v, int | float) and not abs(v) <= _MAX_NUMERO:  # también NaN
            return True
        if isinstance(v, str) and _DADOS_ENORMES.search(v):
            return True
    return False


def _cuenta_rara(raw: Any) -> bool:
    if isinstance(raw, list):
        return any(_cuenta_rara(v) for v in raw)
    if not isinstance(raw, dict):
        return False
    if any(k in _CUENTAS and isinstance(v, str) and len(v) > 200 for k, v in raw.items()):
        return True
    usos = raw.get("uses")
    maximo = usos.get("max") if isinstance(usos, dict) else None
    if isinstance(maximo, str) and (len(maximo) > 200 or not _USOS.fullmatch(maximo)):
        return True
    return any(_cuenta_rara(v) for v in raw.values())


def _entrada_paquete(cruda: Any, i: int) -> Entrada:
    if not isinstance(cruda, dict) or not isinstance(cruda.get("datos"), dict):
        raise PaqueteError(f"La entrada número {i} del archivo no tiene la forma esperada.")
    raw = cruda["datos"]
    e = Entrada(str(cruda.get("categoria")), raw, str(cruda.get("edicion", "ambas")))
    if isinstance(cruda.get("extra"), dict):
        e.extra = cruda["extra"]
    if e.category not in HOMEBREW_CATEGORIES:
        e.errores.append("No sé qué tipo de cosa es.")
    if e.edicion not in EDICIONES_HOMEBREW:
        e.errores.append("No dice si es de las reglas 2014, 2024 o ambas.")
    if e.category == "features" and isinstance(raw.get("source_slug"), str):
        e.duenio = raw["source_slug"] or None
    return e


def _leer_paquete(texto: str, nombre: str) -> Revision:
    try:
        doc = json.loads(texto)
        # «\ud800» suelto entra en un JSON pero no se puede guardar.
        json.dumps(doc, ensure_ascii=False).encode()
    except (ValueError, RecursionError) as exc:
        raise PaqueteError("El archivo está cortado o dañado: no se puede leer.") from exc
    if not isinstance(doc, dict) or doc.get("formato") != FORMATO:
        raise PaqueteError(
            "Este archivo no es de Nat20. Si viene de otro programa todavía no lo sé leer: "
            "se puede pasar a la plantilla de texto."
        )
    if not isinstance(doc.get("version"), int) or doc["version"] > VERSION:
        raise PaqueteError("El archivo se hizo con un Nat20 más nuevo. Actualizá el tuyo.")
    crudas = doc.get("entradas")
    if not isinstance(crudas, list) or not crudas:
        raise PaqueteError("El archivo está vacío: no trae nada para cargar.")
    if len(crudas) > MAX_ENTRADAS:
        raise PaqueteError(f"El archivo trae demasiadas cosas (más de {MAX_ENTRADAS}).")
    return Revision(
        nombre=str(doc.get("nombre") or nombre)[:120],
        autor=str(doc.get("autor") or "")[:120],
        entradas=[_entrada_paquete(c, i) for i, c in enumerate(crudas, 1)],
    )


def _leer(nombre: str, datos: bytes, loaders: dict[str, AssetLoader], edicion: str) -> Revision:
    if not datos.strip():
        raise PaqueteError("El archivo está vacío.")
    if len(datos) > MAX_BYTES:
        raise PaqueteError("El archivo es demasiado grande (el máximo es 5 MB).")
    if datos.startswith(b"%PDF"):
        raise PaqueteError(
            "Un PDF no se puede cargar directo: el texto viene sin orden y saldría mal. "
            "Copiá las reglas a la plantilla de texto y subí esa."
        )
    titulo = PurePath(nombre).name.rsplit(".", 1)[0] or "Mi contenido"
    if datos.startswith(b"PK"):
        texto = _texto_docx(datos)
    elif b"\x00" in datos[:4096]:
        raise PaqueteError("No es un archivo de texto. Sirven .json de Nat20, .txt, .md y .docx.")
    else:
        texto = _texto(datos)
    if texto.lstrip().startswith(("{", "[")):
        return _leer_paquete(texto, titulo)
    cabeza, entradas, avisos = leer_plantilla(texto, loaders, edicion)
    if len(entradas) > MAX_ENTRADAS:
        raise PaqueteError(f"El archivo trae demasiadas cosas (más de {MAX_ENTRADAS}).")
    return Revision(
        nombre=(cabeza.get("nombre") or titulo)[:120],
        autor=(cabeza.get("autor") or "")[:120],
        entradas=entradas,
        avisos=avisos,
    )


# ── revisar ─────────────────────────────────────────────────────────────────


def _problemas(exc: ValidationError) -> list[str]:
    """Los rechazos del esquema en castellano, sin el inglés de pydantic."""
    frases = {"missing": "falta", "extra_forbidden": "no es un campo que exista"}
    out = []
    for error in exc.errors(include_url=False, include_context=False, include_input=False):
        ruta = ".".join(str(x) for x in error["loc"])[:120] or "entrada"
        out.append(f"«{ruta}»: {frases.get(error['type'], 'tiene un valor que no sirve')}.")
    out = list(dict.fromkeys(out))
    return out[:5] + ([f"Y {len(out) - 5} problemas más."] if len(out) > 5 else [])


def _validar_esquema(e: Entrada, store: HomebrewStore) -> None:
    slug = e.raw.get("slug")
    if not isinstance(slug, str) or len(slug) > 200 or not _SLUG.fullmatch(slug):
        e.errores.append("El nombre interno (slug) no es válido.")
        return
    if not str(e.raw.get("name") or "").strip():
        e.errores.append("Le falta el nombre.")
        return
    if len(str(e.raw["name"])) > 200:
        e.errores.append("El nombre es demasiado largo.")
        return
    if _exagerado(e.raw):
        e.errores.append("Tiene números o dados imposibles.")
        return
    if _cuenta_rara(e.raw):
        e.errores.append("Tiene una cuenta que no entiendo (en los usos o en el daño).")
        return
    try:
        e.raw = store.validar(e.category, e.raw)
        e.extra = validar_extra(e.extra)
    except HomebrewValidationError as exc:
        causa = exc.__cause__
        e.errores += _problemas(causa) if isinstance(causa, ValidationError) else [str(exc)]


def _referencias(e: Entrada) -> Iterator[tuple[str, str]]:
    """Lo que la entrada nombra y tiene que existir: ``(categoría, slug)``."""
    raw = e.raw
    refs = list(raw.get("granted_features") or ())
    for eleccion in raw.get("feature_choices") or ():
        refs += eleccion.get("pool") or ()
    for ref in refs:
        yield _DE_REF[ref["ref_type"]], ref["slug"]
    if e.category == "subclasses":
        yield "classes", raw["class_identifier"]
    if e.category == "backgrounds" and raw.get("starting_feat_slug"):
        yield "feats", raw["starting_feat_slug"]


def _ediciones(e: Entrada) -> tuple[str, ...]:
    return ("2014", "2024") if e.edicion == "ambas" else (e.edicion,)


def _faltantes(e: Entrada, loaders: Mapping[str, AssetLoader]) -> list[str]:
    # El corpus busca cada cosa en un archivo con su slug: uno como «../x»
    # saldría a leer otra carpeta.
    if not all(_SLUG_AJENO.fullmatch(slug) for _, slug in _referencias(e)):
        return ["Nombra algo con un nombre interno que no es válido."]
    out = []
    for ed in _ediciones(e):
        for categoria, slug in _referencias(e):
            if getattr(loaders[ed], GETTERS[categoria])(slug) is None:
                tipo = _NOMBRES_CATEGORIA[categoria]
                out.append(f"Necesita {tipo} «{slug}», que no está (reglas {ed}).")
    return list(dict.fromkeys(out))


def _construcciones(e: Entrada, edicion: str) -> list[dict[str, Any]]:
    """Personajes de prueba que usan la entrada."""
    slug = e.raw["slug"]
    base: dict[str, Any] = {"species_slug": "human", "class_slug": "fighter", "level": 1}
    if e.category == "species":
        return [base | {"species_slug": slug}]
    if e.category == "backgrounds":
        return [base | {"background_slug": slug}]
    if e.category == "classes":
        return [base | {"class_slug": slug, "level": n} for n in (1, 5, 20)]
    if e.category == "subclasses":
        return [
            base | {"class_slug": e.raw["class_identifier"], "level": 20, "subclass_slug": slug}
        ]
    if e.category == "items" and e.raw["item_kind"] in ("weapon", "armor"):
        return [base | {"equipment": (slug,)}]
    return []


def _probar(e: Entrada, loaders: Mapping[str, AssetLoader]) -> None:
    """Arma personajes de prueba: hay entradas que el esquema acepta y el motor
    no puede usar, y es mejor saberlo ahora que al abrir una hoja."""
    for ed in _ediciones(e):
        for build in _construcciones(e, ed):
            try:
                spec = BuildRequest.model_validate(build).to_build_spec()
                derive_sheet(spec, name="Prueba", entity_id="char:prueba", loader=loaders[ed])
            except Exception as exc:  # noqa: BLE001 - archivo ajeno: cualquier falla es un "no"
                e.errores.append(f"El motor no la puede usar con las reglas {ed}: {error_es(exc)}")
                return


def _loaders_con(store: HomebrewStore, entradas: Iterable[Entrada]) -> dict[str, AssetLoader]:
    """Lo oficial, lo propio que ya está guardado y, encima, lo del archivo."""
    nuevas = list(entradas)
    out: dict[str, AssetLoader] = {}
    for ed in ("2014", "2024"):
        capas = {
            slug: (x["category"], x["raw"])
            for slug, x in store.entries().items()
            if x["edicion"] in ("ambas", ed)
        }
        capas |= {e.raw["slug"]: (e.category, e.raw) for e in nuevas if ed in _ediciones(e)}
        out[ed] = OverlayAssetLoader(
            base=BundledAssetLoader(edition=ed),
            overlay=armar_loader(capas.values()),
        )
    return out


def revisar(nombre: str, datos: bytes, store: HomebrewStore, edicion: str) -> Revision:
    """Lee el archivo y deja en cada entrada sus errores y avisos. No guarda
    nada. Lanza ``PaqueteError`` si el archivo entero no sirve."""
    try:
        rev = _leer(nombre, datos, _loaders_con(store, ()), edicion)
    except PlantillaError as exc:
        raise PaqueteError(str(exc)) from exc
    vistos: set[str] = set()
    for e in rev.entradas:
        if not e.errores:
            _validar_esquema(e, store)
        slug = str(e.raw.get("slug"))
        if slug in vistos and not e.errores:
            e.errores.append("Está dos veces en el archivo.")
        vistos.add(slug)
        guardada = store.get(slug)
        if guardada is not None and guardada["category"] != e.category and not e.errores:
            tipo = _NOMBRES_CATEGORIA[guardada["category"]]
            e.errores.append(f"Ya tenés otra cosa con ese nombre ({tipo}). Cambiale el nombre.")
    # Una clase con un rasgo roto está rota, y su subclase también: se repite
    # hasta que no caiga nada más.
    while True:
        loaders = _loaders_con(store, rev.sanas())
        caidas = 0
        for e in rev.sanas():
            faltan = _faltantes(e, loaders)
            e.errores += faltan
            caidas += bool(faltan)
        if not caidas:
            break
    for e in rev.sanas():
        _probar(e, loaders)
    return rev


def estado(e: Entrada, store: HomebrewStore) -> str:
    """``nueva``, ``igual`` (ya la tenés idéntica) o ``distinta``."""
    guardada = store.get(str(e.raw.get("slug")))
    if guardada is None:
        return "nueva"

    def sin_fecha(raw: Mapping[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in raw.items() if k != "provenance"}

    igual = (
        sin_fecha(guardada["raw"]) == sin_fecha(e.raw)
        and guardada["extra"] == e.extra
        and guardada["edicion"] == e.edicion
    )
    return "igual" if igual else "distinta"


def _familia(e: Entrada) -> str:
    """Un rasgo va con su dueño: se reemplazan o se dejan juntos."""
    return e.duenio or str(e.raw.get("slug"))


def cargar(rev: Revision, store: HomebrewStore, *, reemplazar: bool) -> dict[str, list[str]]:
    """Guarda lo que no tiene errores. Lo que ya existía y es distinto se pisa
    solo con ``reemplazar``."""
    sanas = rev.sanas()
    # Un rasgo cuyo dueño no entra quedaría suelto y no serviría de nada.
    slugs = {e.raw["slug"] for e in sanas} | set(store.entries())
    sanas = [e for e in sanas if e.duenio is None or e.duenio in slugs]
    chocan = {_familia(e) for e in sanas if estado(e, store) == "distinta"}
    chocan |= {_familia(e) for e in sanas if e.duenio is None and store.get(e.raw["slug"])}
    van = [e for e in sanas if reemplazar or _familia(e) not in chocan]
    van = [e for e in van if estado(e, store) != "igual"]
    if van:
        store.importar(
            (
                {"category": e.category, "raw": e.raw, "edicion": e.edicion, "extra": e.extra}
                for e in van
            ),
            paquete=rev.nombre,
        )
    return {
        "cargadas": [e.raw["slug"] for e in van if e.duenio is None],
        "salteadas": [e.raw["slug"] for e in sanas if e not in van and e.duenio is None],
    }


# ── guardar en un archivo ───────────────────────────────────────────────────


def _con_lo_que_necesitan(store: HomebrewStore, slugs: Iterable[str]) -> list[str]:
    """Los pedidos más lo propio sin lo cual no andan: los rasgos de una clase,
    sus subclases y sus conjuros, la clase de una subclase, la dote de un
    trasfondo."""
    todas = store.entries()
    cola = [s for s in slugs if s in todas]
    van: dict[str, None] = {}
    while cola:
        slug = cola.pop(0)
        if slug in van:
            continue
        van[slug] = None
        x = todas[slug]
        e = Entrada(x["category"], x["raw"], x["edicion"], x["extra"])
        cola += [s for _, s in _referencias(e) if s in todas]
        lista = (x["extra"].get("conjuros") or {}).get("lista")
        cola += [lista] if lista in todas else []
        if x["category"] == "classes":
            cola += [
                s
                for s, otra in todas.items()
                if otra["raw"].get("class_identifier") == slug
                or slug in otra["extra"].get("clases", ())
            ]
    return list(van)


def exportar(
    store: HomebrewStore, slugs: Iterable[str] | None, *, nombre: str, autor: str = ""
) -> dict[str, Any]:
    """El paquete para compartir, con ``slugs`` (o todo) y lo que necesitan."""
    todas = store.entries()
    pedidos = list(todas) if slugs is None else list(slugs)
    entradas = []
    for slug in _con_lo_que_necesitan(store, pedidos):
        x = todas[slug]
        fila = {"categoria": x["category"], "edicion": x["edicion"], "datos": x["raw"]}
        if x["extra"]:
            fila["extra"] = x["extra"]
        entradas.append(fila)
    if not entradas:
        raise PaqueteError("No hay nada para guardar en el archivo.")
    return {
        "formato": FORMATO,
        "version": VERSION,
        "nombre": nombre.strip() or "Mi contenido",
        "autor": autor.strip(),
        "creado": datetime.now(UTC).date().isoformat(),
        "entradas": entradas,
    }


__all__ = ["PaqueteError", "Revision", "cargar", "estado", "exportar", "revisar"]
