"""The fast oracle against the separately written exhaustive one, which makes no simplifying assumption."""
import random
from itertools import product

import pytest

import vfstudy.oracle as oracle
from exhaustive_oracle import ADVERSARIAL, exhaustive_affected, exhaustive_support_sets
from helpers import random_read_once_rule
from vfstudy.lexicon import DOMAINS
from vfstudy.oracle import support_affected, support_sets, support_sets_brute
from vfstudy.rules import UnsupportedRule, cells_of, cell_uses
from vfstudy.worlds import SKELETONS, admitted_world, with_probe

SMALL = [random_read_once_rule(seed, max_cells=5, max_categories=4, int_width=6) for seed in range(600)]


def table_size(rule, domains):
    size = 1
    for c in cells_of(rule):
        size *= len(domains[c].values())
    return size


def test_random_rules_over_full_domains():
    checked = 0
    for r, x, d in SMALL:
        if table_size(r, d) <= 60_000:
            assert support_sets(r, x, d) == support_sets_brute(r, x, d) == exhaustive_support_sets(r, x, d)
            checked += 1
    assert checked >= 550


@pytest.mark.parametrize("case", ADVERSARIAL, ids=lambda c: c[0])
def test_adversarial_rules_are_right_or_refused(case):
    name, rule, x, d, expected = case
    uses = cell_uses(rule)
    if len(uses) != len(set(uses)):
        with pytest.raises(UnsupportedRule):
            support_sets(rule, x, d)
        return
    try:
        got = support_sets(rule, x, d)
    except UnsupportedRule:
        return                      # refusing is allowed, a wrong answer is not
    assert got == expected == support_sets_brute(rule, x, d)


def test_most_adversarial_rules_are_answered():
    answered = 0
    for _, rule, x, d, _ in ADVERSARIAL:
        try:
            support_sets(rule, x, d)
            answered += 1
        except UnsupportedRule:
            pass
    assert answered >= 40


def test_composed_rules_of_generated_worlds():
    """Decision rules at their real ranges, for every domain and every skeleton small enough to tabulate."""
    checked = 0
    for domain, s, how in product(DOMAINS, SKELETONS, ("formula",)):
        w = admitted_world(2, domain, with_probe(s), 0.5, how)
        for name, rule in w.rules.items():
            if table_size(rule, w.domains) > 1_200_000:
                continue
            sets, cells = support_sets(rule, w.assignment, w.domains), sorted(cells_of(rule))
            rng = random.Random(f"{domain}{s}{name}")
            tries = [frozenset({c}) for c in cells] + [frozenset(rng.sample(cells, min(len(cells), 2 + i % 2))) for i in range(6)]
            for withdrawn in tries:
                assert support_affected(sets, withdrawn) == exhaustive_affected(rule, w.assignment, w.domains, withdrawn)
                checked += 1
    assert checked > 400


def test_witness_check_accepts_the_truth_and_catches_wrong_sets():
    caught = tried = 0
    for r, x, d in SMALL[:200]:
        sets = support_sets(r, x, d)
        assert oracle.witness_problems(r, x, d, sets, seed=1) == []
        for s in sets:
            if len(s) > 1:                              # drop one cell: no longer sufficient
                tried += 1
                caught += bool(oracle.witness_problems(r, x, d, {s - {sorted(s)[0]}}, seed=1))
            extra = sorted(cells_of(r) - s)
            if extra:                                   # add one: no longer minimal
                assert oracle.witness_problems(r, x, d, {s | {extra[0]}}, seed=1)
    assert tried > 50 and caught / tried > 0.95


BREAKS = {
    "forget that agreeing branches need no condition":
        ("if evaluate(then, x) == evaluate(otherwise, x):", "if False:"),
    "off by one when a threshold fails": ("len(parts) - k + 1", "len(parts) - k + 2"),
    "unknown numbers take the harmless end": ("(c in small) == truth", "(c in small) != truth"),
    "keep non-minimal sets": ("if not any(k <= s for k in kept):", "if True:"),
}


@pytest.mark.parametrize("name", BREAKS)
def test_a_broken_oracle_would_be_noticed(name):
    source = open(oracle.__file__).read()
    old, new = BREAKS[name]
    assert source.count(old) == 1
    broken = {"__name__": "vfstudy.broken", "__package__": "vfstudy"}
    exec(compile(source.replace(old, new), "broken", "exec"), broken)
    wrong = 0
    for r, x, d in SMALL[:300]:
        if table_size(r, d) <= 20_000:
            try:
                wrong += broken["support_sets"](r, x, d) != support_sets(r, x, d)
            except TypeError:
                wrong += 1
    assert wrong > 0
