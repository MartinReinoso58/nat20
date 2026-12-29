# ruff: noqa: E501  (descripciones largas en datos)
"""Opciones de clase 2014 fuera del SRD, resumidas con palabras propias:

* invocaciones sobrenaturales de Xanathar y de Tasha, y el Pacto del Talismán;
* las dos metamagias de Tasha;
* las infusiones del artífice (las toma ``artifice.py`` para la lista de la clase);
* los rasgos de clase opcionales de Tasha, con ``optional`` en la clase: el motor
  no se los da a nadie por nivel, hay que elegirlos en ``selected_choices``.

Los requisitos de cada opción están en ``dnd5e_srd_data.requisitos`` y las
explicaciones largas en ``explicaciones_es.json``.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.opciones`` (después de ``artifice``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from tools.contenido_2014.base import CANONICAL_2014, _provenance, _review, uses

TCE = "Caldero de Tasha para todo"
XGE = "Guía de Xanathar para todo"
PB = uses("@prof")
LR1 = uses("1")
SR1 = uses("1", "sr")

_CAMINAR = "system.attributes.movement.walk"


@dataclass
class Opcion:
    slug: str
    name: str
    description: str
    clase: str = "warlock"
    libro: str = TCE
    nivel: int = 0
    uses: dict[str, Any] | None = None
    #: (clave, modo, valor) de un efecto siempre activo.
    cambios: list[tuple[str, int, str]] = field(default_factory=list)


def _movimiento_como_caminar(*modos: str) -> list[tuple[str, int, str]]:
    return [(f"system.attributes.movement.{m}", 4, "@attributes.movement.walk") for m in modos]


PACTO = Opcion(
    "pact-of-the-talisman",
    "Pacto del Talismán (Pact of the Talisman)",
    "Tu patrón te da un amuleto. Quien lo lleva suma 1d4 a una prueba de característica fallida; "
    "tantas veces como tu bonificador de competencia por descanso largo.",
    uses=PB,
)

INVOCACIONES = [
    Opcion(
        "aspect-of-the-moon",
        "Aspecto de la luna (Aspect of the Moon)",
        "No necesitas dormir ni pueden dormirte; el descanso largo lo cumples con 8 horas de actividad ligera.",
        libro=XGE,
    ),
    Opcion(
        "cloak-of-flies",
        "Capa de moscas (Cloak of Flies)",
        "Acción adicional: aura de 5 pies. Ventaja en Intimidación y desventaja en las demás pruebas de Carisma; quien empieza su turno en ella recibe daño de veneno igual a tu modificador de Carisma.",
        libro=XGE,
        uses=SR1,
    ),
    Opcion(
        "eldritch-smite",
        "Castigo sobrenatural (Eldritch Smite)",
        "Una vez por turno, al golpear con tu arma de pacto, gastas un espacio de brujo: 1d8 de fuerza más 1d8 por nivel del espacio, y puedes derribar a una criatura Enorme o menor.",
        libro=XGE,
    ),
    Opcion(
        "ghostly-gaze",
        "Mirada fantasmal (Ghostly Gaze)",
        "Acción: ves a través de objetos sólidos a 30 pies, con visión en la oscuridad, 1 minuto con concentración.",
        libro=XGE,
        uses=SR1,
    ),
    Opcion(
        "gift-of-the-depths",
        "Regalo de las profundidades (Gift of the Depths)",
        "Respiras bajo el agua, nadas a tu velocidad de caminar y lanzas respirar bajo el agua una vez por descanso largo sin gastar espacio.",
        libro=XGE,
        uses=LR1,
        cambios=_movimiento_como_caminar("swim"),
    ),
    Opcion(
        "gift-of-the-ever-living-ones",
        "Regalo de los imperecederos (Gift of the Ever-Living Ones)",
        "Con tu familiar a 100 pies o menos, los dados con los que recuperas puntos de golpe valen el máximo.",
        libro=XGE,
    ),
    Opcion(
        "grasp-of-hadar",
        "Agarre de Hadar (Grasp of Hadar)",
        "Una vez en cada uno de tus turnos, al impactar con descarga sobrenatural, acercas al objetivo 10 pies en línea recta.",
        libro=XGE,
    ),
    Opcion(
        "improved-pact-weapon",
        "Arma de pacto mejorada (Improved Pact Weapon)",
        "Tu arma de pacto sirve de canalizador, suma +1 a ataque y daño si no tenía bonificador y puede ser un arco o una ballesta.",
        libro=XGE,
    ),
    Opcion(
        "lance-of-lethargy",
        "Lanza de letargo (Lance of Lethargy)",
        "Una vez en cada uno de tus turnos, al impactar con descarga sobrenatural, bajas 10 pies la velocidad del objetivo hasta el final de tu próximo turno.",
        libro=XGE,
    ),
    Opcion(
        "maddening-hex",
        "Maleficio enloquecedor (Maddening Hex)",
        "Acción adicional: el objetivo de tu maleficio o maldición, y quienes elijas a 5 pies de él, reciben daño psíquico igual a tu modificador de Carisma (mínimo 1).",
        libro=XGE,
    ),
    Opcion(
        "relentless-hex",
        "Maleficio implacable (Relentless Hex)",
        "Acción adicional: te teletransportas hasta 30 pies, a un espacio libre a 5 pies del objetivo de tu maleficio o maldición.",
        libro=XGE,
    ),
    Opcion(
        "shroud-of-shadow",
        "Sudario de sombra (Shroud of Shadow)",
        "Lanzas invisibilidad a voluntad, sin gastar espacios de conjuro.",
        libro=XGE,
    ),
    Opcion(
        "tomb-of-levistus",
        "Tumba de Levistus (Tomb of Levistus)",
        "Reacción al recibir daño: 10 puntos de golpe temporales por nivel de brujo hasta el final de tu próximo turno, a cambio de quedar incapacitado, sin velocidad y vulnerable al fuego.",
        libro=XGE,
        uses=SR1,
    ),
    Opcion(
        "tricksters-escape",
        "Escape del embaucador (Trickster's Escape)",
        "Lanzas libertad de movimiento sobre ti sin gastar espacio, una vez por descanso largo.",
        libro=XGE,
        uses=LR1,
    ),
    Opcion(
        "bond-of-the-talisman",
        "Vínculo del talismán (Bond of the Talisman)",
        "Con una acción te teletransportas junto a quien lleva tu talismán, o esa persona junto a ti; tantas veces como tu bonificador de competencia por descanso largo.",
        uses=PB,
    ),
    Opcion(
        "eldritch-mind",
        "Mente sobrenatural (Eldritch Mind)",
        "Ventaja en las salvaciones de Constitución para mantener la concentración en un conjuro.",
    ),
    Opcion(
        "far-scribe",
        "Escriba lejano (Far Scribe)",
        "Tu Libro de las sombras guarda tantos nombres como tu bonificador de competencia; lanzas recado a cualquiera de ellos sin espacio ni materiales.",
    ),
    Opcion(
        "gift-of-the-protectors",
        "Regalo de los protectores (Gift of the Protectors)",
        "Tu Libro de las sombras guarda tantos nombres como tu bonificador de competencia; el primero que cae a 0 puntos de golpe sin morir queda en 1. Una vez por descanso largo.",
        uses=LR1,
    ),
    Opcion(
        "investment-of-the-chain-master",
        "Investidura del amo de la cadena (Investment of the Chain Master)",
        "Tu familiar vuela o nada a 40 pies, ataca con tu acción adicional, golpea como arma mágica, usa tu CD y puedes darle resistencia a un daño con tu reacción.",
    ),
    Opcion(
        "protection-of-the-talisman",
        "Protección del talismán (Protection of the Talisman)",
        "Quien lleva tu talismán suma 1d4 a una salvación fallida; tantas veces como tu bonificador de competencia por descanso largo.",
        uses=PB,
    ),
    Opcion(
        "rebuke-of-the-talisman",
        "Reprimenda del talismán (Rebuke of the Talisman)",
        "Reacción cuando golpean a quien lleva tu talismán: si ves al atacante a 30 pies o menos, recibe daño psíquico igual a tu bonificador de competencia y lo empujas hasta 10 pies.",
    ),
    Opcion(
        "undying-servitude",
        "Servidumbre imperecedera (Undying Servitude)",
        "Lanzas animar a los muertos sin gastar espacio, una vez por descanso largo.",
        uses=LR1,
    ),
]

METAMAGIA = [
    Opcion(
        "seeking-spell",
        "Conjuro buscador (Seeking Spell)",
        "2 puntos: si fallas la tirada de ataque de un conjuro, repites el d20 y usas el nuevo. Se combina con otra metamagia.",
        clase="sorcerer",
    ),
    Opcion(
        "transmuted-spell",
        "Conjuro transmutado (Transmuted Spell)",
        "1 punto: cambias el tipo de daño del conjuro por otro entre ácido, frío, fuego, relámpago, trueno y veneno.",
        clase="sorcerer",
    ),
]


def _infusion(suf: str, name: str, description: str) -> Opcion:
    return Opcion(f"infusion-{suf}", name, description, clase="artificer")


_REPLICAR = (
    "Fabricas un objeto mágico común, o uno de la lista que abre tu nivel de artífice (2, 6, 10 o 14). "
    "Puedes aprenderla varias veces, una por objeto."
)

INFUSIONES = [
    _infusion(
        "resistant-armor",
        "Armadura resistente (Resistant Armor)",
        "Una armadura (sintonía) que da resistencia a un tipo de daño que eliges al infundirla.",
    ),
    _infusion(
        "arcane-propulsion-armor",
        "Armadura de propulsión arcana (Arcane Propulsion Armor)",
        "Una armadura (sintonía): +5 pies de velocidad, guanteletes de 1d8 de fuerza que se arrojan a 20/60 pies y vuelven, y reemplaza miembros perdidos.",
    ),
    _infusion(
        "armor-of-magical-strength",
        "Armadura de fuerza mágica (Armor of Magical Strength)",
        "Una armadura (sintonía) con 6 cargas: suma tu modificador de Inteligencia a una prueba o salvación de Fuerza, o evita caer derribado. Recupera 1d6 al amanecer.",
    ),
    _infusion(
        "boots-of-the-winding-path",
        "Botas del camino sinuoso (Boots of the Winding Path)",
        "Unas botas (sintonía): con una acción adicional, vuelves por teletransporte a un espacio a 15 pies que ocupaste en este turno.",
    ),
    _infusion(
        "enhanced-arcane-focus",
        "Canalizador arcano mejorado (Enhanced Arcane Focus)",
        "Un bastón, vara o varita (sintonía): +1 a los ataques de conjuro e ignora la cobertura media; +2 desde el nivel 10.",
    ),
    _infusion(
        "enhanced-defense",
        "Defensa mejorada (Enhanced Defense)",
        "Una armadura o un escudo: +1 a la Clase de Armadura; +2 desde el nivel 10.",
    ),
    _infusion(
        "enhanced-weapon",
        "Arma mejorada (Enhanced Weapon)",
        "Un arma sencilla o marcial: +1 al ataque y al daño; +2 desde el nivel 10.",
    ),
    _infusion(
        "helm-of-awareness",
        "Yelmo de alerta (Helm of Awareness)",
        "Un casco (sintonía): ventaja en la iniciativa y no pueden sorprenderte si no estás incapacitado.",
    ),
    _infusion(
        "homunculus-servant",
        "Sirviente homúnculo (Homunculus Servant)",
        "Una gema de 100 po se vuelve un homúnculo que te obedece y actúa con tu acción adicional: ataca a distancia con 1d4 + tu competencia de fuerza y lleva tus conjuros de toque.",
    ),
    _infusion(
        "mind-sharpener",
        "Afilamentes (Mind Sharpener)",
        "Una armadura o túnica con 4 cargas: con la reacción, conviertes en éxito una salvación de concentración fallida. Recupera 1d4 al amanecer.",
    ),
    _infusion(
        "radiant-weapon",
        "Arma radiante (Radiant Weapon)",
        "Un arma (sintonía): +1 al ataque y al daño, da luz y tiene 4 cargas para cegar con la reacción a quien te golpea. Recupera 1d4 al amanecer.",
    ),
    _infusion(
        "repeating-shot",
        "Disparo repetido (Repeating Shot)",
        "Un arma con munición (sintonía): +1 al ataque y al daño a distancia, ignora la recarga y crea su propia munición.",
    ),
    _infusion(
        "repulsion-shield",
        "Escudo de repulsión (Repulsion Shield)",
        "Un escudo (sintonía): +1 a la Clase de Armadura y 4 cargas para empujar 15 pies con la reacción a quien te golpea cuerpo a cuerpo. Recupera 1d4 al amanecer.",
    ),
    _infusion(
        "returning-weapon",
        "Arma retornante (Returning Weapon)",
        "Un arma arrojadiza: +1 al ataque y al daño, y vuelve a tu mano después de cada ataque a distancia.",
    ),
    _infusion(
        "spell-refueling-ring",
        "Anillo recargaconjuros (Spell-Refueling Ring)",
        "Un anillo (sintonía): con una acción recuperas un espacio de conjuro de nivel 3 o menor, una vez al día.",
    ),
    _infusion(
        "replicate-magic-item",
        "Replicar objeto mágico (Replicate Magic Item)",
        _REPLICAR,
    ),
    # Se puede aprender varias veces y la elección no admite repetir una opción.
    *(
        _infusion(
            f"replicate-magic-item-{n}",
            f"Replicar objeto mágico: {orden} objeto (Replicate Magic Item)",
            _REPLICAR,
        )
        for n, orden in ((2, "segundo"), (3, "tercer"), (4, "cuarto"))
    ),
]

#: Infusiones conocidas por nivel de artífice: 4, 6, 8, 10 y 12.
INFUSIONES_CONOCIDAS = ((2, 4), (6, 2), (10, 2), (14, 2), (18, 2))


def _op(
    clase: str,
    nivel: int,
    slug: str,
    name: str,
    description: str,
    usos: dict[str, Any] | None = None,
    cambios: list[tuple[str, int, str]] | None = None,
) -> Opcion:
    return Opcion(f"{slug}-tce", name, description, clase, TCE, nivel, usos, cambios or [])


def _usos_canalizar(clase: str, segundo: int, tercero: int) -> dict[str, Any]:
    """1 uso, 2 desde el nivel ``segundo`` y 3 desde el ``tercero``."""
    nivel = f"@classes.{clase}.levels"
    return uses(
        f"1 + min(1, max(0, {nivel} - {segundo - 1})) + min(1, max(0, {nivel} - {tercero - 1}))"
    )


_CANALIZAR = (
    "Acción adicional: gastas un uso de Canalizar divinidad y recuperas un espacio de conjuro de "
    "nivel no mayor que la mitad de tu bonificador de competencia (hacia arriba)."
)
_CAMBIO = "Cada vez que tu clase te da una mejora de característica, puedes cambiar "

OPCIONALES = [
    _op(
        "barbarian",
        3,
        "primal-knowledge",
        "Conocimiento primigenio (Primal Knowledge)",
        "En los niveles 3 y 10 ganas competencia en una habilidad más de la lista del bárbaro.",
    ),
    _op(
        "barbarian",
        7,
        "instinctive-pounce",
        "Salto instintivo (Instinctive Pounce)",
        "Al entrar en Furia te mueves hasta la mitad de tu velocidad como parte de la misma acción adicional.",
    ),
    _op(
        "bard",
        2,
        "magical-inspiration",
        "Inspiración mágica (Magical Inspiration)",
        "Quien tiene tu dado de Inspiración puede sumarlo al daño o la curación de un conjuro suyo sobre un objetivo.",
    ),
    _op(
        "bard",
        4,
        "bardic-versatility",
        "Versatilidad bárdica (Bardic Versatility)",
        _CAMBIO + "una habilidad con Pericia o un truco de bardo.",
    ),
    _op(
        "cleric",
        2,
        "harness-divine-power-cleric",
        "Aprovechar el poder divino (Harness Divine Power)",
        _CANALIZAR + " Una vez por descanso largo; dos en nivel 6 y tres en nivel 18.",
        _usos_canalizar("cleric", 6, 18),
    ),
    _op(
        "cleric",
        4,
        "cantrip-versatility-cleric",
        "Versatilidad de trucos (Cantrip Versatility)",
        _CAMBIO + "un truco de clérigo por otro.",
    ),
    _op(
        "cleric",
        8,
        "blessed-strikes",
        "Golpes benditos (Blessed Strikes)",
        "Reemplaza a Golpe divino o Lanzamiento potente: una vez por turno, 1d8 radiante más con un truco o un ataque con arma.",
    ),
    _op(
        "druid",
        2,
        "wild-companion",
        "Compañero salvaje (Wild Companion)",
        "Acción: gastas un uso de Forma salvaje y lanzas encontrar familiar sin materiales. El familiar es feérico y dura tantas horas como la mitad de tu nivel de druida.",
    ),
    _op(
        "druid",
        4,
        "cantrip-versatility-druid",
        "Versatilidad de trucos (Cantrip Versatility)",
        _CAMBIO + "un truco de druida por otro.",
    ),
    _op(
        "fighter",
        4,
        "martial-versatility-fighter",
        "Versatilidad marcial (Martial Versatility)",
        _CAMBIO + "un estilo de combate o una maniobra.",
    ),
    _op(
        "monk",
        2,
        "dedicated-weapon",
        "Arma predilecta (Dedicated Weapon)",
        "Tras un descanso, un arma sencilla o marcial con la que eres competente, sin las propiedades pesada ni especial, cuenta como arma de monje.",
    ),
    _op(
        "monk",
        3,
        "ki-fueled-attack",
        "Ataque potenciado por ki (Ki-Fueled Attack)",
        "Si gastas ki como parte de tu acción, haces un ataque sin armas o con un arma de monje como acción adicional.",
    ),
    _op(
        "monk",
        4,
        "quickened-healing",
        "Curación acelerada (Quickened Healing)",
        "Acción y 2 puntos de ki: recuperas un dado de Artes marciales más tu bonificador de competencia.",
    ),
    _op(
        "monk",
        5,
        "focused-aim",
        "Puntería concentrada (Focused Aim)",
        "Al fallar un ataque gastas de 1 a 3 puntos de ki y sumas 2 a la tirada por cada uno.",
    ),
    _op(
        "paladin",
        3,
        "harness-divine-power-paladin",
        "Aprovechar el poder divino (Harness Divine Power)",
        _CANALIZAR + " Una vez por descanso largo; dos en nivel 7 y tres en nivel 15.",
        _usos_canalizar("paladin", 7, 15),
    ),
    _op(
        "paladin",
        4,
        "martial-versatility-paladin",
        "Versatilidad marcial (Martial Versatility)",
        _CAMBIO + "tu estilo de combate de paladín.",
    ),
    _op(
        "ranger",
        1,
        "deft-explorer",
        "Explorador diestro (Deft Explorer)",
        "Reemplaza a Explorador nato: pericia en una habilidad y dos idiomas más. Mejora en los niveles 6 y 10.",
    ),
    _op(
        "ranger",
        6,
        "deft-explorer-roving",
        "Explorador diestro: errante (Roving)",
        "+5 pies de velocidad, y velocidades de trepar y nadar iguales a la de caminar. Pide haber elegido Explorador diestro.",
        cambios=[(_CAMINAR, 2, "5"), *_movimiento_como_caminar("climb", "swim")],
    ),
    _op(
        "ranger",
        10,
        "deft-explorer-tireless",
        "Explorador diestro: infatigable (Tireless)",
        "Acción: 1d8 + Sabiduría puntos de golpe temporales, tantas veces como tu bonificador de competencia por descanso largo. Cada descanso corto te quita 1 nivel de cansancio. Pide haber elegido Explorador diestro.",
        PB,
    ),
    _op(
        "ranger",
        1,
        "favored-foe",
        "Adversario predilecto (Favored Foe)",
        "Reemplaza a Enemigo predilecto: al impactar marcas al objetivo 1 minuto con concentración; una vez en cada turno tuyo le haces 1d4 más (1d6 en nivel 6, 1d8 en 14). Tantas marcas como tu bonificador de competencia por descanso largo.",
        PB,
    ),
    _op(
        "ranger",
        2,
        "spellcasting-focus-ranger",
        "Canalizador de explorador (Spellcasting Focus)",
        "Puedes usar un canalizador druídico para tus conjuros de explorador.",
    ),
    _op(
        "ranger",
        3,
        "primal-awareness",
        "Consciencia primordial (Primal Awareness)",
        "Reemplaza a Percepción primigenia: aprendes un conjuro más en los niveles 3, 5, 9, 13 y 17, y lanzas cada uno una vez por descanso largo sin gastar espacio.",
    ),
    _op(
        "ranger",
        4,
        "martial-versatility-ranger",
        "Versatilidad marcial (Martial Versatility)",
        _CAMBIO + "tu estilo de combate de explorador.",
    ),
    _op(
        "ranger",
        10,
        "natures-veil",
        "Velo de la naturaleza (Nature's Veil)",
        "Reemplaza a Esconderse a plena vista: acción adicional para volverte invisible hasta el comienzo de tu próximo turno, tantas veces como tu bonificador de competencia por descanso largo.",
        PB,
    ),
    _op(
        "rogue",
        3,
        "steady-aim",
        "Puntería firme (Steady Aim)",
        "Acción adicional, si no te moviste en el turno: ventaja en tu próximo ataque de este turno y velocidad 0 hasta que termine.",
    ),
    _op(
        "sorcerer",
        4,
        "sorcerous-versatility",
        "Versatilidad hechicera (Sorcerous Versatility)",
        _CAMBIO + "una opción de Metamagia o un truco de hechicero.",
    ),
    _op(
        "sorcerer",
        5,
        "magical-guidance",
        "Guía mágica (Magical Guidance)",
        "Al fallar una prueba de característica gastas 1 punto de hechicería, repites el d20 y usas el nuevo resultado.",
    ),
    _op(
        "warlock",
        4,
        "eldritch-versatility",
        "Versatilidad sobrenatural (Eldritch Versatility)",
        _CAMBIO + "un truco de brujo, tu don del pacto o, desde el nivel 12, un Arcanum místico.",
    ),
    _op(
        "wizard",
        3,
        "cantrip-formulas",
        "Fórmulas de trucos (Cantrip Formulas)",
        "Al terminar un descanso largo cambias un truco de mago que conoces por otro de la lista de mago.",
    ),
]

#: Lista de la clase a la que se suman las opciones: (clase, subtipo).
_LISTAS: tuple[tuple[str, str, list[Opcion]], ...] = (
    ("warlock", "eldritchInvocation", INVOCACIONES),
    ("warlock", "pact", [PACTO]),
    ("sorcerer", "metamagic", METAMAGIA),
)


def pool_infusiones() -> dict[str, Any]:
    """La elección de infusiones de la clase artífice (``feature_choices``)."""
    return {
        "restriction_subtype": "infusion",
        "pool": [_ref(o) for o in INFUSIONES],
        "schedule": [
            {"level": lvl, "count": n, "replacement": False} for lvl, n in INFUSIONES_CONOCIDAS
        ],
    }


def _ref(o: Opcion, *, optional: bool = False) -> dict[str, Any]:
    return {"level": o.nivel, "optional": optional, "ref_type": "feature", "slug": o.slug}


def _escribir(o: Opcion) -> None:
    from dnd5e_srd_data.schema.feature import Feature

    efectos = [
        {
            "changes": [
                {"key": k, "mode": modo, "priority": None, "value": v} for k, modo, v in o.cambios
            ],
            "description": "",
            "disabled": False,
            "duration": None,
            "id": f"nat20{o.slug.replace('-', '')}"[:16],
            "name": o.name,
            "statuses": [],
            "transfer": True,
        }
    ]
    feature = Feature.model_validate(
        {
            "slug": o.slug,
            "name": o.name,
            "description": o.description,
            "feature_type": "class_feature",
            "source_slug": o.clase,
            "passive_effects": efectos if o.cambios else [],
            "uses": o.uses,
            "provenance": _provenance(o.libro),
            "review": _review(o.libro),
        }
    )
    (CANONICAL_2014 / "features" / f"{o.slug}.json").write_text(
        json.dumps(feature.model_dump(mode="json"), indent=2, sort_keys=True), encoding="utf-8"
    )


def _sumar(destino: list[dict[str, Any]], refs: list[dict[str, Any]]) -> None:
    presentes = {r["slug"] for r in destino}
    destino.extend(r for r in refs if r["slug"] not in presentes)


def main() -> None:
    todas = [PACTO, *INVOCACIONES, *METAMAGIA, *INFUSIONES, *OPCIONALES]
    for o in todas:
        _escribir(o)
    for clase in sorted({o.clase for o in todas}):
        path = CANONICAL_2014 / "classes" / f"{clase}.json"
        blob = json.loads(path.read_text(encoding="utf-8"))
        for de_clase, subtipo, opciones in _LISTAS:
            if de_clase == clase:
                eleccion = next(
                    c for c in blob["feature_choices"] if c["restriction_subtype"] == subtipo
                )
                _sumar(eleccion["pool"], [_ref(o) for o in opciones])
        propios = [_ref(o, optional=True) for o in OPCIONALES if o.clase == clase]
        _sumar(blob["granted_features"], propios)
        path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")
    print(f"[contenido-2014] {len(todas)} opciones de clase")


if __name__ == "__main__":
    main()
