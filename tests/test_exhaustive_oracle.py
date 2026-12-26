import random
from itertools import combinations, product

import pytest

from exhaustive_oracle import ADVERSARIAL, exhaustive_affected, exhaustive_support_sets
from vfstudy.model import Categories, Cell, IntRange
from vfstudy.rules import All, Any, AtLeast, Choose, Compare, Is, Not, SumAtMost

COLOURS = ("red", "green", "blue")


def subsets(cells):
    cells = sorted(set(cells))
    return [frozenset(s) for size in range(len(cells) + 1) for s in combinations(cells, size)]


def random_rule(rng, cats, ints, depth, used):
    """Draws cells with replacement, so reuse is common. `used` logs every occurrence."""
    def take(pool):
        used.append(rng.choice(pool))
        return used[-1]

    if depth == 0 or rng.random() < 0.15:
        kind = rng.choice(["is", "is", "compare", "sum"])
        if kind == "is":
            return Is(take(cats), rng.choice(COLOURS))
        if kind == "compare":
            return Compare(take(ints), rng.choice(["<=", ">="]), take(ints))
        return SumAtMost(tuple(take(ints) for _ in range(rng.randint(1, 3))), take(ints))

    def sub():
        return random_rule(rng, cats, ints, depth - 1, used)

    kind = rng.choice(["all", "any", "not", "atleast", "choose"])
    if kind == "not":
        return Not(sub())
    if kind == "choose":
        return Choose(sub(), sub(), sub())
    parts = [sub() for _ in range(rng.randint(2, 3))]
    if kind == "atleast":
        return AtLeast(rng.randint(1, len(parts)), *parts)
    return (All if kind == "all" else Any)(*parts)


def random_cases(count=200, seed=20261226):
    rng = random.Random(seed)
    cats = [Cell("s", "r", f"c{i}") for i in range(3)]
    ints = [Cell("s", "r", f"i{i}") for i in range(3)]
    out = []
    for _ in range(count):
        used = []
        rule = random_rule(rng, cats, ints, rng.randint(1, 2), used)
        domains = {cell: Categories(COLOURS[:rng.randint(2, 3)]) for cell in cats}
        for cell in ints:
            lo = rng.randint(-1, 1)
            domains[cell] = IntRange(lo, lo + rng.randint(1, 3))
        x = {cell: rng.choice(list(dom.values())) for cell, dom in domains.items()}
        out.append((rule, x, domains, used))
    return out


RANDOM = random_cases()


def truth(rule, x):
    """One assignment at a time in plain Python, to check the vectorised table."""
    match rule:
        case Is():
            return x[rule.cell] == rule.value
        case Compare(op="<="):
            return x[rule.left] <= x[rule.right]
        case Compare(op=">="):
            return x[rule.left] >= x[rule.right]
        case SumAtMost():
            return sum(x[i] for i in rule.items) <= x[rule.limit]
        case All():
            return all(truth(part, x) for part in rule.parts)
        case Any():
            return any(truth(part, x) for part in rule.parts)
        case Not():
            return not truth(rule.part, x)
        case AtLeast():
            return sum(truth(part, x) for part in rule.parts) >= rule.k
        case Choose():
            return truth(rule.then if truth(rule.cond, x) else rule.otherwise, x)
    raise TypeError(rule)


def affected_in_plain_python(rule, x, domains, withdrawn):
    free = sorted(withdrawn)
    return any(truth(rule, {**x, **dict(zip(free, values))}) != truth(rule, x)
               for values in product(*(domains[cell].values() for cell in free)))


def test_adversarial_list_is_large_enough():
    names = [case[0] for case in ADVERSARIAL]
    assert len(names) == len(set(names)) >= 25
    assert sum(name.startswith("repeat:") for name in names) >= 5


@pytest.mark.parametrize("name, rule, x, domains, expected", ADVERSARIAL,
                         ids=[case[0] for case in ADVERSARIAL])
def test_adversarial(name, rule, x, domains, expected):
    assert exhaustive_support_sets(rule, x, domains) == expected
    for withdrawn in subsets(domains):
        hit = not any(s.isdisjoint(withdrawn) for s in expected)
        assert exhaustive_affected(rule, x, domains, withdrawn) == hit


def test_random_rules_are_varied():
    reused = sum(len(set(used)) < len(used) for *_, used in RANDOM)
    supports = [exhaustive_support_sets(rule, x, domains) for rule, x, domains, _ in RANDOM]
    assert 50 <= reused <= len(RANDOM) - 20
    assert sum(s != {frozenset()} for s in supports) >= 100
    assert sum(len(s) > 1 for s in supports) >= 30
    assert 50 <= sum(truth(rule, x) for rule, x, *_ in RANDOM) <= 150


def test_affected_agrees_with_support_sets_on_random_rules():
    for rule, x, domains, used in RANDOM:
        support = exhaustive_support_sets(rule, x, domains)
        for withdrawn in subsets(used):
            hit = not any(s.isdisjoint(withdrawn) for s in support)
            assert exhaustive_affected(rule, x, domains, withdrawn) == hit, (rule, x, withdrawn)


def test_affected_agrees_with_plain_python_on_random_rules():
    for rule, x, domains, used in RANDOM[:120]:
        for withdrawn in subsets(used):
            assert (exhaustive_affected(rule, x, domains, withdrawn)
                    == affected_in_plain_python(rule, x, domains, withdrawn)), (rule, x, withdrawn)


def test_cells_outside_the_rule_do_not_matter():
    a, other = Cell("s", "r", "a"), Cell("s", "r", "other")
    domains = {a: Categories(COLOURS), other: Categories(COLOURS)}
    x = {a: "red", other: "red"}
    assert exhaustive_support_sets(Is(a, "red"), x, domains) == {frozenset({a})}
    assert not exhaustive_affected(Is(a, "red"), x, domains, {other})


def test_table_size_limit():
    cells = [Cell("s", "r", f"n{i}") for i in range(4)]
    rule = SumAtMost(tuple(cells[:3]), cells[3])
    x = dict.fromkeys(cells, 0)
    too_big = dict.fromkeys(cells, IntRange(0, 49))
    with pytest.raises(ValueError):
        exhaustive_support_sets(rule, x, too_big)
    with pytest.raises(ValueError):
        exhaustive_affected(rule, x, too_big, set())


def test_assignment_outside_domain_is_rejected():
    a = Cell("s", "r", "a")
    with pytest.raises(ValueError):
        exhaustive_support_sets(Is(a, "red"), {a: "purple"}, {a: Categories(COLOURS)})
