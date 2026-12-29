# ruff: noqa: E501  (descripciones largas en datos)
"""Objetos mágicos 2014 que no están en el SRD 5.1: Guía del Dungeon Master,
Guía de Xanathar para todo, Caldero de Tasha para todo y Eberron.

Las descripciones resumen la mecánica con palabras propias (uso personal, el
repositorio es público). Cuando el objeto da un número fijo (+1 a la CA, +2 a
la CD de conjuros, arma +3…) se guarda como efecto pasivo o como bonificador
mágico del arma o armadura, así se aplica solo al equiparlo.

Ejecutar desde ``packages/dnd5e-srd-data``::

    python -m tools.contenido_2014.objetos
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tools.contenido_2014.base import CANONICAL_2014, _provenance, _review

DMG = "Guía del Dungeon Master (2014)"
XGE = "Guía de Xanathar para todo"
TCE = "Caldero de Tasha para todo"
ERLW = "Eberron: Surgiendo de la Última Guerra"

ITEMS = CANONICAL_2014 / "items"

C, U, R, MR, L, A = "common", "uncommon", "rare", "very_rare", "legendary", "artifact"


def _cambio(key: str, valor: int, mode: int = 2) -> dict[str, Any]:
    return {"key": key, "mode": mode, "priority": None, "value": f"+{valor}"}


def conjuros(n: int) -> list[dict[str, Any]]:
    """+n a las tiradas de ataque de conjuro y a la CD de salvación de conjuros."""
    return [
        _cambio("system.bonuses.msak.attack", n),
        _cambio("system.bonuses.rsak.attack", n),
        _cambio("system.bonuses.spell.dc", n),
    ]


def ca(n: int) -> list[dict[str, Any]]:
    return [_cambio("system.attributes.ac.bonus", n)]


def salvaciones(n: int) -> list[dict[str, Any]]:
    return [_cambio("system.bonuses.abilities.save", n)]


def _rasgo_de_dano(rasgo: str, tipos: tuple[str, ...]) -> list[dict[str, Any]]:
    return [
        {"key": f"system.traits.{rasgo}.value", "mode": 2, "priority": None, "value": t}
        for t in tipos
    ]


def resistencia(*tipos: str) -> list[dict[str, Any]]:
    """Resistencia a esos tipos de daño mientras se lleva puesto."""
    return _rasgo_de_dano("dr", tipos)


def inmunidad(*tipos: str) -> list[dict[str, Any]]:
    """Inmunidad a esos tipos de daño mientras se lleva puesto."""
    return _rasgo_de_dano("di", tipos)


@dataclass
class Objeto:
    slug: str
    name: str
    libro: str
    rareza: str
    descripcion: str
    sintonia: bool = False
    sintonia_con: str | None = None
    efectos: list[dict[str, Any]] = field(default_factory=list)
    # Base de arma o armadura (slug del SRD 5.1) y su bonificador mágico.
    base: str | None = None
    bonus: int = 0
    peso: float = 0.0
    # Armadura que no da desventaja en Sigilo (Piel de bronce fundido).
    sin_desventaja_sigilo: bool = False


def _bases(kind: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(ITEMS.glob("*.json")):
        blob = json.loads(path.read_text(encoding="utf-8"))
        if blob.get("item_kind") != kind or blob.get("magical"):
            continue
        if (blob.get("provenance") or {}).get("source") != "foundry":
            continue
        if kind == "weapon" and blob["slug"] == "unarmed-strike":
            continue
        out[blob["slug"]] = blob
    return out


ESPADAS = ("greatsword", "longsword", "rapier", "scimitar", "shortsword")


CANALIZADORES = ("crystal", "orb", "rod", "sprig-of-mistletoe", "totem", "wand", "yew-wand")


def _armaduras(*categorias: str) -> list[str]:
    # Foundry guarda los canalizadores (varita, orbe…) como armaduras ligeras de CA 10.
    return [
        s
        for s, b in _bases("armor").items()
        if b["armor_category"] in categorias and s not in CANALIZADORES
    ]


def _armas_de_una_mano_cuerpo_a_cuerpo() -> list[str]:
    return [
        s
        for s, b in _bases("weapon").items()
        if b["weapon_category"].endswith("melee")
        and s not in ("lance", "staff", "wooden-staff")
        and "two_handed" not in b["properties"]
        and "two-handed" not in b["properties"]
    ]


def variantes(slug: str, name: str, bases: list[str] | tuple[str, ...], **kw: Any) -> list[Objeto]:
    """Un objeto por base: ``<slug>-<base>`` y "<nombre> (<Base>)"."""
    todas = {**_bases("weapon"), **_bases("armor")}
    return [Objeto(f"{slug}-{b}", f"{name} ({todas[b]['name']})", base=b, **kw) for b in bases]


def mas_n(slug: str, name: str, **kw: Any) -> list[Objeto]:
    """Objetos +1/+2/+3 que suben ataque y CD de conjuros (focos de Tasha, vara del
    pacto…). ``kw['rarezas']`` da la rareza de cada uno."""
    rarezas = kw.pop("rarezas", (U, R, MR))
    desc = kw.pop("descripcion")
    out = []
    for n, rareza in zip((1, 2, 3), rarezas, strict=True):
        extra = kw.get("efectos_por_n")
        efectos = conjuros(n) + (extra(n) if extra else [])
        out.append(
            Objeto(
                f"{slug}-{n}",
                f"{name} +{n}",
                rareza=rareza,
                descripcion=desc.format(n=n),
                efectos=efectos,
                bonus=n if kw.get("base") else 0,
                **{k: v for k, v in kw.items() if k != "efectos_por_n"},
            )
        )
    return out


# --------------------------------------------------------------------------
# Guía del Dungeon Master (2014), fuera del SRD 5.1
# --------------------------------------------------------------------------

_DMG: list[Objeto] = [
    *mas_n(
        "rod-of-the-pact-keeper",
        "Rod of the Pact Keeper (Vara del guardián del pacto)",
        libro=DMG,
        sintonia=True,
        sintonia_con="by a warlock",
        descripcion=(
            "+{n} a las tiradas de ataque de conjuro y a la CD de tus conjuros de "
            "brujo. Una vez por descanso largo, como acción, recuperas un espacio de "
            "Magia del pacto."
        ),
    ),
    Objeto(
        "sentinel-shield",
        "Sentinel Shield (Escudo centinela)",
        DMG,
        U,
        "Escudo. Ventaja en las tiradas de iniciativa y en Sabiduría (Percepción).",
        base="shield",
    ),
    *variantes(
        "sword-of-vengeance",
        "Sword of Vengeance (Espada de la venganza)",
        ESPADAS,
        libro=DMG,
        rareza=U,
        sintonia=True,
        bonus=1,
        descripcion=(
            "Arma +1 maldita: no quieres separarte de ella, tienes desventaja con "
            "otras armas y, si te dañan en combate, puedes tener que atacar a quien "
            "te dañó (salvación de Sabiduría CD 15)."
        ),
    ),
    Objeto(
        "weapon-of-warning",
        "Weapon of Warning (Arma de advertencia)",
        DMG,
        U,
        "Ventaja en iniciativa. Tú y tus aliados a 30 pies no pueden ser sorprendidos "
        "y el arma despierta mágicamente a quien duerma cuando empieza un combate. "
        "Se aplica sobre cualquier arma.",
        sintonia=True,
    ),
    *variantes(
        "mariners-armor",
        "Mariner's Armor (Armadura de marinero)",
        _armaduras("light", "medium", "heavy"),
        libro=DMG,
        rareza=U,
        descripcion=(
            "Velocidad nadando igual a la caminando. Si empiezas tu turno bajo el agua "
            "con 0 PG, subes 60 pies hacia la superficie."
        ),
    ),
    Objeto(
        "gloves-of-thievery",
        "Gloves of Thievery (Guantes de ladrón)",
        DMG,
        U,
        "Invisibles mientras los llevas. +5 a Destreza (Juego de manos) y a las pruebas "
        "de Destreza para abrir cerraduras.",
    ),
    Objeto(
        "cap-of-water-breathing",
        "Cap of Water Breathing (Gorro de respirar bajo el agua)",
        DMG,
        U,
        "Bajo el agua, como acción, creas una burbuja de aire alrededor de la cabeza "
        "que te deja respirar normalmente.",
    ),
    Objeto(
        "driftglobe",
        "Driftglobe (Globo flotante)",
        DMG,
        U,
        "Esfera que lanza luz o luz del día (1/día) y te sigue flotando a 60 pies.",
    ),
    Objeto(
        "saddle-of-the-cavalier",
        "Saddle of the Cavalier (Silla de monta del caballero)",
        DMG,
        U,
        "Montado, no te pueden desmontar contra tu voluntad y los ataques contra tu "
        "montura tienen desventaja.",
    ),
    Objeto(
        "staff-of-the-adder",
        "Staff of the Adder (Bastón de la víbora)",
        DMG,
        U,
        "Como acción adicional, la punta se vuelve una serpiente viva 1 minuto: ataque "
        "cuerpo a cuerpo que hace 1d6 perforante y 3d6 de veneno si falla una salvación "
        "de Constitución CD 15.",
        sintonia=True,
        sintonia_con="by a cleric, druid, or warlock",
    ),
    Objeto(
        "tentacle-rod",
        "Tentacle Rod (Vara tentacular)",
        DMG,
        R,
        "Como acción, tres tentáculos atacan a una criatura a 15 pies (+9, 1d6 "
        "contundente cada uno). Si impactan los tres, la velocidad del objetivo se "
        "reduce a la mitad, tiene desventaja en salvaciones de Destreza y no puede "
        "usar reacciones.",
        sintonia=True,
    ),
    Objeto(
        "rod-of-resurrection",
        "Rod of Resurrection (Vara de la resurrección)",
        DMG,
        L,
        "5 cargas. Como acción: curar (1 carga) o resurrección (5 cargas). Recupera 1 "
        "carga al amanecer.",
        sintonia=True,
        sintonia_con="by a cleric, druid, or paladin",
    ),
    Objeto(
        "cloak-of-invisibility",
        "Cloak of Invisibility (Capa de invisibilidad)",
        DMG,
        L,
        "Al ponerte la capucha quedas invisible. Dura hasta 2 horas, que se gastan de a "
        "minutos y se recuperan con el tiempo sin usarla.",
        sintonia=True,
    ),
    Objeto(
        "elixir-of-health",
        "Elixir of Health (Elixir de salud)",
        DMG,
        R,
        "Cura enfermedades y quita cegado, ensordecido, paralizado y envenenado.",
    ),
    Objeto(
        "potion-of-longevity",
        "Potion of Longevity (Poción de longevidad)",
        DMG,
        MR,
        "Rejuvenece 1d6 + 6 años; cada poción extra tiene 10 % acumulado de envejecerte.",
    ),
    Objeto(
        "potion-of-vitality",
        "Potion of Vitality (Poción de vitalidad)",
        DMG,
        MR,
        "Quita el agotamiento y cura enfermedades y venenos. Durante 24 horas, cada "
        "dado de golpe que gastes cura el máximo.",
    ),
    Objeto(
        "potion-of-fire-breath",
        "Potion of Fire Breath (Poción de aliento de fuego)",
        DMG,
        U,
        "Durante 1 hora, como acción adicional, escupes fuego a una criatura a 30 pies: "
        "4d6 de fuego, salvación de Destreza CD 13 para la mitad. Tres usos.",
    ),
    Objeto(
        "scroll-of-protection",
        "Scroll of Protection (Pergamino de protección)",
        DMG,
        R,
        "Contra un tipo de criatura (aberraciones, bestias, celestiales…): durante 5 "
        "minutos no puede entrar en un círculo de 5 pies alrededor tuyo ni afectar lo "
        "que esté dentro.",
    ),
    *[
        Objeto(
            f"instrument-of-the-bards-{slug}",
            f"Instrument of the Bards ({nombre})",
            DMG,
            rareza,
            "Instrumento de bardo que lanza, una vez al día cada uno, volar, invisibilidad, "
            f"levitar y protección contra el bien y el mal, además de: {conj}. Quien no "
            "sea bardo y lo toque supera Sabiduría CD 15 o recibe 2d4 de daño psíquico.",
            sintonia=True,
            sintonia_con="by a bard",
        )
        for slug, nombre, rareza, conj in (
            (
                "anstruth-harp",
                "Anstruth Harp",
                MR,
                "controlar el clima, curar heridas (5.º), muro de espinas",
            ),
            (
                "canaith-mandolin",
                "Canaith Mandolin",
                R,
                "curar heridas (3.º), disipar magia, protección contra energía (relámpago)",
            ),
            ("cli-lyre", "Cli Lyre", R, "moldear la piedra, muro de fuego, muro de viento"),
            (
                "doss-lute",
                "Doss Lute",
                U,
                "encantar animal, protección contra energía (fuego), protección contra veneno",
            ),
            (
                "fochlucan-bandore",
                "Fochlucan Bandore",
                U,
                "enmarañar, fuego feérico, hablar con los animales, shillelagh",
            ),
            (
                "mac-fuirmidh-cittern",
                "Mac-Fuirmidh Cittern",
                U,
                "curar heridas, nube de oscurecimiento, piel robliza",
            ),
            ("ollamh-harp", "Ollamh Harp", L, "confusión, controlar el clima, tormenta de fuego"),
        )
    ],
    *[
        Objeto(
            f"sword-of-answering-{slug}",
            f"Sword of Answering ({nombre})",
            DMG,
            L,
            "Espada larga +3 sintiente. Cuando una criatura a tu alcance te daña, puedes "
            "usar tu reacción para atacarla con ventaja; el daño ignora inmunidades y "
            "resistencias.",
            sintonia=True,
            sintonia_con=f"by a creature with {alin} alignment",
            base="longsword",
            bonus=3,
        )
        for slug, nombre, alin in (
            ("answerer", "Answerer", "chaotic good"),
            ("back-talker", "Back Talker", "chaotic evil"),
            ("concluder", "Concluder", "lawful neutral"),
            ("last-quip", "Last Quip", "chaotic neutral"),
            ("rebutter", "Rebutter", "neutral good"),
            ("replier", "Replier", "neutral"),
            ("retorter", "Retorter", "lawful good"),
            ("scather", "Scather", "lawful evil"),
            ("squelcher", "Squelcher", "neutral evil"),
        )
    ],
    Objeto(
        "moonblade",
        "Moonblade (Hoja lunar)",
        DMG,
        L,
        "Espada larga élfica sintiente, al menos +1, con una runa por cada portador "
        "anterior que le da propiedades (sube a +2/+3, daño extra, etc.). Solo se "
        "sintoniza con elfos o semielfos neutrales buenos.",
        sintonia=True,
        sintonia_con="by an elf or half-elf of neutral good alignment",
        base="longsword",
        bonus=1,
    ),
    Objeto(
        "blackrazor",
        "Blackrazor (Navaja negra)",
        DMG,
        L,
        "Espadón +3 sintiente que devora almas: al matar a una criatura recibes PG "
        "temporales iguales a sus PG máximos. Resistencia a necrótico y psíquico; "
        "lanza prisa (1/día).",
        sintonia=True,
        sintonia_con="by a creature of non-lawful alignment",
        base="greatsword",
        bonus=3,
    ),
    Objeto(
        "wave",
        "Wave (Ola)",
        DMG,
        L,
        "Tridente +3 consciente. Un crítico hace además necrótico igual a la mitad de los PG máximos del objetivo. Da aire bajo el agua y funciona como cubo de fuerza.",
        sintonia=True,
        sintonia_con="by a creature that worships a god of the sea",
        base="trident",
        bonus=3,
    ),
    Objeto(
        "whelm",
        "Whelm (Abrumadora)",
        DMG,
        L,
        "Martillo de guerra +3 sintiente, arrojadizo (vuelve a tu mano). Hace 1d8 extra "
        "(2d8 a gigantes) al lanzarlo; onda de choque que aturde (1/día).",
        sintonia=True,
        sintonia_con="by a dwarf",
        base="warhammer",
        bonus=3,
    ),
    *variantes(
        "efreeti-chain",
        "Efreeti Chain (Malla de ifrit)",
        ["chain-mail"],
        libro=DMG,
        rareza=L,
        sintonia=True,
        bonus=3,
        efectos=inmunidad("fire"),
        descripcion=(
            "Cota de malla +3. Inmunidad al fuego, entiendes y hablas ígneo y caminas "
            "sobre roca fundida como si fuera suelo firme."
        ),
    ),
    Objeto(
        "potion-of-invulnerability",
        "Poción de invulnerabilidad (Potion of Invulnerability)",
        DMG,
        R,
        "Al beberla, durante 1 minuto tienes resistencia a todo el daño.",
    ),
    Objeto(
        "sending-stones",
        "Piedras mensajeras (Sending Stones)",
        DMG,
        U,
        "Par de piedras. Acción, tocando una: lanzas Recado al portador de la otra. El par "
        "vuelve a funcionar al amanecer siguiente.",
    ),
    Objeto(
        "tome-of-the-stilled-tongue",
        "Tome of the Stilled Tongue (Tomo de la lengua detenida)",
        DMG,
        L,
        "Sirve de libro de conjuros y foco; una vez por día, como acción adicional, lanzas un conjuro del tomo sin gastar espacio.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "axe-of-the-dwarvish-lords",
        "Axe of the Dwarvish Lords (Hacha de los señores enanos)",
        DMG,
        A,
        "Hacha de batalla +3 artefacto. Reúne un cinturón enano, un martillo arrojadizo enano y una espada afilada; lanza conjurar elemental y teletransporte.",
        sintonia=True,
        base="battleaxe",
        bonus=3,
    ),
    Objeto(
        "book-of-exalted-deeds",
        "Book of Exalted Deeds (Libro de las hazañas sublimes)",
        DMG,
        A,
        "Tras estudiarlo: +2 a Sabiduría (máximo 24) y un halo de luz. Los conjuros de "
        "clérigo y paladín mejoran.",
        sintonia=True,
        sintonia_con="by a creature of good alignment",
        efectos=[_cambio("system.abilities.wis.value", 2)],
    ),
    Objeto(
        "book-of-vile-darkness",
        "Book of Vile Darkness (Libro de la oscuridad vil)",
        DMG,
        A,
        "Tras estudiarlo, +2 a una característica (máximo 24) y -2 a otra. Da poderes malignos y exige hacer el mal.",
        sintonia=True,
    ),
    Objeto(
        "eye-of-vecna",
        "Eye of Vecna (Ojo de Vecna)",
        DMG,
        A,
        "Se pone en la cuenca vacía. Visión verdadera, visión en la oscuridad y "
        "conjuros como clarividencia, corona de locura, desintegrar y dominar monstruo.",
        sintonia=True,
    ),
    Objeto(
        "hand-of-vecna",
        "Hand of Vecna (Mano de Vecna)",
        DMG,
        A,
        "Reemplaza tu mano. Fuerza 20, ataque de toque que hace 2d8 de frío y "
        "conjuros como dedo de la muerte, dormir y teletransporte.",
        sintonia=True,
        efectos=[_cambio("system.abilities.str.value", 20, mode=5)],
    ),
    Objeto(
        "sword-of-kas",
        "Sword of Kas (Espada de Kas)",
        DMG,
        A,
        "Espada larga +3 artefacto: crítico con 19-20, +1d10 a la iniciativa y 2d10 extra contra muertos vivientes. Odia a Vecna.",
        sintonia=True,
        base="longsword",
        bonus=3,
    ),
    Objeto(
        "wand-of-orcus",
        "Wand of Orcus (Varita de Orcus)",
        DMG,
        A,
        "Maza +3 con 2d12 necrótico extra y +3 a la CA. Sintonizarse exige Constitución CD 17: si fallas mueres y te levantas como zombi.",
        sintonia=True,
        base="mace",
        bonus=3,
        efectos=ca(3),
    ),
]


# --------------------------------------------------------------------------
# Guía de Xanathar para todo: objetos mágicos comunes
# --------------------------------------------------------------------------

_X = XGE
_XGE: list[Objeto] = [
    *variantes(
        "armor-of-gleaming",
        "Armor of Gleaming (Armadura resplandeciente)",
        _armaduras("medium", "heavy"),
        libro=_X,
        rareza=C,
        descripcion="Nunca se ensucia.",
    ),
    Objeto(
        "bead-of-nourishment",
        "Bead of Nourishment (Cuenta de alimentación)",
        _X,
        C,
        "Al comerla te alimenta un día entero.",
    ),
    Objeto(
        "bead-of-refreshment",
        "Bead of Refreshment (Cuenta de refrescamiento)",
        _X,
        C,
        "Disuelta en líquido, lo vuelve agua potable.",
    ),
    Objeto(
        "boots-of-false-tracks",
        "Boots of False Tracks (Botas de pistas falsas)",
        _X,
        C,
        "Dejan las huellas del tipo de humanoide que elijas.",
    ),
    Objeto(
        "candle-of-the-deep",
        "Candle of the Deep (Vela de las profundidades)",
        _X,
        C,
        "Su llama no se apaga bajo el agua.",
    ),
    *variantes(
        "cast-off-armor",
        "Cast-Off Armor (Armadura desmontable)",
        _armaduras("light", "medium", "heavy"),
        libro=_X,
        rareza=C,
        descripcion="Te la quitas con una acción.",
    ),
    Objeto(
        "charlatans-die",
        "Charlatan's Die (Dado de charlatán)",
        _X,
        C,
        "Eliges el número que sale.",
        sintonia=True,
    ),
    Objeto(
        "cloak-of-billowing",
        "Cloak of Billowing (Capa de hinchazón)",
        _X,
        C,
        "Como acción adicional, flamea de forma dramática.",
    ),
    Objeto(
        "cloak-of-many-fashions",
        "Cloak of Many Fashions (Capa de muchos estilos)",
        _X,
        C,
        "Como acción adicional, cambia su aspecto.",
    ),
    Objeto(
        "clockwork-amulet",
        "Clockwork Amulet (Amuleto de relojería)",
        _X,
        C,
        "Una vez por día, en una tirada de ataque, cuentas el d20 como un 10.",
    ),
    Objeto(
        "clothes-of-mending",
        "Clothes of Mending (Ropa de remendado)",
        _X,
        C,
        "Se arregla sola cada día.",
    ),
    Objeto(
        "dark-shard-amulet",
        "Dark Shard Amulet (Amuleto de esquirla oscura)",
        _X,
        C,
        "Foco de brujo. Una vez por día intentas lanzar un truco de brujo que no "
        "conoces (prueba de Arcanos CD 10).",
        sintonia=True,
        sintonia_con="by a warlock",
    ),
    Objeto(
        "dread-helm",
        "Dread Helm (Yelmo del terror)",
        _X,
        C,
        "Tus ojos brillan rojos a través del visor.",
    ),
    Objeto(
        "ear-horn-of-hearing",
        "Ear Horn of Hearing (Cuerno de la audición)",
        _X,
        C,
        "Anula la sordera mientras lo usas.",
    ),
    Objeto(
        "enduring-spellbook",
        "Enduring Spellbook (Libro duradero)",
        _X,
        C,
        "Libro de conjuros que no se daña con fuego, agua ni el tiempo.",
    ),
    Objeto(
        "ersatz-eye",
        "Ersatz Eye (Ojo de imitación)",
        _X,
        C,
        "Ojo artificial que ve como uno normal.",
        sintonia=True,
    ),
    Objeto(
        "hat-of-vermin",
        "Hat of Vermin (Sombrero de alimañas)",
        _X,
        C,
        "3 cargas: saca un murciélago, rana o rata.",
    ),
    Objeto(
        "hat-of-wizardry",
        "Hat of Wizardry (Sombrero de magia)",
        _X,
        C,
        "Foco de mago. Una vez por día intentas lanzar un truco de mago que no conoces "
        "(prueba de Arcanos CD 10).",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "hewards-handy-spice-pouch",
        "Heward's Handy Spice Pouch (Bolsa práctica de especias de Heward)",
        _X,
        C,
        "10 cargas: saca el condimento que quieras.",
    ),
    Objeto(
        "horn-of-silent-alarm",
        "Horn of Silent Alarm (Cuerno de alarma silenciosa)",
        _X,
        C,
        "4 cargas: un sonido que solo oye una criatura a 600 pies.",
    ),
    Objeto(
        "instrument-of-illusions",
        "Instrument of Illusions (Instrumento de ilusiones)",
        _X,
        C,
        "Al tocarlo crea ilusiones visuales inofensivas.",
        sintonia=True,
    ),
    Objeto(
        "instrument-of-scribing",
        "Instrument of Scribing (Instrumento de escritura)",
        _X,
        C,
        "3 cargas: escribe un mensaje mágico en un objeto.",
        sintonia=True,
    ),
    Objeto(
        "lock-of-trickery",
        "Lock of Trickery (Candado de trucos)",
        _X,
        C,
        "Las pruebas para abrirlo tienen desventaja.",
    ),
    *variantes(
        "moon-touched-sword",
        "Moon-Touched Sword (Espada tocada por la luna)",
        ESPADAS,
        libro=_X,
        rareza=C,
        descripcion="En la oscuridad da luz brillante 15 pies y tenue 15 más. Cuenta como mágica.",
    ),
    Objeto(
        "mystery-key",
        "Mystery Key (Llave misteriosa)",
        _X,
        C,
        "5 % de abrir cualquier cerradura; luego desaparece.",
    ),
    Objeto(
        "orb-of-direction",
        "Orb of Direction (Orbe de dirección)",
        _X,
        C,
        "Te dice dónde está el norte.",
    ),
    Objeto(
        "orb-of-time",
        "Orb of Time (Orbe del tiempo)",
        _X,
        C,
        "Te dice si es mañana, tarde, noche o madrugada.",
    ),
    Objeto(
        "perfume-of-bewitching",
        "Perfume of Bewitching (Perfume de embrujo)",
        _X,
        C,
        "Durante 1 hora, ventaja en Carisma con humanoides de valor de desafío 1 o menor.",
    ),
    Objeto(
        "pipe-of-smoke-monsters",
        "Pipe of Smoke Monsters (Pipa de monstruos de humo)",
        _X,
        C,
        "El humo toma la forma de una criatura.",
    ),
    Objeto(
        "pole-of-angling",
        "Pole of Angling (Vara de pesca)",
        _X,
        C,
        "Palo que se vuelve caña de pescar.",
    ),
    Objeto(
        "pole-of-collapsing",
        "Pole of Collapsing (Vara de colapso)",
        _X,
        C,
        "Palo de 10 pies que se pliega a 1 pie.",
    ),
    Objeto(
        "pot-of-awakening",
        "Pot of Awakening (Maceta del despertar)",
        _X,
        C,
        "El arbusto que plantes se vuelve un arbusto despertado amigable.",
    ),
    Objeto(
        "rope-of-mending",
        "Rope of Mending (Cuerda de remendado)",
        _X,
        C,
        "Cuerda de 50 pies que se repara sola.",
    ),
    Objeto(
        "ruby-of-the-war-mage",
        "Ruby of the War Mage (Rubí del mago guerrero)",
        _X,
        C,
        "Engarzado en un arma, la deja usar como foco de conjuros.",
        sintonia=True,
        sintonia_con="by a spellcaster",
    ),
    Objeto(
        "shield-of-expression",
        "Shield of Expression (Escudo de expresión)",
        _X,
        C,
        "Escudo con una cara que cambia de expresión.",
        base="shield",
    ),
    *variantes(
        "smoldering-armor",
        "Smoldering Armor (Armadura ardiente)",
        _armaduras("light", "medium", "heavy"),
        libro=_X,
        rareza=C,
        descripcion="Echa humo inofensivo.",
    ),
    Objeto(
        "staff-of-adornment",
        "Staff of Adornment (Bastón de adornos)",
        _X,
        C,
        "Hace flotar objetos pequeños sobre la punta.",
    ),
    Objeto(
        "staff-of-birdcalls",
        "Staff of Birdcalls (Bastón de cantos de aves)",
        _X,
        C,
        "10 cargas: imita cantos de aves.",
    ),
    Objeto(
        "staff-of-flowers",
        "Staff of Flowers (Bastón de flores)",
        _X,
        C,
        "10 cargas: hace brotar una flor.",
    ),
    Objeto(
        "talking-doll",
        "Talking Doll (Muñeca parlante)",
        _X,
        C,
        "Repite frases grabadas.",
        sintonia=True,
    ),
    Objeto(
        "tankard-of-sobriety",
        "Tankard of Sobriety (Jarra de la sobriedad)",
        _X,
        C,
        "Lo que bebas de ella no te emborracha.",
    ),
    Objeto(
        "unbreakable-arrow",
        "Unbreakable Arrow (Flecha irrompible)",
        _X,
        C,
        "Flecha que no se rompe salvo en un campo antimagia.",
    ),
    Objeto(
        "veterans-cane",
        "Veteran's Cane (Caña de veterano)",
        _X,
        C,
        "Como acción adicional, se vuelve una espada larga normal.",
    ),
    Objeto(
        "walloping-ammunition",
        "Walloping Ammunition (Munición de embestida)",
        _X,
        C,
        "Al impactar, salvación de Fuerza CD 10 o el objetivo cae derribado.",
    ),
    Objeto(
        "wand-of-conducting",
        "Wand of Conducting (Varita de conducción)",
        _X,
        C,
        "3 cargas: música orquestal.",
    ),
    Objeto(
        "wand-of-pyrotechnics",
        "Wand of Pyrotechnics (Varita de pirotecnia)",
        _X,
        C,
        "7 cargas: fuegos artificiales inofensivos.",
    ),
    Objeto(
        "wand-of-scowls",
        "Wand of Scowls (Varita de ceños fruncidos)",
        _X,
        C,
        "3 cargas: obliga a fruncir el ceño.",
    ),
    Objeto(
        "wand-of-smiles",
        "Wand of Smiles (Varita de sonrisas)",
        _X,
        C,
        "3 cargas: obliga a sonreír.",
    ),
]


# --------------------------------------------------------------------------
# Caldero de Tasha para todo
# --------------------------------------------------------------------------

_T = TCE
_TCE: list[Objeto] = [
    *mas_n(
        "amulet-of-the-devout",
        "Amulet of the Devout (Amuleto del devoto)",
        libro=_T,
        sintonia=True,
        sintonia_con="by a cleric or paladin",
        descripcion=(
            "Símbolo sagrado: +{n} al ataque y CD de conjuros. Una vez por día usas "
            "Canalizar divinidad sin gastar un uso."
        ),
    ),
    *mas_n(
        "arcane-grimoire",
        "Arcane Grimoire (Grimorio arcano)",
        libro=_T,
        sintonia=True,
        sintonia_con="by a wizard",
        descripcion=(
            "Libro de conjuros y foco: +{n} al ataque y CD de conjuros. Con Recuperación "
            "arcana recuperas un nivel de espacio más."
        ),
    ),
    *mas_n(
        "all-purpose-tool",
        "All-Purpose Tool (Herramienta multiusos)",
        libro=_T,
        sintonia=True,
        sintonia_con="by an artificer",
        descripcion=(
            "Se vuelve cualquier herramienta de artesano. Foco: +{n} al ataque y CD de "
            "conjuros. Una vez por día aprendes un truco temporal."
        ),
    ),
    *mas_n(
        "bloodwell-vial",
        "Bloodwell Vial (Vial de reserva de sangre)",
        libro=_T,
        sintonia=True,
        sintonia_con="by a sorcerer",
        descripcion=(
            "Foco: +{n} al ataque y CD de conjuros. Al gastar dados de golpe en un "
            "descanso corto recuperas 5 puntos de hechicería (1/día)."
        ),
    ),
    *mas_n(
        "rhythm-makers-drum",
        "Rhythm-Maker's Drum (Tambor del percusionista)",
        libro=_T,
        sintonia=True,
        sintonia_con="by a bard",
        descripcion=(
            "Foco: +{n} al ataque y CD de conjuros. Una vez por día recuperas un uso de "
            "Inspiración bárdica."
        ),
    ),
    *mas_n(
        "moon-sickle",
        "Moon Sickle (Hoz lunar)",
        libro=_T,
        base="sickle",
        sintonia=True,
        sintonia_con="by a druid or ranger",
        descripcion=(
            "Hoz +{n} que es foco: +{n} al ataque y CD de conjuros. Al curar con un "
            "conjuro sumas 1d4."
        ),
    ),
    Objeto(
        "astral-shard",
        "Astral Shard (Cristal astral)",
        _T,
        R,
        "Foco: tras lanzar un conjuro con él, te teletransportas 30 pies.",
        sintonia=True,
        sintonia_con="by a sorcerer",
    ),
    Objeto(
        "astromancy-archive",
        "Astromancy Archive (Archivo de astromancia)",
        _T,
        R,
        "Libro de conjuros con conjuros de adivinación; 3 cargas: reacción para sumar o restar 1d4 a una tirada de una criatura a 30 pies.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "atlas-of-endless-horizons",
        "Atlas of Endless Horizons (Atlas de horizontes infinitos)",
        _T,
        R,
        "Libro de conjuros con conjuros de conjuración; 3 cargas: reacción para teletransportarte 10 pies al ser impactado.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "cauldron-of-rebirth",
        "Cauldron of Rebirth (Caldero del renacer)",
        _T,
        MR,
        "Foco de druida y brujo. Prepara una poción de curación mayor tras cada descanso largo y puede revivir a un muerto cada 7 días.",
        sintonia=True,
        sintonia_con="by a druid or warlock",
    ),
    Objeto(
        "crook-of-rao",
        "Crook of Rao (Cayado de Rao)",
        _T,
        A,
        "Artefacto que destierra infernales y otros extraplanares.",
        sintonia=True,
    ),
    Objeto(
        "planecallers-codex",
        "Planecaller's Codex (Códice del llamaplanos)",
        _T,
        R,
        "Libro de conjuros con conjuros de conjuración; 3 cargas: la criatura invocada tiene ventaja en sus ataques 1 minuto.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "alchemical-compendium",
        "Alchemical Compendium (Compendio alquímico)",
        _T,
        R,
        "Libro de conjuros con conjuros de transmutación; 3 cargas: convierte un objeto no mágico en otro.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "revelers-concertina",
        "Reveler's Concertina (Concertina del juerguista)",
        _T,
        R,
        "Foco: +2 a la CD de tus conjuros de bardo. Lanza baile irresistible de Otto (1/día).",
        sintonia=True,
        sintonia_con="by a bard",
        efectos=[_cambio("system.bonuses.spell.dc", 2)],
    ),
    Objeto(
        "feywild-shard",
        "Feywild Shard (Cristal del Feywild)",
        _T,
        U,
        "Foco: cuando usas Metamagia puedes tirar en la tabla de magia salvaje.",
        sintonia=True,
        sintonia_con="by a sorcerer",
    ),
    Objeto(
        "elemental-essence-shard",
        "Elemental Essence Shard (Cristal de esencia elemental)",
        _T,
        R,
        "Foco: al usar Metamagia obtienes el efecto de su elemento (vuelo, resistencia, fuego o una ola).",
        sintonia=True,
        sintonia_con="by a sorcerer",
    ),
    Objeto(
        "outer-essence-shard",
        "Outer Essence Shard (Cristal de esencia exterior)",
        _T,
        R,
        "Foco: al usar Metamagia obtienes el efecto de su plano (quitar un estado, dar desventaja, PG temporales o daño necrótico).",
        sintonia=True,
        sintonia_con="by a sorcerer",
    ),
    Objeto(
        "far-realm-shard",
        "Far Realm Shard (Cristal del Reino Lejano)",
        _T,
        R,
        "Foco: al usar Metamagia una criatura sufre 3d6 psíquico y queda asustada.",
        sintonia=True,
        sintonia_con="by a sorcerer",
    ),
    Objeto(
        "shadowfell-shard",
        "Shadowfell Shard (Cristal del Shadowfell)",
        _T,
        R,
        "Foco: al usar Metamagia una criatura tiene desventaja con una característica.",
        sintonia=True,
        sintonia_con="by a sorcerer",
    ),
    Objeto(
        "crystalline-chronicle",
        "Crystalline Chronicle (Crónica cristalina)",
        _T,
        MR,
        "Libro de conjuros de cristal; conoces mano de mago, astilla mental y mensaje. 3 cargas: lanzas un conjuro sin componentes.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "demonomicon-of-iggwilv",
        "Demonomicon of Iggwilv (Demonomicón de Iggwilv)",
        _T,
        A,
        "Artefacto: libro de conjuros con poder sobre los demonios.",
        sintonia=True,
    ),
    Objeto(
        "teeth-of-dahlver-nar",
        "Teeth of Dahlver-Nar (Dientes de Dahlver-Nar)",
        _T,
        A,
        "Artefacto: cada diente implantado da un poder.",
        sintonia=True,
    ),
    Objeto(
        "prosthetic-limb-tce",
        "Prosthetic Limb (Extremidad prostética)",
        _T,
        C,
        "Reemplaza una mano, brazo, pie o pierna y funciona igual que la parte perdida.",
    ),
    Objeto(
        "guardian-emblem",
        "Guardian Emblem (Emblema guardián)",
        _T,
        U,
        "En un escudo o armadura: 3 cargas para convertir un crítico contra un aliado en golpe normal.",
        sintonia=True,
        sintonia_con="by a cleric or paladin",
    ),
    Objeto(
        "devotees-censer",
        "Devotee's Censer (Incensario del devoto)",
        _T,
        R,
        "Mangual que hace 1d8 radiante extra; una vez por día cura 1d4 por turno a los cercanos.",
        sintonia=True,
        sintonia_con="by a cleric or paladin",
        base="flail",
    ),
    Objeto(
        "libram-of-souls-and-flesh",
        "Libram of Souls and Flesh (Libram de almas y carne)",
        _T,
        R,
        "Libro de conjuros de nigromancia; puedes parecer un no muerto.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "lyre-of-building",
        "Lyre of Building (Lira de construcción)",
        _T,
        R,
        "Lanza reparar; reacción para hacer inmune a un objeto; fabricar, mover la tierra, pasamuros o invocar autómata (1/día cada uno).",
        sintonia=True,
        sintonia_con="by a bard",
    ),
    Objeto(
        "natures-mantle",
        "Nature's Mantle (Manto de la naturaleza)",
        _T,
        U,
        "Foco: puedes Esconderte como acción adicional en zonas levemente oscurecidas.",
        sintonia=True,
        sintonia_con="by a druid or ranger",
    ),
    Objeto(
        "heart-weavers-primer",
        "Heart Weaver's Primer (Manual del tejedor de corazones)",
        _T,
        R,
        "Libro de conjuros de encantamiento; impone desventaja en la salvación de un conjuro.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "duplicitous-manuscript",
        "Duplicitous Manuscript (Manuscrito engañoso)",
        _T,
        R,
        "Libro de conjuros de ilusión; 3 cargas: reacción para dar desventaja contra una ilusión tuya.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "baba-yagas-mortar-and-pestle",
        "Baba Yaga's Mortar and Pestle (Mortero y maja de Baba Yaga)",
        _T,
        A,
        "Artefacto: el mortero vuela y la maja muele cualquier cosa.",
        sintonia=True,
    ),
    Objeto(
        "bell-branch",
        "Bell Branch (Rama sonaja)",
        _T,
        R,
        "Foco de druida y brujo. 3 cargas: detecta tipos de criatura a 60 pies o lanza protección contra el bien y el mal.",
        sintonia=True,
        sintonia_con="by a druid or warlock",
    ),
    Objeto(
        "mighty-servant-of-leuk-o",
        "Mighty Servant of Leuk-o (Sirviente poderoso de Leuk-o)",
        _T,
        A,
        "Artefacto: un enorme constructo que se pilota desde dentro.",
        sintonia=True,
    ),
    Objeto(
        "lubas-tarokka-of-souls",
        "Luba's Tarokka of Souls (Tarokka de las almas de Luba)",
        _T,
        A,
        "Artefacto: baraja que lanza conjuros y atrapa almas.",
        sintonia=True,
    ),
    Objeto(
        "absorbing-tattoo",
        "Absorbing Tattoo (Tatuaje absorbente)",
        _T,
        MR,
        "Resistencia a un tipo de daño; una vez por día, inmunidad a ese daño y curación.",
        sintonia=True,
    ),
    Objeto(
        "coiling-grasp-tattoo",
        "Coiling Grasp Tattoo (Tatuaje de agarre enrollado)",
        _T,
        U,
        "Como acción, una criatura a 15 pies supera Fuerza CD 14 o recibe 3d6 de fuerza y queda agarrada.",
        sintonia=True,
    ),
    Objeto(
        "barrier-tattoo",
        "Barrier Tattoo (Tatuaje de barrera)",
        _T,
        U,
        "Sin armadura, tu CA es 12 + Destreza (infrecuente), 15 + Des máx. 2 (raro) o 18 (muy raro).",
        sintonia=True,
    ),
    Objeto(
        "spellwrought-tattoo",
        "Spellwrought Tattoo (Tatuaje de conjuro incrustado)",
        _T,
        C,
        "Lanzas una vez el conjuro que tenga el tatuaje y desaparece.",
    ),
    Objeto(
        "blood-fury-tattoo",
        "Blood Fury Tattoo (Tatuaje de furia sangrienta)",
        _T,
        L,
        "Tus impactos hacen 4d6 necrótico extra y te curan; reacción para atacar con ventaja.",
        sintonia=True,
    ),
    Objeto(
        "eldritch-claw-tattoo",
        "Eldritch Claw Tattoo (Tatuaje de garra sobrenatural)",
        _T,
        U,
        "Tus ataques sin armas son mágicos y +1. Una vez por día, alcance 15 pies y 1d6 de fuerza extra.",
        sintonia=True,
    ),
    Objeto(
        "shadowfell-brand-tattoo",
        "Shadowfell Brand Tattoo (Tatuaje de marca del Shadowfell)",
        _T,
        R,
        "Visión en la oscuridad 60 pies, ventaja en Sigilo y reacción para reducir el daño a la mitad (1/día).",
        sintonia=True,
    ),
    Objeto(
        "masquerade-tattoo",
        "Masquerade Tattoo (Tatuaje de mascarada)",
        _T,
        C,
        "Cambias el dibujo del tatuaje y lanzas disfrazarse una vez por día (CD 13).",
        sintonia=True,
    ),
    Objeto(
        "ghost-step-tattoo",
        "Ghost Step Tattoo (Tatuaje de paso fantasmal)",
        _T,
        MR,
        "3 cargas por día: como acción adicional te vuelves incorpóreo hasta el final de tu siguiente turno.",
        sintonia=True,
    ),
    Objeto(
        "lifewell-tattoo",
        "Lifewell Tattoo (Tatuaje de reserva de vida)",
        _T,
        MR,
        "Resistencia a necrótico; una vez por día, al caer a 0 PG quedas en 1.",
        sintonia=True,
        efectos=resistencia("necrotic"),
    ),
    Objeto(
        "illuminators-tattoo",
        "Illuminator's Tattoo (Tatuaje del iluminador)",
        _T,
        C,
        "Escribes con el dedo sin tinta; una vez por día vuelves invisible un escrito para todos menos para ti y otra criatura.",
        sintonia=True,
    ),
    Objeto(
        "fulminating-treatise",
        "Fulminating Treatise (Tratado fulminante)",
        _T,
        R,
        "Libro de conjuros de evocación; 3 cargas: reacción para hacer 2d6 de fuerza extra y derribar.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
    Objeto(
        "protective-verses",
        "Protective Verses (Versos protectores)",
        _T,
        R,
        "Libro de conjuros de abjuración; 3 cargas: al lanzar abjuración das 2d10 PG temporales a 30 pies.",
        sintonia=True,
        sintonia_con="by a wizard",
    ),
]


# --------------------------------------------------------------------------
# Eberron: Surgiendo de la Última Guerra
# --------------------------------------------------------------------------

_E = ERLW
_ERLW: list[Objeto] = [
    Objeto(
        "keycharm",
        "Keycharm (Amuleto llave)",
        _E,
        C,
        "Vincula hasta tres alarmas, cerraduras arcanas o glifos a la llave. Requiere la Marca de la Protección.",
        sintonia=True,
    ),
    Objeto(
        "living-armor",
        "Living Armor (Armadura viva)",
        _E,
        MR,
        "Simbionte: +1 a la CA y resistencia a necrótico, psíquico y veneno; tras cada descanso largo le das la mitad de tus dados de golpe o sufres cansancio.",
        sintonia=True,
        efectos=[*ca(1), *resistencia("necrotic", "psychic", "poison")],
    ),
    Objeto(
        "arcane-propulsion-arm",
        "Arcane Propulsion Arm (Brazo propulsor arcano)",
        _E,
        MR,
        "Brazo prostético que lanza golpes a distancia (1d8 fuerza, 20/60 pies) y vuelve a tu mano.",
        sintonia=True,
        sintonia_con="by a creature missing a hand or an arm",
    ),
    Objeto(
        "imbued-wood-focus",
        "Imbued Wood Focus (Canalizador de madera imbuido)",
        _E,
        C,
        "Foco de madera de un árbol especial: +1 al daño de un tipo con tus conjuros.",
        sintonia=True,
    ),
    Objeto(
        "kyrzins-ooze",
        "Kyrzin's Ooze (Cieno de Kyrzin)",
        _E,
        MR,
        "Simbionte daelkyr: resistencia al ácido y al veneno y escupe ácido.",
        sintonia=True,
    ),
    Objeto(
        "belashyrras-beholder-crown",
        "Belashyrra's Beholder Crown (Corona contempladora de Belashyrra)",
        _E,
        L,
        "Corona simbionte: ves en la oscuridad 120 pies y 10 cargas para lanzar conjuros de ojo (CD 16).",
        sintonia=True,
    ),
    Objeto(
        "spellshard",
        "Spellshard (Cristal de conjuros)",
        _E,
        C,
        "Dracofragmento con información o conjuros guardados.",
    ),
    Objeto(
        "docent",
        "Docent (Docente)",
        _E,
        R,
        "Compañero consciente para forjados: conoce idiomas y una habilidad, te estabiliza y lanza detectar magia o detectar el bien y el mal.",
        sintonia=True,
        sintonia_con="by a warforged",
    ),
    Objeto(
        "prosthetic-limb",
        "Prosthetic Limb (Extremidad prostética)",
        _E,
        C,
        "Reemplaza una mano, brazo, pie o pierna.",
        sintonia=True,
        sintonia_con="by a creature missing a limb",
    ),
    Objeto(
        "feather-token-erlw",
        "Feather Token (Ficha de pluma)",
        _E,
        C,
        "Al caer, la lanzas para aterrizar suavemente (como caída de pluma).",
    ),
    *variantes(
        "armblade",
        "Armblade (Filo manual)",
        _armas_de_una_mano_cuerpo_a_cuerpo(),
        libro=_E,
        rareza=C,
        sintonia=True,
        sintonia_con="by a warforged",
        descripcion="Arma integrada a tu cuerpo de forjado: no te la pueden quitar.",
    ),
    Objeto(
        "wand-sheath",
        "Wand Sheath (Funda para varitas)",
        _E,
        C,
        "Funda en el brazo de un forjado: la varita no te la quitan y puedes usarla sin sintonía en algunos casos.",
        sintonia=True,
        sintonia_con="by a warforged",
    ),
    Objeto(
        "finders-goggles",
        "Finder's Goggles (Gafas de hallador)",
        _E,
        U,
        "+1d4 a Perspicacia; una vez por día identificas a quien tocó un objeto y lanzas localizar criatura. Requiere la Marca del Hallazgo.",
        sintonia=True,
        sintonia_con="by a creature with the Mark of Finding",
    ),
    Objeto(
        "living-gloves",
        "Living Gloves (Guantes vivos)",
        _E,
        U,
        "Simbionte: doble competencia con Juego de manos, herramientas de ladrón, unas herramientas de artesano o un instrumento.",
        sintonia=True,
    ),
    Objeto(
        "earworm",
        "Earworm (Gusanoído)",
        _E,
        U,
        "Simbionte: hablas el Habla de las Profundidades. 4 cargas: detectar pensamientos (2) o susurros discordantes (1), CD 15.",
        sintonia=True,
    ),
    Objeto(
        "shiftweave", "Shiftweave (Hilo cambiante)", _E, C, "Ropa que cambia entre cinco diseños."
    ),
    Objeto("glamerweave", "Glamerweave (Hilo ilusorio)", _E, C, "Ropa con ilusiones decorativas."),
    Objeto(
        "dyrrns-tentacle-whip",
        "Dyrrn's Tentacle Whip (Látigo tentacular de Dyrrn)",
        _E,
        MR,
        "Látigo simbionte +2: 1d6 psíquico extra y aturde con un 20. Desventaja contra aberraciones.",
        sintonia=True,
        base="whip",
    ),
    Objeto(
        "everbright-lantern",
        "Everbright Lantern (Linterna siemprebrillante)",
        _E,
        C,
        "Linterna que no necesita aceite.",
    ),
    Objeto(
        "orb-of-shielding",
        "Orb of Shielding (Orbe de escudo)",
        _E,
        C,
        "Foco: reacción para reducir en 1d4 el daño del tipo de su material.",
        sintonia=True,
    ),
    Objeto(
        "cleansing-stone", "Cleansing Stone (Piedra limpiadora)", _E, C, "Limpia a quien la toca."
    ),
    Objeto(
        "speaking-stone",
        "Speaking Stone (Piedra parlante)",
        _E,
        MR,
        "Un gnomo con la Marca de la Escritura lanza recado hacia otra piedra parlante.",
    ),
    Objeto(
        "scribes-pen",
        "Scribe's Pen (Pluma de escriba)",
        _E,
        C,
        "Escribe sin tinta en cualquier superficie.",
        sintonia=True,
        sintonia_con="by a creature with the Mark of Scribing",
    ),
    Objeto(
        "ventilating-lungs",
        "Ventilating Lungs (Pulmones de ventilación)",
        _E,
        R,
        "Reemplazan tus pulmones: respiras en cualquier ambiente, ventaja contra gases y ráfaga de viento una vez por día (CD 15).",
        sintonia=True,
    ),
    Objeto(
        "wheel-of-wind-and-water",
        "Wheel of Wind and Water (Rueda de viento y agua)",
        _E,
        U,
        "Timón que mejora la velocidad de un barco o nave aérea.",
    ),
]

TODOS: list[Objeto] = [*_DMG, *_XGE, *_TCE, *_ERLW]


def _documento(o: Objeto) -> dict[str, Any]:
    efectos = (
        [
            {
                "changes": o.efectos,
                "description": "",
                "disabled": False,
                "duration": None,
                "id": hashlib.sha1(o.slug.encode()).hexdigest()[:16],
                "name": o.name,
                "statuses": [],
                "transfer": True,
            }
        ]
        if o.efectos
        else []
    )
    if o.base:
        doc = json.loads((ITEMS / f"{o.base}.json").read_text(encoding="utf-8"))
        doc["magical"] = True
        doc["magical_bonus"] = o.bonus
        doc["cost_gp"] = None
        if o.sin_desventaja_sigilo:
            doc["stealth_disadvantage"] = False
    else:
        doc = {
            "item_kind": "magic_item",
            "activities": [],
            "weight": o.peso,
            "cost_gp": None,
            "uses": None,
        }
    doc.update(
        {
            "slug": o.slug,
            "name": o.name,
            "description": o.descripcion,
            "rarity": o.rareza,
            "requires_attunement": o.sintonia,
            "attunement_constraint": o.sintonia_con,
            "passive_effects": efectos,
            "provenance": _provenance(o.libro),
            "review": _review(o.libro),
        }
    )
    return doc


def escribir_objetos(objetos: list[Objeto]) -> list[Path]:
    from dnd5e_srd_data.schema.item import Armor, MagicItem, Weapon

    modelos = {"weapon": Weapon, "armor": Armor, "magic_item": MagicItem}
    vistos: set[str] = set()
    escritos: list[Path] = []
    for o in objetos:
        if o.slug in vistos:
            raise ValueError(f"objeto repetido: {o.slug}")
        vistos.add(o.slug)
        path = ITEMS / f"{o.slug}.json"
        if path.exists():
            previo = json.loads(path.read_text(encoding="utf-8"))
            if (previo.get("provenance") or {}).get("source") != "homebrew":
                raise ValueError(f"{o.slug} pisaría un objeto del SRD")
        doc = _documento(o)
        modelo = modelos[doc["item_kind"]].model_validate(doc)
        path.write_text(
            json.dumps(modelo.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        escritos.append(path)
    return escritos


def main() -> None:
    escritos = escribir_objetos(TODOS)
    print(f"[objetos-2014] {len(escritos)} objetos escritos")


if __name__ == "__main__":
    main()
