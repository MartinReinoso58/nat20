"""Tradiciones monásticas 2014 fuera del SRD.

Ejecutar desde ``packages/dnd5e-srd-data``: ``python -m tools.contenido_2014.monje``.
Fuentes: Manual del Jugador (Sombra, Cuatro Elementos), Guía del Aventurero de
la Costa de la Espada (Larga Muerte, Alma del Sol), Guía de Xanathar (Maestro
Borracho, Kensei, Alma del Sol), Caldero de Tasha (Misericordia, Yo Astral).
"""

from __future__ import annotations

from tools.contenido_2014.base import Rasgo, Subclase, escribir, uses

PHB = "Manual del Jugador (2014)"
SCAG = "Guía del Aventurero de la Costa de la Espada"
XGE = "Guía de Xanathar para todo"
TCE = "Caldero de Tasha para todo"

SUBCLASES = [
    Subclase(
        "way-of-shadow",
        "Way of Shadow (Camino de la Sombra)",
        "monk",
        PHB,
        "Monjes del sigilo y la infiltración que usan el ki para imitar conjuros de sombra.",
        [
            Rasgo(
                "shadow-arts",
                "Shadow Arts (Artes de las sombras)",
                3,
                "Acción y 2 ki: lanzar oscuridad, visión en la oscuridad, pasar sin rastro o "
                "silencio, sin componentes materiales. Además conoce el truco ilusión menor.",
            ),
            Rasgo(
                "shadow-step",
                "Shadow Step (Paso sombrío)",
                6,
                "Acción adicional estando en luz tenue u oscuridad: teletransporte hasta 60 pies "
                "a un espacio libre también en penumbra u oscuridad, y ventaja en el primer "
                "ataque cuerpo a cuerpo antes de terminar el turno.",
            ),
            Rasgo(
                "cloak-of-shadows",
                "Cloak of Shadows (Manto de sombras)",
                11,
                "Acción, en luz tenue u oscuridad: invisible hasta atacar, lanzar un conjuro o "
                "pasar a luz brillante.",
            ),
            Rasgo(
                "opportunist",
                "Opportunist (Oportunista)",
                17,
                "Reacción cuando una criatura a 5 pies recibe un ataque de otro: un ataque cuerpo "
                "a cuerpo contra ella.",
            ),
        ],
    ),
    Subclase(
        "way-of-the-four-elements",
        "Way of the Four Elements (Camino de los Cuatro Elementos)",
        "monk",
        PHB,
        "Monjes que canalizan el ki en efectos elementales (disciplinas).",
        [
            Rasgo(
                "disciple-of-the-elements",
                "Disciple of the Elements (Discípulo de los elementos)",
                3,
                "Armonía con los elementos y una disciplina elemental más a elección; aprende "
                "otra en los niveles 6, 11 y 17 y puede cambiar una al subir. CD de las "
                "disciplinas: 8 + competencia + SAB. Desde nivel 5 puede subir el nivel de un "
                "conjuro con ki; máximo por conjuro, con su costo: 3 (nivel 5), 4 (9), 5 (13), "
                "6 (17).",
            ),
            Rasgo(
                "discipline-elemental-attunement",
                "Elemental Attunement (Armonía con los elementos)",
                3,
                "Acción: un efecto elemental menor e inofensivo a 30 pies (chispas, brisa, "
                "prender o apagar una llama, enfriar o calentar 1 libra, dar forma a 1 pie "
                "cúbico).",
            ),
            Rasgo(
                "elemental-discipline-6",
                "Elemental Discipline (Disciplina elemental, nivel 6)",
                6,
                "Aprende una disciplina elemental adicional.",
            ),
            Rasgo(
                "elemental-discipline-11",
                "Elemental Discipline (Disciplina elemental, nivel 11)",
                11,
                "Aprende una disciplina elemental adicional.",
            ),
            Rasgo(
                "elemental-discipline-17",
                "Elemental Discipline (Disciplina elemental, nivel 17)",
                17,
                "Aprende una disciplina elemental adicional.",
            ),
        ],
    ),
    Subclase(
        "way-of-the-long-death",
        "Way of the Long Death (Camino de la Larga Muerte)",
        "monk",
        SCAG,
        "Monjes obsesionados con la mecánica de la muerte.",
        [
            Rasgo(
                "touch-of-death",
                "Touch of Death (Toque de la muerte)",
                3,
                "Al dejar a 0 PG a una criatura a 5 pies, gana PG temporales iguales a SAB + "
                "nivel de monje (mínimo 1).",
            ),
            Rasgo(
                "hour-of-reaping",
                "Hour of Reaping (Hora de la cosecha)",
                6,
                "Acción: cada criatura a 30 pies que pueda verte hace salvación de SAB o queda "
                "asustada de ti hasta el final de tu siguiente turno.",
            ),
            Rasgo(
                "mastery-of-death",
                "Mastery of Death (Maestría de la muerte)",
                11,
                "Al caer a 0 PG sin morir en el acto, 1 ki para quedar con 1 PG.",
            ),
            Rasgo(
                "touch-of-the-long-death",
                "Touch of the Long Death (Toque de la larga muerte)",
                17,
                "Acción, toque: de 1 a 10 ki; salvación de CON, 2d10 necrótico por ki (mitad si "
                "supera).",
            ),
        ],
    ),
    Subclase(
        "way-of-the-sun-soul",
        "Way of the Sun Soul (Camino del Alma del Sol)",
        "monk",
        XGE,
        "Monjes que convierten su energía vital en rayos de luz abrasadora.",
        [
            Rasgo(
                "radiant-sun-bolt",
                "Radiant Sun Bolt (Rayo de sol radiante)",
                3,
                "Ataque de conjuro a distancia de 30 pies (DES, competente): dado de artes "
                "marciales + DES de daño radiante; reemplaza ataques de la acción de Atacar. Tras "
                "esa acción, 1 ki para dos rayos como acción adicional.",
            ),
            Rasgo(
                "searing-arc-strike",
                "Searing Arc Strike (Golpe de arco abrasador)",
                6,
                "Tras la acción de Atacar, acción adicional y 2 ki: manos ardientes; cada ki extra "
                "sube un nivel de conjuro (máximo de ki total: mitad del nivel de monje).",
            ),
            Rasgo(
                "searing-sunburst",
                "Searing Sunburst (Estallido solar abrasador)",
                11,
                "Acción: esfera de 20 pies de radio a hasta 150 pies; salvación de CON o 2d6 "
                "radiante. Hasta 3 ki extra, +2d6 por ki.",
            ),
            Rasgo(
                "sun-shield",
                "Sun Shield (Escudo solar)",
                17,
                "Luz brillante en 30 pies (acción adicional para apagarla). Reacción al ser "
                "impactado cuerpo a cuerpo: 5 + SAB de daño radiante al atacante.",
            ),
        ],
    ),
    Subclase(
        "way-of-the-drunken-master",
        "Way of the Drunken Master (Camino del Maestro Borracho)",
        "monk",
        XGE,
        "Monjes que pelean con movimientos impredecibles de borracho.",
        [
            Rasgo(
                "drunken-master-proficiencies",
                "Bonus Proficiencies (Competencias adicionales)",
                3,
                "Competencia en Interpretación y en suministros de cervecero.",
            ),
            Rasgo(
                "drunken-technique",
                "Drunken Technique (Técnica del borracho)",
                3,
                "Al usar Ráfaga de golpes gana el beneficio de Destrabarse y +10 pies de velocidad "
                "hasta el final del turno.",
            ),
            Rasgo(
                "tipsy-sway",
                "Tipsy Sway (Bamboleo achispado)",
                6,
                "Levantarse del suelo cuesta 5 pies de movimiento. Reacción y 1 ki cuando un "
                "ataque cuerpo a cuerpo falla: redirigirlo a otra criatura a 5 pies.",
            ),
            Rasgo(
                "drunkards-luck",
                "Drunkard's Luck (Suerte del borracho)",
                11,
                "2 ki para anular la desventaja de una prueba, ataque o salvación propia.",
            ),
            Rasgo(
                "intoxicated-frenzy",
                "Intoxicated Frenzy (Frenesí etílico)",
                17,
                "Ráfaga de golpes puede hacer hasta 3 ataques extra (5 en total) si cada uno va a "
                "una criatura distinta.",
            ),
        ],
    ),
    Subclase(
        "way-of-the-kensei",
        "Way of the Kensei (Camino del Kensei)",
        "monk",
        XGE,
        "Monjes que dominan un grupo de armas como extensión del cuerpo.",
        [
            Rasgo(
                "path-of-the-kensei",
                "Path of the Kensei (Senda del kensei)",
                3,
                "Elige 2 armas de kensei (una cuerpo a cuerpo y una a distancia, sin pesada ni "
                "especial); 3 en nivel 6, 4 en 11, 5 en 17. Parada ágil: tras un golpe sin armas "
                "con un arma de kensei en mano, +2 CA hasta tu siguiente turno. Disparo kensei: "
                "acción adicional, +1d4 de daño con armas de kensei a distancia este turno. Senda "
                "del pincel: competencia en caligrafía o pintura.",
            ),
            Rasgo(
                "one-with-the-blade",
                "One with the Blade (Uno con la hoja)",
                6,
                "Las armas de kensei cuentan como mágicas. Golpe certero: 1 ki, una vez por "
                "turno, suma el dado de artes marciales al daño de un impacto con arma de kensei.",
            ),
            Rasgo(
                "sharpen-the-blade",
                "Sharpen the Blade (Afilar la hoja)",
                11,
                "Acción adicional, hasta 3 ki: el arma de kensei gana ese bono al ataque y al daño "
                "durante 1 minuto.",
            ),
            Rasgo(
                "unerring-accuracy",
                "Unerring Accuracy (Precisión infalible)",
                17,
                "Una vez por turno, repetir un ataque fallido con arma de monje.",
            ),
        ],
    ),
    Subclase(
        "way-of-mercy",
        "Way of Mercy (Camino de la Misericordia)",
        "monk",
        TCE,
        "Monjes que usan el ki tanto para curar como para dañar.",
        [
            Rasgo(
                "implements-of-mercy",
                "Implements of Mercy (Instrumentos de misericordia)",
                3,
                "Competencia en Perspicacia, Medicina y útiles de herbolario; máscara ritual.",
            ),
            Rasgo(
                "hand-of-healing",
                "Hand of Healing (Mano sanadora)",
                3,
                "Acción y 1 ki: cura dado de artes marciales + SAB a una criatura tocada. Puede "
                "reemplazar un golpe de Ráfaga de golpes sin gastar ki extra.",
            ),
            Rasgo(
                "hand-of-harm",
                "Hand of Harm (Mano dañina)",
                3,
                "Al impactar con golpe sin armas, 1 ki y una vez por turno: dado de artes "
                "marciales + SAB de daño necrótico extra.",
            ),
            Rasgo(
                "physicians-touch",
                "Physician's Touch (Toque del médico)",
                6,
                "Mano sanadora además quita una enfermedad o cegado, ensordecido, paralizado, "
                "envenenado o aturdido. Mano dañina además envenena hasta el final de tu "
                "siguiente turno.",
            ),
            Rasgo(
                "flurry-of-healing-and-harm",
                "Flurry of Healing and Harm (Ráfaga de sanación y daño)",
                11,
                "Cada golpe de Ráfaga puede reemplazarse por Mano sanadora sin ki. Mano dañina "
                "con un golpe de Ráfaga no gasta ki y sigue siendo una vez por turno. Sin "
                "límite de usos.",
            ),
            Rasgo(
                "hand-of-ultimate-mercy",
                "Hand of Ultimate Mercy (Mano de la misericordia suprema)",
                17,
                "Acción y 5 ki: revive a una criatura muerta en las últimas 24 horas con "
                "4d10 + SAB PG y la libra de condiciones. Una vez por descanso largo.",
                uses=uses("1"),
            ),
        ],
    ),
    Subclase(
        "way-of-the-astral-self",
        "Way of the Astral Self (Camino del Yo Astral)",
        "monk",
        TCE,
        "Monjes que manifiestan una forma astral de su verdadero yo.",
        [
            Rasgo(
                "arms-of-the-astral-self",
                "Arms of the Astral Self (Brazos del yo astral)",
                3,
                "Acción adicional y 1 ki, 10 minutos: brazos astrales. Al invocarlos, cada "
                "criatura elegida a 10 pies hace salvación de DES o recibe 2 dados de artes "
                "marciales de daño de fuerza. Mientras duran: SAB en lugar de FUE para pruebas y "
                "salvaciones de FUE; golpes sin armas con alcance +5 pies, con SAB y daño de "
                "fuerza.",
            ),
            Rasgo(
                "visage-of-the-astral-self",
                "Visage of the Astral Self (Rostro del yo astral)",
                6,
                "Acción adicional y 1 ki, 10 minutos: visión en la oscuridad de 120 pies que ve "
                "a través de la oscuridad mágica, ventaja en Perspicacia e Intimidación, voz "
                "proyectada a 600 pies o solo a una criatura.",
            ),
            Rasgo(
                "body-of-the-astral-self",
                "Body of the Astral Self (Cuerpo del yo astral)",
                11,
                "Con brazos y rostro activos: reacción al recibir daño de ácido, frío, fuego, "
                "fuerza, relámpago o trueno, lo reduce 1d10 + SAB; una vez por turno, un impacto "
                "con los brazos suma un dado de artes marciales.",
            ),
            Rasgo(
                "awakened-astral-self",
                "Awakened Astral Self (Yo astral despertado)",
                17,
                "Acción adicional y 5 ki, 10 minutos: brazos, rostro y armadura astral; +2 CA y "
                "Ataque adicional hace tres ataques con los brazos.",
            ),
        ],
    ),
]


def main() -> None:
    escritos = escribir(SUBCLASES)
    print(f"[contenido-2014] monje: {len(escritos)} archivos")


if __name__ == "__main__":
    main()
