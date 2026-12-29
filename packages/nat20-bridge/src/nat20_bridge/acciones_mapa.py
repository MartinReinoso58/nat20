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

from nat20_bridge.compendio import nombre_accion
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


def _con_mods(formula: str, mod: int, mods: dict[str, int]) -> str:
    """La fórmula con ``@mod`` y ``@abilities.<car>.mod`` ya en números y las
    constantes sumadas: ``"2d4 + @mod -3"`` con +5 es ``"2d4+2"``."""
    texto = re.sub(r"@abilities\.(\w+)\.mod", lambda m: str(mods.get(m[1], 0)), formula)
    texto = texto.replace("@mod", str(mod)).replace(" ", "").replace("+-", "-").replace("--", "+")
    dados, fijo = "", 0
    for signo, termino in re.findall(r"([+-]?)(\d+d\d+|\d+)", texto):
        if "d" in termino:
            dados += (signo or "+" if dados else "") + termino
        else:
            fijo += -int(termino) if signo == "-" else int(termino)
    return f"{dados}{_con_signo(fijo)}" if dados else str(fijo)


def _ataque_2014(act: Any, mod: int, mods: dict[str, int], pb: int) -> tuple[int, str]:
    """Bonificador y daño de un ataque del perfil, con la misma cuenta que el
    motor: un ataque fijo no suma nada más, y el modificador va al primer dado
    de daño si ninguna parte ya lo trae."""
    fijo = int(_con_mods(act.attack.bonus or "0", mod, mods))
    partes = [
        p.custom.formula
        if p.custom.enabled
        else f"{p.number}d{p.denomination}" + (f"+{p.bonus}" if p.bonus else "")
        for p in act.damage.parts
        if p.custom.enabled or (p.number and p.denomination)
    ]
    primera = act.damage.parts[0] if act.damage.parts else None
    if (
        primera is not None
        and not primera.custom.enabled
        and act.damage.include_base
        and primera.number
        and not any("@mod" in p for p in partes)
    ):
        partes[0] += "+@mod"
    danio = "+".join(_con_mods(p, mod, mods) for p in partes)
    return fijo + (0 if act.attack.flat else mod + pb), danio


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
                edicion_2014 = getattr(loader, "edition", "2024") == "2014"
                car = act.attack.ability or (
                    "dex"
                    if tipo_ataque == "ranged"
                    else ("str" if edicion_2014 or mods["str"] >= mods["dex"] else "dex")
                )
                mod = mods.get(car, 0)
                formula, tipo = formula_de(act.damage.parts, 0)
                if formula and act.damage.include_base:
                    formula = re.sub(r"^(\d+d\d+)", rf"\g<1>{_con_signo(mod)}", formula)
                bono = mod + pb + (_num(act.attack.bonus) or 0)
                if edicion_2014:
                    bono, formula = _ataque_2014(act, mod, mods, pb)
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
                dc = _num(act.save.dc.formula) or 8 + pb + max(mods.values())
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
