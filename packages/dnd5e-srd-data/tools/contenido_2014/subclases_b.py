# ruff: noqa: E501  (descripciones largas en datos)
"""Subclases 2014 fuera del SRD: explorador, pícaro, hechicero, brujo y mago.
Solo mecánicas resumidas.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.subclases_b``.
"""

from __future__ import annotations

from tools.contenido_2014.base import escribir, sc, uses

PHB = "Manual del Jugador (2014)"
SCAG = "Guía del Aventurero de la Costa de la Espada"
XGE = "Guía de Xanathar para todo"
TCE = "Caldero de Tasha para todo"
LR1 = uses("1")
SR1 = uses("1", "sr")
PB = uses("@prof")
WIS = uses("max(1,@abilities.wis.mod)")
CHA = uses("max(1,@abilities.cha.mod)")
INT = uses("max(1,@abilities.int.mod)")

SUBCLASES = [
    # ── Explorador (3, 7, 11, 15) ───────────────────────────────────────────
    sc(
        "beast-master",
        "Beast Master (Señor de las Bestias)",
        "ranger",
        PHB,
        "Explorador con un compañero animal.",
        [
            (
                3,
                "rangers-companion",
                "Compañero del explorador",
                "Bestia Mediana o menor de VD 1/4 o menos; suma tu BC a CA, ataques, daño, salvaciones y habilidades; PG máx. = el mayor de los suyos o 4 × nivel. Actúa con tu acción.",
            ),
            (
                7,
                "exceptional-training",
                "Entrenamiento excepcional",
                "Adicional: tu bestia hace Correr, Destrabarse, Esquivar o Ayudar; sus ataques cuentan como mágicos.",
            ),
            (
                11,
                "bestial-fury",
                "Furia bestial",
                "Tu bestia ataca dos veces con su acción de Atacar.",
            ),
            (
                15,
                "share-spells",
                "Compartir conjuros",
                "Los conjuros sobre ti también afectan a tu bestia a 30 pies.",
            ),
        ],
    ),
    sc(
        "gloom-stalker",
        "Gloom Stalker (Acechador en la Penumbra)",
        "ranger",
        XGE,
        "Explorador de la oscuridad.",
        [
            (
                3,
                "dread-ambusher",
                "Emboscador temible",
                "+SAB a la iniciativa; en el primer turno +10 pies y un ataque extra con +1d8.",
            ),
            (
                3,
                "umbral-sight",
                "Visión umbral",
                "Visión en la oscuridad 60 (o +30) e invisible en la oscuridad para quien depende de ella.",
            ),
            (7, "iron-mind", "Mente de hierro", "Competencia en salvaciones de SAB (o INT o CAR)."),
            (
                11,
                "stalkers-flurry",
                "Ráfaga del acechador",
                "Una vez por turno, si fallas, otro ataque.",
            ),
            (
                15,
                "shadowy-dodge",
                "Esquiva sombría",
                "Reacción: desventaja a un ataque contra ti sin ventaja.",
            ),
        ],
    ),
    sc(
        "horizon-walker",
        "Horizon Walker (Caminante del Horizonte)",
        "ranger",
        XGE,
        "Guardián contra amenazas planares.",
        [
            (3, "detect-portal", "Detectar portal", "Detecta portales a 1 milla; 1/desc. corto."),
            (
                3,
                "planar-warrior",
                "Guerrero planar",
                "Adicional: tu próximo impacto a esa criatura es de fuerza y suma 1d8 (2d8 en nivel 11).",
            ),
            (
                7,
                "ethereal-step",
                "Paso etéreo",
                "Adicional: entras al Plano Etéreo hasta el final del turno; 1/desc. corto.",
            ),
            (
                11,
                "distant-strike",
                "Golpe distante",
                "Teletransporte 10 pies antes de cada ataque; si atacas a dos criaturas, un tercer ataque.",
            ),
            (
                15,
                "spectral-defense",
                "Defensa espectral",
                "Reacción: resistencia al daño de un ataque.",
            ),
        ],
        {"detect-portal": SR1, "ethereal-step": SR1},
    ),
    sc(
        "monster-slayer",
        "Monster Slayer (Cazador de Monstruos)",
        "ranger",
        XGE,
        "Cazador de criaturas sobrenaturales.",
        [
            (
                3,
                "hunters-sense",
                "Sentido del cazador",
                "Conoces las inmunidades, resistencias y vulnerabilidades de una criatura; SAB usos.",
            ),
            (
                3,
                "slayers-prey",
                "Presa del cazador",
                "Adicional: marcas a una criatura; +1d6 la primera vez que la impactas cada turno.",
            ),
            (
                7,
                "supernatural-defense",
                "Defensa sobrenatural",
                "+1d6 a salvaciones y pruebas para escapar de tu presa.",
            ),
            (
                11,
                "magic-users-nemesis",
                "Némesis de los magos",
                "Reacción: interrumpe un conjuro o teletransporte (salvación SAB); 1/desc. corto.",
            ),
            (
                15,
                "slayers-counter",
                "Contraataque del cazador",
                "Reacción cuando tu presa te obliga a salvar: atacas y, si impactas, superas la salvación.",
            ),
        ],
        {"hunters-sense": WIS, "magic-users-nemesis": SR1},
    ),
    sc(
        "fey-wanderer",
        "Fey Wanderer (Errante Feérico)",
        "ranger",
        TCE,
        "Explorador tocado por la magia feérica.",
        [
            (
                3,
                "dreadful-strikes",
                "Golpes temibles",
                "Una vez por turno por criatura, +1d4 psíquico al impactar (1d6 en nivel 11).",
            ),
            (
                3,
                "otherworldly-glamour",
                "Encanto de otro mundo",
                "+SAB a pruebas de CAR y una habilidad social.",
            ),
            (
                7,
                "beguiling-twist",
                "Giro seductor",
                "Ventaja contra encantado y asustado; reacción para redirigir el efecto a otro.",
            ),
            (
                11,
                "fey-reinforcements",
                "Refuerzos feéricos",
                "Invocar feérico sin componente material, una vez sin espacio y sin concentración 1 minuto.",
            ),
            (
                15,
                "misty-wanderer",
                "Errante brumoso",
                "Paso brumoso sin espacio SAB veces y con un aliado.",
            ),
        ],
        {"misty-wanderer": WIS},
    ),
    sc(
        "swarmkeeper",
        "Swarmkeeper (Guardián del Enjambre)",
        "ranger",
        TCE,
        "Explorador con un enjambre de espíritus.",
        [
            (
                3,
                "gathered-swarm",
                "Enjambre reunido",
                "Una vez por turno al impactar: +1d6 perforante, empujar 15 pies o moverte 5 pies.",
            ),
            (
                7,
                "writhing-tide",
                "Marea retorcida",
                "Adicional: vuelo 10 pies y planear 1 minuto; BC usos.",
            ),
            (
                11,
                "mighty-swarm",
                "Enjambre poderoso",
                "Enjambre mejorado: 1d8, derribar o media cobertura.",
            ),
            (
                15,
                "swarming-dispersal",
                "Dispersión del enjambre",
                "Reacción al recibir daño: resistencia y teletransporte 30 pies; BC usos.",
            ),
        ],
        {"writhing-tide": PB, "swarming-dispersal": PB},
    ),
    # ── Pícaro (3, 9, 13, 17) ───────────────────────────────────────────────
    sc(
        "assassin",
        "Assassin (Asesino)",
        "rogue",
        PHB,
        "Pícaro asesino.",
        [
            (
                3,
                "bonus-proficiencies",
                "Competencias adicionales",
                "Útiles para disfrazarse y de envenenador.",
            ),
            (
                3,
                "assassinate",
                "Asesinar",
                "Ventaja contra quien no actuó aún; los impactos contra sorprendidos son críticos.",
            ),
            (9, "infiltration-expertise", "Pericia en infiltración", "Crear identidades falsas."),
            (13, "impostor", "Impostor", "Imitar a una persona tras observarla 3 horas."),
            (
                17,
                "death-strike",
                "Golpe mortal",
                "Contra un sorprendido, salvación de CON o doble daño.",
            ),
        ],
    ),
    sc(
        "arcane-trickster",
        "Arcane Trickster (Bribón Arcano)",
        "rogue",
        PHB,
        "Pícaro con magia de mago (encantamiento e ilusión).",
        [
            (
                3,
                "spellcasting",
                "Lanzamiento de conjuros",
                "Lanzador de un tercio con conjuros de mago (INT); mano de mago.",
            ),
            (
                3,
                "mage-hand-legerdemain",
                "Prestidigitación con mano de mago",
                "Mano de mago invisible para robar, guardar o abrir cerraduras.",
            ),
            (
                9,
                "magical-ambush",
                "Emboscada mágica",
                "Escondido, tus conjuros dan desventaja en las salvaciones.",
            ),
            (
                13,
                "versatile-trickster",
                "Embaucador versátil",
                "Adicional: mano de mago da ventaja contra una criatura a 5 pies de ella.",
            ),
            (
                17,
                "spell-thief",
                "Ladrón de conjuros",
                "Reacción al salvar un conjuro: lo anulas y lo aprendes 8 horas; 1/desc. largo.",
            ),
        ],
        {"spell-thief": LR1},
    ),
    sc(
        "mastermind",
        "Mastermind (Mente Maestra)",
        "rogue",
        SCAG,
        "Pícaro intrigante.",
        [
            (
                3,
                "master-of-intrigue",
                "Maestro de la intriga",
                "Disfraz, falsificación, un juego, dos idiomas e imitar acentos.",
            ),
            (
                3,
                "master-of-tactics",
                "Maestro de tácticas",
                "Ayudar como acción adicional y a 30 pies.",
            ),
            (
                9,
                "insightful-manipulator",
                "Manipulador perspicaz",
                "Tras 1 minuto, comparas dos atributos mentales con otra criatura.",
            ),
            (
                13,
                "misdirection",
                "Desvío",
                "Reacción: redirige un ataque a una criatura que te cubre.",
            ),
            (
                17,
                "soul-of-deceit",
                "Alma de engaño",
                "Inmune a la lectura de pensamientos y la magia que detecta mentiras.",
            ),
        ],
    ),
    sc(
        "swashbuckler",
        "Swashbuckler (Espadachín)",
        "rogue",
        SCAG,
        "Pícaro duelista.",
        [
            (
                3,
                "fancy-footwork",
                "Juego de pies",
                "Quien atacas cuerpo a cuerpo no puede hacerte ataque de oportunidad.",
            ),
            (
                3,
                "rakish-audacity",
                "Audacia desenfadada",
                "+CAR a la iniciativa; Ataque furtivo sin ventaja si estás solo a 5 pies del objetivo.",
            ),
            (
                9,
                "panache",
                "Desparpajo",
                "Persuasión contra Perspicacia: el enemigo queda provocado o la criatura encantada.",
            ),
            (
                13,
                "elegant-maneuver",
                "Maniobra elegante",
                "Adicional: ventaja en la próxima prueba de Acrobacias o Atletismo.",
            ),
            (
                17,
                "master-duelist",
                "Duelista consumado",
                "Repetir un ataque fallido con ventaja; 1/desc. corto.",
            ),
        ],
        {"master-duelist": SR1},
    ),
    sc(
        "inquisitive",
        "Inquisitive (Inquisitivo)",
        "rogue",
        XGE,
        "Pícaro investigador.",
        [
            (
                3,
                "ear-for-deceit",
                "Oído para el engaño",
                "Perspicacia: un 7 o menos cuenta como 8.",
            ),
            (
                3,
                "eye-for-detail",
                "Ojo para los detalles",
                "Percepción o Investigación como acción adicional.",
            ),
            (
                3,
                "insightful-fighting",
                "Combate perspicaz",
                "Adicional: Perspicacia contra Engaño; si ganas, Ataque furtivo sin ventaja contra esa criatura 1 minuto.",
            ),
            (
                9,
                "steady-eye",
                "Ojo firme",
                "Ventaja en Percepción e Investigación si te mueves la mitad.",
            ),
            (
                13,
                "unerring-eye",
                "Ojo infalible",
                "Acción: detecta ilusiones y cambiaformas a 30 pies; SAB usos.",
            ),
            (
                17,
                "eye-for-weakness",
                "Ojo para la debilidad",
                "+3d6 al Ataque furtivo contra el objetivo de Combate perspicaz.",
            ),
        ],
        {"unerring-eye": WIS},
    ),
    sc(
        "scout",
        "Scout (Explorador)",
        "rogue",
        XGE,
        "Pícaro explorador.",
        [
            (
                3,
                "skirmisher",
                "Hostigador",
                "Reacción: moverte la mitad sin provocar cuando un enemigo termina a 5 pies.",
            ),
            (3, "survivalist", "Superviviente", "Pericia en Naturaleza y Supervivencia."),
            (9, "superior-mobility", "Movilidad superior", "+10 pies de velocidad."),
            (
                13,
                "ambush-master",
                "Maestro de la emboscada",
                "Ventaja en iniciativa; tu primer objetivo da ventaja a todos contra él.",
            ),
            (
                17,
                "sudden-strike",
                "Golpe repentino",
                "Tras Atacar, otro ataque como adicional con Ataque furtivo propio.",
            ),
        ],
    ),
    sc(
        "phantom",
        "Phantom (Fantasma)",
        "rogue",
        TCE,
        "Pícaro ligado a la muerte.",
        [
            (
                3,
                "whispers-of-the-dead",
                "Susurros de los muertos",
                "Una competencia de habilidad o herramienta que cambias tras cada descanso.",
            ),
            (
                3,
                "wails-from-the-grave",
                "Lamentos de ultratumba",
                "Tras un Ataque furtivo, la mitad de esos dados como necrótico a otra criatura a 30 pies; BC usos.",
            ),
            (
                9,
                "tokens-of-the-departed",
                "Recuerdos de los difuntos",
                "Reacción al ver morir a alguien: guardas una alma (ventaja en CON y muerte; lamentos sin uso).",
            ),
            (
                13,
                "ghost-walk",
                "Paso fantasmal",
                "Adicional, 10 minutos: vuelo 10, desventaja contra ti y atravesar objetos; 1/desc. largo o una alma.",
            ),
            (
                17,
                "deaths-friend",
                "Amigo de la muerte",
                "Lamentos daña a ambos objetivos y siempre tienes una alma.",
            ),
        ],
        {"wails-from-the-grave": PB, "ghost-walk": LR1},
    ),
    sc(
        "soulknife",
        "Soulknife (Hoja Anímica)",
        "rogue",
        TCE,
        "Pícaro con cuchillas psíquicas.",
        [
            (
                3,
                "psionic-power",
                "Poder psiónico",
                "2 × BC dados psiónicos (d6, crecen): Destreza psi-potenciada (+dado a habilidades fallidas) y Susurros psíquicos (telepatía).",
            ),
            (
                3,
                "psychic-blades",
                "Cuchillas psíquicas",
                "Ataque con cuchilla 1d6 + DES psíquica (arrojadiza 60) y otra 1d4 como adicional.",
            ),
            (
                9,
                "soul-blades",
                "Cuchillas del alma",
                "Gastar un dado: sumar al ataque fallido o teletransporte con la cuchilla.",
            ),
            (13, "psychic-veil", "Velo psíquico", "Invisible 1 hora; 1/desc. largo o un dado."),
            (
                17,
                "rend-mind",
                "Desgarrar mente",
                "Con Ataque furtivo, salvación SAB o aturdido 1 minuto; 1/desc. largo o 3 dados.",
            ),
        ],
        {"psionic-power": uses("2 * @prof"), "psychic-veil": LR1, "rend-mind": LR1},
    ),
    # ── Hechicero (1, 6, 14, 18) ────────────────────────────────────────────
    sc(
        "wild-magic",
        "Wild Magic (Magia Salvaje)",
        "sorcerer",
        PHB,
        "Hechicero de magia caótica.",
        [
            (
                1,
                "wild-magic-surge",
                "Oleada de magia salvaje",
                "Tras lanzar un conjuro de nivel 1+, con un 1 en d20 tiras en la tabla de magia salvaje.",
            ),
            (
                1,
                "tides-of-chaos",
                "Mareas del caos",
                "Ventaja en una tirada; el DM puede provocar una oleada para recuperarla; 1/desc. largo.",
            ),
            (6, "bend-luck", "Doblar la suerte", "Reacción y 2 puntos: ±1d4 a una tirada de otro."),
            (14, "controlled-chaos", "Caos controlado", "Tiras dos veces en la tabla y eliges."),
            (
                18,
                "spell-bombardment",
                "Bombardeo de conjuros",
                "Una vez por turno, un dado de daño al máximo se vuelve a tirar y suma.",
            ),
        ],
        {"tides-of-chaos": LR1},
    ),
    sc(
        "storm-sorcery",
        "Storm Sorcery (Hechicería de la Tormenta)",
        "sorcerer",
        SCAG,
        "Hechicero de la tormenta.",
        [
            (1, "wind-speaker", "Hablante del viento", "Primordial y sus dialectos."),
            (
                1,
                "tempestuous-magic",
                "Magia tempestuosa",
                "Tras un conjuro de nivel 1+, adicional: vuelas 10 pies sin provocar.",
            ),
            (
                6,
                "heart-of-the-storm",
                "Corazón de la tormenta",
                "Resistencia a relámpago y trueno; al lanzar esos conjuros, mitad del nivel de daño alrededor.",
            ),
            (6, "storm-guide", "Guía de la tormenta", "Controlas lluvia y viento cercanos."),
            (
                14,
                "storms-fury",
                "Furia de la tormenta",
                "Reacción al ser impactado: relámpago = nivel y empuje 20 pies (salvación FUE).",
            ),
            (
                18,
                "wind-soul",
                "Alma del viento",
                "Inmunidad a relámpago y trueno; vuelo 60, compartible 1 hora.",
            ),
        ],
    ),
    sc(
        "divine-soul",
        "Divine Soul (Alma Divina)",
        "sorcerer",
        XGE,
        "Hechicero con chispa divina.",
        [
            (
                1,
                "divine-magic",
                "Magia divina",
                "Accede a la lista de clérigo y un conjuro según afinidad.",
            ),
            (
                1,
                "favored-by-the-gods",
                "Favorecido por los dioses",
                "+2d4 a un ataque o salvación fallida; 1/desc. corto.",
            ),
            (6, "empowered-healing", "Curación potenciada", "1 punto: repetir dados de curación."),
            (14, "otherworldly-wings", "Alas de otro mundo", "Adicional: vuelo 30."),
            (
                18,
                "unearthly-recovery",
                "Recuperación sobrenatural",
                "Adicional con menos de la mitad: recuperas la mitad de tus PG; 1/desc. largo.",
            ),
        ],
        {"favored-by-the-gods": SR1, "unearthly-recovery": LR1},
    ),
    sc(
        "shadow-magic",
        "Shadow Magic (Magia Sombría)",
        "sorcerer",
        XGE,
        "Hechicero de la sombra.",
        [
            (
                1,
                "eyes-of-the-dark",
                "Ojos de la oscuridad",
                "Visión en la oscuridad 120; oscuridad con 2 puntos y viendo a través.",
            ),
            (
                1,
                "strength-of-the-grave",
                "Fuerza de la tumba",
                "Al caer a 0 PG (no radiante ni crítico), salvación CAR para quedar con 1; 1/desc. largo.",
            ),
            (
                6,
                "hound-of-ill-omen",
                "Sabueso de mal agüero",
                "Adicional y 3 puntos: lobo sombrío que da desventaja contra tus conjuros.",
            ),
            (14, "shadow-walk", "Paseo sombrío", "Adicional en penumbra: teletransporte 120 pies."),
            (
                18,
                "umbral-form",
                "Forma umbral",
                "6 puntos, 1 minuto: resistencia a todo salvo fuerza y radiante y atravesar objetos.",
            ),
        ],
        {"strength-of-the-grave": LR1},
    ),
    sc(
        "aberrant-mind",
        "Aberrant Mind (Mente Aberrante)",
        "sorcerer",
        TCE,
        "Hechicero con poderes psiónicos.",
        [
            (
                1,
                "psionic-spells",
                "Conjuros psiónicos",
                "Conjuros extra conocidos (susurros disonantes, telepatía…).",
            ),
            (
                1,
                "telepathic-speech",
                "Habla telepática",
                "Adicional: telepatía con una criatura 1 minuto por nivel.",
            ),
            (
                6,
                "psionic-sorcery",
                "Hechicería psiónica",
                "Lanzar conjuros psiónicos con puntos sin componentes.",
            ),
            (
                6,
                "psychic-defenses",
                "Defensas psíquicas",
                "Resistencia psíquica y ventaja contra asustado y encantado.",
            ),
            (
                14,
                "revelation-in-flesh",
                "Revelación en la carne",
                "Adicional y puntos: vuelo, nado y respiración acuática, visión de invisibles o atravesar huecos.",
            ),
            (
                18,
                "warping-implosion",
                "Implosión deformante",
                "Teletransporte 120 y atracción con 3d10 fuerza; 1/desc. largo o 5 puntos.",
            ),
        ],
        {"warping-implosion": LR1},
    ),
    sc(
        "clockwork-soul",
        "Clockwork Soul (Alma Mecánica)",
        "sorcerer",
        TCE,
        "Hechicero del orden de Mechanus.",
        [
            (
                1,
                "clockwork-magic",
                "Magia mecánica",
                "Conjuros extra conocidos (alarma, protección contra el mal…).",
            ),
            (
                1,
                "restore-balance",
                "Restaurar equilibrio",
                "Reacción: anula ventaja o desventaja de una tirada a 60 pies; BC usos.",
            ),
            (
                6,
                "bastion-of-law",
                "Bastión de la ley",
                "1-5 puntos: escudo que absorbe esa cantidad de d8 de daño.",
            ),
            (
                14,
                "trance-of-order",
                "Trance del orden",
                "Adicional, 1 minuto: nadie tiene ventaja contra ti y tus d20 mínimos son 10; 1/desc. largo.",
            ),
            (
                18,
                "clockwork-cavalcade",
                "Cabalgata mecánica",
                "Cura 100 PG repartidos, repara objetos y termina conjuros de nivel 6 o menos; 1/desc. largo.",
            ),
        ],
        {"restore-balance": PB, "trance-of-order": LR1, "clockwork-cavalcade": LR1},
    ),
    # ── Brujo (1, 6, 10, 14) ────────────────────────────────────────────────
    sc(
        "the-archfey",
        "The Archfey (El Archihada)",
        "warlock",
        PHB,
        "Pacto con un señor feérico.",
        [
            (
                1,
                "fey-presence",
                "Presencia feérica",
                "Acción: criaturas en un cubo de 10 pies salvan SAB o quedan encantadas o asustadas; 1/desc. corto.",
            ),
            (
                6,
                "misty-escape",
                "Escape brumoso",
                "Reacción al recibir daño: invisible y teletransporte 60 pies; 1/desc. corto.",
            ),
            (
                10,
                "beguiling-defenses",
                "Defensas seductoras",
                "Inmune a encantado y reacción para devolver el encantamiento.",
            ),
            (
                14,
                "dark-delirium",
                "Delirio oscuro",
                "Acción: encantado o asustado 1 minuto en una ilusión; 1/desc. corto.",
            ),
        ],
        {"fey-presence": SR1, "misty-escape": SR1, "dark-delirium": SR1},
    ),
    sc(
        "the-great-old-one",
        "The Great Old One (El Primigenio)",
        "warlock",
        PHB,
        "Pacto con un ser incomprensible.",
        [
            (1, "awakened-mind", "Mente despierta", "Telepatía a 30 pies."),
            (
                6,
                "entropic-ward",
                "Protección entrópica",
                "Reacción: desventaja a un ataque; si falla, ventaja en tu próximo ataque contra él; 1/desc. corto.",
            ),
            (
                10,
                "thought-shield",
                "Escudo de pensamiento",
                "Mente ilegible, resistencia psíquica y devuelves el daño psíquico.",
            ),
            (
                14,
                "create-thrall",
                "Crear siervo",
                "Encantas a un humanoide incapacitado indefinidamente.",
            ),
        ],
        {"entropic-ward": SR1},
    ),
    sc(
        "the-undying",
        "The Undying (El Inmortal)",
        "warlock",
        SCAG,
        "Pacto con un ser que venció a la muerte.",
        [
            (
                1,
                "among-the-dead",
                "Entre los muertos",
                "Truco piedad; ventaja contra enfermedad; los muertos vivientes deben salvar para atacarte.",
            ),
            (
                6,
                "defy-death",
                "Desafiar a la muerte",
                "Al superar una salvación de muerte o estabilizar a alguien, recuperas 1d8 + CON; 1/desc. largo.",
            ),
            (
                10,
                "undying-nature",
                "Naturaleza inmortal",
                "No necesitas respirar, comer ni dormir; envejeces lento.",
            ),
            (
                14,
                "indestructible-life",
                "Vida indestructible",
                "Adicional: cura 1d8 + nivel y vuelve a unir miembros; 1/desc. corto.",
            ),
        ],
        {"defy-death": LR1, "indestructible-life": SR1},
    ),
    sc(
        "the-celestial",
        "The Celestial (El Celestial)",
        "warlock",
        XGE,
        "Pacto con un ser celestial.",
        [
            (
                1,
                "healing-light",
                "Luz sanadora",
                "Reserva de 1 + nivel d6: adicional, cura hasta CAR dados.",
            ),
            (
                6,
                "radiant-soul",
                "Alma radiante",
                "Resistencia radiante; +CAR al daño de fuego o radiante de conjuros.",
            ),
            (
                10,
                "celestial-resilience",
                "Resiliencia celestial",
                "Tras un descanso, PG temporales nivel + CAR para ti y la mitad para 5 aliados.",
            ),
            (
                14,
                "searing-vengeance",
                "Venganza abrasadora",
                "Al hacer una salvación de muerte, te levantas con la mitad de PG y 2d8 + CAR radiante a 30 pies; 1/desc. largo.",
            ),
        ],
        {"searing-vengeance": LR1},
    ),
    sc(
        "the-hexblade",
        "The Hexblade (El Hexblade)",
        "warlock",
        XGE,
        "Pacto con un arma consciente de la Sombra.",
        [
            (
                1,
                "hexblades-curse",
                "Maldición del hexblade",
                "Adicional: +BC al daño, críticos con 19-20 y al morir el maldito recuperas nivel + CAR; 1/desc. corto.",
            ),
            (
                1,
                "hex-warrior",
                "Guerrero maldito",
                "Armadura media, escudos y armas marciales; CAR para atacar con un arma.",
            ),
            (
                6,
                "accursed-specter",
                "Espectro maldito",
                "Un humanoide que matas vuelve como espectro a tu servicio; 1/desc. largo.",
            ),
            (
                10,
                "armor-of-hexes",
                "Armadura de maleficios",
                "Reacción: el ataque del maldito falla con 4+ en d6.",
            ),
            (
                14,
                "master-of-hexes",
                "Maestro de maleficios",
                "Al morir el maldito, pasas la maldición a otra criatura.",
            ),
        ],
        {"hexblades-curse": SR1, "accursed-specter": LR1},
    ),
    sc(
        "the-fathomless",
        "The Fathomless (El Abisal)",
        "warlock",
        TCE,
        "Pacto con un ser de las profundidades.",
        [
            (
                1,
                "tentacle-of-the-deeps",
                "Tentáculo de las profundidades",
                "Adicional, 1 minuto: tentáculo que golpea 1d8 frío y reduce velocidad 10; BC usos.",
            ),
            (1, "gift-of-the-sea", "Don del mar", "Nado 40 y respiras bajo el agua."),
            (6, "oceanic-soul", "Alma oceánica", "Resistencia al frío y hablar bajo el agua."),
            (
                6,
                "guardian-coil",
                "Espiral guardiana",
                "Reacción: el tentáculo reduce el daño a un aliado 1d8 (2d8 en nivel 10).",
            ),
            (
                10,
                "grasping-tentacles",
                "Tentáculos aferradores",
                "Tentáculos negros de Evard sin espacio, con PG temporales; 1/desc. largo.",
            ),
            (
                14,
                "fathomless-plunge",
                "Zambullida abisal",
                "Teletransporte a una masa de agua con hasta 5 aliados; 1/desc. corto.",
            ),
        ],
        {"tentacle-of-the-deeps": PB, "grasping-tentacles": LR1, "fathomless-plunge": SR1},
    ),
    sc(
        "the-genie",
        "The Genie (El Genio)",
        "warlock",
        TCE,
        "Pacto con un genio noble.",
        [
            (
                1,
                "genies-vessel",
                "Recipiente del genio",
                "Refugio en tu recipiente y Ira del genio: +BC de daño elemental una vez por turno.",
            ),
            (
                6,
                "elemental-gift",
                "Don elemental",
                "Resistencia según el genio y vuelo 30 durante 10 minutos; BC usos.",
            ),
            (
                10,
                "sanctuary-vessel",
                "Recipiente santuario",
                "Hasta 5 criaturas en tu recipiente que se curan más al descansar.",
            ),
            (
                14,
                "limited-wish",
                "Deseo limitado",
                "Un conjuro de nivel 6 o menos de cualquier lista; 1 por 1d4 descansos largos.",
            ),
        ],
        {"elemental-gift": PB},
    ),
    # ── Mago (2, 6, 10, 14) ─────────────────────────────────────────────────
    *[
        sc(
            f"school-of-{escuela}",
            f"School of {nombre_en} (Escuela de {nombre})",
            "wizard",
            PHB,
            f"Mago especialista en {nombre.lower()}.",
            rasgos,
            usos,
        )
        for escuela, nombre_en, nombre, rasgos, usos in [
            (
                "abjuration",
                "Abjuration",
                "Abjuración",
                [
                    (
                        2,
                        "savant",
                        "Sabio de abjuración",
                        "Copiar conjuros de abjuración cuesta la mitad.",
                    ),
                    (
                        2,
                        "arcane-ward",
                        "Protección arcana",
                        "Al lanzar una abjuración, escudo de 2 × nivel + INT PG que se recarga con más abjuraciones.",
                    ),
                    (
                        6,
                        "projected-ward",
                        "Protección proyectada",
                        "Reacción: tu protección absorbe el daño de un aliado a 30 pies.",
                    ),
                    (
                        10,
                        "improved-abjuration",
                        "Abjuración mejorada",
                        "+BC a pruebas de contraconjuro y disipar magia.",
                    ),
                    (
                        14,
                        "spell-resistance",
                        "Resistencia a conjuros",
                        "Ventaja contra conjuros y resistencia a su daño.",
                    ),
                ],
                {},
            ),
            (
                "conjuration",
                "Conjuration",
                "Conjuración",
                [
                    (
                        2,
                        "savant",
                        "Sabio de conjuración",
                        "Copiar conjuros de conjuración cuesta la mitad.",
                    ),
                    (
                        2,
                        "minor-conjuration",
                        "Conjuración menor",
                        "Crea un objeto no mágico pequeño 1 hora.",
                    ),
                    (
                        6,
                        "benign-transposition",
                        "Transposición benigna",
                        "Teletransporte 30 pies o intercambio con un aliado; se recarga al lanzar conjuración.",
                    ),
                    (
                        10,
                        "focused-conjuration",
                        "Conjuración concentrada",
                        "El daño no rompe la concentración en conjuraciones.",
                    ),
                    (
                        14,
                        "durable-summons",
                        "Invocaciones resistentes",
                        "Lo que invocas tiene 30 PG temporales.",
                    ),
                ],
                {"benign-transposition": LR1},
            ),
            (
                "divination",
                "Divination",
                "Adivinación",
                [
                    (
                        2,
                        "savant",
                        "Sabio de adivinación",
                        "Copiar conjuros de adivinación cuesta la mitad.",
                    ),
                    (
                        2,
                        "portent",
                        "Presagio",
                        "Tras un descanso largo tiras 2d20 (3 en nivel 14) y reemplazas tiradas con ellos.",
                    ),
                    (
                        6,
                        "expert-divination",
                        "Adivinación experta",
                        "Al lanzar una adivinación de nivel 2+, recuperas un espacio menor.",
                    ),
                    (
                        10,
                        "the-third-eye",
                        "El tercer ojo",
                        "Visión en la oscuridad, etérea, leer idiomas o ver invisible hasta descansar.",
                    ),
                    (14, "greater-portent", "Presagio mayor", "Tres dados de Presagio."),
                ],
                {},
            ),
            (
                "enchantment",
                "Enchantment",
                "Encantamiento",
                [
                    (
                        2,
                        "savant",
                        "Sabio de encantamiento",
                        "Copiar conjuros de encantamiento cuesta la mitad.",
                    ),
                    (
                        2,
                        "hypnotic-gaze",
                        "Mirada hipnótica",
                        "Acción: una criatura a 5 pies salva SAB o queda hechizada e incapacitada.",
                    ),
                    (
                        6,
                        "instinctive-charm",
                        "Encanto instintivo",
                        "Reacción: un atacante salva SAB o ataca a otro.",
                    ),
                    (
                        10,
                        "split-enchantment",
                        "Encantamiento dividido",
                        "Tus encantamientos de un objetivo afectan a dos.",
                    ),
                    (
                        14,
                        "alter-memories",
                        "Alterar recuerdos",
                        "El encantado no recuerda haberlo estado y olvida horas.",
                    ),
                ],
                {},
            ),
            (
                "illusion",
                "Illusion",
                "Ilusión",
                [
                    (
                        2,
                        "savant",
                        "Sabio de ilusión",
                        "Copiar conjuros de ilusión cuesta la mitad.",
                    ),
                    (
                        2,
                        "improved-minor-illusion",
                        "Ilusión menor mejorada",
                        "Ilusión menor crea sonido e imagen a la vez.",
                    ),
                    (
                        6,
                        "malleable-illusions",
                        "Ilusiones maleables",
                        "Cambiar tus ilusiones de larga duración con una acción.",
                    ),
                    (
                        10,
                        "illusory-self",
                        "Yo ilusorio",
                        "Reacción: un ataque contra ti falla automáticamente; 1/desc. corto.",
                    ),
                    (
                        14,
                        "illusory-reality",
                        "Realidad ilusoria",
                        "Un objeto de tu ilusión se vuelve real 1 minuto.",
                    ),
                ],
                {"illusory-self": SR1},
            ),
            (
                "necromancy",
                "Necromancy",
                "Nigromancia",
                [
                    (
                        2,
                        "savant",
                        "Sabio de nigromancia",
                        "Copiar conjuros de nigromancia cuesta la mitad.",
                    ),
                    (
                        2,
                        "grim-harvest",
                        "Cosecha macabra",
                        "Al matar con un conjuro, recuperas 2 × nivel del conjuro en PG (3 × si es nigromancia).",
                    ),
                    (
                        6,
                        "undead-thralls",
                        "Siervos muertos vivientes",
                        "Animar muertos crea uno extra con más PG y daño.",
                    ),
                    (
                        10,
                        "inured-to-undeath",
                        "Acostumbrado a la no muerte",
                        "Resistencia necrótica y PG máximos no se reducen.",
                    ),
                    (
                        14,
                        "command-undead",
                        "Dominar muertos vivientes",
                        "Un muerto viviente salva CAR o te obedece.",
                    ),
                ],
                {},
            ),
            (
                "transmutation",
                "Transmutation",
                "Transmutación",
                [
                    (
                        2,
                        "savant",
                        "Sabio de transmutación",
                        "Copiar conjuros de transmutación cuesta la mitad.",
                    ),
                    (
                        2,
                        "minor-alchemy",
                        "Alquimia menor",
                        "Cambiar el material de un objeto 1 hora.",
                    ),
                    (
                        6,
                        "transmuters-stone",
                        "Piedra del transmutador",
                        "Piedra con un beneficio: visión, velocidad, competencia en CON o resistencia.",
                    ),
                    (
                        10,
                        "shapechanger",
                        "Cambiaformas",
                        "Metamorfosis sobre ti sin espacio; 1/desc. corto.",
                    ),
                    (
                        14,
                        "master-transmuter",
                        "Maestro transmutador",
                        "Rompes tu piedra para transmutar, curar, restaurar o rejuvenecer.",
                    ),
                ],
                {"shapechanger": SR1},
            ),
        ]
    ],
    sc(
        "bladesinging",
        "Bladesinging (Canción del Filo)",
        "wizard",
        SCAG,
        "Mago elfo que combate con espada.",
        [
            (
                2,
                "training-in-war-and-song",
                "Entrenamiento en guerra y canción",
                "Armadura ligera, un arma cuerpo a cuerpo de una mano e Interpretación.",
            ),
            (
                2,
                "bladesong",
                "Canción del filo",
                "Adicional, 1 minuto sin armadura media/pesada ni escudo: +INT a la CA, +10 pies, ventaja en Acrobacias y +INT a concentración; 2/desc. corto.",
            ),
            (6, "extra-attack", "Ataque adicional", "Dos ataques con la acción de Atacar."),
            (
                10,
                "song-of-defense",
                "Canción de defensa",
                "Reacción en Canción del filo: gasta un espacio y reduce el daño 5 × nivel.",
            ),
            (
                14,
                "song-of-victory",
                "Canción de la victoria",
                "+INT al daño cuerpo a cuerpo en Canción del filo.",
            ),
        ],
        {"bladesong": uses("2", "sr")},
    ),
    sc(
        "war-magic",
        "War Magic (Magia de Guerra)",
        "wizard",
        XGE,
        "Mago de batalla.",
        [
            (
                2,
                "arcane-deflection",
                "Desvío arcano",
                "Reacción: +2 CA o +4 a una salvación; esta y la siguiente turno solo trucos.",
            ),
            (2, "tactical-wit", "Ingenio táctico", "+INT a la iniciativa."),
            (
                6,
                "power-surge",
                "Oleada de poder",
                "Cargas por disipar o contraconjuro; una vez por turno, +mitad del nivel de fuerza.",
            ),
            (10, "durable-magic", "Magia duradera", "+2 CA y salvaciones mientras concentras."),
            (
                14,
                "deflecting-shroud",
                "Manto desviador",
                "Al usar Desvío arcano, mitad del nivel de fuerza a hasta 3 criaturas a 60 pies.",
            ),
        ],
    ),
    sc(
        "order-of-scribes",
        "Order of Scribes (Orden de los Escribas)",
        "wizard",
        TCE,
        "Mago bibliófilo.",
        [
            (2, "wizardly-quill", "Pluma de mago", "Copiar conjuros cuesta 2 minutos por nivel."),
            (
                2,
                "awakened-spellbook",
                "Libro despierto",
                "Cambiar el tipo de daño de un conjuro y rituales sin tiempo extra 1/desc. largo.",
            ),
            (
                6,
                "manifest-mind",
                "Mente manifiesta",
                "Espíritu del libro: lanzas conjuros desde él BC veces.",
            ),
            (
                10,
                "master-scrivener",
                "Escriba maestro",
                "Pergamino de nivel 1-2 que se lanza un nivel más alto.",
            ),
            (
                14,
                "one-with-the-word",
                "Uno con la palabra",
                "Ventaja en Conocimiento arcano; reacción para evitar daño perdiendo conjuros del libro.",
            ),
        ],
        {"manifest-mind": PB},
    ),
]


def main() -> None:
    escritos = escribir(SUBCLASES)
    print(f"[contenido-2014] subclases B: {len(SUBCLASES)} subclases, {len(escritos)} archivos")


if __name__ == "__main__":
    main()
