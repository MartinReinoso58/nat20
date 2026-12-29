"""Ayudas para cargar a mano contenido 2014 que no está en el SRD 5.1.

Cada entrada lleva ``provenance.source = "homebrew"``,
``license_tag = "uso-personal"`` y ``review.known_divergence`` (así
``tools.regen_2014`` no la borra). Las descripciones son resúmenes propios de
la mecánica, no el texto de los libros.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CANONICAL_2014 = ROOT / "src" / "dnd5e_srd_data" / "canonical_2014"
INGEST_DATE = date(2026, 12, 14)
VERSION = "contenido-2014-manual-v1"


@dataclass
class Rasgo:
    slug: str
    name: str
    level: int
    description: str
    uses: dict[str, Any] | None = None
    passive_effects: list[dict[str, Any]] = field(default_factory=list)
    # Actividad propia (aliento de los dracónidos de Fizban…) y tablas
    # ScaleValue del rasgo (``@scale.<slug>.<id>``).
    activities: list[dict[str, Any]] = field(default_factory=list)
    advancement: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Subclase:
    slug: str
    name: str
    class_identifier: str
    libro: str
    description: str
    rasgos: list[Rasgo]


# Subclases lanzadoras de un tercio (PHB 2014): conjuros de mago con INT.
_TERCIO_INT = frozenset({"eldritch-knight", "arcane-trickster"})


def _provenance(libro: str) -> dict[str, Any]:
    return {
        "source": "homebrew",
        "source_url": f"libro:{libro}",
        "ingest_date": INGEST_DATE.isoformat(),
        "ingest_version": VERSION,
        "srd_version": ["5.1"],
        "license_tag": "uso-personal",
    }


def _review(libro: str) -> dict[str, Any]:
    return {
        "known_divergence": f"Contenido 2014 fuera del SRD, cargado a mano desde {libro}.",
        "requires_user_decision": False,
    }


def uses(max_: str, period: str = "lr") -> dict[str, Any]:
    return {"max": max_, "spent": 0, "recovery": [{"period": period, "type": "recoverAll"}]}


def escribir(subclases: list[Subclase]) -> list[Path]:
    """Valida cada entrada con el esquema y la escribe en ``canonical_2014``."""
    from dnd5e_srd_data.schema.class_ import Subclass
    from dnd5e_srd_data.schema.feature import Feature
    from tools.contenido_2014.opciones_subclase import elecciones_de

    escritos: list[Path] = []
    for sub in subclases:
        for r in sub.rasgos:
            feature = Feature.model_validate(
                {
                    "slug": r.slug,
                    "name": r.name,
                    "description": r.description,
                    "feature_type": "subclass_feature",
                    "source_slug": sub.slug,
                    "activities": r.activities,
                    "advancement": r.advancement,
                    "passive_effects": r.passive_effects,
                    "uses": r.uses,
                    "provenance": _provenance(sub.libro),
                    "review": _review(sub.libro),
                }
            )
            path = CANONICAL_2014 / "features" / f"{r.slug}.json"
            if path.exists():
                previo = json.loads(path.read_text(encoding="utf-8"))
                if (previo.get("provenance") or {}).get("source") != "homebrew":
                    raise ValueError(f"{r.slug} pisaría un rasgo del SRD")
            path.write_text(
                json.dumps(feature.model_dump(mode="json"), indent=2, sort_keys=True),
                encoding="utf-8",
            )
            escritos.append(path)
        subclass = Subclass.model_validate(
            {
                "slug": sub.slug,
                "name": sub.name,
                "description": sub.description,
                "identifier": sub.slug,
                "class_identifier": sub.class_identifier,
                "spellcasting": (
                    {"ability": "int", "progression": "third"}
                    if sub.slug in _TERCIO_INT
                    else {"ability": "", "progression": "none"}
                ),
                "granted_features": [
                    {"ref_type": "feature", "slug": r.slug, "level": r.level, "optional": False}
                    for r in sub.rasgos
                ],
                "feature_choices": elecciones_de(sub.slug),
                "provenance": _provenance(sub.libro),
                "review": _review(sub.libro),
            }
        )
        path = CANONICAL_2014 / "subclasses" / f"{sub.slug}.json"
        path.write_text(
            json.dumps(subclass.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        escritos.append(path)
    # Índice inverso clase → subclases.
    for sub in subclases:
        class_path = CANONICAL_2014 / "classes" / f"{sub.class_identifier}.json"
        blob = json.loads(class_path.read_text(encoding="utf-8"))
        ids = set(blob.get("subclass_identifiers") or [])
        ids.add(sub.slug)
        blob["subclass_identifiers"] = sorted(ids)
        class_path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")
    return escritos


@dataclass
class Raza:
    slug: str
    name: str
    libro: str
    description: str
    size: str = "medium"
    walk: int = 30
    darkvision: int | None = None
    asi: dict[str, int] = field(default_factory=dict)
    languages: list[str] = field(default_factory=lambda: ["common"])
    trait_grants: list[str] = field(default_factory=list)
    rasgos_existentes: list[str] = field(default_factory=list)
    rasgos: list[Rasgo] = field(default_factory=list)
    creature_subtype: str = ""
    creature_type: str = "humanoid"
    extra_movement: dict[str, int] = field(default_factory=dict)
    # +N a elección (semielfo, humano variante, Mordenkainen...): puntos a
    # repartir y tope por característica, elegidos con ``species:`` en el build.
    asi_puntos: int = 0
    asi_tope: int = 2


# Habilidades a elección de razas fuera del SRD (datos de juego, no texto de
# los libros): slug → [(cantidad, códigos de habilidad o "*")]. Se escriben
# como avance Trait con ``choices``, igual que el semielfo del SRD, para que
# la interfaz las ofrezca.
HABILIDADES_A_ELECCION: dict[str, list[tuple[int, list[str]]]] = {
    "variant-human": [(1, ["*"])],
    "kenku-volo": [(2, ["acr", "dec", "ste", "slt"])],
    "kenku-motm": [(2, ["*"])],
    "lizardfolk-volo": [(2, ["ani", "nat", "prc", "ste", "sur"])],
    "lizardfolk-motm": [(2, ["ani", "med", "nat", "prc", "ste", "sur"])],
    "tortle-motm": [(1, ["ani", "med", "nat", "prc", "ste", "sur"])],
    "changeling-eberron": [(2, ["dec", "ins", "itm", "per"])],
    "changeling-motm": [(2, ["dec", "ins", "itm", "prf", "per"])],
    "centaur-motm": [(1, ["ani", "med", "nat", "sur"])],
    "shifter-motm": [(1, ["acr", "ath", "itm", "sur"])],
    "warforged-eberron": [(1, ["*"])],
    "leonin-moot": [(1, ["ath", "itm", "prc", "sur"])],
}


def _avance_habilidades(slug: str) -> list[dict[str, Any]]:
    return [
        {
            "class_restriction": "",
            "configuration": {
                "allowReplacements": False,
                "choices": [{"count": n, "pool": [f"skills:{c}" for c in pool]}],
                "grants": [],
                "mode": "default",
            },
            "hint": "",
            "id": f"hab{i}{slug[:12]}",
            "level": 0,
            "title": "",
            "type": "Trait",
            "value": {"chosen": []},
        }
        for i, (n, pool) in enumerate(HABILIDADES_A_ELECCION.get(slug, []))
    ]


def escribir_razas(razas: list[Raza]) -> list[Path]:
    """Valida y escribe razas 2014 (y sus rasgos nuevos) en ``canonical_2014``.
    ``rasgos_existentes`` reutiliza rasgos ya generados (``fey-ancestry``…)."""
    from dnd5e_srd_data.schema.feature import Feature
    from dnd5e_srd_data.schema.species import Species

    escritos: list[Path] = []
    for raza in razas:
        for r in raza.rasgos:
            path = CANONICAL_2014 / "features" / f"{r.slug}.json"
            if path.exists():
                previo = json.loads(path.read_text(encoding="utf-8"))
                if (previo.get("provenance") or {}).get("source") != "homebrew":
                    raise ValueError(f"{r.slug} pisaría un rasgo del SRD")
            feature = Feature.model_validate(
                {
                    "slug": r.slug,
                    "name": r.name,
                    "description": r.description,
                    "feature_type": "species_trait",
                    "source_slug": raza.slug,
                    "activities": r.activities,
                    "advancement": r.advancement,
                    "passive_effects": r.passive_effects,
                    "uses": r.uses,
                    "provenance": _provenance(raza.libro),
                    "review": _review(raza.libro),
                }
            )
            path.write_text(
                json.dumps(feature.model_dump(mode="json"), indent=2, sort_keys=True),
                encoding="utf-8",
            )
            escritos.append(path)
        for slug in raza.rasgos_existentes:
            if not (CANONICAL_2014 / "features" / f"{slug}.json").is_file():
                raise ValueError(f"{raza.slug}: el rasgo {slug} no existe en canonical_2014")
        fixed = {k: raza.asi.get(k, 0) for k in ("str", "dex", "con", "int", "wis", "cha")}
        species = Species.model_validate(
            {
                "slug": raza.slug,
                "name": raza.name,
                "description": raza.description,
                "creature_type": {
                    "value": raza.creature_type,
                    "subtype": raza.creature_subtype,
                    "custom": "",
                },
                "size": raza.size,
                "movement": {"walk": raza.walk, **raza.extra_movement},
                "senses": {"darkvision": raza.darkvision},
                "languages": raza.languages,
                "trait_grants": raza.trait_grants,
                "advancement": [
                    {
                        "class_restriction": "",
                        "configuration": {
                            "cap": raza.asi_tope,
                            "fixed": fixed,
                            "locked": [],
                            "points": raza.asi_puntos,
                        },
                        "hint": "",
                        "id": f"asi{raza.slug[:13]}",
                        "level": 0,
                        "title": "",
                        "type": "AbilityScoreImprovement",
                        "value": {},
                    },
                    *_avance_habilidades(raza.slug),
                ],
                "granted_features": [
                    {"ref_type": "feature", "slug": s, "level": 0, "optional": False}
                    for s in [*raza.rasgos_existentes, *(r.slug for r in raza.rasgos)]
                ],
                "provenance": _provenance(raza.libro),
                "review": _review(raza.libro),
            }
        )
        path = CANONICAL_2014 / "species" / f"{raza.slug}.json"
        path.write_text(
            json.dumps(species.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        escritos.append(path)
    return escritos


def sc(
    slug: str,
    name: str,
    clase: str,
    libro: str,
    desc: str,
    rasgos: list[tuple[int, str, str, str]],
    usos: dict[str, dict[str, Any]] | None = None,
) -> Subclase:
    """Atajo: ``rasgos`` como (nivel, sufijo, nombre, descripción); el slug de
    cada rasgo es ``<subclase>-<sufijo>``."""
    usos = usos or {}
    return Subclase(
        slug,
        name,
        clase,
        libro,
        desc,
        [Rasgo(f"{slug}-{suf}", n, lvl, d, uses=usos.get(suf)) for lvl, suf, n, d in rasgos],
    )
