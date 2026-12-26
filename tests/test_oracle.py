from itertools import product

import pytest

from helpers import A, B, C, D, L, X, dom, random_read_once_rule, subsets
from vfstudy.model import IntRange
from vfstudy.oracle import core, support_affected, support_sets, support_sets_brute, value_affected
from vfstudy.rules import (All, Any, AtLeast, Choose, Compare, Is, Not, SumAtMost, UnsupportedRule, cells_of)


def fs(*sets):
    return frozenset(frozenset(s) for s in sets)


ALL_YES = {A: "y", B: "y", C: "y", D: "y"}


def test_alternatives():
    r = Any(All(Is(A, "y"), Is(B, "y")), All(Is(C, "y"), Is(D, "y")))
    assert support_sets(r, ALL_YES, dom) == fs({A, B}, {C, D})
    assert core(support_sets(r, ALL_YES, dom)) == frozenset()


def test_absence_is_required():
    r = All(Is(A, "y"), Not(Is(X, "on file")))
    assert support_sets(r, {A: "y", X: "none on file"}, dom) == fs({A, X})


def test_requirement_depends_on_published_range():
    r, x = SumAtMost((A, B), L), {A: 40, B: 30, L: 100}
    wide = {A: IntRange(0, 500), B: IntRange(0, 500), L: IntRange(0, 500)}
    tight = {**wide, B: IntRange(0, 60)}
    assert support_sets(r, x, wide) == fs({A, B, L})
    assert support_sets(r, x, tight) == fs({A, L})


def test_exceeded_sum_needs_only_enough_items():
    d = {A: IntRange(0, 50), B: IntRange(0, 50), C: IntRange(0, 50), L: IntRange(0, 60)}
    x = {A: 40, B: 30, C: 25, L: 60}
    assert support_sets(SumAtMost((A, B, C), L), x, d) == fs({A, B}, {A, C})


def test_choose_needs_no_condition_when_branches_agree():
    r = Choose(Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert support_sets(r, {A: "y", B: "y", C: "y"}, dom) == fs({A, B}, {B, C})
    assert support_sets(r, {A: "y", B: "y", C: "n"}, dom) == fs({A, B})


def test_at_least_when_it_fails():
    r = AtLeast(2, Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert support_sets(r, {A: "n", B: "n", C: "y"}, dom) == fs({A, B})


def test_two_implementations_agree():
    for seed in range(500):
        r, x, d = random_read_once_rule(seed)
        assert support_sets(r, x, d) == support_sets_brute(r, x, d), seed


def test_both_implementations_refuse_unsupported_rules():
    repeated = All(Compare(A, "<=", L), Compare(B, "<=", L))
    d, x = {A: IntRange(0, 9), B: IntRange(0, 9), L: IntRange(0, 9)}, {A: 1, B: 2, L: 5}
    for f in (support_sets, support_sets_brute):
        with pytest.raises(UnsupportedRule):
            f(repeated, x, d)
        with pytest.raises(UnsupportedRule):
            f(Is(A, 5), x, d)
        with pytest.raises(UnsupportedRule):
            f(Compare(A, "<=", L), {A: 1, L: 99}, d)


def test_flat_and_grouped_safety_conditions():
    """Propositions 2(a), 2(b) and 2(c), for every withdrawal and every pair of declared groups."""
    for seed in range(100):
        r, x, d = random_read_once_rule(seed, max_cells=4)
        s, sub = support_sets(r, x, d), subsets(cells_of(r))
        for g1, g2 in product(sub, repeat=2):
            flat = any(support_affected(s, w) and not w & g1 for w in sub)
            single = any(support_affected(s, w) and not w & g1 for w in sub if len(w) == 1)
            grouped = any(support_affected(s, w) and (not w & g1 or not w & g2) for w in sub)
            assert flat == (not any(e <= g1 for e in s))
            assert single == (not core(s) <= g1)
            assert grouped == (not all(any(e <= g for e in s) for g in (g1, g2)))


def test_value_affected():
    r = Compare(A, "<=", L)
    assert value_affected(r, {A: 3, L: 5}, {A: 9}) is True
    assert value_affected(r, {A: 3, L: 5}, {A: 4}) is False
