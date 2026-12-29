"""Seeded dice for the Activity resolver.

* ``roll_expr`` walks a parsed
  ``d20`` AST and draw each die from the *passed-in* ``random.Random`` so every
  roll lands in the same seed stream. ``d20.roll()`` is never used; it draws from
  d20's global RNG and is not seedable.
* ``roll_damage_part`` applies scaling (cantrip / upcast) BEFORE crit doubling,
  then walks via the seeded rng. The crit doubler doubles ``d20.ast.Dice.num`` only,
  never numeric modifiers (SRD §Critical Hits — dice twice, modifier once).

Damage-part → expression mirrors Foundry's ``shared/damage-field.mjs``
(``_automaticFormula`` / ``scaledFormula``): ``{number}d{denomination}`` with an
optional ``+{bonus}``, ``custom.formula`` overriding when ``custom.enabled``, and
``scaling.mode in {"whole","half"}`` driving how many dice an ``increase`` adds.
"""

from __future__ import annotations

import logging
import random
import re
from typing import TYPE_CHECKING

import d20

if TYPE_CHECKING:
    from dnd5e_srd_data.schema.common import DamagePart, DamagePartBlock

_LOGGER = logging.getLogger(__name__)


def damage_part_to_expr(part: DamagePart | DamagePartBlock) -> str:
    """Build a ``d20`` dice expression string from a damage primitive.

    * Weapon ``DamagePart`` (``common.py:125``) carries a verbatim ``.dice``
      string ("1d8", "2d6+3") — passed through unchanged.
    * Activity ``DamagePartBlock`` (``common.py:313``) mirrors Foundry's
      ``DamageData._automaticFormula``: ``{number}d{denomination}`` plus an
      optional ``+{bonus}``; ``custom.formula`` wins when ``custom.enabled``.
    """
    dice = getattr(part, "dice", None)
    if dice is not None:
        return str(dice)
    return _block_to_expr(part)  # type: ignore[arg-type]


def _block_to_expr(part: DamagePartBlock, *, die_increase: int = 0) -> str:
    """Foundry ``DamageData._automaticFormula(increase)`` — number+increase dice
    of the configured denomination, with the bonus appended."""
    if part.custom.enabled:
        formula = part.custom.formula
        if die_increase:
            formula = _bump_first_die_count(formula, die_increase)
        return formula

    number = (part.number or 0) + die_increase
    formula = ""
    if number and part.denomination:
        formula = f"{number}d{part.denomination}"
    if part.bonus:
        formula = f"{formula}+{part.bonus}" if formula else part.bonus
    return formula


def _bump_first_die_count(formula: str, die_increase: int) -> str:
    """Foundry ``scaledFormula`` custom-branch: increase the leading die count.

    Mirrors ``formula.replace(/^(\\d)+d/, n => (n + dieIncrease) + 'd')`` — only
    the first die term's count is bumped; the rest of the formula is untouched.
    """

    def _bump(match: re.Match[str]) -> str:
        return f"{int(match.group(1)) + die_increase}d"

    return re.sub(r"^(\d+)d", _bump, formula, count=1)


_FLOOR_RE = re.compile(r"(floor|ceil)\(([0-9+\-*/ ().]+?)\)")
_PAREN_COUNT_RE = re.compile(r"\(\s*(\d+)\s*\)d")


def _int_arith(text: str) -> float:
    """Evaluate integer arithmetic (``+ - * /`` and parentheses) without eval."""
    import ast
    import operator

    ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
    }

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return float(ops[type(node.op)](walk(node.left), walk(node.right)))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        raise ValueError(f"Unsupported arithmetic: {text!r}")

    return float(walk(ast.parse(text, mode="eval")))


def _fold_rounding(expr: str) -> str:
    """Foundry formulas round dice counts with ``floor()``/``ceil()`` (PHB 2014
    Spiritual Weapon ``(floor(@item.level / 2))d8``, Flame Blade): fold those to
    integers so ``d20`` can parse the result."""
    import math

    while True:
        match = _FLOOR_RE.search(expr)
        if match is None:
            break
        value = _int_arith(match.group(2))
        rounded = math.floor(value) if match.group(1) == "floor" else math.ceil(value)
        expr = expr[: match.start()] + str(int(rounded)) + expr[match.end() :]
    return _PAREN_COUNT_RE.sub(lambda m: f"{m.group(1)}d", expr)


# Foundry ``NdXxM=V``: dados que explotan con V, como mucho M dados extra
# (Estallido hechicero 2024: ``1d8x@mod=8``, "por cada d8 que saque 8 tirás
# otro, hasta tu modificador de conjuros veces").
_EXPLODE_RE = re.compile(r"(\d+)d(\d+)x(\d+)=(\d+)")


def _roll_limited_explosions(expr: str, rng: random.Random, *, crit: bool) -> str:
    """Tira cada término ``NdXxM=V`` y lo reemplaza por su total, para que
    ``d20`` reciba un número. En un crítico se duplican los dados base."""

    def tirar(match: re.Match[str]) -> str:
        num, size, limit, trigger = (int(g) for g in match.groups())
        if crit:
            num *= 2
        faces = [rng.randint(1, size) for _ in range(num)]
        pending = sum(1 for f in faces if f >= trigger)
        extra = 0
        while pending and extra < limit:
            face = rng.randint(1, size)
            faces.append(face)
            extra += 1
            pending += (1 if face >= trigger else 0) - 1
        return str(sum(faces))

    return _EXPLODE_RE.sub(tirar, expr)


def _parse(expr: str) -> d20.Expression:
    """Parse ``expr``, re-raising d20 parse failures as ``ValueError``.

    An empty or malformed expression (e.g. a
    ``DamagePartBlock`` whose ``_block_to_expr`` yields ``""``) raises
    ``d20.RollSyntaxError``, which is not a ``ValueError`` subclass. Callers that
    wire these rolls in catch the stdlib class, so wrap at the single parse site.
    """
    if "floor(" in expr or "ceil(" in expr:
        expr = _fold_rounding(expr)
    try:
        return d20.parse(expr)
    except d20.RollError as exc:
        raise ValueError(f"Unparseable dice expression: {expr!r}") from exc


def roll_expr(expr: str, rng: random.Random, *, crit: bool = False) -> int:
    """Parse ``expr`` and evaluate it against ``rng`` for deterministic dice.

    Each ``Dice`` node draws
    ``num`` faces via ``rng.randint(1, size)``; literals and +/- operators fold
    as written. Deterministic for a fixed seed.

    ``crit=True`` applies SRD §Critical Hits doubling through the SAME
    ``_double_dice`` idiom ``roll_damage_part`` uses (each ``Dice.num`` doubles —
    ``3d6`` rolls as six sequential d6 draws; literal modifiers untouched), so a
    crit-doubled sidecar expression (the Sneak Attack rider) lands in the seeded
    stream exactly like a crit-doubled damage part.
    """
    ast = _parse(expr)
    if crit:
        ast = _double_dice(ast)
    return _eval_node(ast.roll, rng)


def _eval_node(node: d20.ast.Node, rng: random.Random, die_floor: int | None = None) -> int:
    if isinstance(node, d20.ast.Literal):
        return int(node.value)
    if isinstance(node, d20.ast.Dice):
        faces = [rng.randint(1, int(node.size)) for _ in range(int(node.num))]
        # A floor (SRD 5.2 Great Weapon Fighting) changes faces, never the number
        # of draws, so the seeded stream is the same with or without it.
        if die_floor is not None and die_floor < 0:
            # Piso negativo = PHB 2014 Combate con armas grandes: un 1 o un 2
            # se vuelve a tirar una vez y queda el nuevo resultado.
            size = int(node.size)
            faces = [f if f >= -die_floor else rng.randint(1, size) for f in faces]
            return sum(faces)
        return sum(faces if die_floor is None else (max(face, die_floor) for face in faces))
    if isinstance(node, d20.ast.UnOp):
        inner = _eval_node(node.value, rng, die_floor)
        if node.op == "+":
            return inner
        if node.op == "-":
            return -inner
        raise ValueError(f"Unsupported unary op in dice expression: {node.op!r}")
    if isinstance(node, d20.ast.BinOp):
        left = _eval_node(node.left, rng, die_floor)
        right = _eval_node(node.right, rng, die_floor)
        if node.op == "+":
            return left + right
        if node.op == "-":
            return left - right
        if node.op == "*":
            # PHB 2014 usa fórmulas como "3 * @classes.monk.levels" (Plenitud
            # corporal); el producto se aplica a lo ya tirado.
            return left * right
        raise ValueError(f"Unsupported binary op in dice expression: {node.op!r}")
    if isinstance(node, d20.ast.Parenthetical):
        return _eval_node(node.value, rng, die_floor)
    if isinstance(node, d20.ast.AnnotatedNumber):
        # ``1d4[radiant]``: la etiqueta es el tipo de daño; para el total se
        # ignora (``roll_typed_expr`` la conserva).
        return _eval_node(node.value, rng, die_floor)
    raise ValueError(f"Unsupported node in dice expression: {type(node).__name__}")


def roll_typed_expr(
    expr: str, rng: random.Random, *, crit: bool = False
) -> list[tuple[str | None, int]]:
    """Tira ``expr`` y separa los términos con tipo de daño (``+1d8[Radiant]``,
    el formato de Foundry para un bono como Favor divino o Golpe divino
    mejorado): devuelve ``(tipo o None, total)`` por término, en orden, con
    las mismas tiradas que ``roll_expr`` (``crit`` duplica los dados)."""
    out: list[tuple[str | None, int]] = []

    def walk(node: d20.ast.Node, sign: int) -> None:
        if isinstance(node, d20.ast.BinOp) and node.op in ("+", "-"):
            walk(node.left, sign)
            walk(node.right, sign if node.op == "+" else -sign)
        elif isinstance(node, d20.ast.UnOp) and node.op in ("+", "-"):
            walk(node.value, sign if node.op == "+" else -sign)
        elif isinstance(node, d20.ast.Parenthetical):
            walk(node.value, sign)
        elif isinstance(node, d20.ast.AnnotatedNumber):
            label = "".join(node.annotations).strip("[] ").lower() or None
            out.append((label, sign * _eval_node(node.value, rng)))
        else:
            out.append((None, sign * _eval_node(node, rng)))

    ast = _parse(expr)
    walk((_double_dice(ast) if crit else ast).roll, 1)
    return out


def roll_damage_part(
    part: DamagePart | DamagePartBlock,
    rng: random.Random,
    *,
    crit: bool = False,
    die_floor: int | None = None,
    character_level: int | None = None,
    slot_level: int | None = None,
    base_level: int | None = None,
) -> int:
    """Roll a damage part against ``rng``, applying scaling then crit doubling.

    Order: cantrip / upcast scaling is
    folded into the dice count FIRST, then crit doubling doubles the (already
    scaled) dice count. Crit doubles dice only, never the modifier.

    * ``die_floor`` raises every rolled face to at least that value — Great
      Weapon Fighting's 3.
    * ``character_level`` drives cantrip scaling (SRD §Cantrips: 1 die ≤4, 2
      dice 5–10, 3 dice 11–16, 4 dice 17+), applied via the part's
      ``scaling.number`` step size — mirrors Foundry treating cantrip growth as
      an ``increase`` of (tier − 1).
    * ``slot_level`` / ``base_level`` drive upcast scaling. ``increase`` =
      slots above base, halved for ``scaling.mode == "half"``. There are two
      Foundry scaling mechanisms; a part uses whichever its ``scaling`` block
      sets. The SRD corpus is XOR (a part sets one or the other), and the guard
      below ENFORCES that XOR — if both are set, ``scaling.formula`` wins and the
      dice-count path is skipped (see ``_scaling_die_increase``):
        - ``scaling.number`` set (and no ``scaling.formula``) → each step adds
          ``scaling.number`` dice of the part's denomination (Foundry
          ``scaledFormula`` die-count branch).
        - ``scaling.formula`` set → each step adds the (already @-token-resolved)
          ``scaling.formula`` once, rolled off the same seeded rng so a dice
          formula stays deterministic (Foundry ``scaledFormula`` formula branch).
    """
    steps = _scaling_steps(
        part,
        character_level=character_level,
        slot_level=slot_level,
        base_level=base_level,
    )
    die_increase = _scaling_die_increase(part, steps)
    expr = (
        _block_to_expr(part, die_increase=die_increase)  # type: ignore[arg-type]
        if getattr(part, "dice", None) is None
        else str(part.dice)  # type: ignore[union-attr]
    )

    if _EXPLODE_RE.search(expr):
        expr = _roll_limited_explosions(expr, rng, crit=crit)
    if not expr.strip():
        # Parte vacía (sin dados, sin bono ni fórmula: un dato incompleto del
        # bloque de estadísticas): no suma daño en vez de romper el turno.
        return _scaling_formula_bonus(part, steps, rng)
    ast = _parse(expr)
    if crit:
        ast = _double_dice(ast)
    total = _eval_node(ast.roll, rng, die_floor)
    return total + _scaling_formula_bonus(part, steps, rng)


def _scaling_steps(
    part: DamagePart | DamagePartBlock,
    *,
    character_level: int | None,
    slot_level: int | None,
    base_level: int | None,
) -> int:
    """Number of scaling steps above base for ``part``.

    Weapon ``DamagePart`` has no scaling block → never scales (0 steps). For a
    ``DamagePartBlock`` the step count is gated by the spell's BASE level so the
    two SRD scaling mechanisms never both fire on one part:

    * cantrip (``base_level == 0`` — the EXPLICIT cantrip marker):
      ``character_level`` → SRD tier dice count → steps = tier−1. A leveled
      spell's ``character_level`` is inert here.
    * leveled spell (``base_level >= 1``): ``slot_level − base_level``, halved
      when ``scaling.mode == "half"``. The cantrip table is never consulted.
    * non-spell (``base_level is None`` — item / monster activity): NO scaling
      at all, even when a ``character_level`` is passed. Items don't cantrip-scale
      (an explicit cantrip carries ``base_level == 0``), and a ``None`` base level
      cannot drive the upcast path either.

    A non-``half``/``whole`` mode with scaling content is unsupported; when such
    a part is upcast it is logged loudly and yields 0 steps rather than silently
    mis-scaling.
    """
    scaling = getattr(part, "scaling", None)
    if scaling is None:
        return 0

    # Cantrip scaling requires the EXPLICIT cantrip marker ``base_level == 0``.
    # ``base_level is None`` is a non-spell (item / monster) activity: a passed
    # ``character_level`` must NOT cantrip-scale it (regression — item activities
    # like Ring of the Ram / basic poison carry no spell level but still pass the
    # caster's level through ``resolve_attack`` / ``resolve_damage``).
    if base_level == 0 and character_level is not None:
        return _cantrip_dice_count(character_level) - 1
    if slot_level is not None and base_level is not None and base_level >= 1:
        steps = max(slot_level - base_level, 0)
        if scaling.mode == "half":
            return steps // 2
        if scaling.mode in ("whole", ""):
            return steps
        if steps and (scaling.number is not None or scaling.formula):
            _LOGGER.warning(
                "scaling_mode_unsupported mode=%s number=%s formula=%s",
                scaling.mode,
                scaling.number,
                scaling.formula,
            )
        return 0
    return 0


def _scaling_die_increase(part: DamagePart | DamagePartBlock, steps: int) -> int:
    """Foundry ``scaledFormula`` die-count delta: ``scaling.number * steps``.

    Defaults the per-step die count to 1 when ``scaling.number`` is unset (cantrip
    growth). A part that scales via ``scaling.formula`` contributes NO extra dice
    here — its growth is the flat bonus, not dice.

    ``scaling.formula`` and the dice-count path are treated as MUTUALLY EXCLUSIVE:
    when a formula is set it WINS and the dice-count path is skipped entirely, even
    if ``scaling.number`` is also set. The canonical SRD corpus is XOR (a part sets
    one or the other), so live cases are unaffected; the guard only stops a
    hypothetical both-set block from over-scaling (extra dice AND an extra formula).
    This diverges from Foundry's ``scaledFormula``, which sums both when both are
    set — a deliberate choice: nothing in the corpus exercises that branch, and
    over-scaling silently is the worse failure mode.
    """
    scaling = getattr(part, "scaling", None)
    if scaling is None or not steps:
        return 0
    # ``formula`` set → flat-formula path wins; add no dice (XOR guard).
    if scaling.formula:
        return 0
    # ``number`` unset (and no formula): cantrip growth defaults to 1 die/step.
    if scaling.number is None:
        return steps
    return int(scaling.number) * steps


def _scaling_formula_bonus(
    part: DamagePart | DamagePartBlock, steps: int, rng: random.Random
) -> int:
    """Foundry ``scaledFormula`` formula branch: add ``scaling.formula`` per step.

    The formula's @-tokens are resolved upstream (``formula.resolve_damage_block``)
    before this point; a literal ("5") folds to its value and a dice formula draws
    from the seeded ``rng`` so determinism holds. Added ``steps`` times.
    """
    scaling = getattr(part, "scaling", None)
    if scaling is None or not steps or not scaling.formula:
        return 0
    # Roll the formula once per step (independent draws when it carries dice;
    # identical to multiply for the flat literals in the SRD corpus).
    return sum(roll_expr(scaling.formula, rng) for _ in range(steps))


def _cantrip_dice_count(character_level: int) -> int:
    """SRD §Cantrips scaling table."""
    if character_level < 5:
        return 1
    if character_level < 11:
        return 2
    if character_level < 17:
        return 3
    return 4


def _double_dice(ast: d20.ast.Node) -> d20.ast.Node:
    """SRD §Critical Hits — double every ``Dice.num``, leave literals alone.

    ``d20.utils.tree_map`` rebuilds each ``Dice(num, size)``
    as ``Dice(num*2, size)``; numeric modifiers are untouched.
    """

    def _double(node: d20.ast.Node) -> d20.ast.Node:
        if isinstance(node, d20.ast.Dice):
            return d20.ast.Dice(node.num * 2, node.size)
        return node

    result: d20.ast.Node = d20.utils.tree_map(_double, ast)
    return result
