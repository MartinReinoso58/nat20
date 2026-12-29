"""El tesoro de los dragones de Fizban (2021), para el modo 2014.

Capítulo 1: los dracónidos cromático, gema y metálico (una variante de raza
por linaje, como las marcas de dragón), el Dracoguardián (explorador), el
Camino del Dragón Ascendente (monje) y las tres dotes de don del dragón.
Capítulo 2: los siete conjuros (Invocar espíritu dracónico sienta su espíritu
en ``espiritus.py``), los objetos mágicos, los objetos del tesoro (un objeto
por estado: durmiente, turbado, despierto, ascendente) y los dones dracónicos
(dotes de categoría ``epic_boon``).

El aliento de los dracónidos se resuelve solo: salvación de DES contra
8 + CON + BC, 1d10 que sube a 2d10 (nivel 5), 3d10 (11) y 4d10 (17), usos
igual al BC por descanso largo.

Nombres como en la edición española del libro. Resúmenes propios.

Ejecutar desde ``packages/dnd5e-srd-data`` (después de ``espiritus``):
``python -m tools.contenido_2014.fizban``.
"""

from __future__ import annotations

import copy
import json
from typing import Any

from tools.contenido_2014.base import (
    CANONICAL_2014,
    Rasgo,
    Raza,
    escribir,
    escribir_razas,
    sc,
    uses,
)
from tools.contenido_2014.conjuros import C, S, escribir_conjuros
from tools.contenido_2014.dotes import escribir_dotes
from tools.contenido_2014.objetos import (
    ESPADAS,
    MR,
    L,
    Objeto,
    R,
    U,
    _bases,
    ca,
    escribir_objetos,
    resistencia,
    variantes,
)

FTD = "El tesoro de los dragones de Fizban"
LR1 = uses("1")
PB = uses("@prof")
ASI_LIBRE = " Características: +2 a una y +1 a otra, o +1 a tres distintas, a elección."

# ── Dracónidos ──────────────────────────────────────────────────────────────
_ALIENTO = json.loads(
    (CANONICAL_2014 / "features" / "breath-weapon-red.json").read_text(encoding="utf-8")
)["activities"][0]
_ESCALA = {
    "class_restriction": "",
    "configuration": {
        "distance": {"units": ""},
        "identifier": "breath",
        "scale": {
            "1": {"faces": 10, "modifiers": [], "number": 1},
            "5": {"faces": 10, "modifiers": [], "number": 2},
            "11": {"faces": 10, "modifiers": [], "number": 3},
            "17": {"faces": 10, "modifiers": [], "number": 4},
        },
        "type": "dice",
    },
    "hint": "",
    "id": "",
    "level": 0,
    "title": "Ataque de aliento",
    "type": "ScaleValue",
    "value": {},
}

# familia → (nombre, forma, [(color slug, nombre, tipo de daño)])
_FAMILIAS: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
    "chromatic": (
        "cromático",
        "line",
        [
            ("black", "negro", "acid"),
            ("blue", "azul", "lightning"),
            ("green", "verde", "poison"),
            ("red", "rojo", "fire"),
            ("white", "blanco", "cold"),
        ],
    ),
    "gem": (
        "gema",
        "cone",
        [
            ("amethyst", "amatista", "force"),
            ("crystal", "cristal", "radiant"),
            ("emerald", "esmeralda", "psychic"),
            ("sapphire", "zafiro", "thunder"),
            ("topaz", "topacio", "necrotic"),
        ],
    ),
    "metallic": (
        "metálico",
        "cone",
        [
            ("brass", "oropel", "fire"),
            ("bronze", "bronce", "lightning"),
            ("copper", "cobre", "acid"),
            ("gold", "oro", "fire"),
            ("silver", "plata", "cold"),
        ],
    ),
}
_DANO = {
    "acid": "ácido",
    "cold": "frío",
    "fire": "fuego",
    "force": "fuerza",
    "lightning": "relámpago",
    "necrotic": "necrótico",
    "poison": "veneno",
    "psychic": "psíquico",
    "radiant": "radiante",
    "thunder": "trueno",
}


def _aliento(slug: str, forma: str, dano: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    act = copy.deepcopy(_ALIENTO)
    act["id"] = ("ftd" + slug.replace("-", ""))[:16].ljust(16, "0")
    parte = act["damage"]["parts"][0]
    parte["custom"]["formula"] = f"@scale.{slug}.breath"
    parte["types"] = [dano]
    plantilla = act["target"]["template"]
    if forma == "line":
        plantilla.update({"type": "line", "size": "30", "width": "5"})
    else:
        plantilla.update({"type": "cone", "size": "15", "width": ""})
    escala = copy.deepcopy(_ESCALA)
    escala["id"] = ("esc" + slug.replace("-", ""))[:16].ljust(16, "0")
    return [act], [escala]


def _draconido(familia: str, color: str, nombre_color: str, dano: str) -> Raza:
    nombre_familia, forma, _ = _FAMILIAS[familia]
    slug = f"dragonborn-{familia}-{color}-ftd"
    dano_es = _DANO[dano]
    figura = "línea de 30 × 5 pies" if forma == "line" else "cono de 15 pies"
    actividades, escala = _aliento(f"{slug}-breath", forma, dano)
    rasgos = [
        Rasgo(
            f"{slug}-breath",
            "Ataque de aliento",
            0,
            f"Al usar la acción de Atacar, cambiás un ataque por un aliento de {dano_es} en "
            f"{figura}: DES contra 8 + CON + BC, 1d10 (2d10 al nivel 5, 3d10 al 11, 4d10 al "
            "17), mitad si salva. Usos: tu BC por descanso largo.",
            uses=PB,
            activities=actividades,
            advancement=escala,
        ),
        Rasgo(
            f"{slug}-resilience",
            "Resiliencia dracónica",
            0,
            f"Resistencia al daño de {dano_es}.",
        ),
    ]
    if familia == "chromatic":
        rasgos.append(
            Rasgo(
                f"{slug}-warding",
                "Protección cromática",
                5,
                f"Desde nivel 5, acción: 1 minuto de inmunidad al {dano_es}. 1/desc. largo.",
                uses=LR1,
            )
        )
    elif familia == "gem":
        rasgos += [
            Rasgo(
                f"{slug}-psionic-mind",
                "Mente psiónica",
                0,
                "Telepatía con una criatura que veas a 30 pies (debe entender algún idioma).",
            ),
            Rasgo(
                f"{slug}-gem-flight",
                "Vuelo de gema",
                5,
                "Desde nivel 5, acción adicional: alas espectrales 1 minuto con vuelo igual a "
                "tu velocidad caminando, y podés levitar. 1/desc. largo.",
                uses=LR1,
            ),
        ]
    else:
        rasgos.append(
            Rasgo(
                f"{slug}-metallic-breath",
                "Ataque de aliento metálico",
                5,
                "Desde nivel 5, un segundo aliento en cono de 15 pies (CD 8 + CON + BC): "
                "enervador (CON o incapacitado hasta el inicio de tu turno) o repulsor (FUE o "
                "empujado 20 pies y derribado). 1/desc. largo.",
                uses=LR1,
            )
        )
    return Raza(
        slug,
        f"Dracónido {nombre_familia} ({nombre_color})",
        FTD,
        f"Dracónido de linaje {nombre_familia}: ancestro dragón {nombre_color} ({dano_es})."
        " Idiomas: común y otro a acordar con el DM (se deja dracónico)." + ASI_LIBRE,
        asi_puntos=3,
        asi_tope=2,
        languages=["common", "draconic"],
        trait_grants=[f"dr:{dano}"],
        creature_subtype="dragonborn",
        rasgos=rasgos,
    )


RAZAS: list[Raza] = [
    _draconido(familia, color, nombre, dano)
    for familia, (_, _, colores) in _FAMILIAS.items()
    for color, nombre, dano in colores
]

# ── Subclases ───────────────────────────────────────────────────────────────
SUBCLASES = [
    sc(
        "drakewarden",
        "Dracoguardián (Drakewarden)",
        "ranger",
        FTD,
        "Explorador unido a un espíritu dracónico que se manifiesta como un draco.",
        [
            (
                3,
                "draconic-gift",
                "Don dracónico",
                "Hablás dracónico (u otro idioma) y conocés el truco taumaturgia como conjuro "
                "de explorador.",
            ),
            (
                3,
                "drake-companion",
                "Compañero draco",
                "Acción: invocás tu draco (Pequeño, CA 14 + BC, PG 5 + 5 × nivel de explorador, "
                "mordisco +3 + BC por 1d6 + BC perforante; reacción Golpes imbuidos: +1d6 de su "
                "Esencia a un aliado a 30 pies que acierte). Elegís su Esencia: ácido, frío, "
                "fuego, relámpago o veneno (inmunidad). Actúa tras vos; solo Esquiva salvo que "
                "le ordenes con acción adicional. 1/desc. largo, o gastando un espacio.",
            ),
            (
                7,
                "bond-of-fang-and-scale",
                "Vínculo de colmillo y escama",
                "Tu draco tiene alas (vuelo igual a su velocidad), su mordisco hace +1d6 de su "
                "Esencia, pasa a Mediano y te sirve de montura (sin volar montado). Vos tenés "
                "resistencia al tipo de su Esencia.",
            ),
            (
                11,
                "drakes-breath",
                "Aliento del draco",
                "Acción: vos o tu draco exhalan un cono de 30 pies de ácido, frío, fuego, "
                "relámpago o veneno; DES contra tu CD de conjuros, 8d6 (10d6 al nivel 15), mitad "
                "si salvan. 1/desc. largo, o gastando un espacio de nivel 3+.",
            ),
            (
                15,
                "perfected-bond",
                "Vínculo perfeccionado",
                "El draco es Grande y puede volar con vos montado; su mordisco hace +2d6 de su "
                "Esencia en total. Reacción cuando vos o él reciben daño estando a 30 pies: "
                "resistencia a ese daño. Usos: tu BC por descanso largo.",
            ),
        ],
        usos={"drake-companion": LR1, "drakes-breath": LR1, "perfected-bond": PB},
    ),
    sc(
        "way-of-the-ascendant-dragon",
        "Camino del Dragón Ascendente (Way of the Ascendant Dragon)",
        "monk",
        FTD,
        "Monje que emula a los dragones para canalizar su poder.",
        [
            (
                3,
                "draconic-disciple",
                "Discípulo dracónico",
                "Tus golpes sin armas pueden hacer daño de ácido, frío, fuego, relámpago o "
                "veneno. Hablás dracónico (u otro idioma). Reacción al fallar Intimidación o "
                "Persuasión: repetís la prueba; si pasa a éxito, 1/desc. largo.",
            ),
            (
                3,
                "breath-of-the-dragon",
                "Aliento del dragón",
                "Cambiás un ataque de la acción de Atacar por un cono de 20 pies o línea de 30 × "
                "5 pies de ácido, frío, fuego, relámpago o veneno: DES contra tu CD de ki, dos "
                "dados de Artes marciales (tres desde el nivel 11), mitad si salvan. Usos: tu "
                "BC por descanso largo; sin usos, 2 ki.",
            ),
            (
                6,
                "wings-unfurled",
                "Alas desplegadas",
                "Al usar Paso del viento, alas espectrales hasta el final del turno con vuelo "
                "igual a tu velocidad caminando. Usos: tu BC por descanso largo.",
            ),
            (
                11,
                "aspect-of-the-wyrm",
                "Aspecto de la sierpe",
                "Acción adicional: aura de 10 pies durante 1 minuto con Presencia aterradora "
                "(acción adicional: una criatura del aura hace SAB contra tu CD de ki o queda "
                "asustada 1 minuto, repite al final de sus turnos) o resistencia a ácido, frío, "
                "fuego, relámpago o veneno para vos y tus aliados del aura. 1/desc. largo, o 3 ki.",
            ),
            (
                17,
                "ascendant-aspect",
                "Aspecto ascendente",
                "Por 1 ki el Aliento del dragón crece a cono de 60 pies o línea de 90 pies y "
                "hace cuatro dados de Artes marciales. Al activar el Aspecto de la sierpe, las "
                "criaturas que elijas en el aura hacen DES o reciben 3d10 de ácido, frío, fuego, "
                "relámpago o veneno. Visión ciega 10 pies.",
            ),
        ],
        usos={
            "draconic-disciple": LR1,
            "breath-of-the-dragon": PB,
            "wings-unfurled": PB,
            "aspect-of-the-wyrm": LR1,
        },
    ),
]

# ── Dotes y dones dracónicos ────────────────────────────────────────────────
DOTES: list[tuple[str, str, str, str, str]] = [
    (
        "gift-of-the-chromatic-dragon",
        "Don del dragón cromático (Gift of the Chromatic Dragon)",
        FTD,
        "",
        "Impregnación cromática (acción adicional, 1/desc. largo): un arma sencilla o marcial "
        "hace +1d4 de ácido, frío, fuego, relámpago o veneno durante 1 minuto. Resistencia "
        "reactiva (reacción al recibir uno de esos daños): resistencia a ese daño; usos: tu "
        "BC por descanso largo.",
    ),
    (
        "gift-of-the-gem-dragon",
        "Don del dragón gema (Gift of the Gem Dragon)",
        FTD,
        "",
        "+1 INT, SAB o CAR. Represalia telequinética (reacción cuando te daña una criatura a "
        "10 pies): FUE contra 8 + BC + la característica subida, 2d8 de fuerza y empujada 10 "
        "pies (mitad y sin empuje si salva). Usos: tu BC por descanso largo.",
    ),
    (
        "gift-of-the-metallic-dragon",
        "Don del dragón metálico (Gift of the Metallic Dragon)",
        FTD,
        "",
        "Sanación dracónica: conocés curar heridas y lo lanzás una vez sin espacio (recarga en "
        "descanso largo), con INT, SAB o CAR. Alas protectoras (reacción cuando atacan a vos o "
        "a una criatura a 5 pies): sumás tu BC a su CA contra ese ataque; usos: tu BC por "
        "descanso largo.",
    ),
]

DONES: list[tuple[str, str, str, str, str]] = [
    (
        "draconic-gift-psionic-reach",
        "Don dracónico: Alcance psiónico (muy raro)",
        FTD,
        "Don del DM",
        "Resistencia a psíquico. Conocés telequinesis y la lanzás una vez sin espacio por "
        "descanso largo (o con espacios), con INT, SAB o CAR.",
    ),
    (
        "draconic-gift-scaled-toughness",
        "Don dracónico: Dureza escamosa (legendario)",
        FTD,
        "Don del DM",
        "Resistencia al daño cortante y perforante.",
    ),
    (
        "draconic-gift-echo-of-dragon-sight",
        "Don dracónico: Eco de la visión dracónica (muy raro)",
        FTD,
        "Don del DM",
        "Lanzás contactar con otro plano como ritual; contactás a un dragón de otro mundo.",
    ),
    (
        "draconic-gift-draconic-familiar",
        "Don dracónico: Familiar dracónico (infrecuente)",
        FTD,
        "Don del DM",
        "Encontrar familiar como ritual sin componentes materiales; el familiar es un "
        "pseudodragón. Podés cambiar uno de tus ataques para que ataque con su reacción.",
    ),
    (
        "draconic-gift-tongue-of-the-dragon",
        "Don dracónico: Lengua del dragón (infrecuente)",
        FTD,
        "Don del DM",
        "Ventaja en Persuasión, hablás dracónico y, como acción adicional, tu voz se oye a "
        "300 pies durante 1 minuto.",
    ),
    (
        "draconic-gift-frightful-presence",
        "Don dracónico: Presencia aterradora (muy raro)",
        FTD,
        "Don del DM",
        "Acción adicional: las criaturas que elijas a 120 pies hacen SAB contra 8 + BC + CAR o "
        "quedan asustadas 1 minuto (repiten al final de sus turnos). Usos: tu BC por descanso "
        "largo.",
    ),
    (
        "draconic-gift-draconic-rebirth",
        "Don dracónico: Renacer dracónico (infrecuente)",
        FTD,
        "Don del DM",
        "Te convertís en dracónido cromático, gema o metálico (según el dragón). Conservás "
        "las habilidades de tu raza anterior o elegís dos nuevas.",
    ),
    (
        "draconic-gift-draconic-senses",
        "Don dracónico: Sentidos dracónicos (raro)",
        FTD,
        "Don del DM",
        "Ventaja en Percepción y visión ciega 10 pies.",
    ),
]

# ── Conjuros ────────────────────────────────────────────────────────────────
CONJUROS = [
    C(
        "rimes-binding-ice",
        "Hielo inmovilizador de Escarcha (Rime's Binding Ice)",
        FTD,
        2,
        "evo",
        "a",
        "self",
        "SM",
        "i",
        "Cono de 30 pies: CON, 3d8 de frío y velocidad 0 durante 1 minuto (o hasta que alguien "
        "rompa el hielo con una acción); mitad y sin hielo si salva. +1d8 por nivel sobre 2. "
        "Hechicero, mago.",
        S("con", "3d8", "cold", "half", ("cone", 30), 1),
    ),
    C(
        "nathairs-mischief",
        "Travesura de Nathair (Nathair's Mischief)",
        FTD,
        2,
        "ill",
        "a",
        60,
        "SM",
        "1m",
        "Cubo de 20 pies que podés mover 10 pies por turno; cada turno tirás 1d4: hechizados "
        "(SAB), cegados (DES), risa incapacitante (SAB) o terreno difícil, hasta el inicio de "
        "tu siguiente turno. Bardo, hechicero, mago.",
        conc=True,
    ),
    C(
        "ashardalons-stride",
        "Zancada de Ashardalon (Ashardalon's Stride)",
        FTD,
        3,
        "trans",
        "b",
        "self",
        "VS",
        "1m",
        "+20 pies de velocidad y moverte no provoca ataques de oportunidad. Cada criatura u "
        "objeto suelto al que pases a 5 pies recibe 1d6 de fuego (una vez por turno). +5 pies y "
        "+1d6 por nivel sobre 3. Artífice, explorador, hechicero, mago.",
        conc=True,
    ),
    C(
        "raulothims-psychic-lance",
        "Lanza psíquica de Raulothim (Raulothim's Psychic Lance)",
        FTD,
        4,
        "ench",
        "a",
        120,
        "V",
        "i",
        "Una criatura que veas (o que nombres, si está en alcance) hace INT: 7d6 psíquico e "
        "incapacitada hasta el inicio de tu siguiente turno; mitad y sin incapacitar si salva. "
        "+1d6 por nivel sobre 4. Bardo, brujo, hechicero, mago.",
        S("int", "7d6", "psychic", "half", None, 1, estado="incapacitated"),
    ),
    C(
        "summon-draconic-spirit",
        "Invocar espíritu dracónico (Summon Draconic Spirit)",
        FTD,
        5,
        "conj",
        "a",
        60,
        "VSM",
        "1h",
        "Invocás un espíritu dracónico Grande (cromático, gema o metálico): CA 14 + nivel, "
        "50 PG + 10 por nivel sobre 5, desgarros iguales a la mitad del nivel y aliento de "
        "2d6. Compartís una de sus resistencias. Druida, hechicero, mago.",
        conc=True,
    ),
    C(
        "fizbans-platinum-shield",
        "Escudo de platino de Fizban (Fizban's Platinum Shield)",
        FTD,
        6,
        "abj",
        "b",
        60,
        "VSM",
        "1m",
        "Una criatura obtiene media cobertura, Evasión y resistencia a ácido, frío, fuego, "
        "relámpago y veneno. Acción adicional: pasás el campo a otra criatura a 60 pies. "
        "Hechicero, mago.",
        conc=True,
    ),
    C(
        "draconic-transformation",
        "Transformación dracónica (Draconic Transformation)",
        FTD,
        7,
        "trans",
        "b",
        "self",
        "VSM",
        "1m",
        "Alas (vuelo 60 pies), visión ciega 30 pies y, al lanzarlo y como acción adicional en "
        "turnos siguientes, un aliento en cono de 60 pies: DES, 6d8 de fuerza, mitad si salva. "
        "Druida, hechicero, mago.",
        S("dex", "6d8", "force", "half", ("cone", 60)),
        conc=True,
    ),
]

# ── Objetos mágicos ─────────────────────────────────────────────────────────
_ARCOS = ("longbow", "shortbow")
_ARMAS = tuple(s for s in _bases("weapon") if s not in ("net", "staff", "wooden-staff"))
_ALIENTOS = "ácido, frío, fuego, fuerza, necrótico, psíquico, radiante, relámpago, trueno o veneno"

OBJETOS: list[Objeto] = [
    Objeto(
        "topaz-annihilator",
        "Aniquilador de topacio (Topaz Annihilator)",
        FTD,
        L,
        "Mosquete mágico a dos manos sin munición (alcance 100/300): 2d6 necrótico; si reduce "
        "a 0 PG, el objetivo queda hecho polvo. Acción: desintegrar (CD 18), 1/día.",
        sintonia=True,
    ),
    *variantes(
        "dragon-wing-bow",
        "Arco de ala de dragón (Dragon Wing Bow)",
        _ARCOS,
        libro=FTD,
        rareza=R,
        sintonia=True,
        descripcion=(
            f"+1d6 de daño del aliento que lo imbuye ({_ALIENTOS}) al acertar. Sin munición, "
            "crea la suya, que desaparece al impactar o fallar."
        ),
    ),
    Objeto(
        "sapphire-buckler",
        "Broquel de zafiro (Sapphire Buckler)",
        FTD,
        MR,
        "Escudo. Resistencia a psíquico y trueno. Reacción cuando te daña una criatura a 5 "
        "pies: 2d6 de trueno. Acción: sentís la dirección de las aberraciones a 1 milla (1/día).",
        sintonia=True,
        base="shield",
        efectos=resistencia("psychic", "thunder"),
    ),
    Objeto(
        "platinum-scarf",
        "Bufanda de platino (Platinum Scarf)",
        FTD,
        L,
        "Acción: arrancás una escama (hasta 3 por día): curás 10d4 PG a vos o a "
        "quien toques; se vuelve un escudo +1 "
        "con inmunidad radiante 1 hora; o un martillo ligero de 2d4 radiante (+2d4 a dragones "
        "cromáticos) 1 hora.",
        sintonia=True,
    ),
    *(
        Objeto(
            f"dragonhide-belt-{n}",
            f"Cinturón de cuero de dragón +{n} (Dragonhide Belt)",
            FTD,
            rareza,
            f"+{n} a la CD de salvación de tus rasgos de ki. Acción: recuperás ki igual a una "
            "tirada de tu dado de Artes marciales (1/día).",
            sintonia=True,
            sintonia_con="by a monk",
        )
        for n, rareza in ((1, U), (2, R), (3, MR))
    ),
    *variantes(
        "crystal-blade",
        "Espada de cristal (Crystal Blade)",
        ESPADAS,
        libro=FTD,
        rareza=R,
        sintonia=True,
        descripcion=(
            "+1d8 radiante al acertar. 3 cargas (1d3 al amanecer): al impactar, gastás 1 para "
            "curarte ese daño radiante. Acción adicional: luz de 30 pies, 10 pies o apagada."
        ),
    ),
    Objeto(
        "gold-canary-figurine-of-wondrous-power",
        "Estatuilla de poder maravilloso: canario de oro (Gold Canary Figurine)",
        FTD,
        L,
        "Acción: se vuelve un canario gigante montable 8 horas (1/día) o, si tenés la mitad "
        "de PG o menos, un dragón de oro adulto amistoso 1 hora (1/año, sin acciones "
        "legendarias).",
    ),
    Objeto(
        "ruby-weave-gem",
        "Gema de urdimbre de rubí (Ruby Weave Gem)",
        FTD,
        L,
        "Foco. 3 cargas (al amanecer): cada una ignora hasta 500 po de componentes "
        "materiales con precio. "
        "Al terminar un descanso largo aprendés un conjuro de cualquier lista que puedas "
        "lanzar hasta el próximo descanso largo.",
        sintonia=True,
        sintonia_con="by a spellcaster",
    ),
    Objeto(
        "amethyst-lodestone",
        "Imán de amatista (Amethyst Lodestone)",
        FTD,
        MR,
        "Ventaja en salvaciones de FUE. 6 cargas (1d6 al amanecer): empujar 20 pies a una "
        "criatura a 60 (FUE CD 18, 1 carga), invertir la gravedad (3 cargas) o volar 10 minutos "
        "(acción adicional, 1 carga).",
        sintonia=True,
    ),
    *variantes(
        "dragonlance",
        "Lanza de dragón (Dragonlance)",
        ("lance", "pike"),
        libro=FTD,
        rareza=L,
        sintonia=True,
        bonus=3,
        descripcion=(
            "Arma +3. Contra dragones, +3d6 de fuerza al impactar, y un dragón aliado a 30 pies "
            "puede atacar con su reacción."
        ),
    ),
    *variantes(
        "flail-of-tiamat",
        "Mangual de Tiamat (Flail of Tiamat)",
        ("flail",),
        libro=FTD,
        rareza=L,
        sintonia=True,
        bonus=3,
        descripcion=(
            "Mangual +3: +5d4 de ácido, frío, fuego, relámpago o veneno al impactar. Acción "
            "(1/día): cono de 90 pies, DES CD 18, 14d6 de uno de esos tipos, mitad si salva."
        ),
    ),
    Objeto(
        "emerald-pen",
        "Pluma de esmeralda (Emerald Pen)",
        FTD,
        U,
        "Escribe sin tinta. Lanzás texto ilusorio a voluntad sin componentes materiales.",
    ),
    Objeto(
        "potion-of-dragons-majesty",
        "Poción de majestad del dragón (Potion of Dragon's Majesty)",
        FTD,
        L,
        "Te convertís 1 hora en un dragón adulto del tipo de la escama (sin cambiar de forma "
        "ni acciones legendarias ni de guarida).",
    ),
]

# Objetos del tesoro: uno por estado.
_ESTADOS = (
    ("slumbering", "durmiente", U),
    ("stirring", "turbado", R),
    ("wakened", "despierto", MR),
    ("ascendant", "ascendente", L),
)
_IRA = {
    "slumbering": "Con un 20 natural, las criaturas que elijas a 5 pies del objetivo reciben 5 "
    "de daño del aliento del dragón.",
    "stirring": "Lo de durmiente, +1 al ataque y daño y +1d6 del daño del aliento.",
    "wakened": "Lo de antes con +2 y +2d6. Acción (1/día): cono de 30 pies, DES CD 16, 8d6 del "
    "aliento.",
    "ascendant": "Lo de antes con +3 y +3d6; el cono crece a 60 pies, CD 18 y 12d6.",
}
_ADORNO = {
    "slumbering": "Ventaja en salvaciones contra asustado y hechizado.",
    "stirring": "+1 a la CA, inmune a asustado y hechizado, y las criaturas que elijas a 30 pies "
    "tienen ventaja contra esos estados.",
    "wakened": "Lo de turbado y, como reacción (1/día), anulás un daño del tipo del aliento del "
    "dragón y te curás esa cantidad.",
    "ascendant": "Lo de antes y vuelo igual a tu velocidad caminando (podés levitar).",
}
_CANALIZADOR = {
    "slumbering": "Foco. Ventaja en iniciativa.",
    "stirring": "Lo de durmiente y según la familia del dragón: cromático, +1d6 a un daño de "
    "conjuro de ácido, frío, fuego, relámpago o veneno; gema, teletransporte de 15 pies al "
    "gastar un espacio; metálico, reacción para dar ventaja en una salvación a 30 pies.",
    "wakened": "Lo de antes y 1/día cada conjuro de la familia: cromático, hielo inmovilizador "
    "de Escarcha e inmovilizar monstruo; gema, vínculo telepático de Rary y lanza psíquica de "
    "Raulothim; metálico, conocer las leyendas y escudo de platino de Fizban.",
    "ascendant": "Lo de antes y 1/día lanzás un conjuro como si fuera con un espacio de nivel 9.",
}
_RECIPIENTE = {
    "slumbering": "Acción adicional (1/día): se llena de cerveza, aceite, poción de curación o "
    "de trepar (pierde la magia en 24 h).",
    "stirring": "También hidromiel, poción de aliento de fuego o de curación mayor.",
    "wakened": "También vino, curación superior o poción de vuelo.",
    "ascendant": "También whisky, curación suprema o poción de majestad del dragón.",
}

for estado, nombre_estado, rareza in _ESTADOS:
    n = {"slumbering": 0, "stirring": 1, "wakened": 2, "ascendant": 3}[estado]
    if n:
        OBJETOS += variantes(
            f"dragons-wrath-weapon-{estado}",
            f"Arma de la ira del dragón, {nombre_estado} (Dragon's Wrath Weapon)",
            _ARMAS,
            libro=FTD,
            rareza=rareza,
            sintonia=True,
            bonus=n,
            descripcion=_IRA[estado],
        )
    else:
        OBJETOS.append(
            Objeto(
                f"dragons-wrath-weapon-{estado}",
                f"Arma de la ira del dragón, {nombre_estado} (Dragon's Wrath Weapon)",
                FTD,
                rareza,
                _IRA[estado] + " Se aplica sobre cualquier arma.",
                sintonia=True,
            )
        )
    OBJETOS += [
        Objeto(
            f"scaled-ornament-{estado}",
            f"Adorno escamoso, {nombre_estado} (Scaled Ornament)",
            FTD,
            rareza,
            _ADORNO[estado],
            sintonia=True,
            efectos=ca(1) if n else [],
        ),
        Objeto(
            f"dragon-touched-focus-{estado}",
            f"Canalizador tocado por dragones, {nombre_estado} (Dragon-Touched Focus)",
            FTD,
            rareza,
            _CANALIZADOR[estado],
            sintonia=True,
            sintonia_con="by a spellcaster",
        ),
        Objeto(
            f"dragon-vessel-{estado}",
            f"Recipiente del dragón, {nombre_estado} (Dragon Vessel)",
            FTD,
            rareza,
            _RECIPIENTE[estado],
            sintonia=True,
        ),
    ]


def main() -> None:
    print(f"[fizban] {len(escribir_razas(RAZAS))} archivos de raza")
    print(f"[fizban] {len(escribir(SUBCLASES))} archivos de subclase")
    print(f"[fizban] {len(escribir_dotes(DOTES))} dotes")
    print(f"[fizban] {len(escribir_dotes(DONES, categoria='epic_boon'))} dones")
    print(f"[fizban] {len(escribir_conjuros(CONJUROS))} conjuros")
    print(f"[fizban] {len(escribir_objetos(OBJETOS))} objetos")


if __name__ == "__main__":
    main()
