"""Genera ``nombres_es.json``: el nombre en español de cada entrada del SRD.

Toma solo los **nombres** (no las descripciones) de la traducción al español
del SRD para Foundry VTT de Juan J. Fernández y colaboradores
(https://github.com/ravanno/ravanno-dnd5e-es, licencia MIT) y los une con los
slugs de Nat20 por el nombre en inglés. Sirve para mostrar la interfaz en
español; el motor sigue usando los slugs en inglés.

Uso, desde ``packages/dnd5e-srd-data``:

    git clone --depth 1 https://github.com/ravanno/ravanno-dnd5e-es.git /tmp/ravanno
    python -m tools.nombres_es /tmp/ravanno
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "dnd5e_srd_data"
OUT = DATA / "nombres_es.json"

#: carpeta de Nat20 -> packs de la traducción que la cubren.
_PACKS: dict[str, tuple[str, ...]] = {
    "spells": ("spells",),
    "monsters": ("monsters",),
    "items": ("items", "tradegoods"),
    "classes": ("classes",),
    "subclasses": ("subclasses",),
    "species": ("races",),
    "features": ("classfeatures", "races", "monsterfeatures"),
    "backgrounds": ("backgrounds",),
}

_LANG_KEYS: dict[str, dict[str, str]] = {
    "conditions": {
        "blinded": "ConBlinded",
        "charmed": "ConCharmed",
        "deafened": "ConDeafened",
        "exhaustion": "ConExhaustion",
        "frightened": "ConFrightened",
        "grappled": "ConGrappled",
        "incapacitated": "ConIncapacitated",
        "invisible": "ConInvisible",
        "paralyzed": "ConParalyzed",
        "petrified": "ConPetrified",
        "poisoned": "ConPoisoned",
        "prone": "ConProne",
        "restrained": "ConRestrained",
        "stunned": "ConStunned",
        "unconscious": "ConUnconscious",
    },
    "skills": {
        "acrobatics": "SkillAcr",
        "animal_handling": "SkillAni",
        "arcana": "SkillArc",
        "athletics": "SkillAth",
        "deception": "SkillDec",
        "history": "SkillHis",
        "insight": "SkillIns",
        "intimidation": "SkillItm",
        "investigation": "SkillInv",
        "medicine": "SkillMed",
        "nature": "SkillNat",
        "perception": "SkillPrc",
        "performance": "SkillPrf",
        "persuasion": "SkillPer",
        "religion": "SkillRel",
        "sleight_of_hand": "SkillSlt",
        "stealth": "SkillSte",
        "survival": "SkillSur",
    },
    "abilities": {
        "str": "AbilityStr",
        "dex": "AbilityDex",
        "con": "AbilityCon",
        "int": "AbilityInt",
        "wis": "AbilityWis",
        "cha": "AbilityCha",
    },
}

#: Abreviaturas de la interfaz de Foundry que conviene escribir completas.
_COMPLETAR = {"Conoc. arcano": "Conocimiento Arcano"}

_DAMAGE_TYPES = {
    "acid": "ácido",
    "bludgeoning": "contundente",
    "cold": "frío",
    "fire": "fuego",
    "force": "fuerza",
    "lightning": "relámpago",
    "necrotic": "necrótico",
    "piercing": "perforante",
    "poison": "veneno",
    "psychic": "psíquico",
    "radiant": "radiante",
    "slashing": "cortante",
    "thunder": "trueno",
}


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def _translations(base: Path, packs: tuple[str, ...]) -> dict[str, str]:
    out: dict[str, str] = {}
    for pack in packs:
        path = base / "compendium" / f"dnd5e.{pack}.json"
        entries = json.loads(path.read_text(encoding="utf-8")).get("entries", {})
        for english, value in entries.items():
            name = value.get("name") if isinstance(value, dict) else value
            if isinstance(name, str) and name.strip():
                out.setdefault(_norm(english), name.strip())
    return out


def generar(base: Path) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for folder, packs in _PACKS.items():
        names = _translations(base, packs)
        mapping: dict[str, str] = {}
        for corpus in ("canonical_2014", "canonical"):
            for path in sorted((DATA / corpus / folder).glob("*.json")):
                blob = json.loads(path.read_text(encoding="utf-8"))
                english = blob.get("name")
                slug = blob.get("slug", path.stem)
                if not isinstance(english, str) or slug in mapping:
                    continue
                spanish = names.get(_norm(english))
                if spanish:
                    mapping[slug] = spanish
        result[folder] = dict(sorted(mapping.items()))
    lang = json.loads((base / "lang" / "es.json").read_text(encoding="utf-8"))
    for group, keys in _LANG_KEYS.items():
        result[group] = {
            slug: _COMPLETAR.get(lang[f"DND5E.{key}"], lang[f"DND5E.{key}"])
            for slug, key in keys.items()
            if f"DND5E.{key}" in lang
        }
    result["damage_types"] = dict(_DAMAGE_TYPES)
    return result


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    result = generar(Path(argv[1]))
    OUT.write_text(
        json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    for group, mapping in result.items():
        print(f"{group}: {len(mapping)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
