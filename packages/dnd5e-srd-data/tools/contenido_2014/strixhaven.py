"""Strixhaven: un plan de estudios caótico (2021), para el modo 2014.

Raza (buhónido), los cinco trasfondos de facultad (cada uno da la dote
Iniciado de Strixhaven de su facultad), las dotes, los cinco conjuros y los
objetos mágicos del capítulo 2. Las reglas de campus (extraescolares,
trabajos, exámenes, relaciones) quedan resumidas en ``docs/modo-2014.md``:
son de la campaña, no del combate.

Nombres en español como en el libro de Martin (Sapiéntium = Lorehold,
Prismari, Quándrix, Plumargéntum = Silverquill, Flosmarcitus = Witherbloom),
con el original entre paréntesis. Resúmenes propios, no el texto del libro.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.strixhaven``.
"""

from __future__ import annotations

from tools.contenido_2014.base import Rasgo, Raza, escribir_razas
from tools.contenido_2014.conjuros import C, S, escribir_conjuros
from tools.contenido_2014.dotes import escribir_dotes
from tools.contenido_2014.objetos import C as COMUN
from tools.contenido_2014.objetos import L, Objeto, U, escribir_objetos
from tools.contenido_2014.trasfondos import Trasfondo, escribir_trasfondos

SCC = "Strixhaven: un plan de estudios caótico"
ASI_LIBRE = " Características: +2 a una y +1 a otra, o +1 a tres distintas, a elección."

# ── Raza ────────────────────────────────────────────────────────────────────
RAZAS: list[Raza] = [
    Raza(
        "owlin-scc",
        "Buhónido (Owlin)",
        SCC,
        "Pariente lejano de los búhos gigantes del Feywild, con alas y plumas "
        "silenciosas. Mediano o Pequeño (a elección; el motor lo deja Mediano)." + ASI_LIBRE,
        darkvision=120,
        extra_movement={"fly": 30},
        trait_grants=["skills:ste"],
        asi_puntos=3,
        asi_tope=2,
        rasgos=[
            Rasgo(
                "owlin-scc-flight",
                "Vuelo",
                0,
                "Velocidad de vuelo igual a tu velocidad caminando. No la podés "
                "usar con armadura mediana o pesada.",
            ),
            Rasgo(
                "owlin-scc-silent-feathers",
                "Plumas silenciosas",
                0,
                "Competencia en Sigilo.",
            ),
        ],
    ),
]

# ── Dotes ───────────────────────────────────────────────────────────────────
_FACULTADES = [
    # (slug, nombre, original, trucos a elegir, listas del conjuro de nivel 1)
    ("lorehold", "Sapiéntium", "Lorehold", "luz, llama sagrada, taumaturgia", "clérigo o mago"),
    (
        "prismari",
        "Prismari",
        "Prismari",
        "descarga de fuego, prestidigitación, rayo de escarcha",
        "bardo o hechicero",
    ),
    ("quandrix", "Quándrix", "Quandrix", "saber druídico, guía, mano de mago", "druida o mago"),
    (
        "silverquill",
        "Plumargéntum",
        "Silverquill",
        "llama sagrada, taumaturgia, burla dañina",
        "bardo o clérigo",
    ),
    (
        "witherbloom",
        "Flosmarcitus",
        "Witherbloom",
        "toque helado, saber druídico, piedad con los moribundos",
        "druida o mago",
    ),
]

DOTES: list[tuple[str, str, str, str, str]] = [
    *(
        (
            f"strixhaven-initiate-{slug}",
            f"Iniciado de Strixhaven: {nombre} (Strixhaven Initiate, {orig})",
            SCC,
            "",
            f"Facultad {nombre}. Aprendés dos trucos entre {trucos} y un conjuro de "
            f"nivel 1 de la lista de {listas}. El de nivel 1 lo lanzás una vez sin gastar "
            "espacio (recarga en descanso largo) y también con tus espacios. Característica "
            "de lanzamiento: INT, SAB o CAR (a elección al tomar la dote).",
        )
        for slug, nombre, orig, trucos, listas in _FACULTADES
    ),
    (
        "strixhaven-mascot",
        "Mascota de Strixhaven (Strixhaven Mascot)",
        SCC,
        "Nivel 4 e Iniciado de Strixhaven",
        "Lanzás encontrar familiar como ritual y el familiar puede ser la mascota de tu "
        "facultad. Al usar la acción de Atacar podés renunciar a un ataque para que tu "
        "familiar ataque con su reacción. Acción: intercambiás lugar por teletransporte con "
        "tu familiar a 60 pies (1/desc. largo, o gastando un espacio de nivel 2+).",
    ),
]

# ── Trasfondos ──────────────────────────────────────────────────────────────
_CONJUROS_FACULTAD = {
    "lorehold": "comprender idiomas, identificar; conocimiento prestado, localizar objeto; "
    "hablar con los muertos, espíritus guardianes; ojo arcano, moldear la piedra; "
    "golpe flamígero, conocer las leyendas",
    "prismari": "orbe cromático, ola atronadora; esfera de llamas, paseo cinético; acelerar, "
    "caminar sobre el agua; libertad de movimiento, muro de fuego; cono de frío, "
    "conjurar elemental",
    "quandrix": "enmarañar, saeta guiada; agrandar/reducir, vórtice deformador; aura de "
    "vitalidad, acelerar; controlar agua, libertad de movimiento; círculo de poder, "
    "pasamuros",
    "silverquill": "susurros disonantes, púas plateadas; calmar emociones, oscuridad; "
    "señal de esperanza, luz del día; compulsión, confusión; dominar persona, "
    "vínculo telepático de Rary",
    "witherbloom": "curar heridas, infligir heridas; restablecimiento menor, marchitar y "
    "florecer; revivir, toque vampírico; marchitar, custodia contra la muerte; caparazón "
    "antivida, restablecimiento mayor",
}


def _trasfondo(slug: str, nombre: str, orig: str, skills: list[str], **kw: object) -> Trasfondo:
    return Trasfondo(
        f"{slug}-student",
        f"Estudiante de {nombre} ({orig} Student)",
        SCC,
        skills,
        f"Dote Iniciado de Strixhaven ({nombre}). Si tenés Lanzamiento de conjuros o Magia "
        f"del pacto, sumás a tu lista de clase (niveles 1 a 5): {_CONJUROS_FACULTAD[slug]}.",
        dote=f"strixhaven-initiate-{slug}",
        **kw,  # type: ignore[arg-type]
    )


TRASFONDOS: list[Trasfondo] = [
    _trasfondo("lorehold", "Sapiéntium", "Lorehold", ["his", "rel"], idiomas_a_eleccion=2),
    _trasfondo(
        "prismari",
        "Prismari",
        "Prismari",
        ["acr", "prf"],
        tools=["music:*"],
        idiomas_a_eleccion=1,
        notas="Herramienta: un instrumento musical o herramientas de artesano.",
    ),
    _trasfondo(
        "quandrix", "Quándrix", "Quandrix", ["arc", "nat"], tools=["art:*"], idiomas_a_eleccion=1
    ),
    _trasfondo("silverquill", "Plumargéntum", "Silverquill", ["itm", "per"], idiomas_a_eleccion=2),
    _trasfondo(
        "witherbloom",
        "Flosmarcitus",
        "Witherbloom",
        ["nat", "sur"],
        tools=["herb"],
        idiomas_a_eleccion=1,
    ),
]

# ── Conjuros ────────────────────────────────────────────────────────────────
CONJUROS = [
    C(
        "borrowed-knowledge",
        "Conocimiento prestado (Borrowed Knowledge)",
        SCC,
        2,
        "div",
        "a",
        "self",
        "VSM",
        "1h",
        "Elegís una habilidad en la que no seas competente: sos competente en ella mientras "
        "dure. Termina si lo volvés a lanzar. Bardo, brujo, clérigo, mago.",
    ),
    C(
        "kinetic-jaunt",
        "Paseo cinético (Kinetic Jaunt)",
        SCC,
        2,
        "trans",
        "b",
        "self",
        "S",
        "1m",
        "+10 pies de velocidad caminando, no provocás ataques de oportunidad y atravesás "
        "criaturas sin terreno difícil; si terminás el turno dentro de otra, volvés al último "
        "espacio libre y recibís 1d8 de fuerza. Artífice, bardo, hechicero, mago.",
        conc=True,
    ),
    C(
        "silvery-barbs",
        "Púas plateadas (Silvery Barbs)",
        SCC,
        1,
        "ench",
        "r",
        60,
        "V",
        "i",
        "Reacción cuando una criatura a 60 pies acierta un ataque o supera una prueba o "
        "salvación: la repite y se queda con el resultado más bajo. Otra criatura que elijas "
        "(vos incluido) tiene ventaja en su siguiente ataque, prueba o salvación dentro de 1 "
        "minuto. Bardo, hechicero, mago.",
    ),
    C(
        "vortex-warp",
        "Vórtice deformador (Vortex Warp)",
        SCC,
        2,
        "conj",
        "a",
        90,
        "VS",
        "i",
        "Una criatura que veas hace CON (puede fallar a propósito) o la teletransportás a un "
        "espacio libre a la vista dentro del alcance, sobre una superficie que la sostenga. "
        "+30 pies de alcance por nivel de espacio sobre 2. Artífice, hechicero, mago.",
        S("con"),
    ),
    C(
        "wither-and-bloom",
        "Marchitar y florecer (Wither and Bloom)",
        SCC,
        2,
        "necro",
        "a",
        60,
        "VSM",
        "i",
        "Esfera de 10 pies: las criaturas que elijas hacen CON, 2d6 necrótico (mitad si "
        "salvan). Una criatura del área puede gastar un dado de golpe y curarse lo que saque "
        "más tu modificador de lanzamiento. +1d6 y +1 dado de golpe por nivel sobre 2. "
        "Druida, hechicero, mago.",
        S("con", "2d6", "necrotic", "half", ("sphere", 10), 1),
    ),
]

# ── Objetos mágicos ─────────────────────────────────────────────────────────
_MANUAL = (
    "3 cargas (recupera 1d3 al amanecer). Con el tomo en la mano, gastás 1 carga para "
    "sumar 1d4 a una prueba de {pruebas} después de tirar. Si lo estudiás al terminar un "
    "descanso largo, elegís un conjuro de nivel 1 de la lista de {listas} y podés lanzarlo "
    "una vez sin espacio antes del próximo descanso largo (INT, SAB o CAR a elección)."
)
_MANUALES = [
    ("lorehold", "Sapiéntium", "Lorehold", "Historia o Religión", "clérigo o mago"),
    ("prismari", "Prismari", "Prismari", "Interpretación o Acrobacias", "bardo o hechicero"),
    ("quandrix", "Quándrix", "Quandrix", "Arcanos o Naturaleza", "druida o mago"),
    ("silverquill", "Plumargéntum", "Silverquill", "Intimidación o Persuasión", "bardo o clérigo"),
    ("witherbloom", "Flosmarcitus", "Witherbloom", "Naturaleza o Supervivencia", "druida o mago"),
]

OBJETOS: list[Objeto] = [
    Objeto(
        "cuddly-strixhaven-mascot",
        "Adorable mascota de Strixhaven (Cuddly Strixhaven Mascot)",
        SCC,
        COMUN,
        "Peluche que se queda pegado a tu brazo u hombro 1 hora. Al salvar contra asustado "
        "podés darte ventaja; si salvás, no lo usás así hasta un descanso largo.",
    ),
    Objeto(
        "strixhaven-pennant",
        "Banderín de Strixhaven (Strixhaven Pennant)",
        SCC,
        COMUN,
        "Al agitarlo brilla: luz brillante 10 pies y tenue 10 más.",
    ),
    Objeto(
        "bottle-of-boundless-coffee",
        "Botella de café ilimitado (Bottle of Boundless Coffee)",
        SCC,
        COMUN,
        "Da café caliente sin fin; con un 1 en un d20 al beber, deja de dar café 1 hora.",
    ),
    Objeto(
        "orb-of-murgaxor",
        "Orbe de Murgaxor (Murgaxor's Orb)",
        SCC,
        L,
        "Objeto inteligente caótico maligno (INT 20, SAB 16, CAR 16). Puede lanzar Sugestión "
        "(CD 17) por su cuenta. A los humanoides que tocas mientras lo sostienes los maldice si "
        "fallan una salvación de SAB CD 10, y puede desmayarlos o darles visiones de terror.",
        sintonia=True,
    ),
    Objeto(
        "masquerade-charm",
        "Amuleto de máscara (Masquerade Charm)",
        SCC,
        COMUN,
        "Acción: lanzas Disfrazarse (CD 13 para descubrirlo) durante 1 hora o 6 horas, a tu "
        "elección. Vuelve a funcionar al siguiente atardecer.",
    ),
    *(
        Objeto(
            f"{slug}-primer",
            f"Manual de {nombre} ({orig} Primer)",
            SCC,
            U,
            _MANUAL.format(pruebas=pruebas, listas=listas),
            sintonia=True,
            sintonia_con="by a spellcaster",
        )
        for slug, nombre, orig, pruebas, listas in _MANUALES
    ),
]


def main() -> None:
    print(f"[strixhaven] {len(escribir_razas(RAZAS))} archivos de raza")
    print(f"[strixhaven] {len(escribir_dotes(DOTES))} dotes")
    print(f"[strixhaven] {len(escribir_trasfondos(TRASFONDOS))} trasfondos")
    print(f"[strixhaven] {len(escribir_conjuros(CONJUROS))} conjuros")
    print(f"[strixhaven] {len(escribir_objetos(OBJETOS))} objetos")


if __name__ == "__main__":
    main()
