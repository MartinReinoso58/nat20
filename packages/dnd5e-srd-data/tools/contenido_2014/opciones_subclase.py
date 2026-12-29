# ruff: noqa: E501  (descripciones largas en datos)
"""Lo que algunas subclases 2014 dejan elegir de una lista: disciplinas del
Camino de los Cuatro Elementos, maniobras, disparos arcanos, runas, tótems, el
terreno del Círculo de la Tierra y el tipo de genio.

Cada opción es un rasgo propio (resumen de la mecánica) y entra en el
``feature_choices`` de su subclase, así la creación de personaje la ofrece.
``base.escribir`` lee ``ELECCIONES`` para que regenerar no las borre.

Ejecutar desde ``packages/dnd5e-srd-data``, después de las subclases::

    python -m tools.contenido_2014.opciones_subclase
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

PHB = "Manual del Jugador (2014)"
SCAG = "Guía del Aventurero de la Costa de la Espada"
XGE = "Guía de Xanathar para todo"
TCE = "Caldero de Tasha para todo"


@dataclass(frozen=True)
class Opcion:
    slug: str
    name: str
    description: str
    libro: str
    # Nivel de clase que pide la opción (0: ninguno).
    nivel: int = 0


@dataclass(frozen=True)
class Eleccion:
    subtipo: str
    # (nivel de clase, cuántas opciones nuevas)
    niveles: tuple[tuple[int, int], ...]
    opciones: tuple[Opcion, ...]
    # Al aprender una nueva puede cambiar otra que ya sabía.
    cambia: bool = False

    def datos(self) -> dict[str, Any]:
        return {
            "restriction_subtype": self.subtipo,
            "schedule": [
                {"level": n, "count": c, "replacement": self.cambia and i > 0}
                for i, (n, c) in enumerate(self.niveles)
            ],
            "pool": [
                {"ref_type": "feature", "slug": o.slug, "level": o.nivel, "optional": False}
                for o in self.opciones
            ],
        }


def _op(prefijo: str, libro: str, *filas: tuple[Any, ...]) -> tuple[Opcion, ...]:
    """Filas ``(sufijo, nombre, resumen)`` o ``(sufijo, nombre, resumen, nivel)``."""
    return tuple(Opcion(f"{prefijo}-{f[0]}", f[1], f[2], libro, *f[3:]) for f in filas)


_DISCIPLINAS = _op(
    "discipline",
    PHB,
    (
        "sweeping-cinder-strike",
        "Sweeping Cinder Strike (Barrido de las ascuas)",
        "2 ki: lanza manos ardientes.",
    ),
    (
        "fangs-of-the-fire-snake",
        "Fangs of the Fire Snake (Colmillos de la serpiente ígnea)",
        "1 ki al Atacar: ese turno, golpes sin armas con +10 pies de alcance y daño de fuego; al impactar, 1 ki más por 1d10 de fuego.",
    ),
    (
        "water-whip",
        "Water Whip (Látigo de agua)",
        "Acción, 2 ki: criatura a 30 pies, salvación de DES o 3d10 contundente (+1d10 por ki extra) y la derribas o la acercas 25 pies; mitad si salva.",
    ),
    (
        "shape-the-flowing-river",
        "Shape the Flowing River (Moldear el río que fluye)",
        "Acción, 1 ki: da forma a agua o hielo en una zona de hasta 30 pies de lado a 150 pies.",
    ),
    (
        "fist-of-four-thunders",
        "Fist of Four Thunders (Puño de los cuatro truenos)",
        "2 ki: lanza ola atronadora.",
    ),
    (
        "fist-of-unbroken-air",
        "Fist of Unbroken Air (Puño del aire inquebrantable)",
        "Acción, 2 ki: criatura a 30 pies, salvación de FUE o 3d10 contundente (+1d10 por ki extra), la empujas 20 pies y la derribas; mitad si salva.",
    ),
    (
        "rush-of-the-gale-spirits",
        "Rush of the Gale Spirits (Ráfaga de los espíritus del vendaval)",
        "2 ki: lanza ráfaga de viento.",
    ),
    (
        "clench-of-the-north-wind",
        "Clench of the North Wind (Agarre del viento del norte, nivel 6)",
        "3 ki: lanza inmovilizar persona.",
        6,
    ),
    (
        "gong-of-the-summit",
        "Gong of the Summit (Gong de la cumbre, nivel 6)",
        "3 ki: lanza hacer añicos.",
        6,
    ),
    (
        "ride-the-wind",
        "Ride the Wind (Cabalgar el viento, nivel 11)",
        "4 ki: lanza volar sobre ti.",
        11,
    ),
    (
        "flames-of-the-phoenix",
        "Flames of the Phoenix (Llamas del fénix, nivel 11)",
        "4 ki: lanza bola de fuego.",
        11,
    ),
    (
        "mist-stance",
        "Mist Stance (Postura de la niebla, nivel 11)",
        "4 ki: lanza forma gaseosa sobre ti.",
        11,
    ),
    (
        "breath-of-winter",
        "Breath of Winter (Aliento del invierno, nivel 17)",
        "6 ki: lanza cono de frío.",
        17,
    ),
    (
        "eternal-mountain-defense",
        "Eternal Mountain Defense (Defensa de la montaña eterna, nivel 17)",
        "5 ki: lanza piel pétrea sobre ti.",
        17,
    ),
    (
        "river-of-hungry-flame",
        "River of Hungry Flame (Río de la llama insaciable, nivel 17)",
        "5 ki: lanza muro de fuego.",
        17,
    ),
    (
        "wave-of-rolling-earth",
        "Wave of Rolling Earth (Ola de la tierra ondulante, nivel 17)",
        "6 ki: lanza muro de piedra.",
        17,
    ),
)

_MANIOBRAS = _op(
    "maneuver",
    PHB,
    (
        "sweeping-attack",
        "Sweeping Attack (Ataque de barrido)",
        "Al impactar cuerpo a cuerpo, otra criatura a 5 pies del objetivo y a tu alcance recibe el dado si tu tirada supera su CA.",
    ),
    (
        "maneuvering-attack",
        "Maneuvering Attack (Ataque de maniobra)",
        "Suma el dado al daño; un aliado usa su reacción para moverse la mitad sin provocar al objetivo.",
    ),
    (
        "disarming-attack",
        "Disarming Attack (Ataque desarmante)",
        "Suma el dado al daño; salvación de FUE o suelta un objeto.",
    ),
    (
        "menacing-attack",
        "Menacing Attack (Ataque amenazador)",
        "Suma el dado al daño; salvación de SAB o asustado hasta el final de tu siguiente turno.",
    ),
    (
        "precision-attack",
        "Precision Attack (Ataque preciso)",
        "Suma el dado a la tirada de ataque.",
    ),
    (
        "goading-attack",
        "Goading Attack (Ataque provocador)",
        "Suma el dado al daño; salvación de SAB o desventaja contra otros hasta el final de tu siguiente turno.",
    ),
    (
        "pushing-attack",
        "Pushing Attack (Ataque de empuje)",
        "Suma el dado al daño; Grande o menor, salvación de FUE o empujado hasta 15 pies.",
    ),
    ("rally", "Rally (Arenga)", "Adicional: un aliado gana PG temporales iguales al dado + CAR."),
    (
        "riposte",
        "Riposte (Contraataque)",
        "Reacción cuando una criatura falla cuerpo a cuerpo contra ti: la atacas y sumas el dado al daño.",
    ),
    (
        "trip-attack",
        "Trip Attack (Derribo)",
        "Suma el dado al daño; Grande o menor, salvación de FUE o derribado.",
    ),
    (
        "lunging-attack",
        "Lunging Attack (Estocada)",
        "+5 pies de alcance en un ataque cuerpo a cuerpo; suma el dado al daño.",
    ),
    (
        "feinting-attack",
        "Feinting Attack (Finta)",
        "Adicional: ventaja en tu próximo ataque de este turno contra una criatura a 5 pies; suma el dado al daño.",
    ),
    (
        "commanders-strike",
        "Commander's Strike (Golpe del comandante)",
        "Renuncias a un ataque y usas la adicional: un aliado ataca con su reacción y suma el dado al daño.",
    ),
    (
        "distracting-strike",
        "Distracting Strike (Golpe distractor)",
        "Suma el dado al daño; el próximo ataque de otro contra el objetivo tiene ventaja.",
    ),
    ("parry", "Parry (Parada)", "Reacción: reduces el daño cuerpo a cuerpo en el dado + DES."),
    (
        "evasive-footwork",
        "Evasive Footwork (Paso evasivo)",
        "Suma el dado a tu CA mientras te mueves.",
    ),
) + _op(
    "maneuver",
    TCE,
    (
        "brace",
        "Brace (Afianzarse)",
        "Reacción cuando una criatura entra en tu alcance: la atacas y sumas el dado al daño.",
    ),
    (
        "bait-and-switch",
        "Bait and Switch (Cambio de lugar)",
        "Gastas 5 pies y cambias de lugar con una criatura voluntaria a 5 pies: tú o ella suman el dado a la CA hasta tu siguiente turno.",
    ),
    ("ambush", "Ambush (Emboscada)", "Suma el dado a una prueba de Sigilo o a la iniciativa."),
    (
        "tactical-assessment",
        "Tactical Assessment (Evaluación táctica)",
        "Suma el dado a una prueba de Historia, Investigación o Perspicacia.",
    ),
    (
        "grappling-strike",
        "Grappling Strike (Golpe y agarre)",
        "Tras impactar cuerpo a cuerpo, adicional: intentas agarrar y sumas el dado a Atletismo.",
    ),
    (
        "quick-toss",
        "Quick Toss (Lanzamiento rápido)",
        "Adicional: atacas con un arma arrojadiza y sumas el dado al daño.",
    ),
    (
        "commanding-presence",
        "Commanding Presence (Presencia imponente)",
        "Suma el dado a una prueba de Interpretación, Intimidación o Persuasión.",
    ),
)

_DISPAROS = _op(
    "arcane-shot",
    XGE,
    (
        "banishing-arrow",
        "Banishing Arrow (Flecha de destierro)",
        "Salvación de CAR o desterrado hasta el final de su siguiente turno; nivel 18: +2d6 fuerza.",
    ),
    (
        "beguiling-arrow",
        "Beguiling Arrow (Flecha seductora)",
        "+2d6 psíquico (4d6 en 18); salvación de SAB o hechizado por un aliado hasta el inicio de tu siguiente turno.",
    ),
    (
        "bursting-arrow",
        "Bursting Arrow (Flecha explosiva)",
        "2d6 fuerza (4d6 en 18) al objetivo y a cada criatura a 10 pies.",
    ),
    (
        "enfeebling-arrow",
        "Enfeebling Arrow (Flecha debilitadora)",
        "+2d6 necrótico (4d6 en 18); salvación de CON o la mitad de daño con armas hasta el inicio de tu siguiente turno.",
    ),
    (
        "grasping-arrow",
        "Grasping Arrow (Flecha de atadura)",
        "+2d6 veneno, velocidad -10 pies y 2d6 cortante al moverse (4d6 en 18), 1 minuto.",
    ),
    (
        "piercing-arrow",
        "Piercing Arrow (Flecha perforante)",
        "Línea de 30 pies sin tirada de ataque: salvación de DES o daño de la flecha + 1d6 perforante (2d6 en 18); mitad si salva.",
    ),
    (
        "seeking-arrow",
        "Seeking Arrow (Flecha rastreadora)",
        "Busca a una criatura vista en el último minuto: salvación de DES o daño de la flecha + 1d6 fuerza (2d6 en 18) y sabes dónde está; mitad si salva.",
    ),
    (
        "shadow-arrow",
        "Shadow Arrow (Flecha sombría)",
        "+2d6 psíquico (4d6 en 18); salvación de SAB o no ve más allá de 5 pies hasta el inicio de tu siguiente turno.",
    ),
)

_RUNAS = _op(
    "rune",
    TCE,
    (
        "cloud",
        "Cloud Rune (Runa de nube)",
        "Ventaja en Juego de manos y Engaño. Reacción: desvía un impacto a 30 pies hacia otra criatura a 30 pies.",
    ),
    (
        "fire",
        "Fire Rune (Runa de fuego)",
        "Doble competencia con herramientas. Al impactar: +2d6 fuego y salvación de FUE o apresado 1 minuto, 2d6 fuego al inicio de cada turno.",
    ),
    (
        "frost",
        "Frost Rune (Runa de escarcha)",
        "Ventaja en Trato con animales e Intimidación. Adicional, 10 minutos: +2 a pruebas y salvaciones de FUE y CON.",
    ),
    (
        "stone",
        "Stone Rune (Runa de piedra)",
        "Ventaja en Perspicacia y visión en la oscuridad 120 pies. Reacción: salvación de SAB o hechizado e incapacitado 1 minuto.",
    ),
    (
        "hill",
        "Hill Rune (Runa de colina, nivel 7)",
        "Ventaja contra veneno y resistencia a ese daño. Adicional, 1 minuto: resistencia a contundente, cortante y perforante.",
        7,
    ),
    (
        "storm",
        "Storm Rune (Runa de tormenta, nivel 7)",
        "Ventaja en Conocimiento arcano y no te sorprenden. Adicional, 1 minuto: con la reacción das ventaja o desventaja a una tirada a 60 pies.",
        7,
    ),
)

_TOTEM_3 = _op(
    "totem-spirit",
    PHB,
    (
        "eagle",
        "Eagle (Tótem del águila)",
        "En furia sin armadura pesada: desventaja en los ataques de oportunidad contra ti y Correr como adicional.",
    ),
    (
        "wolf",
        "Wolf (Tótem del lobo)",
        "En furia: tus amigos tienen ventaja cuerpo a cuerpo contra enemigos a 5 pies de ti.",
    ),
    ("bear", "Bear (Tótem del oso)", "En furia: resistencia a todo el daño salvo el psíquico."),
) + _op(
    "totem-spirit",
    SCAG,
    ("elk", "Elk (Tótem del alce)", "En furia sin armadura pesada: +15 pies de velocidad."),
    (
        "tiger",
        "Tiger (Tótem del tigre)",
        "En furia: +10 pies al salto de longitud y +3 pies al de altura.",
    ),
)
_TOTEM_6 = _op(
    "totem-aspect",
    PHB,
    (
        "eagle",
        "Eagle (Aspecto del águila)",
        "Ves con detalle a 1 milla; la luz tenue no da desventaja en Percepción.",
    ),
    (
        "wolf",
        "Wolf (Aspecto del lobo)",
        "Rastreas a paso rápido y te mueves con sigilo a paso normal.",
    ),
    (
        "bear",
        "Bear (Aspecto del oso)",
        "Doble capacidad de carga y ventaja en FUE para empujar, tirar, levantar o romper.",
    ),
) + _op(
    "totem-aspect",
    SCAG,
    (
        "elk",
        "Elk (Aspecto del alce)",
        "Ritmo de viaje doble para ti y hasta diez compañeros a 60 pies.",
    ),
    (
        "tiger",
        "Tiger (Aspecto del tigre)",
        "Competencia en dos de Acrobacias, Atletismo, Sigilo y Supervivencia.",
    ),
)
_TOTEM_14 = _op(
    "totem-attunement",
    PHB,
    (
        "eagle",
        "Eagle (Sintonía del águila)",
        "En furia: velocidad volando igual a la de caminar; caes si terminas el turno en el aire.",
    ),
    (
        "wolf",
        "Wolf (Sintonía del lobo)",
        "En furia, adicional: derribas a una criatura Grande o menor a la que impactes cuerpo a cuerpo.",
    ),
    (
        "bear",
        "Bear (Sintonía del oso)",
        "En furia: los enemigos a 5 pies tienen desventaja contra otros.",
    ),
) + _op(
    "totem-attunement",
    SCAG,
    (
        "elk",
        "Elk (Sintonía del alce)",
        "En furia, adicional: atraviesas a una criatura Grande o menor; salvación de FUE o derribada y 1d12 + FUE contundente.",
    ),
    (
        "tiger",
        "Tiger (Sintonía del tigre)",
        "En furia: tras avanzar 20 pies en línea recta y atacar a una criatura Grande o menor, otro ataque como adicional.",
    ),
)

_TERRENOS = _op(
    "circle-of-the-land",
    PHB,
    ("forest", "Forest (Bosque)", "Conjuros de círculo del bosque."),
    ("coast", "Coast (Costa)", "Conjuros de círculo de la costa."),
    ("desert", "Desert (Desierto)", "Conjuros de círculo del desierto."),
    ("underdark", "Underdark (Infraoscuridad)", "Conjuros de círculo de la Infraoscuridad."),
    ("mountain", "Mountain (Montaña)", "Conjuros de círculo de la montaña."),
    ("swamp", "Swamp (Pantano)", "Conjuros de círculo del pantano."),
    ("arctic", "Arctic (Polar)", "Conjuros de círculo de las tierras polares."),
    ("grassland", "Grassland (Pradera)", "Conjuros de círculo de la pradera."),
)

_GENIOS = _op(
    "the-genie",
    TCE,
    (
        "dao",
        "Dao (Dao, genio de la tierra)",
        "Ira del genio y don elemental de daño contundente; conjuros de tierra.",
    ),
    (
        "djinni",
        "Djinni (Djinn, genio del aire)",
        "Ira del genio y don elemental de daño de trueno; conjuros de aire.",
    ),
    (
        "efreeti",
        "Efreeti (Ifrit, genio del fuego)",
        "Ira del genio y don elemental de daño de fuego; conjuros de fuego.",
    ),
    (
        "marid",
        "Marid (Marid, genio del agua)",
        "Ira del genio y don elemental de daño de frío; conjuros de agua.",
    ),
)

_UNA_CADA_VEZ = ((3, 2), (7, 1), (10, 1), (15, 1))
ELECCIONES: dict[str, tuple[Eleccion, ...]] = {
    "way-of-the-four-elements": (
        Eleccion(
            "elementalDiscipline", ((3, 1), (6, 1), (11, 1), (17, 1)), _DISCIPLINAS, cambia=True
        ),
    ),
    "battle-master": (
        Eleccion("maneuver", ((3, 3), (7, 2), (10, 2), (15, 2)), _MANIOBRAS, cambia=True),
    ),
    "arcane-archer": (Eleccion("arcaneShot", (*_UNA_CADA_VEZ, (18, 1)), _DISPAROS),),
    "rune-knight": (Eleccion("rune", _UNA_CADA_VEZ, _RUNAS, cambia=True),),
    "path-of-the-totem-warrior": (
        Eleccion("espíritu tótem", ((3, 1),), _TOTEM_3),
        Eleccion("aspecto de la bestia", ((6, 1),), _TOTEM_6),
        Eleccion("sintonía totémica", ((14, 1),), _TOTEM_14),
    ),
    "circle-of-the-land": (Eleccion("terreno", ((3, 1),), _TERRENOS),),
    "the-genie": (Eleccion("tipo de genio", ((1, 1),), _GENIOS),),
}


def elecciones_de(subclase: str) -> list[dict[str, Any]]:
    """El ``feature_choices`` de esa subclase (vacío si no elige nada de acá)."""
    return [e.datos() for e in ELECCIONES.get(subclase, ())]


def main() -> None:
    from dnd5e_srd_data.schema.class_ import Subclass
    from dnd5e_srd_data.schema.feature import Feature
    from tools.contenido_2014.base import CANONICAL_2014, _provenance, _review

    total = 0
    for subclase, elecciones in ELECCIONES.items():
        for opcion in (o for e in elecciones for o in e.opciones):
            feature = Feature.model_validate(
                {
                    "slug": opcion.slug,
                    "name": opcion.name,
                    "description": opcion.description,
                    "feature_type": "subclass_feature",
                    "source_slug": subclase,
                    "provenance": _provenance(opcion.libro),
                    "review": _review(opcion.libro),
                }
            )
            (CANONICAL_2014 / "features" / f"{opcion.slug}.json").write_text(
                json.dumps(feature.model_dump(mode="json"), indent=2, sort_keys=True),
                encoding="utf-8",
            )
            total += 1
        path = CANONICAL_2014 / "subclasses" / f"{subclase}.json"
        blob = json.loads(path.read_text(encoding="utf-8"))
        blob["feature_choices"] = elecciones_de(subclase)
        Subclass.model_validate(blob)
        path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")
    print(f"[contenido-2014] {total} opciones de {len(ELECCIONES)} subclases")


if __name__ == "__main__":
    main()
