"""Componentes materiales de los conjuros 2014 cargados a mano (con palabras
propias). ``po`` es el valor mínimo en piezas de oro (el esquema solo guarda
enteros: lo que vale una pieza de plata queda dicho en el texto) y
``se_consume`` si el conjuro gasta el material entero.

``conjuros.py`` controla que todo conjuro con componente M figure acá.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Material:
    texto: str
    po: int = 0
    se_consume: bool = False


M = Material

_ARMA = M("un arma cuerpo a cuerpo que valga al menos una pieza de plata")
_SANGRE = M(
    "un vial con sangre de un humanoide muerto en las últimas 24 horas; "
    "si trazas el círculo protector, se gasta"
)

MATERIALES: dict[str, Material] = {
    # Manual del Jugador (2014)
    "armor-of-agathys": M("una taza de agua"),
    "chromatic-orb": M("un diamante de al menos 50 po", 50),
    "cloud-of-daggers": M("una astilla de cristal"),
    "conjure-barrage": M("una munición o un arma arrojadiza"),
    "conjure-volley": M("una munición o un arma arrojadiza"),
    "cordon-of-arrows": M("cuatro flechas o virotes, o más"),
    "feign-death": M("un poco de tierra de cementerio"),
    "friends": M("un poco de maquillaje, que te pones en la cara al lanzarlo"),
    "hex": M("el ojo petrificado de un tritón"),
    "hunger-of-hadar": M("un tentáculo de pulpo en salmuera"),
    "phantasmal-force": M("un poco de vellón"),
    "swift-quiver": M("un carcaj con al menos una munición"),
    "telepathy": M("dos anillos de plata unidos entre sí"),
    "thorn-whip": M("el tallo de una planta espinosa"),
    "witch-bolt": M("una ramita de un árbol alcanzado por un rayo"),
    # Guía de Xanathar para todo
    "abi-dalzims-horrid-wilting": M("un trozo de esponja"),
    "aganazzars-scorcher": M("una escama de dragón rojo"),
    "beast-bond": M("un mechón de pelo envuelto en tela"),
    "catnap": M("una pizca de arena"),
    "ceremony": M("plata en polvo por valor de 25 po, que se gasta", 25, True),
    "create-homunculus": M(
        "arcilla, ceniza y raíz de mandrágora, que se gastan, y una daga con joyas "
        "de al menos 1.000 po, que no se gasta",
        1000,
    ),
    "dawn": M("un colgante con forma de sol radiante de al menos 100 po", 100),
    "dragons-breath": M("un pimiento picante"),
    "druid-grove": M(
        "muérdago cortado con una hoz de oro a la luz de la luna llena, que se gasta",
        se_consume=True,
    ),
    "dust-devil": M("una pizca de polvo"),
    "erupting-earth": M("un trozo de obsidiana"),
    "ice-knife": M("una gota de agua o un trocito de hielo"),
    "infernal-calling": M("un rubí de al menos 999 po", 999),
    "infestation": M("una pulga viva"),
    "invulnerability": M("un trozo de adamantina de al menos 500 po, que se gasta", 500, True),
    "maddening-darkness": M("una gota de brea mezclada con una de mercurio"),
    "maelstrom": M("un papel o una hoja con forma de embudo"),
    "mass-polymorph": M("un capullo de oruga"),
    "maximilians-earthen-grasp": M("una mano pequeña modelada en arcilla"),
    "melfs-minute-meteors": M("una bolita de nitrato, azufre y resina de pino"),
    "mighty-fortress": M("un diamante de al menos 500 po, que se gasta", 500, True),
    "negative-energy-flood": M("un hueso roto y un paño cuadrado de seda negra"),
    "shadow-of-moil": M("el ojo de un muerto viviente dentro de una gema de al menos 150 po", 150),
    "snare": M("25 pies de cuerda, que se gasta", se_consume=True),
    "snillocs-snowball-swarm": M("un trozo de hielo o una esquirla de roca blanca"),
    "soul-cage": M("una jaula de plata diminuta de 100 po", 100),
    "steel-wind-strike": _ARMA,
    "summon-greater-demon": _SANGRE,
    "summon-lesser-demons": _SANGRE,
    "temple-of-the-gods": M("un símbolo sagrado de al menos 5 po", 5),
    "tensers-transformation": M("unos pelos de toro"),
    "tidal-wave": M("una gota de agua"),
    "transmute-rock": M("arcilla y agua"),
    "vitriolic-sphere": M("una gota de bilis de babosa gigante"),
    "wall-of-light": M("un espejo de mano"),
    "wall-of-sand": M("un puñado de arena"),
    "wall-of-water": M("una gota de agua"),
    "watery-sphere": M("una gota de agua"),
    "whirlwind": M("un trozo de paja"),
    "word-of-radiance": M("un símbolo sagrado"),
    # Caldero de Tasha para todo
    "booming-blade": _ARMA,
    "dream-of-the-blue-veil": M(
        "un objeto mágico del mundo de destino o una criatura voluntaria nacida en él"
    ),
    "green-flame-blade": _ARMA,
    "summon-aberration": M(
        "un tentáculo en salmuera y un ojo dentro de un vial con adornos de platino "
        "de al menos 400 po",
        400,
    ),
    "summon-beast": M(
        "una pluma, un mechón de pelo y una cola de pez dentro de una bellota dorada "
        "de al menos 200 po",
        200,
    ),
    "summon-celestial": M("un relicario de oro de al menos 500 po", 500),
    # El Tasha en español repite aquí el relicario de Invocar celestial: es una
    # errata, el original pide un cofre de 400 po.
    "summon-construct": M("un cofrecito labrado de piedra y metal de al menos 400 po", 400),
    "summon-elemental": M(
        "aire, un guijarro, ceniza y agua dentro de un vial con adornos de oro de al menos 400 po",
        400,
    ),
    "summon-fey": M("una flor dorada de al menos 300 po", 300),
    "summon-fiend": M("sangre humanoide dentro de un vial de rubí de al menos 600 po", 600),
    "summon-shadowspawn": M("lágrimas dentro de una gema de al menos 300 po", 300),
    "summon-undead": M("una calavera dorada de al menos 300 po", 300),
    "tashas-caustic-brew": M("un poco de comida podrida"),
    "tashas-otherworldly-guise": M(
        "un objeto grabado con un símbolo de los Planos Exteriores de al menos 500 po", 500
    ),
    # El tesoro de los dragones de Fizban
    "draconic-transformation": M("una estatuilla de dragón de al menos 500 po", 500),
    "fizbans-platinum-shield": M("una escama de dragón bañada en platino de al menos 500 po", 500),
    "nathairs-mischief": M("un trozo de la masa de una tarta de manzana"),
    "rimes-binding-ice": M("un vial con agua de deshielo"),
    "summon-draconic-spirit": M(
        "un objeto con la imagen de un dragón grabada de al menos 500 po", 500
    ),
    # Strixhaven
    "borrowed-knowledge": M("un libro de al menos 25 po", 25),
    "wither-and-bloom": M("una enredadera marchita enroscada en forma de lazo"),
}
