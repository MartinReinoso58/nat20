"""Subrazas del Manual del Jugador 2014 que no están en el SRD 5.1.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.razas_phb``.
"""

from __future__ import annotations

from tools.contenido_2014.base import Rasgo, Raza, escribir_razas, uses

PHB = "Manual del Jugador (2014)"

RAZAS = [
    Raza(
        "mountain-dwarf",
        "Mountain Dwarf (Enano de las montañas)",
        PHB,
        "Enano robusto acostumbrado a la vida dura en las montañas.",
        walk=25,
        darkvision=60,
        asi={"con": 2, "str": 2},
        languages=["common", "dwarvish"],
        trait_grants=[
            "dr:poison",
            "weapon:sim:handaxe",
            "weapon:sim:lighthammer",
            "weapon:mar:battleaxe",
            "weapon:mar:warhammer",
            "armor:lgt",
            "armor:med",
        ],
        rasgos_existentes=["dwarven-resilience", "stonecunning"],
        rasgos=[
            Rasgo(
                "dwarven-armor-training",
                "Dwarven Armor Training (Entrenamiento enano con armaduras)",
                0,
                "Competencia con armaduras ligeras y medias. La velocidad no baja por usar "
                "armadura pesada.",
            )
        ],
        creature_subtype="dwarf",
    ),
    Raza(
        "wood-elf",
        "Wood Elf (Elfo de los bosques)",
        PHB,
        "Elfo de reflejos y sentidos agudos que vive en los bosques.",
        walk=35,
        darkvision=60,
        asi={"dex": 2, "wis": 1},
        languages=["common", "elvish"],
        trait_grants=[
            "skills:prc",
            "weapon:sim:shortbow",
            "weapon:mar:longbow",
            "weapon:mar:longsword",
            "weapon:mar:shortsword",
        ],
        rasgos_existentes=["fey-ancestry", "trance"],
        rasgos=[
            Rasgo(
                "mask-of-the-wild",
                "Mask of the Wild (Máscara de la naturaleza)",
                0,
                "Puede intentar esconderse aunque solo esté ligeramente oscurecido por "
                "follaje, lluvia intensa, nieve, niebla u otros fenómenos naturales.",
            )
        ],
        creature_subtype="elf",
    ),
    Raza(
        "dark-elf",
        "Dark Elf / Drow (Elfo oscuro)",
        PHB,
        "Elfo de la Infraoscuridad, con visión excelente y sensible al sol.",
        darkvision=120,
        asi={"dex": 2, "cha": 1},
        languages=["common", "elvish"],
        trait_grants=[
            "skills:prc",
            "weapon:mar:rapier",
            "weapon:sim:shortsword",
            "weapon:mar:handcrossbow",
        ],
        rasgos_existentes=["fey-ancestry", "trance"],
        rasgos=[
            Rasgo(
                "superior-darkvision",
                "Superior Darkvision (Visión en la oscuridad superior)",
                0,
                "Visión en la oscuridad de 120 pies.",
            ),
            Rasgo(
                "sunlight-sensitivity",
                "Sunlight Sensitivity (Sensibilidad a la luz del sol)",
                0,
                "Desventaja en ataques y en pruebas de Percepción basadas en la vista cuando "
                "él, el objetivo o lo que intenta percibir está bajo luz solar directa.",
            ),
            Rasgo(
                "drow-magic",
                "Drow Magic (Magia drow)",
                0,
                "Conoce el truco luces danzantes. En nivel 3, fuego feérico una vez por descanso "
                "largo; en nivel 5, oscuridad una vez por descanso largo. Aptitud: CAR.",
                uses=uses("1"),
            ),
        ],
        creature_subtype="elf",
    ),
    Raza(
        "stout-halfling",
        "Stout Halfling (Mediano fornido)",
        PHB,
        "Mediano resistente, se dice que con algo de sangre enana.",
        size="small",
        walk=25,
        asi={"dex": 2, "con": 1},
        languages=["common", "halfling"],
        trait_grants=["dr:poison"],
        rasgos_existentes=["lucky", "brave", "halfling-nimbleness"],
        rasgos=[
            Rasgo(
                "stout-resilience",
                "Stout Resilience (Resistencia de los fornidos)",
                0,
                "Ventaja en salvaciones contra veneno y resistencia al daño de veneno.",
            )
        ],
        creature_subtype="halfling",
    ),
    Raza(
        "forest-gnome",
        "Forest Gnome (Gnomo de los bosques)",
        PHB,
        "Gnomo esquivo con talento natural para la ilusión.",
        size="small",
        walk=25,
        darkvision=60,
        asi={"int": 2, "dex": 1},
        languages=["common", "gnomish"],
        rasgos_existentes=["gnome-cunning"],
        rasgos=[
            Rasgo(
                "natural-illusionist",
                "Natural Illusionist (Ilusionista nato)",
                0,
                "Conoce el truco ilusión menor; aptitud INT.",
            ),
            Rasgo(
                "speak-with-small-beasts",
                "Speak with Small Beasts (Hablar con bestias pequeñas)",
                0,
                "Puede comunicar ideas simples a bestias Pequeñas o menores.",
            ),
        ],
        creature_subtype="gnome",
    ),
    Raza(
        "variant-human",
        "Variant Human (Humano variante)",
        PHB,
        "Humano con la regla opcional: +1 a dos características, una habilidad y una dote.",
        asi={},
        asi_puntos=2,
        asi_tope=1,
        languages=["common"],
        rasgos=[
            Rasgo(
                "variant-human-traits",
                "Variant Human Traits (Rasgos del humano variante)",
                0,
                "+1 a dos características distintas a elección, competencia en una habilidad y "
                "una dote a elección, más un idioma adicional.",
            )
        ],
        creature_subtype="human",
    ),
]


def main() -> None:
    escritos = escribir_razas(RAZAS)
    print(f"[contenido-2014] razas del Manual del Jugador: {len(escritos)} archivos")


if __name__ == "__main__":
    main()
