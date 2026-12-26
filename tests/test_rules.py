import pytest

from helpers import A, B, C, D, L, YN, dom, random_read_once_rule
from vfstudy.model import Categories, IntRange
from vfstudy.rules import (All, Any, AtLeast, Choose, Compare, Is, Not, SumAtMost, UnsupportedRule,
                           cells_of, evaluate, validate_rule)


def test_at_least_two_of_three():
    r = AtLeast(2, Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert evaluate(r, {A: "y", B: "y", C: "n"}) is True
    assert evaluate(r, {A: "y", B: "n", C: "n"}) is False


def test_limit_is_a_cell():
    r = SumAtMost((A, B), L)
    assert evaluate(r, {A: 4, B: 6, L: 10}) is True
    assert evaluate(r, {A: 4, B: 6, L: 9}) is False
    assert L in cells_of(r)


def test_compare_both_ways():
    assert evaluate(Compare(A, "<=", L), {A: 3, L: 3}) is True
    assert evaluate(Compare(A, ">=", L), {A: 2, L: 3}) is False


def test_choose_uses_active_branch():
    r = Choose(Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert evaluate(r, {A: "y", B: "n", C: "y"}) is False
    assert evaluate(r, {A: "n", B: "n", C: "y"}) is True


def test_missing_cell_is_an_error():
    with pytest.raises(KeyError):
        evaluate(All(Is(A, "y"), Is(B, "y")), {A: "y"})


NUM = {A: IntRange(0, 9), B: IntRange(0, 9), L: IntRange(0, 9)}


@pytest.mark.parametrize("rule, domains", [
    (All(Is(A, "y"), Any(Is(B, "y"), Is(A, "n"))), dom),                 # repeated cell, nested
    (Choose(Is(A, "y"), Is(B, "y"), Is(A, "n")), dom),                   # repeated through a branch
    (SumAtMost((A, B, A), L), NUM),                                      # repeated item
    (SumAtMost((A, L), L), NUM),                                         # limit is also an item
    (Compare(A, "<=", A), NUM),
    (Is(A, 5), NUM),                                                     # equality on a number
    (Is(A, "z"), dom),                                                   # value outside the domain
    (Compare(A, "<=", B), {A: YN, B: IntRange(0, 3)}),                   # comparison on a category
    (Compare(A, "<", B), NUM),                                           # unknown operator
    (Compare(A, "<=", B), {A: IntRange(0, 3), B: IntRange(3, 9)}),       # always true
    (SumAtMost((A, B), L), {**NUM, L: IntRange(18, 30)}),                # always true
    (SumAtMost((), L), NUM),
    (All(), dom), (Any(), dom), (AtLeast(0, Is(A, "y")), dom), (AtLeast(2, Is(A, "y")), dom),
    (Is(A, "y"), {A: Categories(("y",))}),                               # nothing could differ
    (SumAtMost((A, B), L), {**NUM, B: IntRange(4, 4)}),                  # a number that cannot vary
    (Is(D, "y"), {A: YN}),                                               # no published domain
    (All(*(Is(c, "y") for c in ())), dom),
    ("not a rule", dom),
])
def test_unsupported_rules_are_rejected(rule, domains):
    with pytest.raises(UnsupportedRule):
        validate_rule(rule, domains)


def test_repeat_appearing_only_after_composition_is_rejected():
    claim_1, claim_2 = Compare(A, "<=", L), Compare(B, "<=", L)
    validate_rule(claim_1, NUM)
    validate_rule(claim_2, NUM)
    with pytest.raises(UnsupportedRule, match="more than once"):
        validate_rule(All(claim_1, claim_2), NUM)


def test_too_many_cells_is_rejected():
    from vfstudy.model import Cell
    cells = [Cell("s", "r", str(i)) for i in range(11)]
    with pytest.raises(UnsupportedRule, match="at most 10"):
        validate_rule(All(*(Is(c, "y") for c in cells)), {c: YN for c in cells})


def test_assignment_must_lie_in_domain():
    with pytest.raises(UnsupportedRule):
        validate_rule(Is(A, "y"), dom, {A: "maybe"})
    with pytest.raises(UnsupportedRule):
        validate_rule(Compare(A, "<=", B), NUM, {A: 3, B: 99})
    with pytest.raises(UnsupportedRule):
        validate_rule(Compare(A, "<=", B), NUM, {A: True, B: 4})


def test_supported_random_rules_pass():
    for seed in range(300):
        validate_rule(*(lambda r, x, d: (r, d, x))(*random_read_once_rule(seed)))


def test_domains_reject_nonsense():
    with pytest.raises(ValueError):
        IntRange(3, 2)
    with pytest.raises(ValueError):
        Categories(("a", "a"))
