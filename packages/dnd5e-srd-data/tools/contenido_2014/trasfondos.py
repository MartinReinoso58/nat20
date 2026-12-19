"""Trasfondos 2014: Manual del Jugador, Guía del Aventurero de la Costa de la
Espada y Eberron.

En 2014 el trasfondo da competencias (habilidades, herramientas, idiomas) y un
rasgo narrativo; no sube características ni da una dote (eso es de 2024). Las
habilidades "a elección" se anotan en la descripción y se fija la opción más
común. Descripciones con palabras propias, solo mecánicas.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.trasfondos``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from tools.contenido_2014.base import CANONICAL_2014, _provenance, _review

PHB = "Manual del Jugador (2014)"
SCAG = "Guía del Aventurero de la Costa de la Espada"
EBERRON = "Eberron: Surgiendo de la Última Guerra"


@dataclass
class Trasfondo:
    slug: str
    name: str
    libro: str
    skills: list[str]
    rasgo: str
    tools: list[str] = field(default_factory=list)
    idiomas_a_eleccion: int = 0
    notas: str = ""
    # Los trasfondos de Strixhaven sí dan una dote (Iniciado de Strixhaven).
    dote: str = ""


TRASFONDOS = [
    # ── Manual del Jugador ──────────────────────────────────────────────────
    Trasfondo(
        "acolyte",
        "Acolyte (Acólito)",
        PHB,
        ["ins", "rel"],
        "Refugio de los fieles: tu templo y los de tu fe te dan techo, curación y apoyo.",
        idiomas_a_eleccion=2,
    ),
    Trasfondo(
        "charlatan",
        "Charlatan (Charlatán)",
        PHB,
        ["dec", "slt"],
        "Identidad falsa: tenés una segunda identidad con documentos y contactos.",
        tools=["disg", "forg"],
    ),
    Trasfondo(
        "criminal",
        "Criminal",
        PHB,
        ["dec", "ste"],
        "Contacto criminal: alguien de confianza te conecta con una red delictiva. "
        "Variante: Espía.",
        tools=["game:*", "thief"],
    ),
    Trasfondo(
        "entertainer",
        "Entertainer (Artista)",
        PHB,
        ["acr", "prf"],
        "Por demanda popular: conseguís alojamiento y comida a cambio de actuar. "
        "Variante: Gladiador.",
        tools=["disg", "music:*"],
    ),
    Trasfondo(
        "folk-hero",
        "Folk Hero (Héroe del pueblo)",
        PHB,
        ["ani", "sur"],
        "Hospitalidad rústica: la gente común te esconde y te da refugio.",
        tools=["art:*", "vehicle:land"],
    ),
    Trasfondo(
        "guild-artisan",
        "Guild Artisan (Artesano gremial)",
        PHB,
        ["ins", "per"],
        "Membresía del gremio: el gremio te aloja y te respalda. Variante: Mercader gremial.",
        tools=["art:*"],
        idiomas_a_eleccion=1,
    ),
    Trasfondo(
        "hermit",
        "Hermit (Ermitaño)",
        PHB,
        ["med", "rel"],
        "Descubrimiento: en tu retiro descubriste un secreto importante.",
        tools=["herb"],
        idiomas_a_eleccion=1,
    ),
    Trasfondo(
        "noble",
        "Noble",
        PHB,
        ["his", "per"],
        "Posición privilegiada: la alta sociedad te recibe. Variante: Caballero (con séquito).",
        tools=["game:*"],
        idiomas_a_eleccion=1,
    ),
    Trasfondo(
        "outlander",
        "Outlander (Forastero)",
        PHB,
        ["ath", "sur"],
        "Errante: recordás mapas y terrenos y encontrás comida y agua para cinco "
        "personas cada día.",
        tools=["music:*"],
        idiomas_a_eleccion=1,
    ),
    Trasfondo(
        "sage",
        "Sage (Sabio)",
        PHB,
        ["arc", "his"],
        "Investigador: sabés dónde o de quién conseguir un dato que no conocés.",
        idiomas_a_eleccion=2,
    ),
    Trasfondo(
        "sailor",
        "Sailor (Marinero)",
        PHB,
        ["ath", "prc"],
        "Pasaje en barco: conseguís viaje gratis en un barco. Variante: Pirata (Mala reputación).",
        tools=["navg", "vehicle:water"],
    ),
    Trasfondo(
        "soldier",
        "Soldier (Soldado)",
        PHB,
        ["ath", "itm"],
        "Rango militar: los soldados leales a tu antigua organización reconocen tu autoridad.",
        tools=["game:*", "vehicle:land"],
    ),
    Trasfondo(
        "urchin",
        "Urchin (Huérfano)",
        PHB,
        ["slt", "ste"],
        "Secretos de la ciudad: en la ciudad te movés el doble de rápido entre dos puntos.",
        tools=["disg", "thief"],
    ),
    # ── Guía del Aventurero de la Costa de la Espada ────────────────────────
    Trasfondo(
        "city-watch",
        "City Watch (Guardia de la ciudad)",
        SCAG,
        ["ath", "ins"],
        "Ojo de vigilante: encontrás rápido el puesto de guardia y los lugares de mala "
        "fama de una ciudad. Variante: Investigador (Investigación en vez de Atletismo).",
        idiomas_a_eleccion=2,
    ),
    Trasfondo(
        "clan-crafter",
        "Clan Crafter (Artesano de clan)",
        SCAG,
        ["his", "ins"],
        "Respeto del pueblo de la piedra: los enanos te dan alojamiento y comida.",
        tools=["art:*"],
        idiomas_a_eleccion=1,
        notas="El idioma suele ser enano.",
    ),
    Trasfondo(
        "cloistered-scholar",
        "Cloistered Scholar (Erudito enclaustrado)",
        SCAG,
        ["his", "arc"],
        "Acceso a la biblioteca: tenés acceso libre a la biblioteca de tu institución.",
        idiomas_a_eleccion=2,
        notas="Segunda habilidad a elegir entre Arcanos, Naturaleza y Religión.",
    ),
    Trasfondo(
        "courtier",
        "Courtier (Cortesano)",
        SCAG,
        ["ins", "per"],
        "Funcionamiento de la corte: conocés la burocracia de las cortes y gobiernos.",
        idiomas_a_eleccion=2,
    ),
    Trasfondo(
        "faction-agent",
        "Faction Agent (Agente de facción)",
        SCAG,
        ["ins", "per"],
        "Refugio seguro: los agentes de tu facción te dan apoyo y alojamiento.",
        idiomas_a_eleccion=2,
        notas="Segunda habilidad a elegir entre las de INT, SAB o CAR.",
    ),
    Trasfondo(
        "far-traveler",
        "Far Traveler (Viajero lejano)",
        SCAG,
        ["ins", "prc"],
        "Todos los ojos sobre ti: tu origen exótico atrae curiosidad e invitaciones.",
        tools=["music:*"],
        idiomas_a_eleccion=1,
        notas="Herramienta: un instrumento musical o un juego.",
    ),
    Trasfondo(
        "inheritor",
        "Inheritor (Heredero)",
        SCAG,
        ["sur", "arc"],
        "Herencia: tenés un objeto o conocimiento heredado de gran valor.",
        tools=["game:*"],
        idiomas_a_eleccion=1,
        notas="Segunda habilidad entre Arcanos, Historia y Religión; herramienta: un "
        "juego o un instrumento.",
    ),
    Trasfondo(
        "knight-of-the-order",
        "Knight of the Order (Caballero de la orden)",
        SCAG,
        ["per", "rel"],
        "Servicio de caballero: tu orden y sus aliados te dan alojamiento y ayuda.",
        tools=["game:*"],
        idiomas_a_eleccion=1,
        notas="Segunda habilidad entre Arcanos, Historia, Naturaleza y Religión; "
        "herramienta: un juego o un instrumento.",
    ),
    Trasfondo(
        "mercenary-veteran",
        "Mercenary Veteran (Mercenario veterano)",
        SCAG,
        ["ath", "per"],
        "Vida de mercenario: conocés las compañías mercenarias y conseguís trabajo.",
        tools=["game:*", "vehicle:land"],
    ),
    Trasfondo(
        "urban-bounty-hunter",
        "Urban Bounty Hunter (Cazarrecompensas urbano)",
        SCAG,
        ["ins", "ste"],
        "Contacto oculto: tenés acceso a un contacto en los bajos fondos o en la alta sociedad.",
        tools=["game:*", "thief"],
        notas="Dos habilidades entre Engaño, Perspicacia, Persuasión y Sigilo; dos "
        "herramientas entre juego, instrumento y herramientas de ladrón.",
    ),
    Trasfondo(
        "uthgardt-tribe-member",
        "Uthgardt Tribe Member (Miembro de tribu Uthgardt)",
        SCAG,
        ["ath", "sur"],
        "Herencia uthgardt: conocés bien la naturaleza del Norte y las tribus te reciben.",
        tools=["music:*"],
        idiomas_a_eleccion=1,
        notas="Herramienta: un instrumento o unas herramientas de artesano.",
    ),
    Trasfondo(
        "waterdhavian-noble",
        "Waterdhavian Noble (Noble de Aguas Profundas)",
        SCAG,
        ["his", "per"],
        "Comodidades del hogar: en Aguas Profundas y alrededores te reciben como noble.",
        tools=["game:*"],
        idiomas_a_eleccion=1,
        notas="Herramienta: un juego o un instrumento.",
    ),
    # ── Eberron ──────────────────────────────────────────────────────────────
    Trasfondo(
        "house-agent",
        "House Agent (Agente de casa)",
        EBERRON,
        ["inv", "per"],
        "Contactos de la casa: tu casa con marca de dragón te da recursos y ayuda.",
        tools=["art:*"],
        notas="Dos herramientas según la casa a la que servís.",
    ),
]

_SKILL_NAMES = {
    "acr": "Acrobacias",
    "ani": "Trato con animales",
    "arc": "Arcanos",
    "ath": "Atletismo",
    "dec": "Engaño",
    "his": "Historia",
    "ins": "Perspicacia",
    "itm": "Intimidación",
    "inv": "Investigación",
    "med": "Medicina",
    "nat": "Naturaleza",
    "prc": "Percepción",
    "prf": "Interpretación",
    "per": "Persuasión",
    "rel": "Religión",
    "slt": "Juego de manos",
    "ste": "Sigilo",
    "sur": "Supervivencia",
}


def _descripcion(t: Trasfondo) -> str:
    partes = [
        "Habilidades: " + ", ".join(_SKILL_NAMES[s] for s in t.skills) + ".",
    ]
    if t.idiomas_a_eleccion:
        partes.append(f"Idiomas: {t.idiomas_a_eleccion} a elección.")
    partes.append(f"Rasgo: {t.rasgo}")
    if t.notas:
        partes.append(t.notas)
    if t.dote:
        partes.append("No sube características; da la dote indicada.")
    else:
        partes.append("En 2014 el trasfondo no sube características ni da dote.")
    return "\n\n".join(partes)


def escribir_trasfondos(trasfondos: list[Trasfondo]) -> list[Path]:
    from dnd5e_srd_data.schema.background import Background

    destino = CANONICAL_2014 / "backgrounds"
    destino.mkdir(parents=True, exist_ok=True)
    escritos = []
    for t in trasfondos:
        bg = Background.model_validate(
            {
                "slug": t.slug,
                "name": t.name,
                "description": _descripcion(t),
                "ability_options": {"options": [], "cap": 0, "points": 0},
                "skill_proficiencies": t.skills,
                "tool_proficiencies": t.tools,
                "languages": [],
                "starting_feat_slug": t.dote,
                "provenance": _provenance(t.libro),
                "review": _review(t.libro),
            }
        )
        path = destino / f"{t.slug}.json"
        path.write_text(
            json.dumps(bg.model_dump(mode="json"), indent=2, sort_keys=True), encoding="utf-8"
        )
        escritos.append(path)
    return escritos


def main() -> None:
    print(f"[trasfondos-2014] {len(escribir_trasfondos(TRASFONDOS))} trasfondos")


if __name__ == "__main__":
    main()
