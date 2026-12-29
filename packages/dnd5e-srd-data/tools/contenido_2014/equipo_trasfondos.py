"""Equipo y monedas con que empieza cada trasfondo 2014.

``EQUIPO``: trasfondo -> (cosas, piezas de oro). Cada cosa es (frase, slug del
objeto en el corpus o "" si no hay uno, cantidad). Lista propia armada a partir
de los libros: solo qué objetos son.
"""

from __future__ import annotations

from typing import Any

_COMUN = ("una muda de ropa común", "common-clothes", 1)
_VIAJE = ("una muda de ropa de viaje", "travelers-clothes", 1)
_FINA = ("una muda de ropa de calidad", "fine-clothes", 1)
_ARTESANO = ("unas herramientas de artesano a tu elección", "", 1)
_TINTA = ("una botella de tinta negra", "ink-bottle", 1)
_PLUMA = ("una pluma", "ink-pen", 1)
_CUCHILLO = ("un cuchillo pequeño", "", 1)
_UNIFORME = ("un uniforme escolar", "", 1)

EQUIPO: dict[str, tuple[list[tuple[str, str, int]], int]] = {
    "acolyte": (
        [
            ("un símbolo sagrado que te dieron al ordenarte", "", 1),
            ("un devocionario o una rueda de oraciones", "", 1),
            ("5 varas de incienso", "stick-of-incense", 5),
            ("unas vestiduras", "vestments", 1),
            _COMUN,
        ],
        15,
    ),
    "charlatan": (
        [
            _FINA,
            ("unos útiles para disfrazarse", "disguise-kit", 1),
            ("lo necesario para tu estafa favorita", "", 1),
        ],
        15,
    ),
    "criminal": (
        [
            ("una palanqueta", "crowbar", 1),
            ("una muda de ropa común oscura con capucha", "common-clothes", 1),
        ],
        15,
    ),
    "entertainer": (
        [
            ("un instrumento musical a tu elección", "", 1),
            ("un recuerdo de alguien que te admira", "", 1),
            ("un disfraz", "costume-clothes", 1),
        ],
        15,
    ),
    "folk-hero": (
        [
            _ARTESANO,
            ("una pala", "shovel", 1),
            ("una olla de hierro", "iron-pot", 1),
            _COMUN,
        ],
        10,
    ),
    "guild-artisan": (
        [_ARTESANO, ("una carta de presentación de tu gremio", "", 1), _VIAJE],
        15,
    ),
    "hermit": (
        [
            ("un estuche para pergaminos con tus notas u oraciones", "map-or-scroll-case", 1),
            ("una manta de invierno", "blanket", 1),
            _COMUN,
            ("unos útiles de herborista", "herbalism-kit", 1),
        ],
        5,
    ),
    "noble": (
        [
            _FINA,
            ("un anillo de sellar", "signet-ring", 1),
            ("un documento que prueba tu linaje", "", 1),
        ],
        25,
    ),
    "outlander": (
        [
            ("un bastón", "quarterstaff", 1),
            ("una trampa para cazar", "hunting-trap", 1),
            ("un trofeo de un animal que mataste", "", 1),
            _VIAJE,
        ],
        10,
    ),
    "sage": (
        [
            _TINTA,
            _PLUMA,
            _CUCHILLO,
            ("la carta de un colega muerto con una pregunta que aún no sabes responder", "", 1),
            _COMUN,
        ],
        10,
    ),
    "sailor": (
        [
            ("una cabilla, que sirve de garrote", "club", 1),
            ("50 pies de cuerda de seda", "silk-rope-50-ft", 1),
            ("un amuleto de la suerte", "", 1),
            _COMUN,
        ],
        10,
    ),
    "soldier": (
        [
            ("una insignia de tu rango", "", 1),
            ("un trofeo de un enemigo caído", "", 1),
            ("un juego de dados o una baraja", "", 1),
            _COMUN,
        ],
        10,
    ),
    "urchin": (
        [
            _CUCHILLO,
            ("un mapa de la ciudad donde creciste", "", 1),
            ("un ratón de mascota", "", 1),
            ("un recuerdo de tus padres", "", 1),
            _COMUN,
        ],
        10,
    ),
    "city-watch": (
        [
            ("el uniforme de tu unidad con la marca de tu rango", "", 1),
            ("un cuerno para pedir ayuda", "horn", 1),
            ("unas esposas", "manacles", 1),
        ],
        10,
    ),
    "clan-crafter": (
        [
            ("las herramientas de artesano con las que eres competente", "", 1),
            ("un cincel con la marca de tu clan para firmar tus obras", "", 1),
            _VIAJE,
            ("una gema de 10 piezas de oro", "", 1),
        ],
        5,
    ),
    "cloistered-scholar": (
        [
            ("la túnica de erudito de tu claustro", "", 1),
            ("un juego de escritura con pluma, tinta, pergamino y cortaplumas", "", 1),
            ("un libro prestado sobre lo que estudias", "", 1),
        ],
        10,
    ),
    "courtier": ([_FINA], 5),
    "faction-agent": (
        [
            ("una insignia o emblema de tu facción", "", 1),
            ("una copia de un texto importante para ella o de su código", "", 1),
            _COMUN,
        ],
        15,
    ),
    "far-traveler": (
        [
            _VIAJE,
            ("un instrumento musical o un juego con el que seas competente", "", 1),
            ("unos mapas toscos de tu tierra", "", 1),
            ("una joya pequeña de tu país que vale 10 piezas de oro", "", 1),
        ],
        5,
    ),
    "inheritor": (
        [
            ("tu herencia", "", 1),
            _VIAJE,
            ("una herramienta, un juego o un instrumento con el que seas competente", "", 1),
        ],
        15,
    ),
    "knight-of-the-order": (
        [_VIAJE, ("un estandarte o sello de tu rango en la orden", "", 1)],
        10,
    ),
    "mercenary-veteran": (
        [
            ("el uniforme de tu compañía", "", 1),
            ("una insignia de tu rango", "", 1),
            ("un juego a tu elección", "", 1),
        ],
        10,
    ),
    "urban-bounty-hunter": ([("una muda de ropa adecuada para tu trabajo", "", 1)], 20),
    "uthgardt-tribe-member": (
        [
            ("una trampa para cazar", "hunting-trap", 1),
            ("un tótem o unos tatuajes que muestran tu lealtad a Uthgar y a tu tribu", "", 1),
            _VIAJE,
        ],
        10,
    ),
    "waterdhavian-noble": (
        [
            _FINA,
            ("un anillo de sellar o un broche", "signet-ring", 1),
            ("un pergamino con tu genealogía", "", 1),
            ("una bota de buen zzar o de vino", "", 1),
        ],
        20,
    ),
    "house-agent": (
        [
            _FINA,
            ("un anillo de sellar de tu casa", "signet-ring", 1),
            ("unos documentos de identidad", "", 1),
        ],
        20,
    ),
    "lorehold-student": (
        [
            _TINTA,
            _PLUMA,
            ("un martillo", "hammer", 1),
            ("una linterna con capucha", "hooded-lantern", 1),
            ("un yesquero", "tinderbox", 1),
            ("un libro de historia", "", 1),
            _UNIFORME,
        ],
        15,
    ),
    "prismari-student": (
        [
            _TINTA,
            _PLUMA,
            ("unas herramientas de artesano o un instrumento musical a tu elección", "", 1),
            _UNIFORME,
        ],
        10,
    ),
    "quandrix-student": (
        [
            _TINTA,
            _PLUMA,
            ("un ábaco", "abacus", 1),
            ("un libro de teoría arcana", "", 1),
            _UNIFORME,
        ],
        15,
    ),
    "silverquill-student": (
        [_TINTA, _PLUMA, ("un libro de poesía", "", 1), _UNIFORME],
        15,
    ),
    "witherbloom-student": (
        [
            _TINTA,
            _PLUMA,
            ("un libro para identificar plantas", "", 1),
            ("una olla de hierro", "iron-pot", 1),
            ("unos útiles de herborista", "herbalism-kit", 1),
            _UNIFORME,
        ],
        15,
    ),
    "athlete-moot": (
        [
            ("un disco de bronce o una pelota de cuero", "", 1),
            ("un amuleto de la suerte o un trofeo viejo", "", 1),
            _VIAJE,
        ],
        10,
    ),
}


def frase(slug: str) -> str:
    """«una pala, una muda de ropa común y una bolsa con 10 piezas de oro»."""
    cosas, oro = EQUIPO[slug]
    return ", ".join(c[0] for c in cosas) + f" y una bolsa con {oro} piezas de oro"


def entradas(slug: str) -> list[dict[str, Any]]:
    """Las cosas con la forma de ``Background.starting_equipment``."""
    return [
        {"type": "linked" if key else "text", "key": key, "count": n, "name": texto}
        for texto, key, n in EQUIPO[slug][0]
    ]


def oro(slug: str) -> str:
    return str(EQUIPO[slug][1])
