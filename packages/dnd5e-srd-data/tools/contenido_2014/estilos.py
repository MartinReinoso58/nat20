"""Estilos de combate opcionales del Caldero de Tasha (2014).

Resúmenes propios de la mecánica (no el texto del libro). Se agregan como
rasgos y se suman a las listas de estilos de guerrero, paladín, explorador y
del Campeón. El motor aplica Combate a ciegas (vista ciega 10 pies), Combate
con armas arrojadizas (+2 al daño al lanzarlas) y Combate sin armas (golpe sin
armas d6, d8 sin escudo). Intercepción, Técnica superior, Guerrero bendito y
Guerrero druídico quedan descritos.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.estilos``.
"""

from __future__ import annotations

import json
from typing import Any

from tools.contenido_2014.base import CANONICAL_2014, _provenance, _review

TCE = "Caldero de Tasha para todo"

GUERRERO, PALADIN, EXPLORADOR = "fighter", "paladin", "ranger"

# (slug, nombre, clases, descripción, efectos pasivos)
ESTILOS: list[tuple[str, str, tuple[str, ...], str, list[dict[str, Any]]]] = [
    (
        "blind-fighting",
        "Blind Fighting",
        (GUERRERO, PALADIN, EXPLORADOR),
        "Vista ciega a 10 pies: ves lo que no está detrás de cobertura total, "
        "aunque estés cegado o a oscuras, y también a lo invisible.",
        [
            {
                "changes": [
                    {
                        "key": "system.attributes.senses.blindsight",
                        "mode": 4,
                        "priority": None,
                        "value": "10",
                    }
                ],
                "description": "",
                "disabled": False,
                "duration": None,
                "id": "nat20blindfight",
                "name": "Fighting Style: Blind Fighting",
                "statuses": [],
                "transfer": True,
            }
        ],
    ),
    (
        "interception",
        "Interception",
        (GUERRERO, PALADIN),
        "Reacción cuando golpean a otra criatura a 5 pies de vos: reducís el "
        "daño en 1d10 + tu bonificador de competencia. Necesitás escudo o un "
        "arma sencilla o marcial en la mano.",
        [],
    ),
    (
        "superior-technique",
        "Superior Technique",
        (GUERRERO,),
        "Aprendés una maniobra del Maestro de batalla y ganás un dado de "
        "superioridad d6, que se recupera con descanso corto o largo.",
        [],
    ),
    (
        "thrown-weapon-fighting",
        "Thrown Weapon Fighting",
        (GUERRERO, EXPLORADOR),
        "Sacás un arma arrojadiza como parte del ataque y sumás +2 al daño de "
        "los ataques a distancia con armas arrojadizas.",
        [],
    ),
    (
        "unarmed-fighting",
        "Unarmed Fighting",
        (GUERRERO,),
        "Tu golpe sin armas hace 1d6 + FUE contundente (1d8 sin armas ni "
        "escudo). Al empezar tu turno, 1d4 contundente a quien tengas agarrado.",
        [],
    ),
    (
        "blessed-warrior",
        "Blessed Warrior",
        (PALADIN,),
        "Aprendés dos trucos de clérigo; usan Carisma y cuentan como conjuros de paladín.",
        [],
    ),
    (
        "druidic-warrior",
        "Druidic Warrior",
        (EXPLORADOR,),
        "Aprendés dos trucos de druida; usan Sabiduría y cuentan como conjuros de explorador.",
        [],
    ),
]


def _agregar_al_pool(path_rel: str, slugs: list[str]) -> None:
    path = CANONICAL_2014 / path_rel
    blob = json.loads(path.read_text(encoding="utf-8"))
    for choice in blob.get("feature_choices") or []:
        if choice.get("restriction_subtype") != "fightingStyle":
            continue
        presentes = {p["slug"] for p in choice["pool"]}
        for slug in slugs:
            if slug not in presentes:
                choice["pool"].append(
                    {"level": 0, "optional": False, "ref_type": "feature", "slug": slug}
                )
    path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")


def main() -> None:
    from dnd5e_srd_data.schema.feature import Feature

    for slug, nombre, _clases, descripcion, efectos in ESTILOS:
        feature = Feature.model_validate(
            {
                "slug": slug,
                "name": nombre,
                "description": descripcion,
                "feature_type": "class_feature",
                "source_slug": "shared-features",
                "activities": [],
                "passive_effects": efectos,
                "uses": None,
                "provenance": _provenance(TCE),
                "review": _review(TCE),
            }
        )
        (CANONICAL_2014 / "features" / f"{slug}.json").write_text(
            json.dumps(feature.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
    for clase in (GUERRERO, PALADIN, EXPLORADOR):
        _agregar_al_pool(
            f"classes/{clase}.json", [s for s, _, clases, _, _ in ESTILOS if clase in clases]
        )
    # El estilo adicional del Campeón sale de la lista del guerrero.
    _agregar_al_pool(
        "subclasses/champion.json", [s for s, _, clases, _, _ in ESTILOS if GUERRERO in clases]
    )


if __name__ == "__main__":
    main()
