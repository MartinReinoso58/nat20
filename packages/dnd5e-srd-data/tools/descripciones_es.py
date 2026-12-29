"""Genera ``descripciones_es.json``: la descripción en español de cada entrada
del SRD, por edición.

* **2014 (SRD 5.1)**: de la traducción al español del SRD para Foundry VTT de
  Juan J. Fernández y colaboradores (https://github.com/ravanno/ravanno-dnd5e-es,
  licencia MIT), que sigue el texto del SRD 5.1 en español publicado por
  Wizards of the Coast bajo CC-BY-4.0. Se une con los slugs de Nat20 por el
  nombre en inglés, igual que ``tools/nombres_es.py``.
* **2024 (SRD 5.2.1)**: de la traducción del SRD 5.2.1 para Foundry VTT
  (https://github.com/foundryvtt-sinregistrar/translate-dnd5e-sdr2-es,
  CC-BY-4.0, solo contenido del SRD). Se une por el id de Foundry
  (``foundry_uuid``) o, si la entrada no lo tiene, por el id que tiene ese
  nombre en las fuentes de Foundry (``--foundry`` con un clon de
  https://github.com/foundryvtt/dnd5e).

Solo se traduce lo que viene del SRD: lo agregado a mano (``homebrew``,
contenido de los libros con palabras propias) ya está en castellano.

Uso, desde ``packages/dnd5e-srd-data``:

    git clone --depth 1 https://github.com/ravanno/ravanno-dnd5e-es.git /tmp/ravanno
    git clone --depth 1 \
        https://github.com/foundryvtt-sinregistrar/translate-dnd5e-sdr2-es.git /tmp/sdr2
    python -m tools.descripciones_es /tmp/ravanno /tmp/sdr2 [--foundry /tmp/foundry-dnd5e]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "dnd5e_srd_data"
OUT = DATA / "descripciones_es.json"

#: carpeta de Nat20 -> packs de ravanno (2014) que la cubren.
_PACKS_2014: dict[str, tuple[str, ...]] = {
    "spells": ("spells",),
    "monsters": ("monsters",),
    "items": ("items", "tradegoods"),
    "classes": ("classes",),
    "subclasses": ("subclasses",),
    "species": ("races",),
    "features": ("classfeatures", "races", "monsterfeatures"),
    "backgrounds": ("backgrounds",),
    "feats": ("classfeatures", "races"),
}

#: carpeta de Nat20 -> packs del SRD 5.2.1 (2024).
_PACKS_2024: dict[str, tuple[str, ...]] = {
    "spells": ("spells24",),
    "monsters": ("actors24",),
    "items": ("equipment24",),
    "classes": ("classes24",),
    "subclasses": ("classes24",),
    "species": ("origins24",),
    "features": ("classes24", "origins24", "monsterfeatures24", "feats24"),
    "backgrounds": ("origins24",),
    "feats": ("feats24", "origins24"),
}

_CONDICIONES = (
    "blinded",
    "charmed",
    "deafened",
    "exhaustion",
    "frightened",
    "grappled",
    "incapacitated",
    "invisible",
    "paralyzed",
    "petrified",
    "poisoned",
    "prone",
    "restrained",
    "stunned",
    "unconscious",
)


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def _es_srd(blob: dict[str, Any]) -> bool:
    """Lo que vino del SRD (no lo agregado a mano, que ya está en castellano)."""
    prov = blob.get("provenance") or {}
    return str(prov.get("source", "")).lower() not in ("homebrew", "uso-personal")


def _texto(value: Any) -> str:
    if not isinstance(value, dict):
        return ""
    for key in ("description", "biography"):
        texto = value.get(key)
        if isinstance(texto, str) and texto.strip():
            return texto.strip()
    return ""


def _por_nombre(base: Path, packs: tuple[str, ...]) -> dict[str, str]:
    out: dict[str, str] = {}
    for pack in packs:
        path = base / "compendium" / f"dnd5e.{pack}.json"
        entries = json.loads(path.read_text(encoding="utf-8")).get("entries", {})
        for english, value in entries.items():
            texto = _texto(value)
            if texto:
                out.setdefault(_norm(english), texto)
    return out


def _nombres_por_nombre(base: Path, packs: tuple[str, ...]) -> dict[str, str]:
    out: dict[str, str] = {}
    for pack in packs:
        path = base / "compendium" / f"dnd5e.{pack}.json"
        for english, value in (
            json.loads(path.read_text(encoding="utf-8")).get("entries", {}).items()
        ):
            if isinstance(value, dict) and isinstance(value.get("name"), str):
                out.setdefault(_norm(english), value["name"].strip())
    return out


def _por_id(base: Path, packs: tuple[str, ...]) -> dict[str, str]:
    out: dict[str, str] = {}
    for pack in packs:
        path = base / "compendium" / f"dnd5e.{pack}.json"
        entries = json.loads(path.read_text(encoding="utf-8")).get("entries", {})
        for ident, value in entries.items():
            texto = _texto(value)
            if texto:
                out.setdefault(ident, texto)
            # Rasgos y acciones dentro de un monstruo: van por su propio id.
            for sub_id, item in (
                (value.get("items") or {}).items() if isinstance(value, dict) else ()
            ):
                texto = _texto(item)
                if texto:
                    out.setdefault(sub_id, texto)
    return out


def _ids_de_foundry(foundry: Path | None) -> dict[str, list[str]]:
    """Nombre en inglés -> ids de Foundry, desde ``packs/_source`` (2024)."""
    if foundry is None:
        return {}
    out: dict[str, list[str]] = {}
    fuente = foundry / "packs" / "_source"
    for path in (p for d in fuente.glob("*24") for p in d.rglob("*")):
        if path.suffix not in (".yml", ".yaml", ".json") or not path.is_file():
            continue
        texto = path.read_text(encoding="utf-8", errors="ignore")
        ident = re.search(r"^_id:\s*['\"]?([A-Za-z0-9]{16})", texto, re.M)
        name = re.search(r"^name:\s*['\"]?(.+?)['\"]?\s*$", texto, re.M)
        if path.suffix == ".json":
            try:
                blob = json.loads(texto)
            except json.JSONDecodeError:
                continue
            ident_v, name_v = blob.get("_id"), blob.get("name")
        else:
            ident_v = ident.group(1) if ident else None
            name_v = name.group(1) if name else None
        if isinstance(ident_v, str) and isinstance(name_v, str):
            out.setdefault(_norm(name_v), []).append(ident_v)
    return out


def _corpus(corpus: str, folder: str) -> list[dict[str, Any]]:
    out = []
    for path in sorted((DATA / corpus / folder).glob("*.json")):
        blob = json.loads(path.read_text(encoding="utf-8"))
        blob.setdefault("slug", path.stem)
        if _es_srd(blob):
            out.append(blob)
    return out


def _acciones_2014(blob: dict[str, Any], rasgos: dict[str, str]) -> dict[str, str]:
    """Acciones y rasgos de un monstruo que tienen traducción por nombre."""
    out: dict[str, str] = {}
    for key in ("special_abilities", "actions", "legendary_actions", "reactions"):
        for accion in blob.get(key) or []:
            name = accion.get("name") if isinstance(accion, dict) else None
            if isinstance(name, str) and _norm(name) in rasgos:
                out[_norm(name)] = rasgos[_norm(name)]
    return out


def generar_2014(base: Path) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for folder, packs in _PACKS_2014.items():
        textos = _por_nombre(base, packs)
        mapping: dict[str, str] = {}
        for blob in _corpus("canonical_2014", folder):
            english = blob.get("name")
            if isinstance(english, str) and _norm(english) in textos:
                mapping[blob["slug"]] = textos[_norm(english)]
        result[folder] = dict(sorted(mapping.items()))
    rasgos = _por_nombre(base, ("monsterfeatures",))
    acciones: dict[str, str] = {}
    for blob in _corpus("canonical_2014", "monsters"):
        acciones |= _acciones_2014(blob, rasgos)
    result["monster_actions"] = dict(sorted(acciones.items()))
    nombres = _nombres_por_nombre(base, ("monsterfeatures",))
    result["monster_action_names"] = {k: nombres[k] for k in sorted(acciones) if k in nombres}
    reglas = json.loads((base / "compendium" / "dnd5e.rules.json").read_text(encoding="utf-8"))
    paginas = reglas["entries"]["Appendix A: Conditions"]["pages"]
    result["conditions"] = {
        slug: paginas[slug.title()]["text"]
        for slug in _CONDICIONES
        if slug.title() in paginas and paginas[slug.title()].get("text")
    }
    return result


def _acciones_2024(base: Path, foundry: Path | None) -> tuple[dict[str, str], dict[str, str]]:
    """``"<slug>|<nombre>"`` -> texto, para las acciones y rasgos de cada
    monstruo 2024: el id de cada una sale de la fuente de Foundry del monstruo."""
    if foundry is None:
        return {}, {}
    import yaml

    traducidos = json.loads(
        (base / "compendium" / "dnd5e.actors24.json").read_text(encoding="utf-8")
    ).get("entries", {})
    por_nombre: dict[str, str] = {}
    for blob in _corpus("canonical", "monsters"):
        if isinstance(blob.get("name"), str):
            por_nombre[_norm(blob["name"])] = blob["slug"]
    out: dict[str, str] = {}
    nombres: dict[str, str] = {}
    for path in (foundry / "packs" / "_source" / "actors24").rglob("*.yml"):
        actor = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(actor, dict) or actor.get("type") != "npc":
            continue
        slug = por_nombre.get(_norm(str(actor.get("name", ""))))
        items = (traducidos.get(actor.get("_id"), {}) or {}).get("items") or {}
        if slug is None or not items:
            continue

        def nombre_item(m: re.Match[str], items: dict[str, Any] = items) -> str:
            return str((items.get(m.group(1)) or {}).get("name") or m.group(0))

        for item in actor.get("items") or []:
            traducido = items.get(item.get("_id"), {})
            texto = _texto(traducido)
            if texto and isinstance(item.get("name"), str):
                clave = f"{slug}|{_norm(item['name'])}"
                # [[/item .id]]: el nombre (traducido) de la otra acción.
                out[clave] = re.sub(r"\[\[/item \.([A-Za-z0-9]{16})\]\]", nombre_item, texto)
                if isinstance(traducido.get("name"), str):
                    nombres[clave] = traducido["name"].strip()
    return out, nombres


def generar_2024(base: Path, foundry: Path | None) -> dict[str, dict[str, str]]:
    ids = _ids_de_foundry(foundry)
    result: dict[str, dict[str, str]] = {}
    for folder, packs in _PACKS_2024.items():
        textos = _por_id(base, packs)
        nombres_id: dict[str, str] = {}
        for pack in packs:
            path = base / "compendium" / f"dnd5e.{pack}.json"
            for ident, value in json.loads(path.read_text(encoding="utf-8"))["entries"].items():
                if isinstance(value, dict) and isinstance(value.get("name"), str):
                    nombres_id.setdefault(ident, value["name"].strip())
        mapping: dict[str, str] = {}
        nombres: dict[str, str] = {}
        for blob in _corpus("canonical", folder):
            uuid = str(blob.get("foundry_uuid") or "")
            candidatos = [uuid.rsplit(".", 1)[-1]] if uuid else []
            english = blob.get("name")
            if isinstance(english, str):
                candidatos += ids.get(_norm(english), [])
            texto = next((textos[c] for c in candidatos if c in textos), None)
            # La traducción de "nightmare" trae por error el texto de otra criatura.
            if texto and (folder, blob["slug"]) != ("monsters", "nightmare"):
                mapping[blob["slug"]] = texto
            nombre = next((nombres_id[c] for c in candidatos if c in nombres_id), None)
            if nombre:
                nombres[blob["slug"]] = nombre
        result[folder] = dict(sorted(mapping.items()))
        result[f"{folder}_names"] = dict(sorted(nombres.items()))
    acciones, nombres = _acciones_2024(base, foundry)
    result["monster_actions"] = dict(sorted(acciones.items()))
    result["monster_action_names"] = dict(sorted(nombres.items()))
    return result


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    foundry = None
    if "--foundry" in argv:
        foundry = Path(argv[argv.index("--foundry") + 1])
        args = [a for a in args if Path(a) != foundry]
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    result = {
        "2014": generar_2014(Path(args[0])),
        "2024": generar_2024(Path(args[1]), foundry),
    }
    OUT.write_text(
        json.dumps(result, indent=0, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    for edicion, grupos in result.items():
        print(edicion, {g: len(m) for g, m in grupos.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
