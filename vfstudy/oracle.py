"""Ground truth: exact support sets and affected labels.

Two implementations. `support_sets` recurses on the rule tree and is fast. `support_sets_brute`
tests every subset of cells against every completion, with integer ranges reduced to their ends and
the actual value. Both refuse rules that break the conditions in rules.validate_rule. The tests add
a third, separately written one that enumerates full domains and shares no code with these.
"""
from __future__ import annotations

import random
from itertools import combinations, product

import numpy as np

from .model import Assignment, Cell, Domains, IntRange
from .rules import (All, Any, AtLeast, Choose, Compare, Is, Not, Rule, SumAtMost, UnsupportedRule,
                    cells_of, evaluate, validate_rule)

SupportSets = frozenset[frozenset[Cell]]


def _minimal(sets) -> SupportSets:
    kept: list[frozenset[Cell]] = []
    for s in sorted(set(sets), key=len):
        if not any(k <= s for k in kept):
            kept.append(s)
    return frozenset(kept)


def _join(families) -> list[frozenset[Cell]]:
    """One support set from every family, united."""
    return [frozenset().union(*choice) for choice in product(*families)]


def support_sets(rule: Rule, assignment: Assignment, domains: Domains) -> SupportSets:
    validate_rule(rule, domains, assignment)
    return _recurse(rule, assignment, domains)


def _recurse(rule: Rule, x: Assignment, d: Domains) -> SupportSets:
    match rule:
        case Is(cell, _):
            return frozenset({frozenset({cell})})
        case Compare() | SumAtMost():
            return _numeric(rule, x, d)
        case Not(part):
            return _recurse(part, x, d)
        case All(parts):
            return _threshold(len(parts), parts, x, d)
        case Any(parts):
            return _threshold(1, parts, x, d)
        case AtLeast(k, parts):
            return _threshold(k, parts, x, d)
        case Choose(cond, then, otherwise):
            c, t, o = (_recurse(p, x, d) for p in (cond, then, otherwise))
            sets = _join([c, t if evaluate(cond, x) else o])
            if evaluate(then, x) == evaluate(otherwise, x):
                sets += _join([t, o])
            return _minimal(sets)
    raise UnsupportedRule(f"unknown rule node {rule!r}")


def _threshold(k: int, parts, x: Assignment, d: Domains) -> SupportSets:
    """`k` parts that hold settle it. Otherwise `n - k + 1` parts that fail do."""
    holds = [evaluate(p, x) for p in parts]
    truth = sum(holds) >= k
    need = k if truth else len(parts) - k + 1
    families = [_recurse(p, x, d) for p, h in zip(parts, holds) if h == truth]
    return _minimal(s for chosen in combinations(families, need) for s in _join(chosen))


def _numeric(rule: Rule, x: Assignment, d: Domains) -> SupportSets:
    """Known cells keep their value, unknown ones take the end of their range that hurts most."""
    truth, cells = evaluate(rule, x), sorted(cells_of(rule))
    if isinstance(rule, SumAtMost):
        small = set(rule.items)                              # cells whose growth can break the test
    else:
        small = {rule.left if rule.op == "<=" else rule.right}
    worst = {c: (d[c].hi if (c in small) == truth else d[c].lo) for c in cells}
    found = []
    for size in range(len(cells) + 1):
        for known in combinations(cells, size):
            if evaluate(rule, {**worst, **{c: x[c] for c in known}}) == truth:
                found.append(frozenset(known))
    return _minimal(found)


def support_sets_brute(rule: Rule, assignment: Assignment, domains: Domains) -> SupportSets:
    validate_rule(rule, domains, assignment)
    cells = sorted(cells_of(rule))
    options = []
    for c in cells:
        dom = domains[c]
        values = {dom.lo, dom.hi} if isinstance(dom, IntRange) else set(dom.options)
        options.append([assignment[c], *sorted(values - {assignment[c]})])
    table = np.array([evaluate(rule, dict(zip(cells, combo))) for combo in product(*options)])
    differs = (table != table[0]).reshape([len(o) for o in options])
    found: list[frozenset[Cell]] = []
    for size in range(len(cells) + 1):
        for known in combinations(range(len(cells)), size):
            s = frozenset(cells[i] for i in known)
            if any(f <= s for f in found):
                continue
            if not differs[tuple(0 if i in known else slice(None) for i in range(len(cells)))].any():
                found.append(s)
    return frozenset(found)


def witness_problems(rule: Rule, assignment: Assignment, domains: Domains, sets, seed: int, samples: int = 200) -> list[str]:
    """Direct evidence for or against claimed support sets, at the real ranges and with no assumption on the rule.

    Minimal: without any one of its cells, some completion must flip the answer. Sufficient: random
    completions, half of them drawn from the ends of ranges, must never flip it.
    """
    rng, cells, truth, why = random.Random(seed), sorted(cells_of(rule)), evaluate(rule, assignment), []

    def draw(c):
        values = domains[c].values()
        return rng.choice((values[0], values[-1])) if rng.random() < 0.5 else rng.choice(values)

    def flips(known, tries):
        free = [c for c in cells if c not in known]
        ends = [sorted({domains[c].values()[0], domains[c].values()[-1]} if isinstance(domains[c], IntRange)
                       else set(domains[c].values())) for c in free]
        corners = product(*ends) if tries is None else ([draw(c) for c in free] for _ in range(tries))
        return any(evaluate(rule, {**assignment, **dict(zip(free, combo))}) != truth for combo in corners)

    for s in sets:
        if flips(s, samples):
            why.append(f"not sufficient: {sorted(s)}")
        for c in sorted(s):
            if not flips(s - {c}, samples) and not flips(s - {c}, None):
                why.append(f"not minimal: {c} is not needed in {sorted(s)}")
    return why


def core(sets: SupportSets) -> frozenset[Cell]:
    return frozenset.intersection(*sets)


def support_affected(sets: SupportSets, withdrawn: frozenset[Cell]) -> bool:
    return all(s & withdrawn for s in sets)


def value_affected(rule: Rule, assignment: Assignment, changes: Assignment) -> bool:
    return evaluate(rule, assignment) != evaluate(rule, {**assignment, **changes})
