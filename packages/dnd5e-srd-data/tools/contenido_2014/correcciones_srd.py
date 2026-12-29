"""Correcciones al corpus 2014 que viene de Foundry (SRD 5.1).

Salen de comparar Nat20 con 5e-database (``tools.comparar_5e_database``) y
revisar cada diferencia contra el Manual de Monstruos, la Guía del Dungeon
Master y el Manual del Jugador. Solo se corrige cuando el libro le da la razón a
5e-database; cuando el libro coincide con Nat20 queda como está (por ejemplo
la escuela de Revivir o la rareza del Bastón de la pitón).

``python -m tools.regen_2014`` las vuelve a aplicar después de regenerar. Se
pueden aplicar solas con ``python -m tools.contenido_2014.correcciones_srd``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CANONICAL_2014 = ROOT / "src" / "dnd5e_srd_data" / "canonical_2014"

#: (carpeta, slug) -> cambios. Un dict anidado cambia solo esas claves.
CORRECCIONES: dict[tuple[str, str], dict[str, Any]] = {
    # Manual de Monstruos 2014
    ("monsters", "specter"): {"movement": {"walk": 0, "fly": 50, "hover": True}},
    ("monsters", "will-o-wisp"): {"movement": {"walk": 0, "fly": 50, "hover": True}},
    ("monsters", "priest"): {"movement": {"walk": 25}},
    ("monsters", "ancient-white-dragon"): {"movement": {"burrow": 40}},
    ("monsters", "young-blue-dragon"): {"movement": {"burrow": 20}},
    ("monsters", "balor"): {"condition_immunities": ["poisoned"]},
    # Guía del Dungeon Master 2014
    ("items", "mirror-of-life-trapping"): {"rarity": "very_rare"},
    ("items", "periapt-of-wound-closure"): {"rarity": "uncommon"},
    ("items", "rod-of-absorption"): {"rarity": "very_rare"},
    ("items", "staff-of-healing"): {"rarity": "rare"},
    # Manual del Jugador 2014: Proyectil mágico crea tres dardos (uno más por
    # cada nivel de espacio por encima del 1) y Rayo abrasador tres rayos (uno
    # más por cada nivel por encima del 2). El corpus traía un solo dardo y
    # los rayos fijos en tres. ``{0: ...}`` cambia la primera actividad.
    ("spells", "magic-missile"): {
        "activities": {0: {"target": {"affects": {"count": "2 + @item.level"}}}}
    },
    ("spells", "scorching-ray"): {
        "activities": {0: {"target": {"affects": {"count": "1 + @item.level"}}}}
    },
    # Duraciones que el corpus dejó sin número.
    ("spells", "magic-circle"): {"duration": {"value": 1}},
    ("spells", "animal-messenger"): {"duration": {"value": 24}},
    # Castigo marcador del SRD (con el nombre de 2024): acción adicional que
    # prepara el próximo golpe. El daño lo suma el motor al golpear, igual que
    # con ``branding-smite``; la actividad no puede dañar al lanzador.
    ("spells", "shining-smite"): {
        "activities": {0: {"activation": {"type": "bonus"}, "damage": {"parts": []}}}
    },
}


def _merge(target: dict[str, Any], changes: dict[str, Any]) -> bool:
    changed = False
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            changed |= _merge(target[key], value)
        elif isinstance(value, dict) and isinstance(target.get(key), list):
            for index, cambios in value.items():
                changed |= _merge(target[key][index], cambios)
        elif target.get(key) != value:
            target[key] = value
            changed = True
    return changed


def aplicar(canonical: Path = CANONICAL_2014) -> list[str]:
    """Aplica las correcciones; devuelve los slugs que cambiaron."""
    cambiados: list[str] = []
    for (carpeta, slug), cambios in CORRECCIONES.items():
        path = canonical / carpeta / f"{slug}.json"
        if not path.is_file():
            raise FileNotFoundError(path)
        blob = json.loads(path.read_text(encoding="utf-8"))
        if _merge(blob, cambios):
            path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")
            cambiados.append(slug)
    return cambiados


if __name__ == "__main__":
    print("corregidos:", ", ".join(aplicar()) or "nada")
