"""Genera el corpus 2014 (SRD 5.1) en ``canonical_2014/``.

Usa los mismos traductores de Foundry que ``regen.py`` pero sobre los packs
heredados (2014) de Foundry: ``classes``, ``subclasses`` y ``classfeatures``.
No toca ``canonical/`` (2024), que sigue intacto.

Ejecutar desde ``packages/dnd5e-srd-data`` después de ``make refresh-upstream``:

    python -m tools.regen_2014

Lo que no está en el SRD 5.1 (subclases de Xanathar, Tasha, etc.) se agrega a
mano en ``canonical_2014/`` con ``review.known_divergence`` para que la
regeneración no lo borre.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from tools import regen
from tools.translators import foundry

ROOT = Path(__file__).resolve().parent.parent
CANONICAL_2014 = ROOT / "src" / "dnd5e_srd_data" / "canonical_2014"

# Packs heredados (2014) → tipo de referencia, igual que _INDEX_PACK_REF_TYPE.
_LEGACY_INDEX: dict[str, str] = {
    "classfeatures": "feature",
    "races": "feature",
    "spells": "spell",
    "subclasses": "feature",
    "classes": "feature",
}
# Tipos de documento del pack ``items`` 2014 (armas, armaduras, objetos
# mágicos, equipo, herramientas…); ``_run_category`` deriva armas y armaduras a
# su traductor.
_ITEM_DOC_TYPES = ("Item", "consumable", "container", "equipment", "loot", "tool", "weapon")
_LEGACY_FEATURE_PACKS = frozenset({"classfeatures", "subclasses", "classes", "races"})

# Concesiones de Foundry 2014 sin documento traducible.
_KNOWN_UNRESOLVABLE_2014: dict[str, str] = {
    "Compendium.dnd5e.classfeatures.eGxoNmSMWKNzChCO": (
        "Golpe sin armas del monje: es type:weapon, no un rasgo (igual que en 2024)"
    ),
}


def _only_2014(category_run):
    """Filtra a documentos con ``system.source.rules == '2014'``."""

    def gate(yaml_path: Path):
        import yaml

        doc = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        source = (doc.get("system") or {}).get("source") or {}
        decision = category_run(yaml_path)
        if (source.get("rules") or "") != "2014" and not (doc.get("flags") or {}).get("srd"):
            from tools.translators.srd_gate import GateDecision

            return GateDecision(is_srd=False, quarantine_reason="not_2014_rules")
        return decision

    return gate


_orig_feature_type_and_source = foundry._feature_type_and_source


def _legacy_feature_type_and_source(yaml_path: Path) -> tuple[str, str]:
    """Packs 2014: ``classfeatures/<clase>/<clase>-features/`` son rasgos de
    clase; ``classfeatures/<clase>/<subclase>-features/`` son de subclase."""
    parts = yaml_path.parts
    if "classfeatures" in parts:
        i = parts.index("classfeatures")
        cls = parts[i + 1]
        folder = parts[i + 2] if len(parts) > i + 3 else ""
        if folder.endswith("-features") and folder != f"{cls}-features":
            return "subclass_feature", folder.removesuffix("-features")
        return "class_feature", cls
    if "races" in parts:  # races/<raza>/<raza>-features/<rasgo>.yml
        return "species_trait", parts[parts.index("races") + 1]
    return _orig_feature_type_and_source(yaml_path)


_orig_index_pack = foundry._index_pack


def _legacy_index_pack(packs_root: Path, pack: str):
    """Foundry 2014 referencia rasgos con y sin el segmento ``.Item.``."""
    out = dict(_orig_index_pack(packs_root, pack))
    for uuid, ref in list(out.items()):
        out[uuid.replace(".Item.", ".")] = ref
    return out


# Rasgos 2014 con el mismo nombre de archivo en varias clases pero distinto
# contenido: la copia de cada clase lleva el sufijo ``-<clase>`` (la de
# ``shared-features``, si existe, conserva el nombre).
_PER_CLASS_SLUGS: frozenset[str] = frozenset(
    {"channel-divinity", "spellcasting", "fighting-style", "timeless-body", "extra-attack"}
)


def _legacy_feature_slug(doc, yaml_path: Path) -> str:
    """En 2014 el slug es el nombre del archivo (``ki``, ``flurry-of-blows``,
    ``deflect-missiles``): Foundry les puso identificadores de 2024
    (``monks-focus``, ``deflect-attacks``) que confundirían ambas ediciones."""
    parts = yaml_path.parts
    if "classfeatures" in parts:
        stem = yaml_path.stem
        owner = parts[parts.index("classfeatures") + 1]
        if stem in _PER_CLASS_SLUGS and owner != "shared-features":
            return f"{stem}-{owner}"
        return stem
    if "races" in parts:
        return yaml_path.stem
    return _orig_feature_slug(doc, yaml_path)


# Actividades 2014 que el motor ya resuelve con la lógica de 2024 porque la regla
# es la misma: se renombran al id de 2024. (rasgo, id 2014) -> id 2024.
_ACTIVITY_IDS_AS_2024: dict[tuple[str, str], str] = {
    ("action-surge", "dnd5eactivity000"): "jtpVG47zPBUI0CZ5",
    ("second-wind", "dnd5eactivity000"): "zumaUC11cpntqme1",
    ("font-of-magic", "EHLXN6WrPpxg0pRN"): "rYDgagyWjp6f3jtO",
    ("font-of-magic", "72ZtIT83h5t5iHHC"): "qAphJay1yKd7VWxH",
    # Forma salvaje: misma transformación; el motor aplica las reglas 2014
    # (VD, nado, PG de la bestia) cuando la edición es 2014.
    ("wild-shape", "dnd5eactivity000"): "FsDnynyqno8XNHgf",
}
# Rasgos cuyas actividades 2014 se reemplazan por las de 2024 (misma regla,
# pero 2014 las junta en una sola actividad sin opción).
# Imposición de manos (reserva de 5 × nivel) e Inspiración de bardo funcionan
# igual en ambas ediciones salvo detalles de duración.
_ACTIVITIES_FROM_2024: frozenset[str] = frozenset(
    {"cunning-action", "lay-on-hands", "bardic-inspiration"}
)


def _align_activities_with_2024() -> None:
    canonical_2024 = regen.ROOT / "src" / "dnd5e_srd_data" / "canonical" / "features"
    for path in sorted((CANONICAL_2014 / "features").glob("*.json")):
        blob = json.loads(path.read_text(encoding="utf-8"))
        slug = blob["slug"]
        changed = False
        if slug in _ACTIVITIES_FROM_2024:
            modern = json.loads((canonical_2024 / f"{slug}.json").read_text(encoding="utf-8"))
            blob["activities"] = modern["activities"]
            blob["passive_effects"] = modern["passive_effects"]
            changed = True
        for activity in blob.get("activities", []):
            new_id = _ACTIVITY_IDS_AS_2024.get((slug, activity["id"]))
            if new_id is not None:
                activity["id"] = new_id
                changed = True
        if changed:
            path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")


def _link_activity_effects_2014() -> None:
    """Furia y Faro de esperanza: en el pack 2014 la actividad no enlaza el
    efecto que debe aplicar (en 2024 sí). Si una actividad utilitaria no aplica
    nada y el documento tiene un solo efecto que ninguna actividad enlaza, se
    enlaza ese."""
    for kind in ("features", "spells"):
        for path in sorted((CANONICAL_2014 / kind).glob("*.json")):
            blob = json.loads(path.read_text(encoding="utf-8"))
            linked = {e["id"] for a in blob.get("activities", []) for e in a.get("effects") or []}
            loose = [
                e
                for e in blob.get("passive_effects", [])
                if (e.get("disabled") or not e.get("transfer")) and e["id"] not in linked
            ]
            empty = [
                a for a in blob.get("activities", []) if a["kind"] == "utility" and not a["effects"]
            ]
            if len(loose) != 1 or len(empty) != 1 or len(blob["activities"]) != 1:
                continue
            empty[0]["effects"] = [
                {
                    "id": loose[0]["id"],
                    "level": {"max": None, "min": None},
                    "on_save": None,
                    "riders": None,
                }
            ]
            path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")


def _unarmed_strike() -> None:
    """El golpe sin armas no está en el pack ``items`` 2014 (en Foundry 2014 es
    una regla, no un objeto): se copia el del corpus 2024, que hace lo mismo
    (1 + FUE contundente), sin maestría."""
    modern = regen.ROOT / "src" / "dnd5e_srd_data" / "canonical" / "items" / "unarmed-strike.json"
    blob = json.loads(modern.read_text(encoding="utf-8"))
    blob["mastery"] = None
    (CANONICAL_2014 / "items" / "unarmed-strike.json").write_text(
        json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8"
    )


def _divine_smite_dice() -> None:
    """Golpe divino 2014: una sola actividad de 2d8 radiante que suma 1d8 por
    nivel de espacio (el motor pasa el nivel ya topado y con el +1 contra muertos
    vivientes o infernales; ver ``_divine_smite_dice_level``)."""
    path = CANONICAL_2014 / "features" / "divine-smite.json"
    blob = json.loads(path.read_text(encoding="utf-8"))
    blob["activities"] = [a for a in blob["activities"] if a["id"] == "dnd5eactivity000"]
    blob["activities"][0]["damage"]["parts"][0]["scaling"]["number"] = 1
    path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")


def _fighter_extra_attacks() -> None:
    """PHB 2014 guerrero: Ataque adicional sube a 3 ataques en el nivel 11 y a 4
    en el 20 (un solo rasgo en Foundry). El motor cuenta los ataques por los
    rasgos ``two-extra-attacks`` / ``three-extra-attacks``."""
    base = json.loads(
        (CANONICAL_2014 / "features" / "extra-attack-fighter.json").read_text(encoding="utf-8")
    )
    for slug, name, attacks in (
        ("two-extra-attacks", "Extra Attack (2)", "tres"),
        ("three-extra-attacks", "Extra Attack (3)", "cuatro"),
    ):
        blob = dict(base, slug=slug, name=name, foundry_id="", activities=[])
        blob["description"] = f"Ataca {attacks} veces al usar la acción de Atacar."
        (CANONICAL_2014 / "features" / f"{slug}.json").write_text(
            json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8"
        )
    path = CANONICAL_2014 / "classes" / "fighter.json"
    fighter = json.loads(path.read_text(encoding="utf-8"))
    for grant in fighter["granted_features"]:
        if grant["slug"] == "extra-attack-fighter":
            grant["slug"] = "extra-attack"  # el motor cuenta este nombre
    fighter["granted_features"] += [
        {"level": 11, "optional": False, "ref_type": "feature", "slug": "two-extra-attacks"},
        {"level": 20, "optional": False, "ref_type": "feature", "slug": "three-extra-attacks"},
    ]
    path.write_text(json.dumps(fighter, indent=2, sort_keys=True), encoding="utf-8")


_ITEM_LINK_2014 = re.compile(r"\[\[/item \.(?P<id>[A-Za-z0-9]+)\]\](?:\{[^}]*\})?")
_USE_THEN_MAKES = re.compile(r" can use its (\[\[/item [^\]]+\]\])\. It then makes ")


# Partes de daño sin tipo en Foundry 2014 (monstruo, acción) → tipo del SRD 5.1.
_DAMAGE_TYPE_2014: dict[tuple[str, str], str] = {
    ("adult-blue-dragon", "lightning-breath"): "lightning",
    ("adult-brass-dragon", "tail-attack"): "bludgeoning",
    ("adult-gold-dragon", "wing-attack"): "bludgeoning",
    ("adult-white-dragon", "cold-breath"): "cold",
    ("ancient-gold-dragon", "claw"): "slashing",
    ("priest", "mace"): "bludgeoning",
}


def _monster_damage_2014(blob: dict, doc: dict) -> bool:
    """Daño de monstruos 2014 que el traductor pierde:

    - Ataques con daño fijo o con fórmula propia en el arma (murciélago: 1
      perforante; puño del glabrezu: 2d4 + mod − 3): Foundry los guarda como
      ``custom`` en ``system.damage.base``.
    - ``@mod`` en daño de salvación (ataque de alas de los dragones, Abrumar del
      elemental de agua): Foundry usa la Fuerza del monstruo; se escribe el número.
    """
    bases = {
        str(it.get("name")): ((it.get("system") or {}).get("damage") or {}).get("base") or {}
        for it in doc.get("items") or []
    }
    str_mod = (int(blob["ability_scores"]["str"]) - 10) // 2
    changed = False
    for group in ("actions", "legendary_actions", "reactions", "bonus_actions"):
        for action in blob.get(group) or []:
            base_custom = (bases.get(action.get("name")) or {}).get("custom") or {}
            for activity in action.get("activities", []):
                damage = activity.get("damage") or {}
                parts = damage.get("parts") or []
                kept = [
                    p
                    for p in parts
                    if p.get("number")
                    or p.get("bonus")
                    or (p.get("custom") or {}).get("formula")
                    or (activity.get("kind") == "attack" and base_custom.get("formula"))
                ]
                if len(kept) != len(parts):
                    damage["parts"] = parts = kept
                    changed = True
                fixed_type = _DAMAGE_TYPE_2014.get((blob["slug"], action.get("slug")))
                for part in parts:
                    if fixed_type and not part.get("types"):
                        part["types"] = [fixed_type]
                        changed = True
                    custom = part.get("custom") or {}
                    if (
                        activity.get("kind") == "attack"
                        and not part.get("number")
                        and not custom.get("formula")
                        and base_custom.get("formula")
                    ):
                        part["custom"] = {"enabled": True, "formula": str(base_custom["formula"])}
                        changed = True
                    if activity.get("kind") != "attack":
                        for key, holder in (("bonus", part), ("formula", part.get("custom") or {})):
                            if "@mod" in str(holder.get(key) or ""):
                                holder[key] = str(holder[key]).replace("@mod", str(str_mod))
                                changed = True
    return changed


# Daño extra de armas mágicas que solo vale contra ciertos tipos de criatura:
# prefijo del slug → (tipos, dados). El motor lee ``activation.condition``
# ``vs:<tipo>,<tipo>`` y descarta el daño contra otros objetivos.
_RIDERS_VS_2014: dict[str, tuple[str, str | None]] = {
    "dragon-slayer-": ("dragon", "3d6"),
    "giant-slayer-": ("giant", "2d6"),
    "holy-avenger-": ("fiend,undead", "2d10"),
    "mace-of-disruption": ("fiend,undead", "2d6"),
}
# Daño extra con un 20 natural: va al ``critical.bonus`` del ataque.
_RIDERS_NAT20_2014 = ("-of-sharpness", "-of-life-stealing", "mace-of-smiting")
# Daño extra que cuesta cargas o una decisión: solo si el ataque lo pide por id.
_RIDERS_OPCIONALES_2014 = ("staff-of-power", "staff-of-withering")


# Bonos de objetos que Foundry deja solo en el texto: +N a ataque y CD de
# conjuros (DMG 2014).
_SPELL_BONUS_2014 = {"robe-of-the-archmagi": 2}


def _item_extra_changes_2014() -> None:
    """Agrega a ``passive_effects`` los bonos de conjuro que el pack no trae
    (Túnica del archimago: +2 a la CD y al ataque de conjuros)."""
    for slug, n in _SPELL_BONUS_2014.items():
        path = CANONICAL_2014 / "items" / f"{slug}.json"
        blob = json.loads(path.read_text(encoding="utf-8"))
        keys = (
            "system.bonuses.msak.attack",
            "system.bonuses.rsak.attack",
            "system.bonuses.spell.dc",
        )
        blob["passive_effects"].append(
            {
                "changes": [
                    {"key": k, "mode": 2, "priority": None, "value": f"+{n}"} for k in keys
                ],
                "description": "",
                "disabled": False,
                "duration": None,
                "id": "nat20spellbonus",
                "name": f"+{n} a conjuros",
                "statuses": [],
                "transfer": True,
            }
        )
        path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")


def _weapon_riders_2014() -> None:
    """Daño extra de armas mágicas 2014 que Foundry deja como actividad aparte
    (y el motor sumaba en cada golpe): se limita al tipo de criatura, se pasa al
    crítico o queda opcional."""
    for path in sorted((CANONICAL_2014 / "items").glob("*.json")):
        blob = json.loads(path.read_text(encoding="utf-8"))
        slug = blob["slug"]
        if blob.get("item_kind") != "weapon":
            continue
        acts = blob.get("activities") or []
        attack = next((a for a in acts if a["kind"] == "attack"), None)
        riders = [a for a in acts if a["kind"] != "attack" and not a["activation"]["type"]]
        if attack is None or not riders:
            continue
        changed = False
        vs = next((v for k, v in _RIDERS_VS_2014.items() if slug.startswith(k)), None)
        if vs is not None:
            tipos, dados = vs
            for r in riders:
                r["activation"]["condition"] = f"vs:{tipos}"
                if r["kind"] == "save" and dados and r["damage"]["parts"]:
                    r["kind"] = "damage"
                    r["damage"] = {
                        "critical": {"allow": True, "bonus": ""},
                        "parts": r["damage"]["parts"],
                    }
                    for k in ("save",):
                        r.pop(k, None)
                for part in (r.get("damage") or {}).get("parts") or []:
                    if dados:
                        n, d = dados.split("d")
                        part["number"], part["denomination"] = int(n), int(d)
            changed = True
        elif any(t in slug for t in _RIDERS_NAT20_2014):
            extra = []
            for r in riders:
                for part in (r.get("damage") or {}).get("parts") or []:
                    extra.append(f"{part['number']}d{part['denomination']}")
            if extra:
                attack["damage"]["critical"]["bonus"] = " + ".join(extra)
                blob["activities"] = [a for a in acts if a not in riders]
                changed = True
        elif slug.startswith(_RIDERS_OPCIONALES_2014):
            for r in riders:
                r["activation"]["condition"] = "opcional"
            changed = True
        if changed:
            path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")


def _multiattack_2014() -> None:
    """Multiataque 2014: Foundry enlaza cada ataque por id (``[[/item .ID]]{claws}``,
    en plural y minúscula). Se reemplaza por el nombre de la acción
    (``[[/item Claw]]``) para que el motor una cada parte con su acción, y la
    forma de los dragones ("puede usar Presencia aterradora. Luego hace tres
    ataques") se pasa a una sola oración."""
    import yaml

    for path in sorted((CANONICAL_2014 / "monsters").glob("*.json")):
        blob = json.loads(path.read_text(encoding="utf-8"))
        url = (blob.get("provenance") or {}).get("source_url") or ""
        raw = regen.FOUNDRY_PACKS / url.split("/packs/_source/", 1)[-1]
        if not raw.is_file():
            continue
        doc = yaml.safe_load(raw.read_text(encoding="utf-8"))
        names = {str(it.get("_id")): str(it.get("name")) for it in doc.get("items") or []}
        changed = _monster_damage_2014(blob, doc)
        for action in blob.get("actions", []):
            if action.get("slug") != "multiattack":
                continue
            text = _ITEM_LINK_2014.sub(
                lambda m, names=names: f"[[/item {names[m['id']]}]]" if m["id"] in names else m[0],
                action["description"],
            )
            text = _USE_THEN_MAKES.sub(r" uses its \1 and makes ", text)
            if text != action["description"]:
                action["description"] = text
                changed = True
        if changed:
            path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")


_orig_feature_slug = foundry._feature_slug


def main() -> int:
    ingest_date = regen._pinned_ingest_date()
    foundry._feature_slug = _legacy_feature_slug
    foundry._feature_type_and_source = _legacy_feature_type_and_source
    foundry._index_pack = _legacy_index_pack
    regen.CANONICAL = CANONICAL_2014
    regen._gate_for_yaml = _only_2014(regen._gate_for_yaml)
    foundry._INDEX_PACK_REF_TYPE.clear()
    foundry._INDEX_PACK_REF_TYPE.update(_LEGACY_INDEX)
    foundry._FEATURE_PACKS = _LEGACY_FEATURE_PACKS
    CANONICAL_2014.mkdir(parents=True, exist_ok=True)

    # Limpia lo generado antes (conserva lo cargado a mano con known_divergence).
    for sub in ("classes", "subclasses", "features", "species", "spells", "items", "monsters"):
        d = CANONICAL_2014 / sub
        if not d.is_dir():
            continue
        for stale in d.glob("*.json"):
            blob = json.loads(stale.read_text(encoding="utf-8"))
            if (blob.get("review") or {}).get("known_divergence"):
                continue
            stale.unlink()

    excluded: list[dict] = []
    for pack, sub, fn, kind in (
        ("classes", "classes", foundry.translate_class_yaml, "class"),
        ("subclasses", "subclasses", foundry.translate_subclass_yaml, "subclass"),
        ("classfeatures", "features", foundry.translate_feature_yaml, "feat"),
        ("races", "species", foundry.translate_species_yaml, "race"),
        ("races", "features", foundry.translate_feature_yaml, "feat"),
        ("spells", "spells", foundry.translate_spell_yaml, "spell"),
        ("items", "items", foundry.translate_generic_item_yaml, _ITEM_DOC_TYPES),
        ("monsters", "monsters", foundry.translate_monster_yaml, "npc"),
    ):
        a, q, e = regen._run_category(pack, sub, fn, ingest_date, kind)
        excluded.extend(e)
        print(f"[regen-2014] {pack}: aceptados={a}, en cuarentena={q}")

    # Marca la edición en la procedencia.
    for sub in ("classes", "subclasses", "features", "species", "spells", "items", "monsters"):
        for path in (CANONICAL_2014 / sub).glob("*.json"):
            blob = json.loads(path.read_text(encoding="utf-8"))
            prov = blob.get("provenance") or {}
            if prov.get("srd_version") != ["5.1"]:
                prov["srd_version"] = ["5.1"]
                blob["provenance"] = prov
                path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")

    # Índice inverso clase → subclases.
    index: dict[str, list[str]] = {}
    for sub_path in sorted((CANONICAL_2014 / "subclasses").glob("*.json")):
        blob = json.loads(sub_path.read_text(encoding="utf-8"))
        if blob.get("class_identifier"):
            index.setdefault(blob["class_identifier"], []).append(blob["slug"])
    for class_path in sorted((CANONICAL_2014 / "classes").glob("*.json")):
        blob = json.loads(class_path.read_text(encoding="utf-8"))
        ident = blob.get("identifier") or blob.get("slug")
        merged = set(blob.get("subclass_identifiers") or []) | set(index.get(ident, []))
        blob["subclass_identifiers"] = sorted(merged)
        class_path.write_text(json.dumps(blob, indent=2, sort_keys=True), encoding="utf-8")

    # Resuelve las concesiones de rasgos por nivel.
    from dnd5e_srd_data.schema.refs import ChoiceLevel, FeatureChoice, GrantRef

    feat_index = foundry.build_feature_index(regen.FOUNDRY_PACKS)
    for sub in ("classes", "subclasses", "species"):
        for path in sorted((CANONICAL_2014 / sub).glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if (data.get("review") or {}).get("known_divergence"):
                continue
            granted: list[GrantRef] = []
            choices: list[FeatureChoice] = []
            for entry in data.get("advancement", []):
                cfg = entry.get("configuration") or {}
                if entry.get("type") == "ItemChoice":
                    pool = []
                    for it in cfg.get("pool", []):
                        ref = feat_index.get(str(it.get("uuid") or ""))
                        if ref is None:
                            raise RuntimeError(f"{path.name}: opción sin resolver {it}")
                        pool.append(GrantRef(ref_type=ref.ref_type, slug=ref.slug, level=0))
                    schedule = tuple(
                        sorted(
                            (
                                ChoiceLevel(
                                    level=int(lvl),
                                    count=int(spec.get("count") or 0),
                                    replacement=bool(spec.get("replacement")),
                                )
                                for lvl, spec in (cfg.get("choices") or {}).items()
                            ),
                            key=lambda cl: cl.level,
                        )
                    )
                    choices.append(
                        FeatureChoice(
                            restriction_subtype=(cfg.get("restriction") or {}).get("subtype") or "",
                            pool=tuple(pool),
                            schedule=schedule,
                        )
                    )
                    continue
                if entry.get("type") != "ItemGrant":
                    continue
                level = int(entry.get("level") or 0)
                for it in cfg.get("items", []):
                    uuid = str(it.get("uuid") or "")
                    ref = feat_index.get(uuid)
                    if ref is None:
                        if uuid in _KNOWN_UNRESOLVABLE_2014:
                            continue
                        raise RuntimeError(f"{path.name}: concesión sin resolver {uuid}")
                    if ref.ref_type == "spell":
                        # Conjuros: todavía del corpus 2024 si no hay versión 2014.
                        targets = [
                            CANONICAL_2014 / "spells" / f"{ref.slug}.json",
                            regen.ROOT / "src/dnd5e_srd_data/canonical/spells" / f"{ref.slug}.json",
                        ]
                    else:
                        targets = [CANONICAL_2014 / "features" / f"{ref.slug}.json"]
                    if not any(t.is_file() for t in targets):
                        raise RuntimeError(f"{path.name}: {ref.slug} no se generó")
                    granted.append(GrantRef(ref_type=ref.ref_type, slug=ref.slug, level=level))
            data["granted_features"] = [g.model_dump() for g in granted]
            data["feature_choices"] = [c.model_dump() for c in choices]
            path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

    _align_activities_with_2024()
    _link_activity_effects_2014()
    _unarmed_strike()
    _multiattack_2014()
    _weapon_riders_2014()
    _item_extra_changes_2014()
    _fighter_extra_attacks()
    _divine_smite_dice()

    # Correcciones revisadas contra los libros (ver tools/contenido_2014/correcciones_srd.py).
    from tools.contenido_2014 import correcciones_srd

    correcciones_srd.aplicar(CANONICAL_2014)
    # El terreno del Círculo de la Tierra (subclase del SRD) se elige.
    from tools.contenido_2014 import opciones_subclase

    opciones_subclase.main()

    (ROOT / "audit" / "non_srd_excluded_2014.json").write_text(
        json.dumps(excluded, indent=2, sort_keys=True), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
