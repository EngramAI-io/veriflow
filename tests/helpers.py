"""Cells, domains and random rules shared by the tests."""
import random

from vfstudy.model import Categories, Cell, IntRange
from vfstudy.rules import All, Any, AtLeast, Choose, Compare, Is, Not, SumAtMost

A, B, C, D, L, X = (Cell("s", "r", f) for f in "ABCDLX")
YN = Categories(("y", "n"))
FILE = Categories(("none on file", "on file"))
dom = {A: YN, B: YN, C: YN, D: YN, X: FILE}


def random_read_once_rule(seed, max_cells=6, max_categories=3, int_width=40):
    """A random supported rule with an assignment and domains. No cell repeats."""
    rng = random.Random(seed)
    domains, assignment = {}, {}
    budget = rng.randint(1, max_cells)

    def cell(domain):
        c = Cell("s", f"r{len(domains)}", "f")
        domains[c] = domain
        values = list(domain.values())
        assignment[c] = rng.choice(values)
        return c

    def int_cell():
        lo = rng.randint(0, 5)
        return cell(IntRange(lo, lo + rng.randint(1, int_width)))

    def leaf(n):
        if n >= 3 and rng.random() < 0.5:
            items = tuple(int_cell() for _ in range(n - 1))
            lo = sum(domains[i].lo for i in items)
            hi = sum(domains[i].hi for i in items)
            limit_lo = rng.randint(lo, hi - 1)
            limit = cell(IntRange(limit_lo, limit_lo + rng.randint(1, int_width)))
            return SumAtMost(items, limit)
        if n == 2 and rng.random() < 0.6:
            a, b = int_cell(), int_cell()
            op = rng.choice(("<=", ">="))
            lo, hi = domains[a], domains[b]
            always = lo.hi <= hi.lo if op == "<=" else lo.lo >= hi.hi
            never = lo.lo > hi.hi if op == "<=" else lo.hi < hi.lo
            if always or never:
                op = ">=" if op == "<=" else "<="
                always = lo.hi <= hi.lo if op == "<=" else lo.lo >= hi.hi
                never = lo.lo > hi.hi if op == "<=" else lo.hi < hi.lo
            if not (always or never):
                return Compare(a, op, b)
            for c in (a, b):
                domains.pop(c), assignment.pop(c)
        if n == 1:
            k = rng.randint(2, max_categories)
            c = cell(Categories(tuple("pqrst"[:k])))
            return Is(c, rng.choice(domains[c].options))
        return tree(n)

    def split(n, parts):
        cuts = sorted(rng.sample(range(1, n), parts - 1))
        return [b - a for a, b in zip([0, *cuts], [*cuts, n])]

    def tree(n):
        if n == 1:
            return leaf(1)
        kinds = ["all", "any", "atleast"] + (["choose"] if n >= 3 else [])
        kind = rng.choice(kinds)
        if kind == "choose":
            node = Choose(*(build(m) for m in split(n, 3)))
        else:
            parts = [build(m) for m in split(n, rng.randint(2, min(n, 4)))]
            node = {"all": lambda: All(*parts), "any": lambda: Any(*parts),
                    "atleast": lambda: AtLeast(rng.randint(1, len(parts)), *parts)}[kind]()
        return Not(node) if rng.random() < 0.25 else node

    def build(n):
        return leaf(n) if rng.random() < 0.5 else tree(n)

    rule = build(budget)
    return rule, assignment, domains


def subsets(items):
    items = sorted(items)
    return [frozenset(c for i, c in enumerate(items) if m >> i & 1) for m in range(1 << len(items))]
