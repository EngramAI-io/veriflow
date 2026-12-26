"""The rule language, its evaluation, and the structural checks the oracle relies on."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Union

from .model import Assignment, Categories, Cell, Domains, IntRange

MAX_CELLS = 10


class UnsupportedRule(ValueError):
    """The rule breaks a condition under which support sets are computed exactly."""


@dataclass(frozen=True)
class Is:
    cell: Cell
    value: str


@dataclass(frozen=True)
class Compare:
    left: Cell
    op: str
    right: Cell


@dataclass(frozen=True)
class SumAtMost:
    items: tuple[Cell, ...]
    limit: Cell


@dataclass(frozen=True, init=False)
class All:
    parts: tuple["Rule", ...]

    def __init__(self, *parts):
        object.__setattr__(self, "parts", parts)


@dataclass(frozen=True, init=False)
class Any:
    parts: tuple["Rule", ...]

    def __init__(self, *parts):
        object.__setattr__(self, "parts", parts)


@dataclass(frozen=True)
class Not:
    part: "Rule"


@dataclass(frozen=True, init=False)
class AtLeast:
    k: int
    parts: tuple["Rule", ...]

    def __init__(self, k, *parts):
        object.__setattr__(self, "k", k)
        object.__setattr__(self, "parts", parts)


@dataclass(frozen=True)
class Choose:
    cond: "Rule"
    then: "Rule"
    otherwise: "Rule"


Rule = Union[Is, Compare, SumAtMost, All, Any, Not, AtLeast, Choose]


def evaluate(rule: Rule, x: Assignment) -> bool:
    match rule:
        case Is(cell, value):
            return x[cell] == value
        case Compare(left, op, right):
            if op not in ("<=", ">="):
                raise UnsupportedRule(f"unknown operator {op!r}")
            return x[left] <= x[right] if op == "<=" else x[left] >= x[right]
        case SumAtMost(items, limit):
            return sum(x[i] for i in items) <= x[limit]
        case All(parts):
            return all([evaluate(p, x) for p in parts])
        case Any(parts):
            return any([evaluate(p, x) for p in parts])
        case Not(part):
            return not evaluate(part, x)
        case AtLeast(k, parts):
            return sum([evaluate(p, x) for p in parts]) >= k
        case Choose(cond, then, otherwise):
            return evaluate(then if evaluate(cond, x) else otherwise, x)
    raise UnsupportedRule(f"unknown rule node {rule!r}")


def children(rule: Rule) -> tuple[Rule, ...]:
    match rule:
        case All(parts) | Any(parts) | AtLeast(_, parts):
            return tuple(parts)
        case Not(part):
            return (part,)
        case Choose(cond, then, otherwise):
            return (cond, then, otherwise)
        case Is() | Compare() | SumAtMost():
            return ()
    raise UnsupportedRule(f"unknown rule node {rule!r}")


def cell_uses(rule: Rule) -> list[Cell]:
    """Every use of a cell, repeats included."""
    match rule:
        case Is(cell, _):
            return [cell]
        case Compare(left, _, right):
            return [left, right]
        case SumAtMost(items, limit):
            return [*items, limit]
    return [c for part in children(rule) for c in cell_uses(part)]


def cells_of(rule: Rule) -> frozenset[Cell]:
    return frozenset(cell_uses(rule))


def validate_rule(rule: Rule, domains: Domains, assignment: Assignment | None = None) -> None:
    """Raise UnsupportedRule unless support sets can be computed exactly for this rule.

    Must be called on the composed, end-to-end rule: rules that are fine on their own can share
    a cell once they are combined.
    """
    uses = cell_uses(rule)
    repeated = sorted({c for c in uses if uses.count(c) > 1})
    if repeated:
        raise UnsupportedRule(f"cells used more than once: {repeated}")
    if len(uses) > MAX_CELLS:
        raise UnsupportedRule(f"{len(uses)} cells; at most {MAX_CELLS} are supported")
    for cell in uses:
        if cell not in domains:
            raise UnsupportedRule(f"no published domain for {cell}")
        if assignment is not None and (cell not in assignment or assignment[cell] not in domains[cell]):
            raise UnsupportedRule(f"value of {cell} is missing or outside its domain")
    _check_node(rule, domains)


def _check_node(rule: Rule, domains: Domains) -> None:
    def numeric(cells):
        for c in cells:
            if not isinstance(domains[c], IntRange):
                raise UnsupportedRule(f"{c} is not numeric")
            if domains[c].lo == domains[c].hi:
                raise UnsupportedRule(f"{c} has only one possible value")
        return [domains[c] for c in cells]

    match rule:
        case Is(cell, value):
            d = domains[cell]
            if not isinstance(d, Categories):
                raise UnsupportedRule(f"equality test on numeric cell {cell}")
            if value not in d or len(d.options) < 2:
                raise UnsupportedRule(f"test on {cell} is constant over its domain")
        case Compare(left, op, right):
            if op not in ("<=", ">="):
                raise UnsupportedRule(f"unknown operator {op!r}")
            a, b = numeric((left, right))
            if op == ">=":
                a, b = b, a
            if a.hi <= b.lo or a.lo > b.hi:
                raise UnsupportedRule("comparison is constant over its domains")
        case SumAtMost(items, limit):
            if not items:
                raise UnsupportedRule("empty sum")
            ds, lim = numeric(items), numeric((limit,))[0]
            if sum(d.hi for d in ds) <= lim.lo or sum(d.lo for d in ds) > lim.hi:
                raise UnsupportedRule("sum test is constant over its domains")
        case All(parts) | Any(parts):
            if not parts:
                raise UnsupportedRule("empty conjunction or disjunction")
        case AtLeast(k, parts):
            if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= len(parts):
                raise UnsupportedRule(f"at least {k!r} of {len(parts)}")
    for part in children(rule):
        _check_node(part, domains)
