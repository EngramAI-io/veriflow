"""Deliberately naive reference for support sets, used only to check the real oracle.

Everything here is read off the definitions: the truth value is tabulated over the full
product of the domains and each set of cells is tested against that table on its own.
Nothing is imported from the package except the plain data classes.
"""
from __future__ import annotations

from itertools import combinations
from math import prod

import numpy as np

from vfstudy.model import Categories, Cell, IntRange
from vfstudy.rules import All, Any, AtLeast, Choose, Compare, Is, Not, SumAtMost

MAX_TABLE = 5_000_000


def _cells(rule) -> set[Cell]:
    if isinstance(rule, Is):
        return {rule.cell}
    if isinstance(rule, Compare):
        return {rule.left, rule.right}
    if isinstance(rule, SumAtMost):
        return {*rule.items, rule.limit}
    if isinstance(rule, Not):
        return _cells(rule.part)
    if isinstance(rule, Choose):
        return _cells(rule.cond) | _cells(rule.then) | _cells(rule.otherwise)
    if isinstance(rule, (All, Any, AtLeast)):
        return set().union(*(_cells(p) for p in rule.parts))
    raise TypeError(f"unknown rule node {rule!r}")


def _truth(rule, grid, shape):
    """Truth value at every point; grid[cell] holds that cell's value along its own axis."""
    if isinstance(rule, Is):
        out = grid[rule.cell] == rule.value
    elif isinstance(rule, Compare):
        if rule.op == "<=":
            out = grid[rule.left] <= grid[rule.right]
        elif rule.op == ">=":
            out = grid[rule.left] >= grid[rule.right]
        else:
            raise ValueError(f"unknown comparison {rule.op!r}")
    elif isinstance(rule, SumAtMost):
        total = np.zeros(shape, dtype=np.int64)
        for item in rule.items:
            total = total + grid[item]
        out = total <= grid[rule.limit]
    elif isinstance(rule, Not):
        out = ~_truth(rule.part, grid, shape)
    elif isinstance(rule, Choose):
        out = np.where(_truth(rule.cond, grid, shape),
                       _truth(rule.then, grid, shape),
                       _truth(rule.otherwise, grid, shape))
    elif isinstance(rule, (All, Any, AtLeast)):
        count = np.zeros(shape, dtype=np.int64)
        for part in rule.parts:
            count = count + _truth(part, grid, shape)
        need = {All: len(rule.parts), Any: 1}.get(type(rule))
        out = count >= (rule.k if need is None else need)
    else:
        raise TypeError(f"unknown rule node {rule!r}")
    return np.broadcast_to(np.asarray(out, dtype=bool), shape)


def _tabulate(rule, assignment, domains):
    """(cells in axis order, full truth table, position of the assignment in it)."""
    cells = sorted(_cells(rule))
    values = [list(domains[c].values()) for c in cells]
    shape = tuple(len(v) for v in values)
    if prod(shape) > MAX_TABLE:
        raise ValueError(f"table of {prod(shape)} entries exceeds {MAX_TABLE}")
    grid = {}
    for axis, (cell, vals) in enumerate(zip(cells, values)):
        dtype = np.int64 if isinstance(domains[cell], IntRange) else object
        along = [1] * len(cells)
        along[axis] = len(vals)
        grid[cell] = np.array(vals, dtype=dtype).reshape(along)
    # list.index raises ValueError when the assignment lies outside a domain
    here = tuple(vals.index(assignment[c]) for c, vals in zip(cells, values))
    return cells, _truth(rule, grid, shape), here


def _sufficient(kept, cells, table, here) -> bool:
    """Fix the kept cells at the assignment, let all others range freely, look at every entry."""
    region = table[tuple(i if c in kept else slice(None) for c, i in zip(cells, here))]
    return bool(np.all(region == table[here]))


def exhaustive_support_sets(rule, assignment, domains) -> frozenset[frozenset[Cell]]:
    cells, table, here = _tabulate(rule, assignment, domains)
    sufficient = [frozenset(s) for n in range(len(cells) + 1) for s in combinations(cells, n)
                  if _sufficient(s, cells, table, here)]
    return frozenset(s for s in sufficient if not any(other < s for other in sufficient))


def exhaustive_affected(rule, assignment, domains, withdrawn) -> bool:
    cells, table, here = _tabulate(rule, assignment, domains)
    withdrawn = set(withdrawn)
    return not _sufficient({c for c in cells if c not in withdrawn}, cells, table, here)


# ---------------------------------------------------------------------------------------
# Hand-derived cases. In the comments a..e are yes/no cells, "A" means a == "y";
# t, u, v are three-way categories; k0 has the single option "y", so K is always true;
# m, n, p, q, r, L, M are integers whose ranges are given with each case.

def _cell(name):
    return Cell("s", "r", name)


_NAMES = "a b c d e t u v k0 m n p q r L M".split()
a, b, c, d, e, t, u, v, k0, m, n, p, q, r, L, M = map(_cell, _NAMES)
A, B, C, D, E, K = (Is(cell, "y") for cell in (a, b, c, d, e, k0))
_FIXED = {**{cell: Categories(("y", "n")) for cell in (a, b, c, d, e)},
          **{cell: Categories(("red", "green", "blue")) for cell in (t, u, v)},
          k0: Categories(("y",))}

ADVERSARIAL: list[tuple] = []


def _case(name, rule, values, expected, **ranges):
    """values: "a=y b=n p=3"; expected: "ab cd" is {{a,b},{c,d}}, "-" is the empty set."""
    by_name = dict(zip(_NAMES, (a, b, c, d, e, t, u, v, k0, m, n, p, q, r, L, M)))
    assignment, domains = {}, {}
    for pair in values.split():
        key, text = pair.split("=")
        cell = by_name[key]
        assignment[cell] = int(text) if key in ranges else text
        domains[cell] = IntRange(*ranges[key]) if key in ranges else _FIXED[cell]
    sets = frozenset(frozenset() if word == "-" else frozenset(by_name[ch] for ch in word)
                     for word in expected.split())
    ADVERSARIAL.append((name, rule, assignment, domains, sets))


# --- constants and categories
_case("single-option category is constant", K, "k0=y", "-")
_case("value outside the domain is constantly false", Is(a, "maybe"), "a=y", "-")
_case("three-way category, false", Is(t, "red"), "t=blue", "t")
_case("three-way categories, one of two, both false",
      Any(Is(t, "red"), Is(u, "green")), "t=blue u=red", "tu")
# t matches, u does not, v matches: exactly two hold, so both holders are needed
_case("three-way categories, two of three, exactly met",
      AtLeast(2, Is(t, "red"), Is(u, "green"), Is(v, "blue")), "t=red u=blue v=blue", "tv")

# --- nested negation. not(A and not(B or not C)) is (not A) or B or (not C)
_NEG = Not(All(A, Not(Any(B, Not(C)))))
_case("nested negation, two reasons", _NEG, "a=n b=y c=y", "a b")
_case("nested negation, one reason", _NEG, "a=y b=n c=n", "c")
_case("nested negation, false needs everything", _NEG, "a=y b=n c=y", "abc")
_case("triple negation", Not(Not(Not(A))), "a=y", "a")

# --- at least k
_case("two of three, surplus", AtLeast(2, A, B, C), "a=y b=y c=y", "ab ac bc")
_case("two of three, exactly met", AtLeast(2, A, B, C), "a=y b=y c=n", "ab")
# false means at most one holds, so three of the four must be known to fail
_case("two of four, false by one", AtLeast(2, A, B, C, D), "a=y b=n c=n d=n", "bcd")
_case("two of four, all fail", AtLeast(2, A, B, C, D), "a=n b=n c=n d=n", "abc abd acd bcd")
_case("two of three with a conjunction, false",
      AtLeast(2, All(A, B), C, D), "a=n b=n c=n d=y", "ac bc")
_case("negated two of three", Not(AtLeast(2, A, B, C)), "a=y b=n c=n", "bc")
_case("at least two with one part constant", AtLeast(2, K, A, B), "k0=y a=y b=y", "a b")

# --- choose
_case("choose, both branches true", Choose(A, B, C), "a=y b=y c=y", "ab bc")
_case("choose, both branches false", Choose(A, B, C), "a=n b=n c=n", "ac bc")
_case("choose, then true, otherwise false", Choose(A, B, C), "a=y b=y c=n", "ab")
_case("choose, then false, otherwise true, first taken", Choose(A, B, C), "a=y b=n c=y", "ab")
_case("choose, then true, otherwise false, second taken", Choose(A, B, C), "a=n b=y c=n", "ac")
_case("choose, then false, otherwise true, second taken", Choose(A, B, C), "a=n b=n c=y", "ac")
_case("choose, branches agree through a negation", Choose(A, B, Not(C)), "a=n b=y c=n", "ac bc")
_case("choose, condition has two reasons", Choose(Any(A, B), C, D), "a=y b=y c=y d=y", "ac bc cd")
_case("choose, condition false needs both", Choose(Any(A, B), C, D), "a=n b=n c=n d=y", "abd")
_case("choose on three-way categories, both false",
      Choose(Is(t, "red"), Is(u, "red"), Is(v, "red")), "t=green u=blue v=green", "tv uv")

# --- candidates that are sufficient but not minimal
# value is (not A) or B: at a=y the pair {a,b} is sufficient but b alone already is
_case("choose, constant otherwise branch, first taken", Choose(A, B, K), "a=y b=y k0=y", "b")
_case("choose, constant otherwise branch, second taken", Choose(A, B, K), "a=n b=y k0=y", "a b")
_case("choose, constant condition", Choose(K, B, C), "k0=y b=y c=y", "b")
_case("alternative that is always true", Any(All(A, B), K), "a=y b=y k0=y", "-")
_case("nested alternatives of equal standing",
      Any(All(A, B), All(C, Any(D, E))), "a=y b=y c=y d=y e=y", "ab cd ce")

# --- comparisons
_LE, _GE = Compare(m, "<=", n), Compare(m, ">=", n)
_case("m<=n, equal in the interior", _LE, "m=3 n=3", "mn", m=(0, 5), n=(0, 5))
_case("m<=n, equal at the bottom", _LE, "m=0 n=0", "m", m=(0, 5), n=(0, 5))
_case("m<=n, equal at the top", _LE, "m=5 n=5", "n", m=(0, 5), n=(0, 5))
_case("m<=n, opposite ends", _LE, "m=0 n=5", "m n", m=(0, 5), n=(0, 5))
_case("m<=n, false by one", _LE, "m=4 n=3", "mn", m=(0, 5), n=(0, 5))
# n never reaches 4, so m=4 settles it; n=3 does not, since m could be 0
_case("m<=n, false, left out of reach", _LE, "m=4 n=3", "m", m=(0, 5), n=(0, 3))
_case("m>=n, equal at the bottom", _GE, "m=0 n=0", "n", m=(0, 5), n=(0, 5))
_case("m>=n, equal at the top", _GE, "m=5 n=5", "m", m=(0, 5), n=(0, 5))
# n is at least 2, so m=1 is always below it; n=2 does not settle it
_case("m>=n, false, left below the range", _GE, "m=1 n=2", "m", m=(0, 5), n=(2, 6))
_case("m<=n, ranges touch, constant", _LE, "m=2 n=2", "-", m=(0, 2), n=(2, 4))

# --- sums
_SUM = SumAtMost((p, q), L)
_W = dict(p=(0, 3), q=(0, 3), L=(0, 6))
_case("sum exactly at the limit", _SUM, "p=1 q=2 L=3", "pqL", **_W)
_case("sum over by one", _SUM, "p=2 q=2 L=3", "pqL", **_W)
_case("limit at the largest possible sum", _SUM, "p=1 q=2 L=6", "L", **_W)
_case("other item at its maximum lands on the limit", _SUM, "p=0 q=2 L=3", "pL", **_W)
# 0+3<=3 either way round, and 0+0 is within every possible limit
_case("both items at zero", _SUM, "p=0 q=0 L=3", "pL qL pq", **_W)
# each item alone beats a limit of 2; 3+3=6 is still allowed when the limit is 6
_case("sum false, either item enough", _SUM, "p=3 q=3 L=2", "pL qL", **_W)
_case("sum false, limit cannot reach the sum", _SUM, "p=3 q=3 L=2", "pL qL pq",
      p=(0, 3), q=(0, 3), L=(0, 5))
_case("negated sum", Not(_SUM), "p=3 q=3 L=2", "pL qL", **_W)
_case("small item cannot matter, true", _SUM, "p=2 q=1 L=4", "pL", p=(0, 5), q=(0, 1), L=(0, 6))
_case("small item cannot matter, false", _SUM, "p=5 q=0 L=4", "pL", p=(0, 5), q=(0, 1), L=(0, 6))
# the limit is 3 or 4 and the sum at most 4: p=2 gives at most 3
_case("narrow uncertain limit, item settles it", _SUM, "p=2 q=1 L=3", "p",
      p=(0, 3), q=(0, 1), L=(3, 4))
# L=4 covers the largest sum; q=0 caps the sum at 3; p=3 could still meet q=1 and L=3
_case("narrow uncertain limit, limit or small item", _SUM, "p=3 q=0 L=4", "q L",
      p=(0, 3), q=(0, 1), L=(3, 4))
_case("negative values", _SUM, "p=-2 q=1 L=0", "pL", p=(-2, 2), q=(-2, 2), L=(-4, 4))
# one known 1 caps the sum at 1+2+2=5; none known allows 6
_case("three items, any one with the limit", SumAtMost((p, q, r), L), "p=1 q=1 r=1 L=5",
      "pL qL rL", p=(0, 2), q=(0, 2), r=(0, 2), L=(0, 6))

# --- rules that use a cell more than once
_case("repeat: absorbed alternative", Any(A, All(A, B)), "a=y b=y", "a")
_case("repeat: excluded middle", Any(A, Not(A)), "a=n", "-")
_case("repeat: contradiction", All(A, B, Not(A)), "a=y b=y", "-")
_case("repeat: alternatives of different size",
      Any(A, All(B, C), All(A, B)), "a=y b=y c=y", "a bc")
_case("repeat: consensus of two cases",
      Any(All(A, B), All(Not(A), C)), "a=y b=y c=y", "ab bc")
_case("repeat: majority from pairs",
      Any(All(A, B), All(A, C), All(B, C)), "a=n b=n c=n", "ab ac bc")
_case("repeat: exactly one of two",
      Any(All(A, Not(B)), All(Not(A), B)), "a=y b=n", "ab")
# a counts twice, so it alone decides whether two of the three hold
_case("repeat: a part listed twice", AtLeast(2, A, A, B), "a=n b=y", "a")
# the value is A or B
_case("repeat: choose returns its condition", Choose(A, A, B), "a=y b=y", "a b")
_case("repeat: every option of a category",
      Any(Is(t, "red"), Is(t, "green"), Is(t, "blue")), "t=green", "-")
_case("repeat: two options cannot both hold", All(Is(t, "red"), Is(t, "green")), "t=red", "-")
_case("repeat: cell compared with itself", Compare(m, "<=", m), "m=2", "-", m=(0, 5))
_case("repeat: total order", Any(_LE, _GE), "m=2 n=3", "-", m=(0, 5), n=(0, 5))
# equality: even at the bottom of the range both are needed
_case("repeat: equality from two comparisons", All(_LE, _GE), "m=0 n=0", "mn",
      m=(0, 5), n=(0, 5))
# n=0 is below every p, and m=0 then satisfies the first part
_case("repeat: chain at the bottom", All(_LE, Compare(n, "<=", p)), "m=0 n=0 p=0", "mn",
      m=(0, 3), n=(0, 3), p=(0, 3))
# 2p<=L with L at least 3: p=1 settles it. Counting p once would make the rule constant.
_case("repeat: item counted twice", SumAtMost((p, p), L), "p=1 L=4", "p", p=(0, 3), L=(3, 6))
# p+L<=L is p<=0
_case("repeat: limit is also an item", SumAtMost((p, L), L), "p=0 L=2", "p",
      p=(0, 3), L=(0, 3))
# p=0 caps the sum at 2=L, and L=2<=M needs M because M could be 0
_case("repeat: limit is itself limited", All(_SUM, Compare(L, "<=", M)), "p=0 q=2 L=2 M=4",
      "pLM", p=(0, 2), q=(0, 2), L=(0, 4), M=(0, 4))
