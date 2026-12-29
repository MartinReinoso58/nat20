"""La botonera de cada ficha del mapa: qué puede hacer y con qué números.

Para un personaje sale de su hoja (armas y conjuros que conoce); para un
monstruo, de sus acciones. Cada acción dice si se ataca contra la CA, si el
blanco tira una salvación, si cura, su alcance y su área. ``sala_mapa`` la
resuelve tirando los dados en el servidor.
"""

from __future__ import annotations

import re
from typing import Any

from dnd5e_srd_data.loader import AssetLoader

from nat20_bridge.compendio import nombre_accion, numeros_de_ataque_2014
from nat20_bridge.fichas import nombre as nombre_es
from nat20_bridge.mapa import forma_de

_CAR = ("str", "dex", "con", "int", "wis", "cha")
_DANIO_ES = {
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
    "healing": "curación",
}


def _mod(v: int) -> int:
    return (v - 10) // 2


def _num(texto: Any) -> int | None:
    try:
        return int(str(texto).strip())
    except ValueError:
        return None


_TOKEN = re.compile(r"@abilities\.(str|dex|con|int|wis|cha)\.mod|@mod|@prof")


def _fija(texto: Any, mods: dict[str, int], pb: int, car: str | None) -> int:
    """Una fórmula sin dados de la ficha («@abilities.dex.mod + 2», «@prof»,
    «8 + @prof»), como la resuelve el motor. Vacía vale 0."""
    t = str(texto or "").strip()
    if not t:
        return 0

    def valor(m: re.Match[str]) -> str:
        if m.group(1):
            return str(mods.get(m.group(1), 0))
        return str(pb) if m.group(0) == "@prof" else str(mods.get(car or "", 0))

    limpio = _TOKEN.sub(valor, t).replace(" ", "")
    if not re.fullmatch(r"[+-]?\d+([+-]\d+)*", limpio):
        return _num(t) or 0
    return sum(int(x) for x in re.findall(r"[+-]?\d+", limpio))


def _con_signo(n: int) -> str:
    return f"+{n}" if n > 0 else (str(n) if n < 0 else "")


def formula_de(
    partes: list[Any], mod: int, nivel_pj: int = 0, truco: bool = False
) -> tuple[str, str]:
    """De las partes de daño de la base a ``2d6+3`` y su tipo en español."""
    dados: list[str] = []
    tipos: list[str] = []
    for p in partes:
        n, caras = p.number, p.denomination
        if not n or not caras:
            if p.custom.enabled and _num(p.custom.formula) is not None:
                dados.append(_con_signo(int(p.custom.formula)) or "0")
            continue
        if truco and p.scaling.mode in ("whole", "half"):
            n += sum(nivel_pj >= t for t in (5, 11, 17)) * (p.scaling.number or 1)
        extra = 0
        bono = (p.bonus or "").strip()
        if bono:
            extra = mod if "@mod" in bono else (_num(bono) or 0)
        termino = f"{n}d{caras}{_con_signo(extra)}"
        dados.append(termino if not dados else f"+{termino}")
        tipos.extend(_DANIO_ES.get(t, t) for t in p.types)
    return "".join(dados), ", ".join(dict.fromkeys(tipos))


def _pies(rango: Any, defecto: int = 5) -> int:
    units = getattr(rango, "units", "") or ""
    valor = _num(getattr(rango, "value", None))
    if str(units) in ("ft", "SpellRangeUnits.FEET") or str(getattr(units, "value", units)) == "ft":
        return valor or defecto
    if str(getattr(units, "value", units)) == "mi":
        return (valor or 1) * 5280
    if str(getattr(units, "value", units)) == "touch":
        return 5
    return 0 if str(getattr(units, "value", units)) == "self" else defecto


def _area(act: Any) -> dict[str, Any] | None:
    t = act.target.template
    forma = forma_de(t.type or "")
    tam = _num(t.size)
    if forma is None or not tam:
        return None
    return {"forma": forma, "pies": tam, "ancho": _num(t.width) or 5}


def acciones_de_personaje(
    hoja: dict[str, Any], conjuros: list[str], loader: AssetLoader, nivel_pj: int
) -> list[dict[str, Any]]:
    mods = {c["slug"]: c["mod"] for c in hoja.get("caracteristicas", [])}
    pb = int(hoja.get("bono_competencia", 2))
    out: list[dict[str, Any]] = []
    for a in hoja.get("ataques", []):
        partes = a.get("danio", "")
        formula = "+".join(x.strip().split(" ")[0] for x in partes.split(" + ") if x.strip())
        tipo = ", ".join(
            x.strip().split(" ", 1)[1] for x in partes.split(" + ") if " " in x.strip()
        )
        props = set(a.get("propiedades") or [])
        out.append(
            {
                "id": f"arma:{a['slug']}",
                "nombre": a["nombre"],
                "grupo": "Armas",
                "tipo": "ataque",
                "bono": a["bono"],
                "danio": formula,
                "tipo_danio": tipo,
                "alcance": _alcance_arma(loader, a["slug"], props),
            }
        )
    car = ""
    for fila in hoja.get("conjuros_clase", []):
        if fila.get("caracteristica") and mods.get(fila["caracteristica"], -9) >= mods.get(car, -9):
            car = fila["caracteristica"]
    mod = mods.get(car, 0)
    for slug in conjuros:
        sp = loader.get_spell(slug)
        if sp is None:
            continue
        accion = _de_actividades(
            sp.activities,
            slug,
            nombre_es("spells", slug, sp.name),
            mod,
            pb,
            nivel_pj,
            sp.level == 0,
        )
        if accion is None:
            continue
        accion["grupo"] = "Trucos" if sp.level == 0 else f"Conjuros de nivel {sp.level}"
        accion["nivel"] = sp.level
        accion["alcance"] = _pies(sp.range, 5) if accion["alcance"] is None else accion["alcance"]
        accion["concentracion"] = sp.concentration
        if slug == "magic-missile":
            accion["dardos"] = 3  # cada dardo pega solo; se reparten entre los blancos
        out.append(accion)
    return out


def _alcance_arma(loader: AssetLoader, slug: str, props: set[str]) -> int:
    """Alcance normal: el del arma a distancia o arrojadiza (jabalina 30), 10 con
    alcance extendido, 5 cuerpo a cuerpo."""
    item = loader.get_item(slug)
    valor = getattr(getattr(item, "range", None), "value", None)
    if valor:
        return int(valor)
    return 10 if "reach" in props else 5


def _de_actividades(
    actividades: list[Any], slug: str, nombre: str, mod: int, pb: int, nivel_pj: int, truco: bool
) -> dict[str, Any] | None:
    """La primera actividad que sirve en el mapa: ataque, salvación, daño o curación."""
    for act in actividades:
        kind = str(getattr(act, "kind", ""))
        base: dict[str, Any] = {
            "id": f"conjuro:{slug}",
            "nombre": nombre,
            "area": _area(act),
            # El alcance es el del conjuro, salvo que la actividad diga otro.
            "alcance": _pies(act.range, 5) if act.range.override else None,
        }
        if kind == "attack":
            formula, tipo = formula_de(act.damage.parts, mod, nivel_pj, truco)
            return base | {"tipo": "ataque", "bono": mod + pb, "danio": formula, "tipo_danio": tipo}
        if kind == "save":
            formula, tipo = formula_de(act.damage.parts, mod, nivel_pj, truco)
            car = (act.save.ability or ["dex"])[0]
            return base | {
                "tipo": "salvacion",
                "cd": 8 + mod + pb,
                "salvacion": car,
                "danio": formula,
                "tipo_danio": tipo,
                "mitad": act.damage.on_save == "half",
            }
        if kind == "damage":
            formula, tipo = formula_de(act.damage.parts, mod, nivel_pj, truco)
            if formula:
                return base | {"tipo": "danio", "danio": formula, "tipo_danio": tipo}
        if kind == "heal":
            formula, _ = formula_de([act.healing], mod, nivel_pj, truco)
            if formula:
                return base | {"tipo": "cura", "danio": formula, "tipo_danio": "curación"}
    return None


def acciones_de_monstruo(slug: str, loader: AssetLoader) -> list[dict[str, Any]]:
    m = loader.get_monster(slug)
    if m is None:
        return []
    mods = {c: _mod(int(getattr(m.ability_scores, c, 10))) for c in _CAR}
    pb = int(m.proficiency_bonus or 2)
    out: list[dict[str, Any]] = []
    for a in list[Any](m.actions):
        nombre = nombre_accion(str(getattr(loader, "edition", "2024")), slug, a.name)
        for act in list[Any](a.activities):
            kind = str(getattr(act, "kind", ""))
            if kind == "attack":
                tipo_ataque = act.attack.type.value or "melee"
                car = act.attack.ability or (
                    "dex"
                    if tipo_ataque == "ranged"
                    else ("str" if mods["str"] >= mods["dex"] else "dex")
                )
                mod = mods.get(car, 0)
                formula, tipo = formula_de(act.damage.parts, 0)
                if formula and act.damage.include_base:
                    formula = re.sub(r"^(\d+d\d+)", rf"\g<1>{_con_signo(mod)}", formula)
                # Como el motor: «flat» es la fórmula sola; si no,
                # característica + competencia + la fórmula.
                bono = _fija(act.attack.bonus, mods, pb, car) + (0 if act.attack.flat else mod + pb)
                if getattr(loader, "edition", "2024") == "2014":
                    bono, partes = numeros_de_ataque_2014(act, mods, pb)
                    formula = "+".join(partes)
                out.append(
                    {
                        "id": f"monstruo:{a.slug}",
                        "nombre": nombre,
                        "grupo": "Acciones",
                        "tipo": "ataque",
                        "bono": bono,
                        "danio": formula,
                        "tipo_danio": tipo,
                        "alcance": _pies(act.range, 5) or 5,
                        "area": None,
                    }
                )
                break
            if kind == "save":
                formula, tipo = formula_de(act.damage.parts, 0)
                calculo = str(act.save.dc.calculation or "")
                if calculo in _CAR:
                    dc = 8 + pb + mods[calculo]
                elif act.save.dc.formula:
                    # Sin característica indicada, @mod es el de Fuerza (como
                    # el motor con una ficha de monstruo).
                    dc = _fija(act.save.dc.formula, mods, pb, "str")
                else:
                    dc = 8 + pb + max(mods.values())
                out.append(
                    {
                        "id": f"monstruo:{a.slug}",
                        "nombre": nombre,
                        "grupo": "Acciones",
                        "tipo": "salvacion",
                        "cd": dc,
                        "salvacion": (act.save.ability or ["dex"])[0],
                        "danio": formula,
                        "tipo_danio": tipo,
                        "mitad": act.damage.on_save == "half",
                        "alcance": _pies(act.range, 5),
                        "area": _area(act),
                    }
                )
                break
    return out


def salvacion_de_monstruo(slug: str, car: str, loader: AssetLoader) -> int:
    m = loader.get_monster(slug)
    if m is None:
        return 0
    fija = getattr(m.saving_throws, car, None)
    if fija is not None:
        return int(fija)
    return _mod(int(getattr(m.ability_scores, car, 10)))


__all__ = ["acciones_de_monstruo", "acciones_de_personaje", "formula_de", "salvacion_de_monstruo"]
