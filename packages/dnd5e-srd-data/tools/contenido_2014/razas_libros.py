# ruff: noqa: E501  (descripciones largas en datos)
"""Razas 2014 de los suplementos: Volo, Mordenkainen presenta Monstruos del
Multiverso, Eberron, Costa de la Espada y Tasha.

Las versiones de cada libro se guardan por separado (``-volo``, ``-motm``…):
la misma raza cambia de reglas entre Volo (2016) y Mordenkainen (2022).

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.razas_libros``.
"""

from __future__ import annotations

from typing import Any

from tools.contenido_2014.base import Rasgo, Raza, escribir_razas, uses

VOLO = "Guía de Monstruos de Volo"
MOTM = "Mordenkainen presenta Monstruos del Multiverso"
ERLW = "Eberron: Surgiendo de la Última Guerra"
SCAG = "Guía del Aventurero de la Costa de la Espada"
TCE = "Caldero de Tasha para todo"
MOTM_ASI = (
    " Características: +2 a una y +1 a otra, o +1 a tres distintas, a elección "
    "(regla de Mordenkainen)."
)


def raza(
    slug: str,
    name: str,
    libro: str,
    desc: str,
    rasgos: list[tuple[str, str, str]],
    *,
    reuse: tuple[str, ...] = (),
    rasgo_uses: dict[str, dict[str, Any]] | None = None,
    **kw: Any,
) -> Raza:
    """``rasgos``: (sufijo, nombre, descripción); el slug del rasgo es
    ``<raza>-<sufijo>`` para no chocar con otros rasgos."""
    rasgo_uses = rasgo_uses or {}
    if libro == MOTM:
        desc += MOTM_ASI
        kw.setdefault("asi_puntos", 3)
        kw.setdefault("asi_tope", 2)
    return Raza(
        slug,
        name,
        libro,
        desc,
        rasgos_existentes=list(reuse),
        rasgos=[Rasgo(f"{slug}-{suf}", n, 0, d, uses=rasgo_uses.get(suf)) for suf, n, d in rasgos],
        **kw,
    )


# Las marcas de dragón son variantes o subrazas del Manual del Jugador: hablan
# lo mismo que su raza. Hallazgo reemplaza todos los rasgos y trae el suyo.
IDIOMAS_BASE = {
    "half-elf": ["common", "elvish"],
    "elf": ["common", "elvish"],
    "halfling": ["common", "halfling"],
    "gnome": ["common", "gnomish"],
    "dwarf": ["common", "dwarvish"],
}
MARCA_IDIOMAS = {"finding": ["common", "goblin"]}

ARMAS_ENANAS = [
    "weapon:sim:handaxe",
    "weapon:sim:lighthammer",
    "weapon:mar:battleaxe",
    "weapon:mar:warhammer",
]

LR1 = uses("1")
PB = uses("@prof")

RAZAS: list[Raza] = [
    # ── Volo ────────────────────────────────────────────────────────────────
    raza(
        "aasimar-protector-volo",
        "Protector Aasimar (Volo)",
        VOLO,
        "Aasimar guiado por un ángel protector.",
        [
            (
                "celestial-resistance",
                "Resistencia celestial",
                "Resistencia a necrótico y radiante.",
            ),
            (
                "healing-hands",
                "Manos sanadoras",
                "Acción: cura PG iguales a tu nivel; 1/desc. largo.",
            ),
            ("light-bearer", "Portador de luz", "Conoce el truco luz (CAR)."),
            (
                "radiant-soul",
                "Alma radiante",
                "Desde nivel 3, acción: 1 minuto con vuelo 30 pies y +nivel de daño radiante "
                "una vez por turno; 1/desc. largo.",
            ),
        ],
        rasgo_uses={"healing-hands": LR1, "radiant-soul": LR1},
        darkvision=60,
        asi={"cha": 2, "wis": 1},
        languages=["common", "celestial"],
        trait_grants=["dr:necrotic", "dr:radiant"],
        creature_subtype="aasimar",
    ),
    raza(
        "aasimar-scourge-volo",
        "Scourge Aasimar (Volo)",
        VOLO,
        "Aasimar con una luz divina que arde en su interior.",
        [
            (
                "celestial-resistance",
                "Resistencia celestial",
                "Resistencia a necrótico y radiante.",
            ),
            (
                "healing-hands",
                "Manos sanadoras",
                "Acción: cura PG iguales a tu nivel; 1/desc. largo.",
            ),
            ("light-bearer", "Portador de luz", "Conoce el truco luz (CAR)."),
            (
                "radiant-consumption",
                "Consunción radiante",
                "Desde nivel 3, acción: 1 minuto irradiando luz; al final de cada turno, mitad "
                "del nivel de daño radiante a ti y a todo a 10 pies, y +nivel radiante una vez "
                "por turno; 1/desc. largo.",
            ),
        ],
        rasgo_uses={"healing-hands": LR1, "radiant-consumption": LR1},
        darkvision=60,
        asi={"cha": 2, "con": 1},
        languages=["common", "celestial"],
        trait_grants=["dr:necrotic", "dr:radiant"],
        creature_subtype="aasimar",
    ),
    raza(
        "aasimar-fallen-volo",
        "Fallen Aasimar (Volo)",
        VOLO,
        "Aasimar que dio la espalda a su naturaleza celestial.",
        [
            (
                "celestial-resistance",
                "Resistencia celestial",
                "Resistencia a necrótico y radiante.",
            ),
            (
                "healing-hands",
                "Manos sanadoras",
                "Acción: cura PG iguales a tu nivel; 1/desc. largo.",
            ),
            ("light-bearer", "Portador de luz", "Conoce el truco luz (CAR)."),
            (
                "necrotic-shroud",
                "Sudario necrótico",
                "Desde nivel 3, acción: criaturas a 10 pies salvan CAR (CD 8+comp+CAR) o quedan "
                "asustadas hasta tu siguiente turno; 1 minuto con +nivel necrótico una vez por "
                "turno; 1/desc. largo.",
            ),
        ],
        rasgo_uses={"healing-hands": LR1, "necrotic-shroud": LR1},
        darkvision=60,
        asi={"cha": 2, "str": 1},
        languages=["common", "celestial"],
        trait_grants=["dr:necrotic", "dr:radiant"],
        creature_subtype="aasimar",
    ),
    raza(
        "firbolg-volo",
        "Firbolg (Volo)",
        VOLO,
        "Gigante de los bosques, tímido y protector.",
        [
            (
                "firbolg-magic",
                "Magia firbolg",
                "Detectar magia y disfrazarse (puede parecer 3 pies más bajo) 1/desc. corto (SAB).",
            ),
            (
                "hidden-step",
                "Paso oculto",
                "Acción adicional: invisible hasta tu siguiente turno o hasta atacar, dañar o "
                "forzar una salvación; 1/desc. corto.",
            ),
            ("powerful-build", "Complexión poderosa", "Cuenta como una talla más para cargar."),
            (
                "speech-of-beast-and-leaf",
                "Habla de bestia y hoja",
                "Comunica ideas simples a bestias y plantas.",
            ),
        ],
        rasgo_uses={"hidden-step": uses("1", "sr"), "firbolg-magic": uses("1", "sr")},
        asi={"wis": 2, "str": 1},
        languages=["common", "elvish", "giant"],
        creature_subtype="firbolg",
    ),
    raza(
        "goliath-volo",
        "Goliath (Volo)",
        VOLO,
        "Montañés enorme y competitivo.",
        [
            ("natural-athlete", "Atleta natural", "Competencia en Atletismo."),
            (
                "stones-endurance",
                "Aguante de piedra",
                "Reacción al recibir daño: lo reduce 1d12 + CON; 1/desc. corto.",
            ),
            ("powerful-build", "Complexión poderosa", "Cuenta como una talla más para cargar."),
            ("mountain-born", "Nacido en la montaña", "Aclimatado a la altura y al frío extremo."),
        ],
        rasgo_uses={"stones-endurance": uses("1", "sr")},
        asi={"str": 2, "con": 1},
        languages=["common", "giant"],
        trait_grants=["skills:ath"],
        creature_subtype="goliath",
    ),
    raza(
        "kenku-volo",
        "Kenku (Volo)",
        VOLO,
        "Ave humanoide sin vuelo que solo puede imitar sonidos.",
        [
            (
                "expert-forgery",
                "Falsificador experto",
                "Ventaja para copiar escritura y artesanías.",
            ),
            (
                "kenku-training",
                "Entrenamiento kenku",
                "Competencia en dos de Acrobacias, Engaño, Sigilo y Juego de manos.",
            ),
            (
                "mimicry",
                "Mimetismo",
                "Imita sonidos y voces; Perspicacia contra Engaño para notarlo.",
            ),
        ],
        asi={"dex": 2, "wis": 1},
        languages=["common", "auran"],
        creature_subtype="kenku",
    ),
    raza(
        "lizardfolk-volo",
        "Lizardfolk (Volo)",
        VOLO,
        "Reptil práctico y frío de las ciénagas.",
        [
            ("bite", "Mordisco", "Ataque sin armas de 1d6 + FUE perforante."),
            (
                "cunning-artisan",
                "Artesano astuto",
                "Fabrica escudo o armas simples con restos de criaturas.",
            ),
            ("hold-breath", "Aguantar la respiración", "Hasta 15 minutos."),
            (
                "hunters-lore",
                "Saber del cazador",
                "Competencia en dos de Trato con animales, Naturaleza, Percepción, Sigilo y Supervivencia.",
            ),
            ("natural-armor", "Armadura natural", "CA 13 + DES sin armadura (escudo permitido)."),
            (
                "hungry-jaws",
                "Fauces hambrientas",
                "Acción adicional: mordisco que da PG temporales = CON; 1/desc. corto.",
            ),
        ],
        rasgo_uses={"hungry-jaws": uses("1", "sr")},
        asi={"con": 2, "wis": 1},
        languages=["common", "draconic"],
        extra_movement={"swim": 30},
        creature_subtype="lizardfolk",
    ),
    raza(
        "tabaxi-volo",
        "Tabaxi (Volo)",
        VOLO,
        "Felino humanoide curioso y viajero.",
        [
            (
                "feline-agility",
                "Agilidad felina",
                "Duplica su velocidad un turno; se recarga quedándose quieto un turno.",
            ),
            ("cats-claws", "Garras de gato", "Trepar 20 pies; ataque sin armas 1d4 cortante."),
            ("cats-talent", "Talento de gato", "Competencia en Percepción y Sigilo."),
        ],
        darkvision=60,
        asi={"dex": 2, "cha": 1},
        languages=["common"],
        trait_grants=["skills:prc", "skills:ste"],
        extra_movement={"climb": 20},
        creature_subtype="tabaxi",
    ),
    raza(
        "triton-volo",
        "Triton (Volo)",
        VOLO,
        "Guardián de las profundidades oceánicas.",
        [
            ("amphibious", "Anfibio", "Respira aire y agua."),
            (
                "control-air-and-water",
                "Control de aire y agua",
                "Niebla, luego ráfaga de viento (3) y muro de agua (5), 1/desc. largo cada uno (CAR).",
            ),
            (
                "emissary-of-the-sea",
                "Emisario del mar",
                "Ideas simples a bestias que respiran agua.",
            ),
            (
                "guardians-of-the-depths",
                "Guardianes de las profundidades",
                "Resistencia al frío; ignora la presión del fondo.",
            ),
        ],
        darkvision=60,
        asi={"str": 1, "con": 1, "cha": 1},
        languages=["common", "primordial"],
        trait_grants=["dr:cold"],
        extra_movement={"swim": 30},
        creature_subtype="triton",
    ),
    raza(
        "bugbear-volo",
        "Bugbear (Volo)",
        VOLO,
        "Goblinoide grande y sigiloso.",
        [
            (
                "long-limbed",
                "Extremidades largas",
                "Alcance +5 pies en sus ataques cuerpo a cuerpo de su turno.",
            ),
            ("powerful-build", "Complexión poderosa", "Cuenta como una talla más para cargar."),
            ("sneaky", "Furtivo", "Competencia en Sigilo."),
            (
                "surprise-attack",
                "Ataque sorpresa",
                "+2d6 de daño al impactar a una criatura sorprendida en el primer turno.",
            ),
        ],
        darkvision=60,
        asi={"str": 2, "dex": 1},
        languages=["common", "goblin"],
        trait_grants=["skills:ste"],
        creature_subtype="goblinoid",
    ),
    raza(
        "goblin-volo",
        "Goblin (Volo)",
        VOLO,
        "Goblinoide pequeño y escurridizo.",
        [
            (
                "fury-of-the-small",
                "Furia de los pequeños",
                "+nivel de daño a una criatura más grande; 1/desc. corto.",
            ),
            ("nimble-escape", "Huida ágil", "Destrabarse o Esconderse como acción adicional."),
        ],
        rasgo_uses={"fury-of-the-small": uses("1", "sr")},
        size="small",
        darkvision=60,
        asi={"dex": 2, "con": 1},
        languages=["common", "goblin"],
        creature_subtype="goblinoid",
    ),
    raza(
        "hobgoblin-volo",
        "Hobgoblin (Volo)",
        VOLO,
        "Goblinoide disciplinado y marcial.",
        [
            (
                "martial-training",
                "Entrenamiento marcial",
                "Competencia con dos armas marciales y armadura ligera.",
            ),
            (
                "saving-face",
                "Salvar las apariencias",
                "Al fallar, suma +1 por aliado visible a 30 pies (máx. +5); 1/desc. corto.",
            ),
        ],
        rasgo_uses={"saving-face": uses("1", "sr")},
        darkvision=60,
        asi={"con": 2, "int": 1},
        languages=["common", "goblin"],
        trait_grants=["armor:lgt"],
        creature_subtype="goblinoid",
    ),
    raza(
        "kobold-volo",
        "Kobold (Volo)",
        VOLO,
        "Pequeño reptil que sobrevive en manada.",
        [
            (
                "grovel-cower-and-beg",
                "Arrastrarse, encogerse y suplicar",
                "Acción: aliados tienen ventaja contra enemigos a 10 pies hasta tu siguiente turno; 1/desc. corto.",
            ),
            (
                "pack-tactics",
                "Tácticas de manada",
                "Ventaja si un aliado está a 5 pies del objetivo.",
            ),
            (
                "sunlight-sensitivity",
                "Sensibilidad a la luz del sol",
                "Desventaja en ataques y Percepción visual bajo luz solar.",
            ),
        ],
        rasgo_uses={"grovel-cower-and-beg": uses("1", "sr")},
        size="small",
        darkvision=60,
        asi={"dex": 2, "str": -2},
        languages=["common", "draconic"],
        creature_subtype="kobold",
    ),
    raza(
        "orc-volo",
        "Orc (Volo)",
        VOLO,
        "Orco feroz, menos astuto que fuerte.",
        [
            ("aggressive", "Agresivo", "Acción adicional: moverse su velocidad hacia un enemigo."),
            ("menacing", "Amenazador", "Competencia en Intimidación."),
            ("powerful-build", "Complexión poderosa", "Cuenta como una talla más para cargar."),
        ],
        darkvision=60,
        asi={"str": 2, "con": 1, "int": -2},
        languages=["common", "orc"],
        trait_grants=["skills:itm"],
        creature_subtype="orc",
    ),
    raza(
        "yuan-ti-pureblood-volo",
        "Yuan-ti Pureblood (Volo)",
        VOLO,
        "Descendiente casi humano de los hombres serpiente.",
        [
            (
                "innate-spellcasting",
                "Lanzamiento innato",
                "Rociada venenosa; encantar animal (solo serpientes) a voluntad; sugestión desde nivel 3, 1/desc. largo (CAR).",
            ),
            (
                "magic-resistance",
                "Resistencia mágica",
                "Ventaja en salvaciones contra conjuros y efectos mágicos.",
            ),
            (
                "poison-immunity",
                "Inmunidad al veneno",
                "Inmune al daño y a la condición de envenenado.",
            ),
        ],
        darkvision=60,
        asi={"cha": 2, "int": 1},
        languages=["common", "abyssal", "draconic"],
        trait_grants=["di:poison", "ci:poisoned"],
        creature_subtype="yuan-ti",
    ),
    # ── Mordenkainen presenta Monstruos del Multiverso (versiones 2022) ─────
    *[
        raza(slug, name, MOTM, desc, rasgos, rasgo_uses=ru, **kw)
        for slug, name, desc, rasgos, ru, kw in [
            (
                "aarakocra-motm",
                "Aarakocra (Mordenkainen)",
                "Pueblo alado del Plano Elemental del Aire.",
                [
                    ("talons", "Garras", "Ataque sin armas 1d6 + FUE cortante."),
                    (
                        "wind-caller",
                        "Llamada al viento",
                        "Desde nivel 3, ráfaga de viento sin componentes materiales, 1/desc. largo (o con espacio de nivel 2+); aptitud INT, SAB o CAR.",
                    ),
                    (
                        "flight",
                        "Volar",
                        "Velocidad de vuelo igual a la de caminar; sin armadura media ni pesada.",
                    ),
                ],
                {"wind-caller": LR1},
                {"extra_movement": {"fly": 30}},
            ),
            (
                "aasimar-motm",
                "Aasimar (Mordenkainen)",
                "Aasimar con guía celestial.",
                [
                    (
                        "celestial-resistance",
                        "Resistencia celestial",
                        "Resistencia a necrótico y radiante.",
                    ),
                    (
                        "healing-hands",
                        "Manos sanadoras",
                        "Acción: cura tantos d4 como tu bonificador de competencia; 1/desc. largo.",
                    ),
                    ("light-bearer", "Portador de luz", "Conoce el truco luz."),
                    (
                        "celestial-revelation",
                        "Revelación celestial",
                        "Desde nivel 3, acción adicional, 1 minuto: alas, aura radiante o necrótica; +BC de daño una vez por turno; 1/desc. largo.",
                    ),
                ],
                {"healing-hands": LR1, "celestial-revelation": LR1},
                {"darkvision": 60, "trait_grants": ["dr:necrotic", "dr:radiant"]},
            ),
            (
                "bugbear-motm",
                "Bugbear (Mordenkainen)",
                "Goblinoide feérico y sigiloso.",
                [
                    ("fey-ancestry", "Ascendencia feérica", "Ventaja contra hechizado."),
                    (
                        "long-limbed",
                        "Extremidades largas",
                        "Alcance +5 pies en ataques cuerpo a cuerpo.",
                    ),
                    (
                        "powerful-build",
                        "Complexión poderosa",
                        "Cuenta como una talla más para cargar.",
                    ),
                    ("sneaky", "Furtivo", "Competencia en Sigilo; cabe en espacios pequeños."),
                    (
                        "surprise-attack",
                        "Ataque sorpresa",
                        "+2d6 al impactar a quien no haya actuado aún en el primer turno.",
                    ),
                ],
                {},
                {"creature_subtype": "goblinoid", "darkvision": 60, "trait_grants": ["skills:ste"]},
            ),
            (
                "centaur-motm",
                "Centaur (Mordenkainen)",
                "Mitad humano, mitad caballo; criatura feérica.",
                [
                    (
                        "charge",
                        "Carga",
                        "Tras moverse 30 pies en línea y golpear cuerpo a cuerpo, acción adicional: un ataque de cascos.",
                    ),
                    (
                        "equine-build",
                        "Cuerpo equino",
                        "Cuenta como una talla más para cargar; trepar cuesta 5 pies por pie.",
                    ),
                    ("hooves", "Cascos", "Ataque sin armas de 1d6 + FUE contundente."),
                    (
                        "natural-affinity",
                        "Afinidad natural",
                        "Competencia en una de Trato con animales, Medicina, Naturaleza o Supervivencia.",
                    ),
                ],
                {},
                {"walk": 40, "creature_type": "fey"},
            ),
            (
                "changeling-motm",
                "Changeling (Mordenkainen)",
                "Cambiaformas feérico.",
                [
                    (
                        "changeling-instincts",
                        "Instintos de replicante",
                        "Competencia en dos de Engaño, Interpretación, Intimidación, Perspicacia y Persuasión.",
                    ),
                    ("shapechanger", "Cambiaformas", "Acción: cambia de aspecto y voz."),
                ],
                {},
                {"creature_type": "fey"},
            ),
            (
                "deep-gnome-motm",
                "Deep Gnome (Mordenkainen)",
                "Gnomo de la Infraoscuridad.",
                [
                    (
                        "gift-of-the-svirfneblin",
                        "Don de los svirfneblin",
                        "Desde nivel 3, disfrazarse; desde 5, no detección; 1/desc. largo cada uno.",
                    ),
                    (
                        "gnomish-magic-resistance",
                        "Resistencia mágica gnoma",
                        "Ventaja en salvaciones de INT, SAB y CAR contra conjuros.",
                    ),
                    (
                        "svirfneblin-camouflage",
                        "Camuflaje svirfneblin",
                        "Ventaja en Sigilo BC veces por desc. largo.",
                    ),
                ],
                {"svirfneblin-camouflage": PB},
                {"creature_subtype": "gnome", "size": "small", "darkvision": 120},
            ),
            (
                "duergar-motm",
                "Duergar (Mordenkainen)",
                "Enano gris de la Infraoscuridad.",
                [
                    (
                        "duergar-magic",
                        "Magia duergar",
                        "Desde nivel 3, agrandar/reducir (solo agrandar); desde 5, invisibilidad; 1/desc. largo cada uno.",
                    ),
                    (
                        "dwarven-resilience",
                        "Resiliencia enana",
                        "Ventaja contra envenenado y resistencia al veneno.",
                    ),
                    (
                        "psionic-fortitude",
                        "Fortaleza psiónica",
                        "Ventaja contra hechizado y aturdido.",
                    ),
                ],
                {},
                {"creature_subtype": "dwarf", "darkvision": 120, "trait_grants": ["dr:poison"]},
            ),
            (
                "eladrin-motm",
                "Eladrin (Mordenkainen)",
                "Elfo feérico ligado a las estaciones.",
                [
                    (
                        "fey-step",
                        "Paso feérico",
                        "Acción adicional: teletransporte 30 pies; efecto según estación desde nivel 3; BC usos por desc. largo.",
                    ),
                    ("keen-senses", "Sentidos agudos", "Competencia en Percepción."),
                    ("fey-ancestry", "Ascendencia feérica", "Ventaja contra hechizado."),
                    ("trance", "Trance", "Descanso largo en 4 horas de trance."),
                ],
                {"fey-step": PB},
                {"creature_subtype": "elf", "darkvision": 60, "trait_grants": ["skills:prc"]},
            ),
            (
                "fairy-motm",
                "Fairy (Mordenkainen)",
                "Hada diminuta con alas.",
                [
                    (
                        "fairy-magic",
                        "Magia feérica",
                        "Druidismo; desde 3 fuego feérico, desde 5 agrandar/reducir; 1/desc. largo cada uno.",
                    ),
                    (
                        "flight",
                        "Vuelo",
                        "Velocidad de vuelo igual a la de caminar; sin armadura media ni pesada.",
                    ),
                ],
                {},
                {"size": "small", "creature_type": "fey", "extra_movement": {"fly": 30}},
            ),
            (
                "firbolg-motm",
                "Firbolg (Mordenkainen)",
                "Gigante de los bosques.",
                [
                    (
                        "firbolg-magic",
                        "Magia firbolg",
                        "Detectar magia y disfrazarse 1/desc. largo cada uno.",
                    ),
                    (
                        "hidden-step",
                        "Paso oculto",
                        "Acción adicional: invisible hasta tu siguiente turno; BC usos por desc. largo.",
                    ),
                    (
                        "powerful-build",
                        "Complexión poderosa",
                        "Cuenta como una talla más para cargar.",
                    ),
                    (
                        "speech-of-beast-and-leaf",
                        "Habla de bestia y hoja",
                        "Se comunica con bestias y plantas; ventaja en CAR con ellas.",
                    ),
                ],
                {"hidden-step": PB},
                {},
            ),
            (
                "genasi-air-motm",
                "Air Genasi (Mordenkainen)",
                "Genasi con sangre de los djinn.",
                [
                    (
                        "unending-breath",
                        "Aliento infinito",
                        "Aguanta la respiración indefinidamente.",
                    ),
                    (
                        "lightning-resistance",
                        "Resistencia al relámpago",
                        "Resistencia al relámpago.",
                    ),
                    (
                        "mingle-with-the-wind",
                        "Unirse al viento",
                        "Agarre electrizante; desde 3 caída de pluma, desde 5 levitar.",
                    ),
                ],
                {},
                {"walk": 35, "darkvision": 60, "trait_grants": ["dr:lightning"]},
            ),
            (
                "genasi-earth-motm",
                "Earth Genasi (Mordenkainen)",
                "Genasi con sangre de los dao.",
                [
                    (
                        "earth-walk",
                        "Andar por la tierra",
                        "Al caminar por suelo o piso, el terreno difícil no cuesta movimiento extra.",
                    ),
                    (
                        "merge-with-stone",
                        "Fundirse con la piedra",
                        "Custodia de cuchillas (también como acción adicional, BC veces por desc. largo); desde 5, pasar sin rastro.",
                    ),
                ],
                {"merge-with-stone": PB},
                {"darkvision": 60},
            ),
            (
                "genasi-fire-motm",
                "Fire Genasi (Mordenkainen)",
                "Genasi con sangre de los efrit.",
                [
                    ("fire-resistance", "Resistencia al fuego", "Resistencia al fuego."),
                    (
                        "reach-to-the-blaze",
                        "Alcanzar la llama",
                        "Crear llama; desde 3 manos ardientes, desde 5 hoja de fuego.",
                    ),
                ],
                {},
                {"darkvision": 60, "trait_grants": ["dr:fire"]},
            ),
            (
                "genasi-water-motm",
                "Water Genasi (Mordenkainen)",
                "Genasi con sangre de los marid.",
                [
                    ("acid-resistance", "Resistencia al ácido", "Resistencia al ácido."),
                    ("amphibious", "Anfibio", "Respira aire y agua."),
                    (
                        "call-to-the-wave",
                        "Llamada de la ola",
                        "Salpicadura ácida; desde 3 crear o destruir agua, desde 5 caminar sobre el agua.",
                    ),
                ],
                {},
                {"darkvision": 60, "trait_grants": ["dr:acid"], "extra_movement": {"swim": 30}},
            ),
            (
                "githyanki-motm",
                "Githyanki (Mordenkainen)",
                "Guerrero gith del Plano Astral.",
                [
                    (
                        "astral-knowledge",
                        "Conocimiento astral",
                        "Competencia en una habilidad y una herramienta o arma, a elección cada desc. largo.",
                    ),
                    (
                        "githyanki-psionics",
                        "Psiónica githyanki",
                        "Mano de mago invisible; desde 3 salto, desde 5 paso brumoso.",
                    ),
                    ("psychic-resilience", "Resiliencia psíquica", "Resistencia al daño psíquico."),
                ],
                {},
                {"trait_grants": ["dr:psychic"]},
            ),
            (
                "githzerai-motm",
                "Githzerai (Mordenkainen)",
                "Monje gith de Limbo.",
                [
                    (
                        "githzerai-psionics",
                        "Psiónica githzerai",
                        "Mano de mago invisible; desde 3 escudo, desde 5 detectar pensamientos.",
                    ),
                    (
                        "mental-discipline",
                        "Disciplina mental",
                        "Ventaja contra asustado y hechizado.",
                    ),
                    ("psychic-resilience", "Resiliencia psíquica", "Resistencia al daño psíquico."),
                ],
                {},
                {"trait_grants": ["dr:psychic"]},
            ),
            (
                "goblin-motm",
                "Goblin (Mordenkainen)",
                "Goblinoide feérico y escurridizo.",
                [
                    ("fey-ancestry", "Ascendencia feérica", "Ventaja contra hechizado."),
                    (
                        "fury-of-the-small",
                        "Furia de los pequeños",
                        "+BC de daño a una criatura más grande; BC usos por desc. largo.",
                    ),
                    (
                        "nimble-escape",
                        "Huida ágil",
                        "Destrabarse o Esconderse como acción adicional.",
                    ),
                ],
                {"fury-of-the-small": PB},
                {"creature_subtype": "goblinoid", "size": "small", "darkvision": 60},
            ),
            (
                "goliath-motm",
                "Goliath (Mordenkainen)",
                "Montañés enorme.",
                [
                    (
                        "little-giant",
                        "Pequeño gigante",
                        "Competencia en Atletismo; cuenta una talla más para cargar.",
                    ),
                    (
                        "mountain-born",
                        "Nacido en la montaña",
                        "Resistencia al frío; aclimatado a la altura.",
                    ),
                    (
                        "stones-endurance",
                        "Aguante de piedra",
                        "Reacción: reduce el daño 1d12 + CON; BC usos por desc. largo.",
                    ),
                ],
                {"stones-endurance": PB},
                {"trait_grants": ["skills:ath", "dr:cold"]},
            ),
            (
                "harengon-motm",
                "Harengon (Mordenkainen)",
                "Conejo humanoide de origen feérico.",
                [
                    ("hare-trigger", "Gatillo de liebre", "Suma el BC a la iniciativa."),
                    ("leporine-senses", "Sentidos de liebre", "Competencia en Percepción."),
                    (
                        "lucky-footwork",
                        "Juego de pies afortunado",
                        "Reacción al fallar una salvación de DES: +1d4.",
                    ),
                    (
                        "rabbit-hop",
                        "Salto de conejo",
                        "Acción adicional: salta 5 × BC pies sin provocar; BC usos por desc. largo.",
                    ),
                ],
                {"rabbit-hop": PB},
                {"trait_grants": ["skills:prc"]},
            ),
            (
                "hobgoblin-motm",
                "Hobgoblin (Mordenkainen)",
                "Goblinoide feérico y disciplinado.",
                [
                    ("fey-ancestry", "Ascendencia feérica", "Ventaja contra hechizado."),
                    (
                        "fey-gift",
                        "Don feérico",
                        "Ayudar como acción adicional, BC usos por desc. largo; desde 3, con beneficio extra.",
                    ),
                    (
                        "fortune-from-the-many",
                        "Fortuna de los muchos",
                        "Al fallar, +1 por aliado visible a 30 pies (máx. +3); BC usos por desc. largo.",
                    ),
                ],
                {"fey-gift": PB, "fortune-from-the-many": PB},
                {"creature_subtype": "goblinoid", "darkvision": 60},
            ),
            (
                "kenku-motm",
                "Kenku (Mordenkainen)",
                "Ave humanoide con recuerdos del pasado.",
                [
                    (
                        "expert-duplication",
                        "Duplicación experta",
                        "Ventaja al copiar escritura o artesanías.",
                    ),
                    (
                        "kenku-recall",
                        "Recuerdo kenku",
                        "Dos habilidades a elección; ventaja en una prueba BC veces por desc. largo.",
                    ),
                    ("mimicry", "Mimetismo", "Imita sonidos y voces."),
                ],
                {"kenku-recall": PB},
                {},
            ),
            (
                "kobold-motm",
                "Kobold (Mordenkainen)",
                "Pequeño dracónido.",
                [
                    (
                        "draconic-cry",
                        "Grito dracónico",
                        "Acción adicional: aliados con ventaja contra enemigos a 10 pies; BC usos por desc. largo.",
                    ),
                    (
                        "kobold-legacy",
                        "Legado kobold",
                        "Elige: habilidad de artesano, ventaja contra asustado o un truco de hechicero.",
                    ),
                ],
                {"draconic-cry": PB},
                {"size": "small", "darkvision": 60},
            ),
            (
                "lizardfolk-motm",
                "Lizardfolk (Mordenkainen)",
                "Reptil práctico.",
                [
                    ("bite", "Mordisco", "Ataque sin armas 1d6 + FUE cortante."),
                    ("hold-breath", "Aguantar la respiración", "Hasta 15 minutos."),
                    (
                        "hungry-jaws",
                        "Fauces hambrientas",
                        "Acción adicional: mordisco con PG temporales = BC; BC usos por desc. largo.",
                    ),
                    ("natural-armor", "Armadura natural", "CA 13 + DES sin armadura."),
                    (
                        "natures-intuition",
                        "Intuición natural",
                        "Dos de Trato con animales, Medicina, Naturaleza, Percepción, Sigilo, Supervivencia.",
                    ),
                ],
                {"hungry-jaws": PB},
                {"extra_movement": {"swim": 30}},
            ),
            (
                "minotaur-motm",
                "Minotaur (Mordenkainen)",
                "Humanoide toro.",
                [
                    ("horns", "Cuernos", "Ataque sin armas 1d6 + FUE perforante."),
                    (
                        "goring-rush",
                        "Embestida",
                        "Tras Correr y moverse 20 pies, acción adicional: cornada.",
                    ),
                    (
                        "hammering-horns",
                        "Cuernos martilladores",
                        "Tras impactar con Atacar, acción adicional: empujar 10 pies (salvación de FUE).",
                    ),
                    (
                        "labyrinthine-recall",
                        "Memoria laberíntica",
                        "Siempre sabe el norte; ventaja para orientarse o rastrear.",
                    ),
                ],
                {},
                {},
            ),
            (
                "orc-motm",
                "Orc (Mordenkainen)",
                "Orco tenaz.",
                [
                    (
                        "adrenaline-rush",
                        "Subidón de adrenalina",
                        "Correr como acción adicional con PG temporales = BC; BC usos por desc. largo.",
                    ),
                    (
                        "powerful-build",
                        "Complexión poderosa",
                        "Cuenta como una talla más para cargar.",
                    ),
                    (
                        "relentless-endurance",
                        "Aguante incansable",
                        "Al caer a 0 PG, queda a 1; 1/desc. largo.",
                    ),
                ],
                {"adrenaline-rush": PB, "relentless-endurance": LR1},
                {"darkvision": 60},
            ),
            (
                "satyr-motm",
                "Satyr (Mordenkainen)",
                "Feérico juerguista.",
                [
                    ("ram", "Embestida", "Ataque sin armas 1d6 + FUE contundente."),
                    ("magic-resistance", "Resistencia mágica", "Ventaja contra conjuros."),
                    ("mirthful-leaps", "Saltos alegres", "+1d8 pies a los saltos."),
                    (
                        "reveler",
                        "Juerguista",
                        "Competencia en Interpretación y Persuasión y un instrumento.",
                    ),
                ],
                {},
                {"walk": 35, "creature_type": "fey", "trait_grants": ["skills:prf", "skills:per"]},
            ),
            (
                "sea-elf-motm",
                "Sea Elf (Mordenkainen)",
                "Elfo del océano.",
                [
                    (
                        "child-of-the-sea",
                        "Hijo del mar",
                        "Respira aire y agua; resistencia al frío.",
                    ),
                    ("friend-of-the-sea", "Amigo del mar", "Ideas simples a bestias que nadan."),
                    ("fey-ancestry", "Ascendencia feérica", "Ventaja contra hechizado."),
                    ("keen-senses", "Sentidos agudos", "Competencia en Percepción."),
                    ("trance", "Trance", "Descanso largo en 4 horas."),
                ],
                {},
                {
                    "creature_subtype": "elf",
                    "darkvision": 60,
                    "trait_grants": ["dr:cold", "skills:prc"],
                    "extra_movement": {"swim": 30},
                },
            ),
            (
                "shadar-kai-motm",
                "Shadar-kai (Mordenkainen)",
                "Elfo del Páramo Sombrío.",
                [
                    (
                        "blessing-of-the-raven-queen",
                        "Bendición de la Reina Cuervo",
                        "Acción adicional: teletransporte 30 pies; desde 3 con resistencia a todo hasta tu turno; BC usos por desc. largo.",
                    ),
                    (
                        "necrotic-resistance",
                        "Resistencia necrótica",
                        "Resistencia al daño necrótico.",
                    ),
                    ("fey-ancestry", "Ascendencia feérica", "Ventaja contra hechizado."),
                    ("trance", "Trance", "Descanso largo en 4 horas."),
                ],
                {"blessing-of-the-raven-queen": PB},
                {
                    "creature_subtype": "elf",
                    "darkvision": 60,
                    "trait_grants": ["dr:necrotic", "skills:prc"],
                },
            ),
            (
                "shifter-motm",
                "Shifter (Mordenkainen)",
                "Descendiente de licántropos.",
                [
                    (
                        "bestial-instincts",
                        "Instintos bestiales",
                        "Competencia en una de Acrobacias, Atletismo, Intimidación o Supervivencia.",
                    ),
                    (
                        "shifting",
                        "Cambio",
                        "Acción adicional, 1 minuto: PG temporales 2 × BC y un beneficio según linaje (bestial, colmilludo, veloz, cazador); BC usos por desc. largo.",
                    ),
                ],
                {"shifting": PB},
                {"darkvision": 60},
            ),
            (
                "tabaxi-motm",
                "Tabaxi (Mordenkainen)",
                "Felino humanoide.",
                [
                    (
                        "cats-claws",
                        "Garras de gato",
                        "Trepar igual a caminar; ataque sin armas 1d6 cortante.",
                    ),
                    ("cats-talent", "Talento de gato", "Competencia en Percepción y Sigilo."),
                    (
                        "feline-agility",
                        "Agilidad felina",
                        "Duplica la velocidad un turno; se recarga quedándose quieto.",
                    ),
                ],
                {},
                {
                    "darkvision": 60,
                    "trait_grants": ["skills:prc", "skills:ste"],
                    "extra_movement": {"climb": 30},
                },
            ),
            (
                "tortle-motm",
                "Tortle (Mordenkainen)",
                "Tortuga humanoide.",
                [
                    ("claws", "Garras", "Ataque sin armas 1d6 + FUE cortante."),
                    ("hold-breath", "Aguantar la respiración", "Hasta 1 hora."),
                    ("natural-armor", "Armadura natural", "CA 17 base; no usa armadura."),
                    (
                        "natures-intuition",
                        "Intuición natural",
                        "Una de Trato con animales, Medicina, Naturaleza, Percepción, Sigilo, Supervivencia.",
                    ),
                    (
                        "shell-defense",
                        "Defensa del caparazón",
                        "Acción: +4 CA y ventaja en FUE y CON, pero velocidad 0 y desventaja en DES.",
                    ),
                ],
                {},
                {},
            ),
            (
                "triton-motm",
                "Triton (Mordenkainen)",
                "Guardián del océano.",
                [
                    ("amphibious", "Anfibio", "Respira aire y agua."),
                    (
                        "control-air-and-water",
                        "Control de aire y agua",
                        "Nube de oscurecimiento; desde 3 ráfaga de viento, desde 5 caminar sobre las aguas; 1/desc. largo cada uno.",
                    ),
                    (
                        "emissary-of-the-sea",
                        "Emisario del mar",
                        "Ideas simples a bestias, elementales y monstruosidades que respiran agua.",
                    ),
                    (
                        "guardian-of-the-depths",
                        "Guardián de las profundidades",
                        "Resistencia al frío.",
                    ),
                ],
                {},
                {"darkvision": 60, "trait_grants": ["dr:cold"], "extra_movement": {"swim": 30}},
            ),
            (
                "yuan-ti-motm",
                "Yuan-ti (Mordenkainen)",
                "Hombre serpiente.",
                [
                    (
                        "magic-resistance",
                        "Resistencia mágica",
                        "Ventaja en salvaciones contra conjuros.",
                    ),
                    (
                        "poison-resilience",
                        "Resiliencia al veneno",
                        "Ventaja contra envenenado y resistencia al veneno.",
                    ),
                    (
                        "serpentine-spellcasting",
                        "Lanzamiento serpentino",
                        "Rociada venenosa, encantar animal (serpientes) a voluntad; desde 3 sugestión 1/desc. largo.",
                    ),
                ],
                {},
                {"darkvision": 60, "trait_grants": ["dr:poison"]},
            ),
        ]
    ],
    # ── Eberron ─────────────────────────────────────────────────────────────
    raza(
        "changeling-eberron",
        "Changeling (Eberron)",
        ERLW,
        "Cambiaformas de Khorvaire.",
        [
            ("change-appearance", "Cambiar apariencia", "Acción: cambia de aspecto y voz."),
            (
                "changeling-instincts",
                "Instintos de replicante",
                "Dos de Engaño, Perspicacia, Intimidación y Persuasión.",
            ),
        ],
        asi={"cha": 2},
        asi_puntos=1,
        asi_tope=1,
        languages=["common"],
        creature_subtype="changeling",
    ),
    raza(
        "kalashtar-eberron",
        "Kalashtar (Eberron)",
        ERLW,
        "Humano unido a un espíritu de los sueños.",
        [
            ("dual-mind", "Mente doble", "Ventaja en salvaciones de SAB."),
            ("mental-discipline", "Disciplina mental", "Resistencia al daño psíquico."),
            ("mind-link", "Vínculo mental", "Telepatía a 10 × nivel pies."),
            (
                "severed-from-dreams",
                "Separado de los sueños",
                "Inmune a conjuros que afectan los sueños.",
            ),
        ],
        asi={"wis": 2, "cha": 1},
        languages=["common", "quori"],
        trait_grants=["dr:psychic"],
        creature_subtype="human",
    ),
    *[
        raza(
            f"shifter-{linaje}-eberron",
            f"{nombre} Shifter (Eberron)",
            ERLW,
            "Descendiente de licántropos.",
            [
                (
                    "shifting",
                    "Cambio",
                    f"Acción adicional, 1 minuto: PG temporales nivel + CON. {efecto} 1/desc. corto.",
                ),
                ("linaje", "Linaje", competencia),
            ],
            rasgo_uses={"shifting": uses("1", "sr")},
            darkvision=60,
            asi=asi,
            languages=["common"],
            trait_grants=grants,
            creature_subtype="shifter",
        )
        for linaje, nombre, asi, efecto, competencia, grants in [
            (
                "beasthide",
                "Beasthide",
                {"con": 2, "str": 1},
                "Además 1d6 PG temporales y +1 CA.",
                "Competencia en Atletismo.",
                ["skills:ath"],
            ),
            (
                "longtooth",
                "Longtooth",
                {"str": 2, "dex": 1},
                "Colmillos: acción adicional, 1d6 + FUE perforante.",
                "Competencia en Intimidación.",
                ["skills:itm"],
            ),
            (
                "swiftstride",
                "Swiftstride",
                {"dex": 2, "cha": 1},
                "+10 pies de velocidad y reacción para moverse 10 pies.",
                "Competencia en Acrobacias.",
                ["skills:acr"],
            ),
            (
                "wildhunt",
                "Wildhunt",
                {"wis": 2, "dex": 1},
                "Ventaja en SAB y nadie tiene ventaja contra ti.",
                "Competencia en Supervivencia.",
                ["skills:sur"],
            ),
        ]
    ],
    raza(
        "warforged-eberron",
        "Warforged (Eberron)",
        ERLW,
        "Constructo vivo creado para la Última Guerra.",
        [
            (
                "constructed-resilience",
                "Resiliencia de constructo",
                "Ventaja contra envenenado; resistencia al veneno; no come, respira ni duerme.",
            ),
            (
                "sentrys-rest",
                "Descanso del centinela",
                "Descanso largo de 6 horas inactivo pero consciente.",
            ),
            (
                "integrated-protection",
                "Protección integrada",
                "+1 a la CA; ponerse armadura lleva 1 hora.",
            ),
            (
                "specialized-design",
                "Diseño especializado",
                "Una habilidad y una herramienta a elección.",
            ),
        ],
        asi={"con": 2},
        asi_puntos=1,
        asi_tope=1,
        languages=["common"],
        trait_grants=["dr:poison"],
        creature_subtype="warforged",
    ),
    # Trasgoides y orcos de Khorvaire: los trasgoides repiten los rasgos de Volo;
    # el orco cambia Amenazador por dos habilidades y no pierde Inteligencia.
    raza(
        "bugbear-eberron",
        "Bugbear (Eberron)",
        ERLW,
        "Goblinoide grande y sigiloso de Darguun.",
        [],
        reuse=(
            "bugbear-volo-long-limbed",
            "bugbear-volo-powerful-build",
            "bugbear-volo-sneaky",
            "bugbear-volo-surprise-attack",
        ),
        darkvision=60,
        asi={"str": 2, "dex": 1},
        languages=["common", "goblin"],
        trait_grants=["skills:ste"],
        creature_subtype="goblinoid",
    ),
    raza(
        "goblin-eberron",
        "Goblin (Eberron)",
        ERLW,
        "Goblinoide pequeño y escurridizo de Darguun y las grandes ciudades.",
        [],
        reuse=("goblin-volo-fury-of-the-small", "goblin-volo-nimble-escape"),
        size="small",
        darkvision=60,
        asi={"dex": 2, "con": 1},
        languages=["common", "goblin"],
        creature_subtype="goblinoid",
    ),
    raza(
        "hobgoblin-eberron",
        "Hobgoblin (Eberron)",
        ERLW,
        "Goblinoide disciplinado de Darguun.",
        [],
        reuse=("hobgoblin-volo-martial-training", "hobgoblin-volo-saving-face"),
        darkvision=60,
        asi={"con": 2, "int": 1},
        languages=["common", "goblin"],
        trait_grants=["armor:lgt"],
        creature_subtype="goblinoid",
    ),
    raza(
        "orc-eberron",
        "Orc (Eberron)",
        ERLW,
        "Orco de la Marca Sombría y los confines de Khorvaire, de emociones y fe intensas.",
        [
            (
                "primal-intuition",
                "Intuición primitiva",
                "Competencia en dos de Trato con animales, Perspicacia, Intimidación, Medicina, "
                "Naturaleza, Percepción y Supervivencia.",
            ),
        ],
        reuse=("orc-volo-aggressive", "orc-volo-powerful-build"),
        darkvision=60,
        asi={"str": 2, "con": 1},
        languages=["common", "orc"],
        creature_subtype="orc",
    ),
    # Marcas de dragón (Eberron): variantes de raza con su intuición (+1d4 a
    # dos habilidades) y conjuros de la marca 1/descanso largo.
    *[
        raza(
            f"mark-of-{marca}-eberron",
            f"{nombre} (Eberron)",
            ERLW,
            f"Marca de dragón sobre {base}.",
            [
                ("intuition", "Intuición de la marca", intuicion),
                ("magic", "Magia de la marca", magia),
            ],
            reuse=reuse,
            rasgo_uses={"magic": LR1},
            asi=asi,
            asi_puntos=puntos,
            asi_tope=1,
            darkvision=vision,
            walk=paso,
            languages=MARCA_IDIOMAS.get(marca, IDIOMAS_BASE.get(sub, ["common"])),
            size="small" if sub in ("halfling", "gnome") else "medium",
            trait_grants=grants,
            creature_subtype=sub,
        )
        for marca, nombre, base, intuicion, magia, reuse, asi, puntos, vision, paso, grants, sub in [
            (
                "detection",
                "Mark of Detection Half-Elf",
                "semielfo",
                "+1d4 a Investigación y Perspicacia.",
                "Detectar magia y detectar veneno; desde nivel 3 ver lo invisible.",
                ("fey-ancestry",),
                {"wis": 2},
                1,
                60,
                30,
                [],
                "half-elf",
            ),
            (
                "finding",
                "Mark of Finding Half-Orc",
                "semiorco o humano",
                "+1d4 a Percepción y Supervivencia.",
                "Marca del cazador; desde nivel 3 localizar objeto.",
                (),
                {"wis": 2, "con": 1},
                0,
                60,
                30,
                [],
                "half-orc",
            ),
            (
                "handling",
                "Mark of Handling Human",
                "humano",
                "+1d4 a Trato con animales y Naturaleza.",
                "Encantar animal y hablar con los animales, sin componentes materiales; desde "
                "nivel 3 esos dos conjuros también valen con monstruosidades. La criatura "
                "elegida, bestia o monstruosidad, con Inteligencia 3 o menos.",
                (),
                {"wis": 2},
                1,
                None,
                30,
                [],
                "human",
            ),
            (
                "healing",
                "Mark of Healing Halfling",
                "mediano",
                "+1d4 a Medicina y a herramientas de herborista.",
                "Curar heridas; desde nivel 3 restablecimiento menor.",
                ("lucky", "brave", "halfling-nimbleness"),
                {"dex": 2, "wis": 1},
                0,
                None,
                25,
                [],
                "halfling",
            ),
            (
                "hospitality",
                "Mark of Hospitality Halfling",
                "mediano",
                "+1d4 a Persuasión y a herramientas de cervecero y cocinero.",
                "Prestidigitación, purificar comida y bebida y sirviente invisible.",
                ("lucky", "brave", "halfling-nimbleness"),
                {"dex": 2, "cha": 1},
                0,
                None,
                25,
                [],
                "halfling",
            ),
            (
                "making",
                "Mark of Making Human",
                "humano",
                "+1d4 a Arcanos y a herramientas de artesano; competencia con un tipo de ellas.",
                "Truco reparar; arma mágica una vez por descanso largo.",
                (),
                {"int": 2},
                1,
                None,
                30,
                [],
                "human",
            ),
            (
                "passage",
                "Mark of Passage Human",
                "humano",
                "+1d4 a Acrobacias y a vehículos terrestres.",
                "Paso brumoso una vez por descanso largo.",
                (),
                {"dex": 2},
                1,
                None,
                35,
                [],
                "human",
            ),
            (
                "scribing",
                "Mark of Scribing Gnome",
                "gnomo",
                "+1d4 a Historia y a útiles de caligrafía.",
                "Truco mensaje y comprensión idiomática; desde nivel 3 boca mágica.",
                ("gnome-cunning",),
                {"int": 2, "cha": 1},
                0,
                60,
                25,
                [],
                "gnome",
            ),
            (
                "sentinel",
                "Mark of Sentinel Human",
                "humano",
                "+1d4 a Perspicacia y Percepción.",
                "Escudo una vez por descanso largo; reacción para cambiar de lugar con un "
                "aliado a 5 pies que va a recibir un ataque y recibirlo vos.",
                (),
                {"con": 2, "wis": 1},
                0,
                None,
                30,
                [],
                "human",
            ),
            (
                "shadow",
                "Mark of Shadow Elf",
                "elfo",
                "+1d4 a Interpretación y Sigilo.",
                "Truco ilusión menor; desde nivel 3 invisibilidad una vez por descanso largo.",
                ("fey-ancestry", "trance"),
                {"dex": 2, "cha": 1},
                0,
                60,
                30,
                ["skills:prc"],
                "elf",
            ),
            (
                "storm",
                "Mark of Storm Half-Elf",
                "semielfo",
                "+1d4 a Acrobacias y a herramientas de navegante.",
                "Resistencia al relámpago; truco ráfaga; desde nivel 3 ráfaga de viento.",
                ("fey-ancestry",),
                {"cha": 2, "dex": 1},
                0,
                60,
                30,
                ["dr:lightning"],
                "half-elf",
            ),
            (
                "warding",
                "Mark of Warding Dwarf",
                "enano",
                "+1d4 a Investigación y a herramientas de ladrón y cerrajero.",
                "Alarma y armadura de mago; desde nivel 3 cerradura arcana.",
                ("dwarven-resilience", "stonecunning"),
                {"con": 2, "int": 1},
                0,
                60,
                25,
                ["dr:poison", *ARMAS_ENANAS],
                "dwarf",
            ),
        ]
    ],
    # ── Costa de la Espada ──────────────────────────────────────────────────
    raza(
        "duergar-scag",
        "Gray Dwarf / Duergar (Costa de la Espada)",
        SCAG,
        "Subraza enana de la Infraoscuridad.",
        [
            ("superior-darkvision", "Visión en la oscuridad superior", "120 pies."),
            (
                "duergar-resilience",
                "Resiliencia duergar",
                "Ventaja contra ilusiones, hechizado y paralizado.",
            ),
            (
                "duergar-magic",
                "Magia duergar",
                "Desde 3 agrandar/reducir (solo agrandar), desde 5 invisibilidad; 1/desc. largo.",
            ),
            ("sunlight-sensitivity", "Sensibilidad a la luz del sol", "Desventaja bajo luz solar."),
        ],
        reuse=("dwarven-resilience", "stonecunning"),
        walk=25,
        darkvision=120,
        asi={"con": 2, "str": 1},
        languages=["common", "dwarvish", "undercommon"],
        trait_grants=["dr:poison", *ARMAS_ENANAS],
        creature_subtype="dwarf",
    ),
    raza(
        "svirfneblin-scag",
        "Deep Gnome / Svirfneblin (Costa de la Espada)",
        SCAG,
        "Subraza gnoma de la Infraoscuridad.",
        [
            ("superior-darkvision", "Visión en la oscuridad superior", "120 pies."),
            ("stone-camouflage", "Camuflaje de piedra", "Ventaja en Sigilo en terreno rocoso."),
        ],
        reuse=("gnome-cunning",),
        size="small",
        walk=25,
        darkvision=120,
        asi={"int": 2, "dex": 1},
        languages=["common", "gnomish", "undercommon"],
        creature_subtype="gnome",
    ),
    raza(
        "ghostwise-halfling-scag",
        "Ghostwise Halfling (Costa de la Espada)",
        SCAG,
        "Mediano de los bosques con telepatía.",
        [("silent-speech", "Habla silenciosa", "Telepatía a 30 pies con quien comparta idioma.")],
        reuse=("lucky", "brave", "halfling-nimbleness"),
        size="small",
        walk=25,
        asi={"dex": 2, "wis": 1},
        languages=["common", "halfling"],
        creature_subtype="halfling",
    ),
    *[
        raza(
            f"half-elf-{var}-scag",
            f"Half-Elf, {nombre} (Costa de la Espada)",
            SCAG,
            "Semielfo con herencia élfica específica; reemplaza Versatilidad de habilidades.",
            [("heritage", "Herencia", texto)],
            reuse=("fey-ancestry",),
            darkvision=60,
            asi={"cha": 2},
            asi_puntos=2,
            asi_tope=1,
            languages=["common", "elvish"],
            extra_movement=mov,
            creature_subtype="elf",
        )
        for var, nombre, texto, mov in [
            (
                "wood",
                "Wood Elf Descent",
                "Entrenamiento con armas élficas, velocidad 35 o Máscara de la naturaleza (a elección).",
                {},
            ),
            (
                "moon-sun",
                "Moon/Sun Elf Descent",
                "Entrenamiento con armas élficas o un truco de mago.",
                {},
            ),
            (
                "drow",
                "Drow Descent",
                "Magia drow (luces danzantes; fuego feérico y oscuridad con nivel).",
                {},
            ),
            ("aquatic", "Aquatic Elf Descent", "Velocidad de nado 30 pies.", {"swim": 30}),
        ]
    ],
    *[
        raza(
            f"tiefling-{var}-scag",
            f"Tiefling, {nombre} (Costa de la Espada)",
            SCAG,
            "Variante de tiefling.",
            [("variant", "Variante", texto)],
            reuse=("hellish-resistance", "infernal-legacy")
            if var in ("feral", "hellfire")
            else ("hellish-resistance",),
            darkvision=60,
            asi=asi,
            languages=["common", "infernal"],
            trait_grants=["dr:fire"],
            creature_subtype="tiefling",
            extra_movement={"fly": 30} if var == "winged" else {},
        )
        for var, nombre, texto, asi in [
            (
                "feral",
                "Feral",
                "Mismo Legado infernal; +2 DES +1 INT en lugar de CAR/INT.",
                {"dex": 2, "int": 1},
            ),
            (
                "devils-tongue",
                "Devil's Tongue",
                "Burla dañina, encantar persona y enemistad en lugar de Legado infernal.",
                {"int": 1, "cha": 2},
            ),
            (
                "hellfire",
                "Hellfire",
                "Manos ardientes en lugar de reprensión infernal.",
                {"int": 1, "cha": 2},
            ),
            (
                "winged",
                "Winged",
                "Alas: vuelo 30 pies en lugar de Legado infernal.",
                {"int": 1, "cha": 2},
            ),
        ]
    ],
    # ── Tasha ───────────────────────────────────────────────────────────────
    raza(
        "custom-lineage-tce",
        "Custom Lineage (Tasha)",
        TCE,
        "Linaje propio: +2 a una característica, una dote, y visión en la oscuridad 60 o "
        "una habilidad.",
        [
            (
                "variable-trait",
                "Rasgo variable",
                "Visión en la oscuridad de 60 pies o competencia en una habilidad.",
            ),
            ("feat", "Dote", "Una dote a elección."),
        ],
        asi={},
        asi_puntos=2,
        asi_tope=2,
        languages=["common"],
    ),
]


def main() -> None:
    escritos = escribir_razas(RAZAS)
    print(f"[contenido-2014] razas de suplementos: {len(RAZAS)} razas, {len(escritos)} archivos")


if __name__ == "__main__":
    main()
