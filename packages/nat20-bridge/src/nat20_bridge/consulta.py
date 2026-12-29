"""Consulta sin personaje: opciones de clase (maniobras, invocaciones,
metamagia...) y un resumen de reglas.

Las reglas están escritas con palabras propias, como recordatorio de cómo
se juega; no copian el texto de ningún libro. Cada tema tiene lo común a las
dos ediciones y, si hace falta, lo que cambia en 2014 o en 2024.
"""

from __future__ import annotations

from typing import Any

from dnd5e_srd_data.loader import AssetLoader
from dnd5e_srd_data.requisitos import requisito

from nat20_bridge.fichas import en_espanol, limpiar, nombre

_SUBTIPOS = {
    "maneuver": "Maniobra",
    "eldritchInvocation": "Invocación sobrenatural",
    "metamagic": "Metamagia",
    "fightingStyle": "Estilo de combate",
    "pact": "Don del pacto",
    "infusion": "Infusión",
    "rune": "Runa",
    "arcaneShot": "Disparo arcano",
    "elementalDiscipline": "Disciplina elemental",
    "espíritu tótem": "Espíritu tótem",
    "aspecto de la bestia": "Aspecto de la bestia",
    "sintonía totémica": "Sintonía totémica",
    "terreno": "Terreno del druida",
    "tipo de genio": "Tipo de genio",
}


def _nombre(loader: AssetLoader, grupo: str, slug: str, ingles: str) -> str:
    return nombre(grupo, slug, ingles)


def _texto_rasgo(loader: AssetLoader, slug: str, ref: str) -> str:
    if ref == "feat":
        f = loader.get_feat(slug)
        grupo = "feats"
    else:
        f = loader.get_feature(slug)  # type: ignore[assignment]
        grupo = "features"
    if f is None:
        return ""
    return limpiar(en_espanol(loader, grupo, slug, f.description), 4000)


def _fuentes(loader: AssetLoader) -> list[tuple[Any, str]]:
    """Clases y subclases, con su nombre en español."""
    out: list[tuple[Any, str]] = []
    for slug in loader.list_slugs("classes"):
        cls = loader.get_class(slug)
        if cls is not None:
            out.append((cls, _nombre(loader, "classes", slug, cls.name)))
    for slug in loader.list_slugs("subclasses"):
        sub = loader.get_subclass(slug)
        if sub is not None:
            out.append((sub, _nombre(loader, "subclasses", slug, sub.name)))
    return out


def _entrada(loader: AssetLoader, opt: Any) -> tuple[Any, str]:
    if opt.ref_type == "feat":
        return loader.get_feat(opt.slug), "feats"
    return loader.get_feature(opt.slug), "features"


def opciones_de_clase(loader: AssetLoader) -> list[dict[str, Any]]:
    """Todo lo que una clase o subclase deja elegir de una lista."""
    vistos: dict[str, dict[str, Any]] = {}
    for doc, fuente in _fuentes(loader):
        for choice in getattr(doc, "feature_choices", ()) or ():
            tipo = _SUBTIPOS.get(choice.restriction_subtype, "")
            if choice.restriction_subtype == "maneuver" and doc.slug == "battle-master":
                continue  # las agrega ``maniobras()``, con su libro y su costo
            for opt in choice.pool if tipo else ():
                entrada, grupo = _entrada(loader, opt)
                if entrada is None:
                    continue
                fila = vistos.setdefault(
                    opt.slug,
                    {
                        "slug": opt.slug,
                        "nombre": _nombre(loader, grupo, opt.slug, entrada.name),
                        "tipo": tipo,
                        "fuentes": [],
                        "ref": opt.ref_type,
                    },
                )
                if fuente not in fila["fuentes"]:
                    fila["fuentes"].append(fuente)
    filas = list(vistos.values())
    edicion = str(getattr(loader, "edition", "2024"))
    for f in filas:
        pide = requisito(edicion, f["slug"])
        f["requisito"] = pide.texto if pide else ""
        f["detalle"] = f"{f['tipo']} · {', '.join(f['fuentes'])}"
        if pide:
            f["detalle"] += f" · Pide {pide.texto}"
    filas += maniobras()
    return sorted(filas, key=lambda f: (f["tipo"], f["nombre"]))


# Maniobras del Maestro de batalla (y de Adepto marcial), resumidas con palabras
# propias: qué gastan y qué hacen. "dado" es el dado de superioridad.
_MANIOBRAS: list[tuple[str, str, str, str]] = [
    (
        "commanders-strike",
        "Golpe del comandante",
        "Manual del Jugador",
        "Al atacar, renunciás a uno de tus ataques y usás la acción adicional: un aliado "
        "que te vea usa su reacción para atacar y suma el dado al daño.",
    ),
    (
        "disarming-attack",
        "Ataque desarmante",
        "Manual del Jugador",
        "Al impactar, sumás el dado al daño y el objetivo hace salvación de Fuerza; si "
        "falla, suelta lo que tiene en la mano.",
    ),
    (
        "distracting-strike",
        "Golpe distractor",
        "Manual del Jugador",
        "Al impactar, sumás el dado al daño y el próximo ataque de otro contra ese "
        "objetivo, antes de tu próximo turno, tiene ventaja.",
    ),
    (
        "evasive-footwork",
        "Paso evasivo",
        "Manual del Jugador",
        "Al moverte, tirás el dado y sumás el resultado a tu CA hasta que dejes de moverte.",
    ),
    (
        "feinting-attack",
        "Finta",
        "Manual del Jugador",
        "Con la acción adicional, elegís a alguien a 5 pies: tu próximo ataque contra él "
        "en este turno tiene ventaja y, si impacta, suma el dado al daño.",
    ),
    (
        "goading-attack",
        "Ataque provocador",
        "Manual del Jugador",
        "Al impactar, sumás el dado al daño y el objetivo hace salvación de Sabiduría; si "
        "falla, tiene desventaja para atacar a otros que no seas vos hasta el final de tu "
        "próximo turno.",
    ),
    (
        "lunging-attack",
        "Estocada",
        "Manual del Jugador",
        "Al atacar cuerpo a cuerpo, tu alcance crece 5 pies para ese ataque y, si impacta, "
        "suma el dado al daño.",
    ),
    (
        "maneuvering-attack",
        "Ataque de maniobra",
        "Manual del Jugador",
        "Al impactar, sumás el dado al daño y un aliado puede usar su reacción para "
        "moverse la mitad de su velocidad sin provocar ataques de oportunidad del objetivo.",
    ),
    (
        "menacing-attack",
        "Ataque amenazador",
        "Manual del Jugador",
        "Al impactar, sumás el dado al daño y el objetivo hace salvación de Sabiduría; si "
        "falla, queda asustado de vos hasta el final de tu próximo turno.",
    ),
    (
        "parry",
        "Parada",
        "Manual del Jugador",
        "Con tu reacción, cuando te dañan cuerpo a cuerpo, reducís el daño en el dado más "
        "tu modificador de Destreza.",
    ),
    (
        "precision-attack",
        "Ataque preciso",
        "Manual del Jugador",
        "Al tirar un ataque, antes o después de tirar pero antes del resultado, sumás el "
        "dado a la tirada.",
    ),
    (
        "pushing-attack",
        "Ataque de empuje",
        "Manual del Jugador",
        "Al impactar, sumás el dado al daño y, si el objetivo es Grande o menor y falla "
        "una salvación de Fuerza, lo empujás hasta 15 pies.",
    ),
    (
        "rally",
        "Arenga",
        "Manual del Jugador",
        "Con la acción adicional, un aliado que te oiga gana puntos de golpe temporales "
        "iguales al dado más tu modificador de Carisma.",
    ),
    (
        "riposte",
        "Contraataque",
        "Manual del Jugador",
        "Con tu reacción, cuando alguien falla un ataque cuerpo a cuerpo contra vos, lo "
        "atacás y, si impactás, sumás el dado al daño.",
    ),
    (
        "sweeping-attack",
        "Ataque de barrido",
        "Manual del Jugador",
        "Al impactar cuerpo a cuerpo, otra criatura a 5 pies de vos y del objetivo recibe "
        "el dado de daño si tu tirada le alcanza su CA.",
    ),
    (
        "trip-attack",
        "Derribo",
        "Manual del Jugador",
        "Al impactar, sumás el dado al daño y, si el objetivo es Grande o menor y falla "
        "una salvación de Fuerza, cae derribado.",
    ),
    (
        "ambush",
        "Emboscada",
        "Caldero de Tasha",
        "En una prueba de Sigilo o en la iniciativa, sumás el dado (si no estás incapacitado).",
    ),
    (
        "bait-and-switch",
        "Cambio de lugar",
        "Caldero de Tasha",
        "En tu turno, gastás 5 pies de movimiento para cambiar de lugar con un aliado "
        "dispuesto a 5 pies que no esté incapacitado, sin provocar ataques de oportunidad; uno "
        "de los dos, a tu elección, suma el dado a la CA hasta el comienzo de tu próximo turno.",
    ),
    (
        "brace",
        "Afianzarse",
        "Caldero de Tasha",
        "Con tu reacción, cuando alguien entra en tu alcance, lo atacás y sumás el dado al daño.",
    ),
    (
        "commanding-presence",
        "Presencia imponente",
        "Caldero de Tasha",
        "En una prueba de Intimidación, Interpretación o Persuasión, sumás el dado.",
    ),
    (
        "grappling-strike",
        "Golpe y agarre",
        "Caldero de Tasha",
        "Después de impactar cuerpo a cuerpo, intentás agarrar con la acción adicional y "
        "sumás el dado a la prueba de Atletismo.",
    ),
    (
        "quick-toss",
        "Lanzamiento rápido",
        "Caldero de Tasha",
        "Con la acción adicional, lanzás un arma arrojadiza y, si impacta, sumás el dado al daño.",
    ),
    (
        "tactical-assessment",
        "Evaluación táctica",
        "Caldero de Tasha",
        "En una prueba de Historia, Investigación o Perspicacia, sumás el dado.",
    ),
]


def maniobras() -> list[dict[str, Any]]:
    return [
        {
            "slug": f"maniobra-{s}",
            "nombre": n,
            "tipo": "Maniobra",
            "fuentes": [libro],
            "detalle": f"Maniobra · {libro}",
        }
        for s, n, libro, _ in _MANIOBRAS
    ]


def ficha_maniobra(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    for s, n, libro, texto in _MANIOBRAS:
        if f"maniobra-{s}" == slug:
            return {
                "tipo": "maniobra",
                "slug": slug,
                "nombre": n,
                "subtitulo": "Maniobra del Maestro de batalla",
                "datos": [["Libro", libro], ["Cuesta", "un dado de superioridad"]],
                # En 2014 cada maniobra es un rasgo, con su explicación larga.
                "descripcion": _texto_rasgo(loader, f"maneuver-{s}", "feature")
                or texto + " (Resumen con palabras propias.)",
            }
    return None


def ficha_opcion(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    fila = next((f for f in opciones_de_clase(loader) if f["slug"] == slug), None)
    if slug.startswith(("maniobra-", "maneuver-")):
        return ficha_maniobra(loader, slug.replace("maneuver-", "maniobra-", 1), edicion)
    if fila is None:
        return None
    return {
        "tipo": "opcion",
        "slug": slug,
        "nombre": fila["nombre"],
        "subtitulo": fila["tipo"],
        "datos": [["De", ", ".join(fila["fuentes"])]],
        "descripcion": _texto_rasgo(loader, slug, fila["ref"]),
    }


# --------------------------------------------------------------------------- reglas

# (slug, título, [(tema, texto común, texto 2014, texto 2024)])
_REGLAS: list[tuple[str, str, list[tuple[str, str, str, str]]]] = [
    (
        "tiradas",
        "Tiradas de d20",
        [
            (
                "Cómo se tira",
                "Se tira un d20, se suma el modificador de la característica y, si "
                "corresponde, el bono de competencia y otros bonos. Si el total iguala o "
                "supera la CD (o la CA en un ataque), sale bien.",
                "",
                "",
            ),
            (
                "Ventaja y desventaja",
                "Con ventaja se tiran dos d20 y se usa el más alto; con desventaja, el "
                "más bajo. No se acumulan: si hay de las dos, se anulan y se tira uno solo.",
                "",
                "",
            ),
            (
                "Pruebas de característica",
                "Se piden cuando el resultado de algo es dudoso. Si el personaje es "
                "competente en la habilidad que se usa, suma el bono de competencia.",
                "",
                "",
            ),
            (
                "Tiradas de salvación",
                "Sirven para resistir un peligro: un veneno, un conjuro, una trampa. Cada "
                "clase da competencia en dos salvaciones.",
                "",
                "",
            ),
            (
                "Inspiración",
                "Un premio del DM que se gasta para mejorar una tirada.",
                "Inspiración: se gasta para tener ventaja en una tirada.",
                "Inspiración heroica: se gasta para volver a tirar un dado. Los humanos "
                "la recuperan con cada descanso largo.",
            ),
            (
                "Crítico y pifia",
                "Un 20 natural en un ataque siempre impacta y es crítico: se tiran el "
                "doble de dados de daño. Un 1 natural siempre falla.",
                "",
                "En 2024 el 20 y el 1 automáticos son solo para ataques; las pruebas y "
                "salvaciones no tienen éxito ni fallo automático.",
            ),
        ],
    ),
    (
        "combate",
        "Combate: el turno",
        [
            (
                "Iniciativa",
                "Al empezar el combate todos tiran Destreza (iniciativa) y actúan de "
                "mayor a menor. Una ronda dura unos 6 segundos.",
                "",
                "",
            ),
            (
                "Qué se puede hacer en el turno",
                "Moverse hasta la velocidad, una acción, como mucho una acción adicional "
                "(si algo la da) y una interacción simple con un objeto. Una reacción por "
                "ronda, que se puede usar también en el turno de otro.",
                "",
                "",
            ),
            (
                "Moverse",
                "El movimiento se puede partir antes y después de la acción. El terreno "
                "difícil cuesta el doble. Levantarse de derribado cuesta la mitad de la "
                "velocidad.",
                "",
                "",
            ),
            (
                "Ataque de oportunidad",
                "Cuando un enemigo sale del alcance de una criatura que lo ve, esa "
                "criatura puede usar su reacción para atacarlo cuerpo a cuerpo. "
                "Destrabarse evita este ataque.",
                "",
                "",
            ),
            (
                "Cobertura",
                "Media cobertura da +2 a la CA y a las salvaciones de Destreza; tres "
                "cuartos, +5. Con cobertura total no se puede apuntar directamente.",
                "",
                "",
            ),
            (
                "Atacar sin ver",
                "Atacar a quien no se ve da desventaja; atacar sin que te vean da ventaja.",
                "",
                "",
            ),
        ],
    ),
    (
        "acciones",
        "Combate: las acciones",
        [
            (
                "Atacar",
                "Un ataque con arma o sin armas (más si un rasgo da Ataque adicional).",
                "",
                "",
            ),
            (
                "Lanzar un conjuro",
                "Usar un conjuro con tiempo de lanzamiento de una acción.",
                "",
                "En 2024 se llama Magia, e incluye usar objetos mágicos que piden una acción.",
            ),
            ("Correr", "Se gana movimiento extra igual a la velocidad.", "", ""),
            (
                "Destrabarse",
                "Moverse no provoca ataques de oportunidad hasta el final del turno.",
                "",
                "",
            ),
            (
                "Esquivar",
                "Hasta el próximo turno, los ataques contra vos tienen desventaja y tus "
                "salvaciones de Destreza, ventaja.",
                "",
                "",
            ),
            (
                "Ayudar",
                "Otro tiene ventaja en su próxima prueba o en su próximo ataque contra "
                "un enemigo cercano.",
                "",
                "",
            ),
            ("Esconderse", "Prueba de Destreza (Sigilo) para que no te vean.", "", ""),
            (
                "Preparar",
                "Se elige una acción y qué la dispara; cuando pasa, se hace con la reacción.",
                "",
                "",
            ),
            (
                "Buscar",
                "Prueba de Sabiduría (Percepción) o Inteligencia (Investigación) para "
                "encontrar algo.",
                "",
                "En 2024 están Buscar (Sabiduría) y Estudiar (Inteligencia) por separado.",
            ),
            ("Usar un objeto", "Para un objeto que pide una acción.", "", ""),
            (
                "Influir",
                "",
                "",
                "Solo 2024: convencer o intimidar con una prueba de Carisma o Sabiduría.",
            ),
            (
                "Agarrar y empujar",
                "Para sujetar a alguien o tirarlo al suelo o empujarlo 5 pies.",
                "Reemplaza un ataque: prueba de Atletismo contra Atletismo o Acrobacias del otro.",
                "Es un ataque sin armas: el otro hace una salvación de Fuerza o Destreza.",
            ),
        ],
    ),
    (
        "danio",
        "Daño, curación y muerte",
        [
            (
                "Daño",
                "Se resta de los puntos de golpe. La resistencia divide el daño a la "
                "mitad, la vulnerabilidad lo duplica y la inmunidad lo anula.",
                "",
                "",
            ),
            (
                "Puntos de golpe temporales",
                "Se pierden primero y no se suman entre sí: si recibís otros, te quedás "
                "con los que prefieras.",
                "",
                "",
            ),
            (
                "Caer a 0",
                "Con 0 puntos de golpe se queda inconsciente. Si el daño que sobra iguala "
                "los puntos de golpe máximos, la muerte es instantánea.",
                "",
                "",
            ),
            (
                "Salvaciones contra muerte",
                "En cada turno a 0 se tira un d20: 10 o más es un éxito, menos es un "
                "fallo. Tres éxitos estabilizan; tres fallos, muerte. Un 1 cuenta como "
                "dos fallos y un 20 devuelve 1 punto de golpe. Recibir daño suma un fallo.",
                "",
                "",
            ),
        ],
    ),
    (
        "descansos",
        "Descansos",
        [
            (
                "Descanso corto",
                "Al menos una hora. Se pueden gastar dados de golpe para curarse: cada "
                "dado más el modificador de Constitución.",
                "",
                "",
            ),
            (
                "Descanso largo",
                "Ocho horas, como mucho una por día. Devuelve todos los puntos de golpe "
                "y los espacios de conjuro.",
                "Devuelve la mitad de los dados de golpe totales y baja un nivel de agotamiento.",
                "Devuelve todos los dados de golpe y baja un nivel de agotamiento.",
            ),
        ],
    ),
    (
        "agotamiento",
        "Agotamiento",
        [
            (
                "Cómo funciona",
                "Se acumula por niveles hasta 6; en el nivel 6 el personaje muere.",
                "Cada nivel suma un efecto: 1, desventaja en pruebas; 2, velocidad a la "
                "mitad; 3, desventaja en ataques y salvaciones; 4, puntos de golpe "
                "máximos a la mitad; 5, velocidad 0.",
                "Cada nivel resta 2 a todas las tiradas de d20 y 5 pies a la velocidad.",
            ),
        ],
    ),
    (
        "conjuros",
        "Lanzar conjuros",
        [
            (
                "Espacios de conjuro",
                "Lanzar un conjuro de nivel 1 o más gasta un espacio de ese nivel o "
                "mayor. Usar un espacio más alto suele mejorar el conjuro. Los trucos "
                "no gastan espacios.",
                "",
                "",
            ),
            (
                "Concentración",
                "Solo se puede mantener un conjuro de concentración a la vez. Al recibir "
                "daño se hace una salvación de Constitución con CD 10 o la mitad del "
                "daño (lo que sea mayor); si falla, se pierde.",
                "",
                "En 2024 la CD tiene un tope de 30.",
            ),
            (
                "Componentes",
                "V es hablar, S es mover las manos y M es un material (un canalizador "
                "o una bolsa de componentes reemplaza a los que no tienen precio).",
                "",
                "",
            ),
            (
                "Un conjuro por turno",
                "Si se lanza un conjuro con la acción adicional, la acción solo puede "
                "ser un truco de una acción.",
                "",
                "En 2024: con espacio de conjuro, solo un conjuro por turno.",
            ),
            (
                "Rituales",
                "Los conjuros con la etiqueta ritual se pueden lanzar sin gastar espacio "
                "si se tardan 10 minutos más.",
                "",
                "",
            ),
        ],
    ),
    (
        "entorno",
        "Luz, visión y entorno",
        [
            (
                "Luz",
                "Con luz tenue se tiene desventaja en Percepción con la vista. En la "
                "oscuridad se está como cegado, salvo con visión en la oscuridad (que ve "
                "la oscuridad como luz tenue).",
                "",
                "",
            ),
            (
                "Caídas",
                "1d6 de daño contundente cada 10 pies, hasta 20d6, y se cae derribado.",
                "",
                "",
            ),
            (
                "Saltar",
                "Con carrerilla de 10 pies, en largo se salta tantos pies como la Fuerza "
                "y en alto 3 más el modificador de Fuerza.",
                "",
                "",
            ),
            (
                "Aguantar la respiración",
                "1 más el modificador de Constitución en minutos (mínimo 30 segundos).",
                "",
                "",
            ),
        ],
    ),
    (
        "maestria",
        "Maestría con armas (2024)",
        [
            (
                "Qué es",
                "",
                "No existe en 2014.",
                "Algunas clases eligen armas de las que usan su propiedad de maestría "
                "(derribar, empujar, ralentizar, etc.). Cada arma tiene una.",
            ),
        ],
    ),
]


def lista_reglas(edicion: str) -> list[dict[str, Any]]:
    return [{"slug": s, "nombre": titulo} for s, titulo, _ in _REGLAS]


def ficha_regla(loader: AssetLoader, slug: str, edicion: str = "2014") -> dict[str, Any] | None:
    for s, titulo, temas in _REGLAS:
        if s != slug:
            continue
        filas = []
        for tema, comun, de2014, de2024 in temas:
            propio = de2014 if edicion == "2014" else de2024
            texto = " ".join(t for t in (comun, propio) if t)
            if texto:
                filas.append({"nombre": tema, "descripcion": texto})
        return {
            "tipo": "regla",
            "slug": slug,
            "nombre": titulo,
            "subtitulo": f"Resumen de reglas {edicion}, con palabras propias",
            "secciones": [{"titulo": "Temas", "filas": filas}],
        }
    return None


FICHAS_CONSULTA = {"opcion": ficha_opcion, "regla": ficha_regla, "maniobra": ficha_maniobra}
