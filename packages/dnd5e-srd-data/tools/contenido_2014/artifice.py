# ruff: noqa: E501  (descripciones largas en datos)
"""Artífice 2014 (Eberron: Surgiendo de la Última Guerra / Caldero de Tasha):
clase y sus cuatro especialidades. Solo mecánicas resumidas.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.artifice`` (antes de las subclases).
"""

from __future__ import annotations

import json

from tools.contenido_2014.base import (
    CANONICAL_2014,
    Rasgo,
    Subclase,
    _provenance,
    _review,
    escribir,
    sc,
    uses,
)
from tools.contenido_2014.opciones import pool_infusiones

TCE = "Caldero de Tasha para todo"
ERLW = "Eberron: Surgiendo de la Última Guerra"
INT = uses("max(1,@abilities.int.mod)")
LR1 = uses("1")
PB = uses("@prof")

RASGOS_CLASE = [
    (
        1,
        "magical-tinkering",
        "Retoques mágicos",
        "Imbuye objetos diminutos con luz, mensajes, sonidos u olores (hasta INT objetos).",
    ),
    (
        1,
        "spellcasting",
        "Lanzamiento de conjuros",
        "Medio lanzador (redondeo hacia arriba) con INT; prepara nivel / 2 + INT conjuros; foco: herramientas.",
    ),
    (
        2,
        "infuse-item",
        "Infundir objeto",
        "Conoce infusiones (4 en nivel 2, crecen) y mantiene hasta 2 objetos infundidos (3 en 6, 4 en 10, 5 en 14, 6 en 18).",
    ),
    (
        3,
        "artificer-specialist",
        "Especialista artífice",
        "Elige especialidad: Alquimista, Armero, Artillero o Herrero de batalla.",
    ),
    (
        3,
        "the-right-tool-for-the-job",
        "La herramienta adecuada",
        "Crea en 1 hora unas herramientas de artesano.",
    ),
    (
        6,
        "tool-expertise",
        "Pericia con herramientas",
        "Doble competencia en pruebas con herramientas.",
    ),
    (
        7,
        "flash-of-genius",
        "Destello de genio",
        "Reacción: +INT a una prueba o salvación de una criatura a 30 pies; INT usos.",
    ),
    (
        10,
        "magic-item-adept",
        "Adepto en objetos mágicos",
        "Sintoniza 4 objetos y crea comunes o poco comunes más rápido y barato.",
    ),
    (
        11,
        "spell-storing-item",
        "Objeto almacenador de conjuros",
        "Guarda un conjuro de nivel 1-2 que se usa 2 × INT veces.",
    ),
    (
        14,
        "magic-item-savant",
        "Sabio en objetos mágicos",
        "Sintoniza 5 objetos e ignora requisitos de clase, raza, conjuro y nivel.",
    ),
    (18, "magic-item-master", "Maestro de objetos mágicos", "Sintoniza 6 objetos."),
    (
        20,
        "soul-of-artifice",
        "Alma del artificio",
        "+1 a salvaciones por objeto sintonizado; al caer a 0 PG, terminas una infusión para quedar a 1.",
    ),
]
USOS_CLASE = {"flash-of-genius": INT}

SUBCLASES: list[Subclase] = [
    sc(
        "alchemist",
        "Alchemist (Alquimista)",
        "artificer",
        TCE,
        "Artífice de pociones.",
        [
            (3, "tool-proficiency", "Competencia con herramientas", "Suministros de alquimista."),
            (
                3,
                "experimental-elixir",
                "Elixir experimental",
                "Tras un descanso largo, un elixir aleatorio (curación, rapidez, resiliencia, audacia, vuelo o transformación); más en 6 y 15; también gastando espacios.",
            ),
            (
                5,
                "alchemical-savant",
                "Sabio alquímico",
                "+INT a curación y a daño de ácido, fuego, necrótico o veneno de tus conjuros.",
            ),
            (
                9,
                "restorative-reagents",
                "Reactivos restauradores",
                "Los elixires dan 2d6 + INT PG temporales; restablecimiento menor sin espacio INT veces.",
            ),
            (
                15,
                "chemical-mastery",
                "Maestría química",
                "Resistencia al ácido y al veneno, inmune a envenenado; restablecimiento mayor y curar sin espacio, cada uno 1/desc. largo.",
            ),
        ],
        {"restorative-reagents": INT, "chemical-mastery": LR1},
    ),
    sc(
        "armorer",
        "Armorer (Armero)",
        "artificer",
        TCE,
        "Artífice con armadura arcana.",
        [
            (
                3,
                "tools-of-the-trade",
                "Herramientas del oficio",
                "Armadura pesada y herramientas de herrero.",
            ),
            (
                3,
                "arcane-armor",
                "Armadura arcana",
                "Tu armadura es foco, reemplaza miembros y no puede quitarse contra tu voluntad.",
            ),
            (
                3,
                "armor-model",
                "Modelo de armadura",
                "Guardián (guanteletes 1d8 trueno con desventaja contra otros y Campo defensivo de PG temporales) o Infiltrador (rayo de 1d6 relámpago a 90 pies, +5 velocidad, ventaja en Sigilo).",
            ),
            (5, "extra-attack", "Ataque adicional", "Dos ataques con la acción de Atacar."),
            (
                9,
                "armor-modifications",
                "Modificaciones de armadura",
                "Cuatro piezas para infusiones (casco, pecho, botas, armas) y dos infusiones extra.",
            ),
            (
                15,
                "perfected-armor",
                "Armadura perfeccionada",
                "Guardián: atraer 30 pies y atacar como reacción. Infiltrador: +1d6 al impactar y desventaja contra el objetivo.",
            ),
        ],
    ),
    sc(
        "artillerist",
        "Artillerist (Artillero)",
        "artificer",
        TCE,
        "Artífice de cañones mágicos.",
        [
            (
                3,
                "tool-proficiency",
                "Competencia con herramientas",
                "Útiles de tallador de madera.",
            ),
            (
                3,
                "eldritch-cannon",
                "Cañón arcano",
                "Acción: cañón Pequeño o Diminuto 1 hora: Lanzallamas (2d8 fuego, cono), Balista de fuerza (2d8 fuerza y empuje) o Protector (1d8 + INT PG temporales); 1/desc. largo o un espacio.",
            ),
            (
                5,
                "arcane-firearm",
                "Arma de fuego arcana",
                "Tu varita, bastón o vara suma 1d8 al daño de tus conjuros.",
            ),
            (
                9,
                "explosive-cannon",
                "Cañón explosivo",
                "El cañón hace 3d8 y puedes detonarlo (3d8 en 20 pies).",
            ),
            (
                15,
                "fortified-position",
                "Posición fortificada",
                "Dos cañones a la vez y media cobertura a 10 de ellos.",
            ),
        ],
        {"eldritch-cannon": LR1},
    ),
    sc(
        "battle-smith",
        "Battle Smith (Herrero de Batalla)",
        "artificer",
        ERLW,
        "Artífice con un defensor de acero.",
        [
            (3, "tool-proficiency", "Competencia con herramientas", "Herramientas de herrero."),
            (
                3,
                "battle-ready",
                "Listo para la batalla",
                "Armas marciales; INT para atacar con armas mágicas.",
            ),
            (
                3,
                "steel-defender",
                "Defensor de acero",
                "Constructo compañero (PG 2 + INT + 5 × nivel) que actúa con tu acción adicional; reacción para dar desventaja a un ataque.",
            ),
            (5, "extra-attack", "Ataque adicional", "Dos ataques con la acción de Atacar."),
            (
                9,
                "arcane-jolt",
                "Sacudida arcana",
                "Al impactar tú o el defensor, +2d6 fuerza o curar 2d6; INT usos.",
            ),
            (
                15,
                "improved-defender",
                "Defensor mejorado",
                "Sacudida de 4d6; el defensor tiene +2 CA y su reacción daña 1d4 + INT.",
            ),
        ],
        {"arcane-jolt": INT},
    ),
]


def _clase_artifice() -> None:
    from dnd5e_srd_data.schema.class_ import Class
    from dnd5e_srd_data.schema.feature import Feature

    for _lvl, suf, name, desc in RASGOS_CLASE:
        feature = Feature.model_validate(
            {
                "slug": f"artificer-{suf}",
                "name": name,
                "description": desc,
                "feature_type": "class_feature",
                "source_slug": "artificer",
                "uses": USOS_CLASE.get(suf),
                "provenance": _provenance(TCE),
                "review": _review(TCE),
            }
        )
        (CANONICAL_2014 / "features" / f"artificer-{suf}.json").write_text(
            json.dumps(feature.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
    paladin = json.loads((CANONICAL_2014 / "classes" / "paladin.json").read_text(encoding="utf-8"))

    def asi(level: int) -> dict:
        return {
            "class_restriction": "",
            "configuration": {
                "cap": 2,
                "fixed": dict.fromkeys(("cha", "con", "dex", "int", "str", "wis"), 0),
                "locked": [],
                "points": 2,
            },
            "hint": "",
            "id": f"artificerasi{level:02d}",
            "level": level,
            "title": "Ability Score Improvement",
            "type": "AbilityScoreImprovement",
            "value": {},
        }

    def trait(level: int, grants: list[str], choices=None, ident="", restriccion="") -> dict:
        return {
            "class_restriction": restriccion,
            "configuration": {
                "allowReplacements": False,
                "choices": choices or [],
                "grants": grants,
                "mode": "default",
            },
            "hint": "",
            "id": f"artificertr{ident}",
            "level": level,
            "title": "",
            "type": "Trait",
            "value": {},
        }

    hit_points = next(a for a in paladin["advancement"] if a["type"] == "HitPoints")
    subclass = next(a for a in paladin["advancement"] if a["type"] == "Subclass")
    advancement = [
        dict(hit_points, id="artificerhitpts1"),
        # "primary": solo si artífice es la primera clase. Como clase secundaria da
        # armaduras, escudos y las dos herramientas fijas. El orden importa: los
        # personajes guardados nombran cada elección por su posición.
        trait(
            1,
            ["armor:lgt", "armor:med", "armor:shl", "tool:thief", "tool:art:tinker"],
            ident="armor",
        ),
        trait(1, ["weapon:sim"], ident="weapons", restriccion="primary"),
        trait(1, ["saves:con", "saves:int"], ident="saves", restriccion="primary"),
        trait(
            1,
            [],
            [
                {
                    "count": 2,
                    "pool": [
                        "skills:arc",
                        "skills:his",
                        "skills:inv",
                        "skills:med",
                        "skills:nat",
                        "skills:prc",
                        "skills:slt",
                    ],
                },
                {"count": 1, "pool": ["tool:art:*"]},
            ],
            ident="skills",
            restriccion="primary",
        ),
        dict(subclass, id="artificersubcls3", level=3, title="Artificer Specialist"),
        *(asi(level) for level in (4, 8, 12, 16, 19)),
    ]
    cls = Class.model_validate(
        {
            "slug": "artificer",
            "name": "Artificer (Artífice)",
            "description": "Inventor que canaliza la magia a través de objetos.",
            "identifier": "artificer",
            "hit_die": "d8",
            "primary_ability": {"all": True, "value": ["int"]},
            "spellcasting": {"ability": "int", "progression": "artificer"},
            "saving_throws": ["con", "int"],
            "wealth": "5d4 * 10",
            "advancement": advancement,
            "granted_features": [
                {"ref_type": "feature", "slug": f"artificer-{suf}", "level": lvl, "optional": False}
                for lvl, suf, _, _ in RASGOS_CLASE
            ],
            "feature_choices": [pool_infusiones()],
            "provenance": _provenance(TCE),
            "review": _review(TCE),
        }
    )
    (CANONICAL_2014 / "classes" / "artificer.json").write_text(
        json.dumps(cls.model_dump(mode="json"), indent=2, sort_keys=True), encoding="utf-8"
    )


def main() -> None:
    _clase_artifice()
    escritos = escribir(SUBCLASES)
    print(
        f"[contenido-2014] artífice: clase y {len(SUBCLASES)} especialidades ({len(escritos)} archivos)"
    )


if __name__ == "__main__":
    main()


__all__ = ["SUBCLASES", "Rasgo", "main"]
