"""Odiseas míticas de Theros (Mythic Odysseys of Theros, 2020), modo 2014.

El libro de Martin está en inglés: todo va traducido al español con los
nombres de la edición española de D&D (original entre paréntesis).

- Razas de Theros: centauro, leonino, minotauro y sátiro (versión Theros;
  los tritones son los de Volo, ya cargados).
- Dones sobrenaturales (cada héroe empieza con uno): dotes de categoría
  ``epic_boon``.
- Trasfondo Atleta.
- Objetos mágicos y las armas de los dioses (artefactos +3).

El Colegio de la Elocuencia y el Juramento de Gloria ya estaban cargados
(Caldero de Tasha los reimprime igual). La piedad, los dioses y los dones
divinos son reglas del DM: van resumidas en ``docs/modo-2014.md``.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.theros``.
"""

from __future__ import annotations

from tools.contenido_2014.base import Rasgo, Raza, escribir_razas, uses
from tools.contenido_2014.dotes import escribir_dotes
from tools.contenido_2014.objetos import MR, A, L, Objeto, R, escribir_objetos, variantes
from tools.contenido_2014.trasfondos import Trasfondo, escribir_trasfondos

MOOT = "Odiseas míticas de Theros"
LR1 = uses("1")
SR1 = uses("1", "sr")


def _raza(
    slug: str, nombre: str, desc: str, rasgos: list[tuple[str, str, str]], **kw: object
) -> Raza:
    usos = kw.pop("usos", {})
    return Raza(
        slug,
        nombre,
        MOOT,
        desc,
        rasgos=[
            Rasgo(f"{slug}-{suf}", n, 0, d, uses=usos.get(suf))  # type: ignore[attr-defined]
            for suf, n, d in rasgos
        ],
        **kw,  # type: ignore[arg-type]
    )


# ── Razas ───────────────────────────────────────────────────────────────────
RAZAS: list[Raza] = [
    _raza(
        "centaur-moot",
        "Centauro (Centaur, Theros)",
        "Mitad humanoide, mitad caballo, de las manadas Lagonna y Pheres. Es feérico.",
        [
            (
                "charge",
                "Carga",
                "Si te movés 30 pies en línea recta y acertás un ataque cuerpo a cuerpo con un "
                "arma, como acción adicional atacás con los cascos.",
            ),
            ("hooves", "Cascos", "Ataque sin armas 1d4 + FUE contundente."),
            (
                "equine-build",
                "Complexión equina",
                "Contás como una talla más para cargar, empujar y arrastrar. Trepar con manos "
                "y pies te cuesta 4 pies extra por pie.",
            ),
            (
                "survivor",
                "Superviviente",
                "Competencia en una de: Trato con animales, Medicina, Naturaleza o Supervivencia.",
            ),
        ],
        walk=40,
        asi={"str": 2, "wis": 1},
        languages=["common", "sylvan"],
        creature_type="fey",
    ),
    _raza(
        "leonin-moot",
        "Leonino (Leonin)",
        "Humanoide león de las llanuras de Oreskos, orgulloso y desconfiado de los dioses.",
        [
            ("claws", "Garras", "Ataque sin armas 1d4 + FUE cortante."),
            (
                "hunters-instincts",
                "Instinto de cazador",
                "Competencia en una de: Atletismo, Intimidación, Percepción o Supervivencia.",
            ),
            (
                "daunting-roar",
                "Rugido intimidante",
                "Acción adicional: las criaturas que elijas a 10 pies que te oigan hacen SAB "
                "contra 8 + BC + CON o quedan asustadas hasta el final de tu siguiente turno. "
                "1/desc. corto o largo.",
            ),
        ],
        usos={"daunting-roar": SR1},
        walk=35,
        darkvision=60,
        asi={"con": 2, "str": 1},
        languages=["common", "leonin"],
    ),
    _raza(
        "minotaur-moot",
        "Minotauro (Minotaur, Theros)",
        "Humanoide toro de Phoberos y Skophos.",
        [
            ("horns", "Cuernos", "Ataque sin armas 1d6 + FUE perforante."),
            (
                "goring-rush",
                "Embestida",
                "Justo después de Correr y moverte 20 pies, acción adicional: un ataque con "
                "los cuernos.",
            ),
            (
                "hammering-horns",
                "Cuernos martilladores",
                "Tras acertar un ataque cuerpo a cuerpo con la acción de Atacar, acción "
                "adicional: empujás 10 pies a la criatura (hasta una talla más que vos) si "
                "falla FUE contra 8 + BC + FUE.",
            ),
            (
                "imposing-presence",
                "Presencia imponente",
                "Competencia en Intimidación o Persuasión, a elección.",
            ),
        ],
        asi={"str": 2, "con": 1},
        languages=["common", "minotaur"],
    ),
    _raza(
        "satyr-moot",
        "Sátiro (Satyr, Theros)",
        "Feérico juerguista del valle de Skola, con cuernos y patas de cabra.",
        [
            ("ram", "Topetazo", "Ataque sin armas 1d4 + FUE contundente."),
            (
                "magic-resistance",
                "Resistencia mágica",
                "Ventaja en salvaciones contra conjuros y otros efectos mágicos.",
            ),
            (
                "mirthful-leaps",
                "Saltos alegres",
                "Al saltar en largo o en alto sumás 1d8 pies (también sin carrerilla).",
            ),
            (
                "reveler",
                "Juerguista",
                "Competencia en Interpretación, Persuasión y un instrumento musical.",
            ),
        ],
        walk=35,
        asi={"cha": 2, "dex": 1},
        languages=["common", "sylvan"],
        creature_type="fey",
        trait_grants=["skills:prf", "skills:per"],
    ),
    # Mismos rasgos que el de Volo, que ya están cargados.
    _raza(
        "triton-moot",
        "Tritón (Triton, Theros)",
        "Pueblo anfibio del mar de las Sirenas, devoto de Thassa.",
        [],
        rasgos_existentes=[
            "triton-volo-amphibious",
            "triton-volo-control-air-and-water",
            "triton-volo-emissary-of-the-sea",
            "triton-volo-guardians-of-the-depths",
        ],
        darkvision=60,
        asi={"str": 1, "con": 1, "cha": 1},
        languages=["common", "primordial"],
        trait_grants=["dr:cold"],
        extra_movement={"swim": 30},
        creature_subtype="triton",
    ),
]

# ── Dones sobrenaturales ────────────────────────────────────────────────────
DONES: list[tuple[str, str, str, str, str]] = [
    (
        "supernatural-gift-anvilwrought",
        "Don sobrenatural: Forjado en el yunque (Anvilwrought)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Te forjó Purphoros. Ventaja contra envenenado y resistencia a veneno; no comés, "
        "bebés, respirás ni dormís; inmune a enfermedades y al sueño mágico. Descansás 6 "
        "horas inmóvil pero consciente.",
    ),
    (
        "supernatural-gift-heroic-destiny",
        "Don sobrenatural: Destino heroico (Heroic Destiny)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Ventaja en las salvaciones contra la muerte. Al caer a 0 PG sin morir en el acto, "
        "quedás en 1 PG; 1/desc. largo.",
    ),
    (
        "supernatural-gift-iconoclast",
        "Don sobrenatural: Iconoclasta (Iconoclast)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "No ganás ni perdés piedad. Protección contra el bien y el mal sobre vos sin "
        "componentes (1/desc. largo). Nivel 5: disipar magia; 11: disipar el bien y el mal y "
        "disipar magia de nivel 4; 17: campo antimagia y disipar magia de nivel 5 (cada uno "
        "1/desc. largo, con SAB).",
    ),
    (
        "supernatural-gift-inscrutable",
        "Don sobrenatural: Inescrutable (Inscrutable)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Resistencia a psíquico. Inmune a que lean tus emociones o pensamientos; las pruebas "
        "de Perspicacia sobre tus intenciones tienen desventaja.",
    ),
    (
        "supernatural-gift-lifelong-companion",
        "Don sobrenatural: Compañero de por vida (Lifelong Companion)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Tus aliados a 5 pies tienen ventaja contra asustado y hechizado (si no estás "
        "incapacitado). Reacción cuando aciertan a una criatura a 5 pies: el ataque te da a "
        "vos; 1/desc. largo.",
    ),
    (
        "supernatural-gift-nyxborn",
        "Don sobrenatural: Nacido de Nyx (Nyxborn)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Resistencia a necrótico y radiante. Acción: manto de estrellas 1 minuto, los ataques "
        "contra vos tienen desventaja; 1/desc. largo.",
    ),
    (
        "supernatural-gift-oracle",
        "Don sobrenatural: Oráculo (Oracle)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Hablás celestial y un dios puede hablar por tu boca. Una vez por descanso corto o "
        "largo sumás 1d10 a una prueba de característica. Con piedad 3: augurio como ritual; "
        "10: adivinación; 25: comunión y no te sorprenden; 50: +2 a INT o SAB (máximo 22).",
    ),
    (
        "supernatural-gift-pious",
        "Don sobrenatural: Piadoso (Pious)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Si fallás una salvación, la repetís (1/desc. largo). Ventaja en Religión sobre tu "
        "dios. Empezás con piedad 3 con tu dios.",
    ),
    (
        "supernatural-gift-unscarred",
        "Don sobrenatural: Sin cicatrices (Unscarred)",
        MOOT,
        "Don sobrenatural (1 por héroe)",
        "Reacción al recibir daño: lo reducís en 1d12 + CON. 1/desc. corto o largo.",
    ),
]

# ── Trasfondo ───────────────────────────────────────────────────────────────
TRASFONDOS = [
    Trasfondo(
        "athlete-moot",
        "Atleta (Athlete)",
        MOOT,
        ["acr", "ath"],
        "Ecos de victoria: en un pueblo a 100 millas de donde creciste hay un 50 % de "
        "encontrar un admirador que te da información o refugio.",
        tools=["vehicle:land"],
        idiomas_a_eleccion=1,
    ),
]

# ── Objetos mágicos ─────────────────────────────────────────────────────────
_PIEDAD = (
    " Con piedad suficiente hacia su dios gana propiedades de artefacto; si no lo adorás, "
    "tiene propiedades perjudiciales (las decide el DM)."
)

OBJETOS: list[Objeto] = [
    Objeto(
        "flying-chariot",
        "Carro volador (Flying Chariot)",
        MOOT,
        R,
        "+1 a la CA de quienes van en el carro y de quienes lo tiran. Si lo tiran criaturas "
        "voladoras, vuela. Montado: media cobertura; subir o bajar cuesta 5 pies.",
    ),
    Objeto(
        "helm-of-the-gods",
        "Yelmo de los dioses (Helm of the Gods)",
        MOOT,
        R,
        "Sabés si hay celestiales o infernales a 30 pies y dónde. Al terminar un descanso "
        "largo guardás el conjuro de un dios (CD 13). 3 cargas (1d3 al amanecer), 1 por "
        "lanzamiento. Athreos: protección contra el bien y el mal; Ephara: santuario; Erebos: "
        "infligir heridas; Heliod: saeta guiada; Iroas: heroísmo; Karametra: bayas "
        "nutritivas; Keranos: castigo atronador; Klothys: enmarañar; Kruphix: susurros "
        "disonantes; Mogis: reprensión infernal; Nylea: fuego feérico; Pharika: "
        "restablecimiento menor; Phenax: hechizar persona; Purphoros: castigo abrasador; "
        "Thassa: identificar.",
        sintonia=True,
    ),
    *variantes(
        "molten-bronze-skin",
        "Piel de bronce fundido (Molten Bronze Skin)",
        ("breastplate", "half-plate-armor", "plate-armor"),
        libro=MOOT,
        rareza=R,
        sintonia=True,
        sin_desventaja_sigilo=True,
        efectos=[{"key": "system.traits.dr.value", "mode": 2, "priority": None, "value": "fire"}],
        descripcion=(
            "Se adhiere a tu piel y se lleva bajo la ropa. Resistencia al fuego y sin "
            "desventaja en Sigilo."
        ),
    ),
    Objeto(
        "potion-of-aqueous-form",
        "Poción de forma acuosa (Potion of Aqueous Form)",
        MOOT,
        R,
        "10 minutos como charco de agua: nado 30, atravesás huecos y criaturas, resistencia "
        "al daño no mágico y ventaja en salvaciones de FUE, DES y CON. No hablás, atacás, "
        "lanzás conjuros ni activás objetos.",
    ),
    Objeto(
        "pyxis-of-pandemonium",
        "Píxide del pandemonio (Pyxis of Pandemonium)",
        MOOT,
        L,
        "Tocarla 1 minuto da un descanso corto y bendecir hasta el próximo descanso (1/desc. "
        "largo), pero SAB CD 17 o quedás hechizado queriendo abrirla. Abierta desata una "
        "calamidad al azar (CD 17): furia, dañar, tsunami, de carne a piedra, laberinto, "
        "demonios de sombra, plaga de insectos o danza irresistible.",
    ),
    Objeto(
        "siren-song-lyre",
        "Lira del canto de sirena (Siren Song Lyre)",
        MOOT,
        R,
        "Acción: lanzás amistad con los animales, hechizar persona, cautivar o sugestión "
        "(CD 13), cada uno 1/día.",
        sintonia=True,
    ),
    Objeto(
        "sling-bullets-of-althemone",
        "Balas de honda de Althemone (Sling Bullets of Althemone)",
        MOOT,
        MR,
        "Bolsa con 1d4 + 4 balas +2 que vuelven si fallan y pierden la magia al impactar. "
        "Cada una tiene un poder: destierro (CAR CD 15), fulgor (+2d8 relámpago y 1d8 de "
        "trueno a 10 pies, CON CD 15), aturdidora (+1d10 fuerza y aturdido) o rastreo.",
    ),
    *variantes(
        "two-birds-sling",
        "Honda de dos pájaros (Two-Birds Sling)",
        ("sling",),
        libro=MOOT,
        rareza=R,
        bonus=1,
        descripcion=(
            "Honda +1. Al acertar, podés hacer que la munición rebote hacia otra "
            "criatura a 10 pies y la "
            "atacás también."
        ),
    ),
    # Artefactos: las armas de los dioses.
    *variantes(
        "akmon-hammer-of-purphoros",
        "Akmon, martillo de Purphoros (Akmon, Hammer of Purphoros)",
        ("warhammer",),
        libro=MOOT,
        rareza=A,
        sintonia=True,
        bonus=3,
        efectos=[{"key": "system.traits.dr.value", "mode": 2, "priority": None, "value": "fire"}],
        descripcion=(
            "Martillo de guerra +3, +3d10 de fuego al impactar. Resistencia al fuego, inmune "
            "al agotamiento, competencia y ventaja con herramientas de herrero. Acción (cada "
            "uno 1/anochecer, CD 18): animar objetos, calentar metal, fabricar, arma mágica, "
            "reparar, romper." + _PIEDAD
        ),
    ),
    *variantes(
        "dekella-bident-of-thassa",
        "Dekella, bidente de Thassa (Dekella, Bident of Thassa)",
        ("trident",),
        libro=MOOT,
        rareza=A,
        sintonia=True,
        bonus=3,
        descripcion=(
            "Tridente +3, +2d10 de frío al impactar. Acción (1/anochecer): calmás o "
            "desatás una tormenta en el mar a 1 milla. Dominar monstruo sobre bestias y "
            "monstruosidades nadadoras y polimorfar verdadero en criaturas nadadoras (cada uno "
            "1/anochecer, CD 18). Piedad 10: respirás bajo el agua y nadás 60." + _PIEDAD
        ),
    ),
    *variantes(
        "ephixis-bow-of-nylea",
        "Ephixis, arco de Nylea (Ephixis, Bow of Nylea)",
        ("shortbow",),
        libro=MOOT,
        rareza=A,
        sintonia=True,
        bonus=3,
        descripcion=(
            "Arco corto +3, sin desventaja a larga distancia y crítico con 19-20. Cuatro "
            "flechas de las estaciones (vuelven al anochecer, CD 18): primavera (despertar a "
            "una bestia o planta 8 horas), verano (invoca un lince de Nyx, tigre, 1 hora), "
            "otoño (muro de espinas) e invierno (tormenta de hielo)." + _PIEDAD
        ),
    ),
    *variantes(
        "khrusor-spear-of-heliod",
        "Khrusor, lanza de Heliod (Khrusor, Spear of Heliod)",
        ("spear",),
        libro=MOOT,
        rareza=A,
        sintonia=True,
        bonus=3,
        descripcion=(
            "Lanza +3, +2d8 radiante al impactar; da luz solar de 30 pies. Reacción al recibir "
            "daño a 5 pies: atacás y si acertás lo cegás (1/día). 10 cargas (1d6 + 4 al "
            "amanecer, CD 18): saeta guiada (1), luz del día (3), rayo de sol (6). Piedad 3: 15 "
            "PG temporales cada amanecer." + _PIEDAD
        ),
    ),
    *variantes(
        "mastix-whip-of-erebos",
        "Mastix, látigo de Erebos (Mastix, Whip of Erebos)",
        ("whip",),
        libro=MOOT,
        rareza=A,
        sintonia=True,
        bonus=3,
        descripcion=(
            "Látigo +3, +2d8 necrótico al impactar y te curás la mitad. Una vez por anochecer "
            "un ataque llega a 300 pies. Acción (1/anochecer cada uno, CD 18): círculo de "
            "muerte o dominar monstruo (solo muertos vivientes)." + _PIEDAD
        ),
    ),
]


def main() -> None:
    print(f"[theros] {len(escribir_razas(RAZAS))} archivos de raza")
    print(f"[theros] {len(escribir_dotes(DONES, categoria='epic_boon'))} dones")
    print(f"[theros] {len(escribir_trasfondos(TRASFONDOS))} trasfondos")
    print(f"[theros] {len(escribir_objetos(OBJETOS))} objetos")


if __name__ == "__main__":
    main()
