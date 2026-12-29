"""El mapa de combate: cuadrícula, paredes, visión, áreas y distancias.

Todo es cálculo puro, sin estado: lo usa ``sala_mapa`` para validar lo que
pide cada persona en el servidor (nadie puede mover, ver ni atacar a mano
desde el navegador).

Coordenadas: las casillas son enteras, ``(x, y)`` con ``(0, 0)`` arriba a la
izquierda. Las paredes van por los bordes de las casillas, de esquina a
esquina (también enteras). Los centros de las casillas caen en ``x + 0.5``.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any, Final

#: Tamaño máximo del mapa, en casillas por lado.
MAX_LADO: Final = 80
MAX_PAREDES: Final = 600
MAX_FICHAS: Final = 80
MAX_ZONAS: Final = 40

#: Qué frena cada tipo de pared: (la vista, el paso).
PAREDES: Final[dict[str, tuple[bool, bool]]] = {
    "pared": (True, True),
    "invisible": (True, True),  # como una pared, pero los jugadores no la ven dibujada
    "vidrio": (False, True),  # se ve a través, no se pasa
    "velo": (True, False),  # cortina o niebla mágica: se pasa, no se ve
    "puerta": (True, True),  # mientras está cerrada
}
#: Paredes que los jugadores no ven dibujadas en su mapa.
OCULTAS: Final = {"invisible"}

#: Clima: nombre y hasta cuántos pies se ve (0 = sin límite). El máster lo puede cambiar.
CLIMAS: Final[dict[str, tuple[str, int]]] = {
    "despejado": ("Despejado", 0),
    "nublado": ("Nublado", 0),
    "lluvia": ("Lluvia", 0),
    "tormenta": ("Tormenta", 60),
    "granizo": ("Granizo", 60),
    "nieve": ("Nieve", 60),
    "ceniza": ("Lluvia de ceniza", 30),
    "niebla": ("Niebla", 30),
}

TAMANOS: Final = {"tiny": 1, "small": 1, "medium": 1, "large": 2, "huge": 3, "gargantuan": 4}

_EPS: Final = 1e-9

Punto = tuple[float, float]


# ── geometría ───────────────────────────────────────────────────────────────


def _orientacion(a: Punto, b: Punto, c: Punto) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _en_segmento(a: Punto, b: Punto, c: Punto) -> bool:
    return (
        min(a[0], b[0]) - _EPS <= c[0] <= max(a[0], b[0]) + _EPS
        and min(a[1], b[1]) - _EPS <= c[1] <= max(a[1], b[1]) + _EPS
    )


def se_cruzan(p1: Punto, p2: Punto, q1: Punto, q2: Punto) -> bool:
    """Si los segmentos se tocan (también en una punta: una esquina tapa)."""
    d1 = _orientacion(q1, q2, p1)
    d2 = _orientacion(q1, q2, p2)
    d3 = _orientacion(p1, p2, q1)
    d4 = _orientacion(p1, p2, q2)
    if ((d1 > _EPS and d2 < -_EPS) or (d1 < -_EPS and d2 > _EPS)) and (
        (d3 > _EPS and d4 < -_EPS) or (d3 < -_EPS and d4 > _EPS)
    ):
        return True
    return (
        (abs(d1) <= _EPS and _en_segmento(q1, q2, p1))
        or (abs(d2) <= _EPS and _en_segmento(q1, q2, p2))
        or (abs(d3) <= _EPS and _en_segmento(p1, p2, q1))
        or (abs(d4) <= _EPS and _en_segmento(p1, p2, q2))
    )


def frena(pared: dict[str, Any], que: str) -> bool:
    """Si la pared frena ``"vista"`` o ``"paso"`` ahora (una puerta abierta, nada)."""
    if pared.get("tipo") == "puerta" and pared.get("abierta"):
        return False
    vista, paso = PAREDES.get(str(pared.get("tipo")), (True, True))
    return vista if que == "vista" else paso


Segmento = tuple[float, float, float, float]


def segmentos(paredes: Iterable[dict[str, Any]], que: str) -> list[Segmento]:
    return [
        (float(p["x1"]), float(p["y1"]), float(p["x2"]), float(p["y2"]))
        for p in paredes
        if frena(p, que)
    ]


def libre(a: Punto, b: Punto, segs: list[Segmento]) -> bool:
    """Si no hay ninguna pared entre ``a`` y ``b``."""
    xmin, xmax = min(a[0], b[0]) - _EPS, max(a[0], b[0]) + _EPS
    ymin, ymax = min(a[1], b[1]) - _EPS, max(a[1], b[1]) + _EPS
    for x1, y1, x2, y2 in segs:
        if max(x1, x2) < xmin or min(x1, x2) > xmax or max(y1, y2) < ymin or min(y1, y2) > ymax:
            continue
        if se_cruzan(a, b, (x1, y1), (x2, y2)):
            return False
    return True


# ── fichas y distancias ─────────────────────────────────────────────────────


def casillas(f: dict[str, Any]) -> list[tuple[int, int]]:
    """Las casillas que ocupa una ficha (una grande ocupa 2×2)."""
    t = max(1, int(f.get("tam", 1)))
    return [(f["x"] + i, f["y"] + j) for i in range(t) for j in range(t)]


def centro(f: dict[str, Any]) -> Punto:
    t = max(1, int(f.get("tam", 1)))
    return (f["x"] + t / 2, f["y"] + t / 2)


def pies_entre_casillas(a: tuple[int, int], b: tuple[int, int], pies: int = 5) -> int:
    """Distancia de 5e en la cuadrícula: cada casilla, también en diagonal, son 5 pies."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1])) * pies


def pies_entre(f: dict[str, Any], g: dict[str, Any], pies: int = 5) -> int:
    """De borde a borde: dos fichas pegadas están a 5 pies."""
    return min(pies_entre_casillas(a, b, pies) for a in casillas(f) for b in casillas(g))


def pies_a_punto(f: dict[str, Any], p: Punto, pies: int = 5) -> int:
    celda = (math.floor(p[0]), math.floor(p[1]))
    return min(pies_entre_casillas(a, celda, pies) for a in casillas(f))


# ── visión ──────────────────────────────────────────────────────────────────


def visibles(
    ojos: list[Punto], cols: int, filas: int, paredes: list[dict[str, Any]], alcance: float = 0
) -> set[tuple[int, int]]:
    """Las casillas que se ven desde alguno de ``ojos``. ``alcance`` en casillas
    (0 = sin límite): con niebla o ceniza no se ve lejos."""
    segs = segmentos(paredes, "vista")
    vistas: set[tuple[int, int]] = set()
    for ojo in ojos:
        for y in range(filas):
            for x in range(cols):
                if (x, y) in vistas:
                    continue
                c = (x + 0.5, y + 0.5)
                if alcance and math.hypot(c[0] - ojo[0], c[1] - ojo[1]) > alcance + 0.5:
                    continue
                if libre(ojo, c, segs):
                    vistas.add((x, y))
    return vistas


def ve_a(
    ojo: dict[str, Any], otro: dict[str, Any], paredes: list[dict[str, Any]], alcance: float = 0
) -> bool:
    """Si una ficha ve alguna casilla de la otra."""
    segs = segmentos(paredes, "vista")
    a = centro(ojo)
    for x, y in casillas(otro):
        c = (x + 0.5, y + 0.5)
        if alcance and math.hypot(c[0] - a[0], c[1] - a[1]) > alcance + 0.5:
            continue
        if libre(a, c, segs):
            return True
    return False


def mascara(vistas: set[tuple[int, int]], cols: int, filas: int) -> str:
    """Las casillas vistas como texto de ``0`` y ``1``, fila por fila."""
    return "".join("1" if (x, y) in vistas else "0" for y in range(filas) for x in range(cols))


# ── áreas de conjuros ───────────────────────────────────────────────────────

#: Abertura del cono de 5e: a cada distancia, tan ancho como largo.
_MEDIO_CONO: Final = math.atan(0.5)


def area(
    forma: str,
    origen: Punto,
    destino: Punto,
    tamano: float,
    ancho: float,
    cols: int,
    filas: int,
) -> set[tuple[int, int]]:
    """Casillas tocadas por un área. Medidas en casillas.

    * ``circulo`` (esfera, cilindro): centro en ``destino``, radio ``tamano``.
    * ``cubo``: centrado en ``destino``, lado ``tamano``.
    * ``cono``: sale de ``origen`` hacia ``destino``, largo ``tamano``.
    * ``linea``: sale de ``origen`` hacia ``destino``, largo ``tamano`` y ancho ``ancho``.
    """
    out: set[tuple[int, int]] = set()
    dx, dy = destino[0] - origen[0], destino[1] - origen[1]
    largo = math.hypot(dx, dy) or 1.0
    ux, uy = dx / largo, dy / largo
    for y in range(filas):
        for x in range(cols):
            cx, cy = x + 0.5, y + 0.5
            if forma == "circulo":
                dentro = math.hypot(cx - destino[0], cy - destino[1]) <= tamano + _EPS
            elif forma == "cubo":
                dentro = (
                    abs(cx - destino[0]) <= tamano / 2 + _EPS
                    and abs(cy - destino[1]) <= tamano / 2 + _EPS
                )
            else:
                vx, vy = cx - origen[0], cy - origen[1]
                t = vx * ux + vy * uy  # cuánto avanza
                lado = abs(vx * uy - vy * ux)  # cuánto se aparta
                if forma == "cono":
                    d = math.hypot(vx, vy)
                    dentro = 0.5 < d <= tamano + 0.5 and math.atan2(lado, t) <= _MEDIO_CONO + 0.02
                else:  # línea
                    dentro = 0 < t <= tamano + _EPS and lado <= max(ancho, 1) / 2 + _EPS
            if dentro:
                out.add((x, y))
    return out


def con_efecto(
    celdas: set[tuple[int, int]], desde: Punto, paredes: list[dict[str, Any]]
) -> set[tuple[int, int]]:
    """Saca las casillas que quedan detrás de una pared sólida (cobertura total)."""
    segs = segmentos(paredes, "paso")
    return {c for c in celdas if libre(desde, (c[0] + 0.5, c[1] + 0.5), segs)}


def forma_de(tipo: str) -> str | None:
    """De los nombres de la base de datos a las cuatro formas del mapa."""
    return {
        "sphere": "circulo",
        "circle": "circulo",
        "cylinder": "circulo",
        "radius": "circulo",
        "cube": "cubo",
        "square": "cubo",
        "rect": "cubo",
        "cone": "cono",
        "line": "linea",
        "ray": "linea",
        "wall": "linea",
    }.get(tipo)


__all__ = [
    "CLIMAS",
    "MAX_FICHAS",
    "MAX_LADO",
    "MAX_PAREDES",
    "MAX_ZONAS",
    "OCULTAS",
    "PAREDES",
    "TAMANOS",
    "area",
    "casillas",
    "centro",
    "con_efecto",
    "forma_de",
    "frena",
    "libre",
    "mascara",
    "pies_a_punto",
    "pies_entre",
    "pies_entre_casillas",
    "se_cruzan",
    "segmentos",
    "ve_a",
    "visibles",
]
