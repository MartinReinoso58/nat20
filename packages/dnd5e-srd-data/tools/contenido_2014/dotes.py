"""Dotes 2014: Manual del Jugador, Guía de Xanathar, Caldero de Tasha y Eberron.

Resúmenes propios de la mecánica (no el texto de los libros). El motor aplica
en combate: Alerta (+5 iniciativa, sin sorpresa), Duro (+2 PG por nivel), Móvil
(+10 pies), Lanzador de guerra (ventaja en concentración), Agarrador, Atacante
salvaje y el -5/+10 de Maestro de armas grandes y Tirador de primera
(``power_attack`` en la intención de ataque), el +1 de las medias dotes
(leído del comienzo de la descripción: ``+1 FUE o DES.``), Resiliente,
Observador, Maestro en armaduras medias, Tirador de primera, Experto en
ballestas, Francotirador de conjuros y Centinela. El resto queda descrito.

Ejecutar desde ``packages/dnd5e-srd-data``:
``python -m tools.contenido_2014.dotes``.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.contenido_2014.base import CANONICAL_2014, _provenance, _review

PHB = "Manual del Jugador (2014)"
XGE = "Guía de Xanathar para todo"
TCE = "Caldero de Tasha para todo"
ERLW = "Eberron: Surgiendo de la Última Guerra"
SCAG = "Guía del Aventurero de la Costa de la Espada"

# (slug, nombre, libro, requisito, descripción)
DOTES: list[tuple[str, str, str, str, str]] = [
    # ── Manual del Jugador ──────────────────────────────────────────────────
    (
        "actor",
        "Actor",
        PHB,
        "",
        "+1 CAR. Ventaja en Engaño e Interpretación al hacerte pasar "
        "por otro; podés imitar voces y sonidos.",
    ),
    (
        "alert",
        "Alert (Alerta)",
        PHB,
        "",
        "+5 a la iniciativa. No podés ser sorprendido "
        "mientras estés consciente. Las criaturas ocultas no tienen ventaja al atacarte.",
    ),
    (
        "athlete",
        "Athlete (Atleta)",
        PHB,
        "",
        "+1 FUE o DES. Levantarte de derribado cuesta "
        "solo 5 pies; trepar no cuesta movimiento extra; saltos con carrerilla de 5 pies.",
    ),
    (
        "charger",
        "Charger (Embestidor)",
        PHB,
        "",
        "Tras usar la acción de Correr, como acción "
        "adicional atacás cuerpo a cuerpo (+5 al daño) o empujás 10 pies, si te moviste 10 pies "
        "en línea recta.",
    ),
    (
        "crossbow-expert",
        "Crossbow Expert (Experto en ballestas)",
        PHB,
        "",
        "Ignorás la "
        "propiedad de recarga de las ballestas; sin desventaja a distancia con enemigos "
        "adyacentes; tras atacar con un arma a una mano, ataque adicional con ballesta de mano.",
    ),
    (
        "defensive-duelist",
        "Defensive Duelist (Duelista defensivo)",
        PHB,
        "DES 13",
        "Reacción: con un arma sutil en la que sos competente, sumás tu competencia a la CA "
        "contra un ataque cuerpo a cuerpo.",
    ),
    (
        "dual-wielder",
        "Dual Wielder (Combatiente con dos armas)",
        PHB,
        "",
        "+1 a la CA "
        "empuñando dos armas cuerpo a cuerpo; podés combatir con dos armas aunque no sean "
        "ligeras; desenvainás o guardás dos armas a la vez.",
    ),
    (
        "dungeon-delver",
        "Dungeon Delver (Explorador de mazmorras)",
        PHB,
        "",
        "Ventaja para "
        "detectar puertas secretas y en salvaciones contra trampas; resistencia al daño de "
        "trampas; viajar a ritmo rápido no te quita 5 a la Percepción pasiva.",
    ),
    (
        "durable",
        "Durable (Resistente)",
        PHB,
        "",
        "+1 CON. Al gastar un dado de golpe, "
        "recuperás como mínimo el doble de tu modificador de CON.",
    ),
    (
        "elemental-adept",
        "Elemental Adept (Adepto elemental)",
        PHB,
        "Lanzar al menos un conjuro",
        "Elegí ácido, frío, fuego, relámpago o trueno: tus conjuros ignoran la "
        "resistencia a ese daño y los 1 de sus dados cuentan como 2. Repetible.",
    ),
    (
        "grappler",
        "Grappler (Agarrador)",
        PHB,
        "FUE 13",
        "Ventaja en los ataques contra una "
        "criatura que tenés agarrada; podés inmovilizarla (ambos quedan apresados).",
    ),
    (
        "great-weapon-master",
        "Great Weapon Master (Maestro de armas grandes)",
        PHB,
        "",
        "Al hacer un crítico o dejar a 0 PG a una criatura con un arma cuerpo a cuerpo, ataque "
        "adicional como acción adicional. Antes de atacar con un arma pesada podés aceptar -5 "
        "al ataque para +10 al daño (power_attack).",
    ),
    (
        "healer",
        "Healer (Sanador)",
        PHB,
        "",
        "Estabilizar con un kit de sanador devuelve 1 PG; "
        "como acción, un uso del kit cura 1d6 + 4 + el máximo de dados de golpe de la criatura "
        "(una vez por descanso por criatura).",
    ),
    (
        "heavily-armored",
        "Heavily Armored (Acorazado)",
        PHB,
        "Competencia con armadura media",
        "+1 FUE. Competencia con armadura pesada.",
    ),
    (
        "heavy-armor-master",
        "Heavy Armor Master (Maestro en armaduras pesadas)",
        PHB,
        "Competencia con armadura pesada",
        "+1 FUE. Con armadura pesada, el daño contundente, "
        "perforante y cortante no mágico se reduce en 3.",
    ),
    (
        "inspiring-leader",
        "Inspiring Leader (Líder inspirador)",
        PHB,
        "CAR 13",
        "Con 10 "
        "minutos de discurso, hasta seis criaturas ganan PG temporales = tu nivel + mod. de CAR.",
    ),
    (
        "keen-mind",
        "Keen Mind (Mente aguda)",
        PHB,
        "",
        "+1 INT. Siempre sabés el norte y las "
        "horas hasta el amanecer; recordás todo lo del último mes.",
    ),
    (
        "lightly-armored",
        "Lightly Armored (Armadura ligera)",
        PHB,
        "",
        "+1 FUE o DES. Competencia con armadura ligera.",
    ),
    (
        "linguist",
        "Linguist (Lingüista)",
        PHB,
        "",
        "+1 INT. Aprendés tres idiomas y podés crear cifrados.",
    ),
    (
        "lucky",
        "Lucky (Afortunado)",
        PHB,
        "",
        "3 puntos de suerte por descanso largo: tirás un "
        "d20 extra en un ataque, prueba o salvación propia, o en un ataque contra vos, y elegís "
        "cuál vale.",
    ),
    (
        "mage-slayer",
        "Mage Slayer (Asesino de magos)",
        PHB,
        "",
        "Reacción: atacás a quien "
        "lanza un conjuro a 5 pies; tus daños le dan desventaja en concentración; ventaja en "
        "salvaciones contra conjuros de criaturas a 5 pies.",
    ),
    (
        "magic-initiate",
        "Magic Initiate (Iniciado en la magia)",
        PHB,
        "",
        "Elegí bardo, "
        "clérigo, druida, hechicero, brujo o mago: dos trucos y un conjuro de nivel 1 de esa "
        "lista, este último una vez por descanso largo sin gastar espacio.",
    ),
    (
        "martial-adept",
        "Martial Adept (Adepto marcial)",
        PHB,
        "",
        "Aprendés dos maniobras del "
        "Maestro de batalla y ganás un dado de superioridad d6 (descanso corto).",
    ),
    (
        "medium-armor-master",
        "Medium Armor Master (Maestro en armaduras medias)",
        PHB,
        "Competencia con armadura media",
        "La armadura media no da desventaja en Sigilo y suma hasta +3 de DES a la CA.",
    ),
    (
        "mobile",
        "Mobile (Móvil)",
        PHB,
        "",
        "+10 pies de velocidad. Correr ignora el terreno "
        "difícil; la criatura que atacás cuerpo a cuerpo no puede hacerte ataques de "
        "oportunidad ese turno.",
    ),
    (
        "moderately-armored",
        "Moderately Armored (Armadura moderada)",
        PHB,
        "Competencia con armadura ligera",
        "+1 FUE o DES. Competencia con armadura media y escudos.",
    ),
    (
        "mounted-combatant",
        "Mounted Combatant (Combatiente montado)",
        PHB,
        "",
        "Montado: "
        "ventaja contra criaturas más pequeñas que tu montura sin montar; podés redirigir "
        "ataques a tu montura; la montura gana evasión.",
    ),
    (
        "observant",
        "Observant (Observador)",
        PHB,
        "",
        "+1 INT o SAB. Leés los labios; +5 a Percepción e Investigación pasivas.",
    ),
    (
        "polearm-master",
        "Polearm Master (Maestro de armas de asta)",
        PHB,
        "",
        "Con alabarda, "
        "guja, bastón o lanza: ataque adicional con el otro extremo (1d4 contundente) como "
        "acción adicional; ataques de oportunidad cuando una criatura entra en tu alcance.",
    ),
    (
        "resilient",
        "Resilient (Tenaz)",
        PHB,
        "",
        "+1 a una característica y competencia en sus salvaciones.",
    ),
    (
        "ritual-caster",
        "Ritual Caster (Lanzador de rituales)",
        PHB,
        "INT o SAB 13",
        "Libro de "
        "rituales con dos conjuros de nivel 1 de una clase; podés añadir más rituales que "
        "encuentres.",
    ),
    (
        "savage-attacker",
        "Savage Attacker (Atacante salvaje)",
        PHB,
        "",
        "Una vez por turno, "
        "volvés a tirar el daño de un arma cuerpo a cuerpo y usás cualquiera de las dos tiradas.",
    ),
    (
        "sentinel",
        "Sentinel (Centinela)",
        PHB,
        "",
        "Tus ataques de oportunidad dejan la "
        "velocidad en 0; Destrabarse no evita tus ataques de oportunidad; reacción para atacar a "
        "quien ataca a otro a 5 pies tuyo.",
    ),
    (
        "sharpshooter",
        "Sharpshooter (Tirador de primera)",
        PHB,
        "",
        "Sin desventaja a "
        "distancia larga; ignorás la cobertura media y tres cuartos; -5 al ataque para +10 al "
        "daño con un arma a distancia (power_attack).",
    ),
    (
        "shield-master",
        "Shield Master (Maestro con escudos)",
        PHB,
        "",
        "Tras Atacar, empujón "
        "con el escudo como acción adicional; sumás el escudo a salvaciones de DES contra un "
        "solo objetivo; reacción para no recibir daño si superás una de DES por la mitad.",
    ),
    (
        "skilled",
        "Skilled (Habilidoso)",
        PHB,
        "",
        "Competencia en tres habilidades o herramientas a elección.",
    ),
    (
        "skulker",
        "Skulker (Acechador)",
        PHB,
        "DES 13",
        "Podés esconderte con oscuridad leve; "
        "fallar un ataque a distancia escondido no revela tu posición; la luz tenue no te da "
        "desventaja en Percepción.",
    ),
    (
        "spell-sniper",
        "Spell Sniper (Francotirador de conjuros)",
        PHB,
        "Lanzar al menos un conjuro",
        "Duplicás el alcance de tus conjuros de ataque; ignorás cobertura media y "
        "tres cuartos; aprendés un truco de ataque.",
    ),
    (
        "tavern-brawler",
        "Tavern Brawler (Camorrista)",
        PHB,
        "",
        "+1 FUE o CON. Competencia "
        "con armas improvisadas; golpe sin armas 1d4; tras impactar sin armas o con arma "
        "improvisada, agarre como acción adicional.",
    ),
    ("tough", "Tough (Duro)", PHB, "", "Tus PG máximos suben 2 por cada nivel."),
    (
        "war-caster",
        "War Caster (Lanzador de guerra)",
        PHB,
        "Lanzar al menos un conjuro",
        "Ventaja en las salvaciones de concentración; componentes somáticos con las manos "
        "ocupadas; un conjuro como ataque de oportunidad.",
    ),
    (
        "weapon-master",
        "Weapon Master (Maestro de armas)",
        PHB,
        "",
        "+1 FUE o DES. Competencia con cuatro armas a elección.",
    ),
    # ── Guía de Xanathar (dotes raciales) ───────────────────────────────────
    (
        "bountiful-luck",
        "Bountiful Luck (Suerte abundante)",
        XGE,
        "Mediano",
        "Reacción: un aliado a 30 pies que saca 1 en un d20 lo vuelve a tirar.",
    ),
    (
        "dragon-fear",
        "Dragon Fear (Miedo dracónico)",
        XGE,
        "Dracónido",
        "+1 FUE, CON o CAR. "
        "En vez de tu aliento, rugido que asusta a criaturas a 30 pies (salvación de SAB).",
    ),
    (
        "dragon-hide",
        "Dragon Hide (Piel de dragón)",
        XGE,
        "Dracónido",
        "+1 FUE, CON o CAR. Sin armadura, CA 13 + DES; garras de 1d4 cortante.",
    ),
    (
        "drow-high-magic",
        "Drow High Magic (Alta magia drow)",
        XGE,
        "Elfo oscuro",
        "Detectar magia a voluntad; levitar y disipar magia una vez por descanso largo.",
    ),
    (
        "dwarven-fortitude",
        "Dwarven Fortitude (Fortaleza enana)",
        XGE,
        "Enano",
        "+1 CON. Al Esquivar, podés gastar un dado de golpe para curarte.",
    ),
    (
        "elven-accuracy",
        "Elven Accuracy (Precisión élfica)",
        XGE,
        "Elfo o semielfo",
        "+1 DES, "
        "INT, SAB o CAR. Con ventaja en un ataque con esas características, volvés a tirar uno "
        "de los dados.",
    ),
    (
        "fade-away",
        "Fade Away (Desvanecerse)",
        XGE,
        "Gnomo",
        "+1 DES o INT. Reacción al "
        "recibir daño: invisible hasta tu próximo turno (descanso corto).",
    ),
    (
        "fey-teleportation",
        "Fey Teleportation (Teletransporte feérico)",
        XGE,
        "Alto elfo",
        "+1 INT o CAR. Aprendés silvano; paso brumoso una vez por descanso corto.",
    ),
    (
        "flames-of-phlegethos",
        "Flames of Phlegethos (Llamas de Flegetos)",
        XGE,
        "Tiefling",
        "+1 INT o CAR. Volvés a tirar los 1 del daño de fuego de tus conjuros; al hacer daño de "
        "fuego te envuelven llamas (1d4 a quien te golpee).",
    ),
    (
        "infernal-constitution",
        "Infernal Constitution (Constitución infernal)",
        XGE,
        "Tiefling",
        "+1 CON. Resistencia al frío y al veneno; ventaja contra envenenado.",
    ),
    (
        "orcish-fury",
        "Orcish Fury (Furia orca)",
        XGE,
        "Semiorco",
        "+1 FUE o CON. Un dado "
        "extra de daño de arma una vez por descanso corto; ataque como reacción al usar "
        "Aguante incansable.",
    ),
    (
        "prodigy",
        "Prodigy (Prodigio)",
        XGE,
        "Semielfo, semiorco o humano",
        "Una habilidad, una herramienta, un idioma y pericia en una habilidad.",
    ),
    (
        "second-chance",
        "Second Chance (Segunda oportunidad)",
        XGE,
        "Mediano",
        "+1 DES, CON o CAR. Reacción: obligás a repetir un ataque que te impacta (descanso corto).",
    ),
    (
        "squat-nimbleness",
        "Squat Nimbleness (Agilidad achaparrada)",
        XGE,
        "Enano o raza pequeña",
        "+1 FUE o DES. +5 pies de velocidad; Acrobacias o Atletismo; ventaja para "
        "escapar de agarres.",
    ),
    (
        "wood-elf-magic",
        "Wood Elf Magic (Magia de elfo de los bosques)",
        XGE,
        "Elfo de los bosques",
        "Un truco de druida; zancada prodigiosa y pasar sin rastro una vez por descanso largo.",
    ),
    # ── Caldero de Tasha ────────────────────────────────────────────────────
    (
        "artificer-initiate",
        "Artificer Initiate (Iniciado artífice)",
        TCE,
        "",
        "Un truco y un "
        "conjuro de nivel 1 de artífice (una vez por descanso largo); competencia con una "
        "herramienta de artesano.",
    ),
    (
        "chef",
        "Chef",
        TCE,
        "",
        "+1 CON o SAB. En un descanso corto, comida que cura 1d8 extra; "
        "golosinas que dan PG temporales.",
    ),
    (
        "crusher",
        "Crusher (Aplastador)",
        TCE,
        "",
        "+1 FUE o CON. Al impactar con daño "
        "contundente movés 5 pies al objetivo una vez por turno; tus críticos contundentes dan "
        "ventaja contra el objetivo.",
    ),
    (
        "eldritch-adept",
        "Eldritch Adept (Adepto sobrenatural)",
        TCE,
        "Lanzar conjuros o Magia del pacto",
        "Aprendés una invocación sobrenatural.",
    ),
    (
        "fey-touched",
        "Fey Touched (Tocado por las hadas)",
        TCE,
        "",
        "+1 INT, SAB o CAR. Paso "
        "brumoso y un conjuro de nivel 1 de adivinación o encantamiento, cada uno una vez por "
        "descanso largo sin espacio.",
    ),
    (
        "fighting-initiate",
        "Fighting Initiate (Iniciado en el combate)",
        TCE,
        "Competencia con un arma marcial",
        "Aprendés un estilo de combate.",
    ),
    (
        "gunner",
        "Gunner (Pistolero)",
        TCE,
        "",
        "+1 DES. Competencia con armas de fuego; "
        "ignorás la recarga; sin desventaja a distancia con enemigos adyacentes.",
    ),
    (
        "metamagic-adept",
        "Metamagic Adept (Adepto en metamagia)",
        TCE,
        "Lanzar conjuros o Magia del pacto",
        "Dos opciones de metamagia y 2 puntos de hechicería por descanso largo.",
    ),
    (
        "piercer",
        "Piercer (Perforador)",
        TCE,
        "",
        "+1 FUE o DES. Una vez por turno, repetís un "
        "dado de daño perforante; tus críticos perforantes suman un dado más.",
    ),
    (
        "poisoner",
        "Poisoner (Envenenador)",
        TCE,
        "",
        "Ignorás la resistencia al veneno; "
        "aplicás veneno como acción adicional; competencia con el kit de envenenador.",
    ),
    (
        "shadow-touched",
        "Shadow Touched (Tocado por las sombras)",
        TCE,
        "",
        "+1 INT, SAB o "
        "CAR. Invisibilidad y un conjuro de nivel 1 de ilusión o nigromancia, una vez por "
        "descanso largo sin espacio.",
    ),
    (
        "skill-expert",
        "Skill Expert (Experto en habilidades)",
        TCE,
        "",
        "+1 a una característica, una habilidad y pericia en una habilidad.",
    ),
    (
        "slasher",
        "Slasher (Cortador)",
        TCE,
        "",
        "+1 FUE o DES. Al impactar con daño cortante "
        "bajás 10 pies la velocidad del objetivo; tus críticos cortantes le dan desventaja en "
        "sus ataques.",
    ),
    (
        "telekinetic",
        "Telekinetic (Telequinético)",
        TCE,
        "",
        "+1 INT, SAB o CAR. Mano de mago "
        "invisible; empujón telequinético de 5 pies como acción adicional (salvación de FUE).",
    ),
    (
        "telepathic",
        "Telepathic (Telépata)",
        TCE,
        "",
        "+1 INT, SAB o CAR. Telepatía a 60 pies; detectar pensamientos una vez por descanso largo.",
    ),
    # ── Eberron ──────────────────────────────────────────────────────────────
    (
        "aberrant-dragonmark",
        "Aberrant Dragonmark (Marca de dragón aberrante)",
        ERLW,
        "Sin marca de dragón",
        "+1 CON. Un truco y un conjuro de nivel 1 de hechicero; al lanzar "
        "este último podés gastar y tirar un dado de golpe: par, PG temporales; impar, ese daño de "
        "fuerza a una criatura al azar a 30 pies (o a vos).",
    ),
    (
        "revenant-blade-eberron",
        "Revenant Blade (Hoja revivida)",
        ERLW,
        "Elfo",
        "+1 FUE o DES. Empuñando a dos manos una cimitarra doble, +1 a la CA, y esa arma "
        "cuenta como sutil en tus manos.",
    ),
    # ── Costa de la Espada ──────────────────────────────────────────────────
    (
        "svirfneblin-magic-scag",
        "Svirfneblin Magic (Magia svirfneblin)",
        SCAG,
        "Gnomo de las profundidades",
        "Indetectable a voluntad sobre vos, sin componente material; ceguera/sordera, contorno "
        "borroso y disfrazarse, una vez cada uno por descanso largo. Aptitud: INT.",
    ),
]

REPETIBLES = frozenset({"elemental-adept"})


def escribir_dotes(
    dotes: list[tuple[str, str, str, str, str]] | None = None,
    categoria: str = "general",
) -> list[Path]:
    """``categoria`` ``epic_boon`` para los dones (Fizban, Theros)."""
    from dnd5e_srd_data.schema.feat import Feat

    destino = CANONICAL_2014 / "feats"
    destino.mkdir(parents=True, exist_ok=True)
    escritos = []
    for slug, name, libro, req, desc in DOTES if dotes is None else dotes:
        feat = Feat.model_validate(
            {
                "slug": slug,
                "name": name,
                "description": desc,
                "category": categoria,
                "prerequisites": [{"requirement": req}] if req else [],
                "repeatable": slug in REPETIBLES,
                "activities": [],
                "provenance": _provenance(libro),
                "review": _review(libro),
            }
        )
        path = destino / f"{slug}.json"
        path.write_text(
            json.dumps(feat.model_dump(mode="json"), indent=2, sort_keys=True), encoding="utf-8"
        )
        escritos.append(path)
    return escritos


def main() -> None:
    print(f"[dotes-2014] {len(escribir_dotes())} dotes")


if __name__ == "__main__":
    main()
