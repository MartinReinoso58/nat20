"""Informe de cobertura del modo 2014: qué rasgos de cada clase y raza resuelve
el motor en combate. Escribe ``docs/cobertura-2014.md``.

Ejecutar desde la raíz del repo: ``python packages/dnd5e-engine/scripts/cobertura_2014.py``.
"""

from __future__ import annotations

from pathlib import Path

from dnd5e_srd_data.loader import BundledAssetLoader

from dnd5e_engine.orchestrator import (
    _CUNNING_ACTION_ACTIVITIES,
    _RESOLVED_FEATURE_ACTIVITIES,
    _RESOLVED_FEATURE_ACTIVITIES_2014,
)

L14 = BundledAssetLoader(edition="2014")
# Se resuelven por su propia ruta (no por use_feature genérico).
_RUTAS_PROPIAS = {
    "patient-defense",
    "step-of-the-wind",
    "cunning-action",
    "channel-divinity-turn-undead",
    "channel-divinity-preserve-life",
    "destroy-undead",
}
_PASIVOS_DEL_MOTOR = {
    "extra-attack",
    "two-extra-attacks",
    "three-extra-attacks",
    "martial-arts",
    "unarmored-defense",
    "unarmored-defense-barbarian",
    "unarmored-movement",
    "sneak-attack",
    "diamond-soul",
    "ki",
    # Los aplica el motor solo, sin acción propia.
    "relentless-rage",
    "indomitable",
    "deflect-missiles",
    "uncanny-dodge",
    "relentless-endurance",
    "improved-divine-smite",
    # Rasgos de raza que el motor aplica solo (armas naturales, resistencia
    # mágica, vuelo según la armadura).
    "aarakocra-motm-talons",
    "aarakocra-motm-flight",
    "centaur-moot-hooves",
    "centaur-motm-hooves",
    "leonin-moot-claws",
    "lizardfolk-motm-bite",
    "lizardfolk-volo-bite",
    "minotaur-moot-horns",
    "minotaur-motm-horns",
    "satyr-moot-ram",
    "satyr-motm-ram",
    "tabaxi-motm-cats-claws",
    "tabaxi-volo-cats-claws",
    "tortle-motm-claws",
    "satyr-moot-magic-resistance",
    "satyr-motm-magic-resistance",
    "yuan-ti-motm-magic-resistance",
    "yuan-ti-pureblood-volo-magic-resistance",
    "gnome-cunning",
    "deep-gnome-motm-gnomish-magic-resistance",
    "fairy-motm-flight",
    "owlin-scc-flight",
}


def _estado(slug: str) -> str:
    feature = L14.get_feature(slug)
    if feature is None:
        return "falta"
    if slug in _RUTAS_PROPIAS or slug in _PASIVOS_DEL_MOTOR:
        return "funciona"
    if not feature.activities:
        return "descriptivo"
    resolved = _RESOLVED_FEATURE_ACTIVITIES | _RESOLVED_FEATURE_ACTIVITIES_2014
    ids = {(slug, a.id) for a in feature.activities}
    if slug == "cunning-action" and {i for _, i in ids} <= set(_CUNNING_ACTION_ACTIVITIES):
        return "funciona"
    if slug.endswith("-ftd-breath"):  # aliento de los dracónidos de Fizban
        return "funciona"
    if ids & resolved:
        return "funciona" if ids <= resolved else "parcial"
    return "pendiente"


_SIMBOLO = {
    "funciona": "✅",
    "parcial": "🟡",
    "pendiente": "⬜",
    "descriptivo": "📄",
    "falta": "❌",
}


def main() -> None:
    lines = [
        "# Cobertura del modo 2014",
        "",
        "Generado por `packages/dnd5e-engine/scripts/cobertura_2014.py`.",
        "",
        "✅ el motor lo resuelve · 🟡 algunas opciones · ⬜ el motor lo rechaza "
        "(`unsupported_activity`) · 📄 rasgo sin acción propia (pasivo o solo "
        "descrito; puede no tener efecto en el motor)",
        "",
    ]
    totales: dict[str, int] = {}
    for clase in L14.list_slugs("classes"):
        cls = L14.get_class(clase)
        lines += [f"## {cls.name}", "", "| Nivel | Rasgo | Estado |", "|---|---|---|"]
        for grant in cls.granted_features:
            estado = _estado(grant.slug)
            totales[estado] = totales.get(estado, 0) + 1
            name = L14.get_feature(grant.slug).name if estado != "falta" else grant.slug
            lines.append(f"| {grant.level} | {name} | {_SIMBOLO[estado]} |")
        subs = ", ".join(L14.get_subclass(s).name for s in cls.subclass_identifiers)
        lines += ["", f"Subclases: {subs}.", ""]
    lines += ["## Razas", "", "| Raza | Rasgos |", "|---|---|"]
    for slug in L14.list_slugs("species"):
        sp = L14.get_species(slug)
        rasgos = ", ".join(
            f"{g.slug} {_SIMBOLO[_estado(g.slug)]}"
            if g.ref_type == "feature"
            else f"{g.slug} (conjuro)"
            for g in sp.granted_features
        )
        lines.append(f"| {sp.name} | {rasgos or '—'} |")
    resumen = ", ".join(f"{_SIMBOLO[k]} {v}" for k, v in sorted(totales.items()))
    lines[4:4] = [f"Rasgos de clase: {resumen}.", ""]
    out = Path("docs/cobertura-2014.md")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"escrito {out}: {resumen}")


if __name__ == "__main__":
    main()
