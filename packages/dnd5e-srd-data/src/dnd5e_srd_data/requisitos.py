"""Requisitos de las opciones de clase de 2014: qué hay que cumplir para
aprender cada invocación del brujo o infusión del artífice.

El nivel que pide un requisito es el de la clase, no el del personaje. Una
opción que no está en la tabla no pide nada. Es un dato para mostrar y para
filtrar elecciones nuevas: el motor no rechaza a quien ya tiene la opción, así
los personajes guardados siguen andando.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from typing import Final

_NOMBRES_PACTO: Final = {
    "pact-of-the-blade": "Pacto del Filo",
    "pact-of-the-chain": "Pacto de la Cadena",
    "pact-of-the-tome": "Pacto del Grimorio",
    "pact-of-the-talisman": "Pacto del Talismán",
}
_NOMBRES_CLASE: Final = {"warlock": "brujo", "artificer": "artífice"}


@dataclass(frozen=True)
class Requisito:
    """Lo que pide una opción. ``pacto`` es el slug del don del pacto, ``truco``
    el slug de un truco que hay que conocer y ``otro`` una condición escrita que
    no se puede comprobar sola."""

    clase: str = "warlock"
    nivel: int = 0
    pacto: str = ""
    truco: str = ""
    otro: str = ""

    @property
    def texto(self) -> str:
        """El requisito en una frase corta, sin punto final."""
        partes = []
        if self.nivel:
            partes.append(f"nivel {self.nivel} de {_NOMBRES_CLASE[self.clase]}")
        if self.pacto:
            partes.append(_NOMBRES_PACTO[self.pacto])
        if self.truco:
            partes.append("el truco descarga sobrenatural")
        if self.otro:
            partes.append(self.otro)
        return " y ".join(partes)

    def cumplido(
        self, nivel_clase: int, elegidas: Collection[str], trucos: Collection[str]
    ) -> bool:
        """Si lo cumple quien tiene ``nivel_clase`` niveles en la clase, eligió
        las opciones ``elegidas`` y conoce ``trucos``. ``otro`` no se mira."""
        return (
            nivel_clase >= self.nivel
            and (not self.pacto or self.pacto in elegidas)
            and (not self.truco or self.truco in trucos)
        )


def _r(nivel: int = 0, pacto: str = "", otro: str = "") -> Requisito:
    return Requisito(nivel=nivel, pacto=f"pact-of-the-{pacto}" if pacto else "", otro=otro)


_DESCARGA: Final = Requisito(truco="eldritch-blast")
_MALDICION: Final = "el conjuro maleficio o un rasgo de brujo que maldiga"


def _artifice(nivel: int) -> Requisito:
    return Requisito(clase="artificer", nivel=nivel)


REQUISITOS_2014: Final[dict[str, Requisito]] = {
    # Manual del Jugador
    "agonizing-blast": _DESCARGA,
    "ascendant-step": _r(9),
    "bewitching-whispers": _r(7),
    "book-of-ancient-secrets": _r(pacto="tome"),
    "chains-of-carceri": _r(15, "chain"),
    "dreadful-word": _r(7),
    "eldritch-spear": _DESCARGA,
    "lifedrinker": _r(12, "blade"),
    "master-of-myriad-forms": _r(15),
    "minions-of-chaos": _r(9),
    "mire-the-mind": _r(5),
    "one-with-shadows": _r(5),
    "otherworldly-leap": _r(9),
    "repelling-blast": _DESCARGA,
    "sculptor-of-flesh": _r(7),
    "sign-of-ill-omen": _r(5),
    "thirsting-blade": _r(5, "blade"),
    "visions-of-distant-realms": _r(15),
    "voice-of-the-chain-master": _r(pacto="chain"),
    "whispers-of-the-grave": _r(9),
    "witch-sight": _r(15),
    # Guía de Xanathar
    "aspect-of-the-moon": _r(pacto="tome"),
    "cloak-of-flies": _r(5),
    "eldritch-smite": _r(5, "blade"),
    "ghostly-gaze": _r(7),
    "gift-of-the-depths": _r(5),
    "gift-of-the-ever-living-ones": _r(pacto="chain"),
    "grasp-of-hadar": _DESCARGA,
    "improved-pact-weapon": _r(pacto="blade"),
    "lance-of-lethargy": _DESCARGA,
    "maddening-hex": _r(5, otro=_MALDICION),
    "relentless-hex": _r(7, otro=_MALDICION),
    "shroud-of-shadow": _r(15),
    "tomb-of-levistus": _r(5),
    "tricksters-escape": _r(7),
    # Caldero de Tasha
    "bond-of-the-talisman": _r(12, "talisman"),
    "far-scribe": _r(5, "tome"),
    "gift-of-the-protectors": _r(9, "tome"),
    "investment-of-the-chain-master": _r(pacto="chain"),
    "protection-of-the-talisman": _r(7, "talisman"),
    "rebuke-of-the-talisman": _r(pacto="talisman"),
    "undying-servitude": _r(5),
    "infusion-arcane-propulsion-armor": _artifice(14),
    "infusion-boots-of-the-winding-path": _artifice(6),
    "infusion-helm-of-awareness": _artifice(10),
    "infusion-radiant-weapon": _artifice(6),
    "infusion-repulsion-shield": _artifice(6),
    "infusion-resistant-armor": _artifice(6),
    "infusion-spell-refueling-ring": _artifice(6),
}


def requisito(edicion: str, slug: str) -> Requisito | None:
    """El requisito de ``slug`` (``None`` si no pide nada o no es de 2014)."""
    return REQUISITOS_2014.get(slug) if edicion == "2014" else None


__all__ = ["REQUISITOS_2014", "Requisito", "requisito"]
