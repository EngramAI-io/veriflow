import math

import numpy as np
import pytest

from vfstudy.stats import (bootstrap, bounded, critical, exact_upper, holm, lower_band, rate, tail, verdict, wald)


def test_distributions_match_published_tables():
    assert tail(1.959964) == pytest.approx(0.05, abs=1e-6)
    for df, t95 in ((1, 12.7062), (5, 2.5706), (35, 2.0301), (100, 1.9840)):
        assert critical(0.05, df) == pytest.approx(t95, abs=1e-4)
    assert critical(0.025) == pytest.approx(2.241403, abs=1e-5)
    assert exact_upper(0, 300) == pytest.approx(1 - 0.025 ** (1 / 300), abs=1e-9)
    assert exact_upper(5, 50) == pytest.approx(0.2181, abs=1e-4)       # Clopper-Pearson for 5 of 50: 0.0333 to 0.2181
    assert exact_upper(3, 3) == 1


def test_wald_by_hand():
    d = [1, 0, 0, -1, 1, 1, 0, 0]
    t = wald({"m": {str(i): x for i, x in enumerate(d)}})
    se = np.std(d, ddof=1) / math.sqrt(8)
    assert t.interval.estimate == 0.25 and t.se == pytest.approx(se)
    assert t.df == 7 and t.p == pytest.approx(tail(0.25 / se, 7))


def test_models_are_weighted_equally_whatever_their_number_of_usable_worlds():
    data = {"a": {str(i): 1.0 for i in range(90)} | {"x": 0.0}, "b": {"0": 0.0, "1": 0.0}}
    assert wald(data).interval.estimate == pytest.approx(0.5 * 90 / 91) == bootstrap(data, n=10).estimate


def test_repeating_worlds_across_models_does_not_narrow_the_interval():
    rng = np.random.default_rng(0)
    one = {str(i): float(x) for i, x in enumerate(rng.normal(0, 1, 60))}
    copies = {f"m{k}": one for k in range(5)}
    assert wald(copies).se == pytest.approx(wald({"m": one}).se)
    a, b = bootstrap(copies), bootstrap({"m": one})
    assert (a.low, a.high) == pytest.approx((b.low, b.high))


def test_shared_templates_widen_the_interval():
    rng = np.random.default_rng(1)
    effect = rng.normal(0, 1, 12)
    data = {"m": {str(i): float(effect[i % 12] + rng.normal(0, 0.3)) for i in range(240)}}
    groups = {str(i): str(i % 12) for i in range(240)}
    assert wald(data, groups).se > 2 * wald(data).se
    wide, narrow = bootstrap(data, groups), bootstrap(data)
    assert wide.high - wide.low > 2 * (narrow.high - narrow.low) and wide.clusters == 12


def test_coverage_and_false_alarms():
    rng = np.random.default_rng(2)
    hits = wrong = clustered = 0
    for s in range(300):
        hits += (lambda i: i.low <= 0.8 <= i.high)(rate({str(i): float(x) for i, x in enumerate(rng.random(100) < 0.8)}, n=600, seed=s))
        wrong += wald({"m": {str(i): float(x) for i, x in enumerate(rng.choice([-1, 0, 1], 100, p=[.15, .7, .15]))}}).p < 0.05
        e = rng.normal(0, 1, 18)
        clustered += wald({"m": {str(i): float(e[i % 18] + rng.normal()) for i in range(90)}},
                          {str(i): str(i % 18) for i in range(90)}).p < 0.05
    assert 0.91 <= hits / 300 <= 0.98 and wrong / 300 <= 0.09 and clustered / 300 <= 0.09


def test_nothing_varied():
    same = wald({"m": {str(i): 0.0 for i in range(5)}})
    assert same.p == 1 and same.interval.high == pytest.approx(exact_upper(0, 5))
    assert not bounded({"m": {str(i): 0.0 for i in range(5)}}) and bounded({"m": {str(i): 0.0 for i in range(100)}})
    assert wald({"m": {str(i): -1.0 for i in range(10)}}).p == pytest.approx(2 ** -9)
    assert wald({}).p is None and wald({"m": {"1": 1.0}}).p is None


def test_holm():
    assert holm([.01, .04, .03]) == pytest.approx([.03, .06, .06])
    assert holm([.012, .001, .5, .9]) == pytest.approx([.036, .004, 1, 1])


def test_opposite_effects_in_two_models_are_not_bounded():
    rng = np.random.default_rng(3)
    up, down = ({str(i): float(x) for i, x in enumerate(rng.choice([0, s], 400, p=[.7, .3]))} for s in (1, -1))
    pooled = wald({"a": up, "b": down}, level=0.975).interval
    assert pooled.inside(0.10) and not bounded({"a": up, "b": down})
    flat = {str(i): float(x) for i, x in enumerate(rng.choice([0, 1, -1], 2000, p=[.9, .05, .05]))}
    assert bounded({"a": flat, "b": flat})


@pytest.mark.parametrize("args,said", [
    ((-.2, .01, False, -1), "supported"), ((.2, .01, False, -1), "contradicted"), ((.2, .01, False, 0), "supported"),
    ((-.2, .06, False, -1), "inconclusive"), ((0.0, .9, True, -1), "bounded"),
    ((-.03, .01, True, -1), "supported and bounded"), ((None, None, False, -1), "inconclusive")])
def test_verdicts(args, said):
    assert verdict(*args) == said


def test_band_covers_all_points_at_once():
    rng = np.random.default_rng(4)
    true, ok = np.linspace(-1, 1, 8), 0
    for s in range(200):
        rows = true + rng.normal(0, 1, (80, 1)) + rng.normal(0, 1, (80, 8))
        ok += bool((lower_band(rows, level=0.95, n=500, seed=s) <= true).all())
    assert 0.90 <= ok / 200 <= 0.99


@pytest.mark.parametrize("n", [42, 60, 100, 150, 424])
def test_equivalence_is_rarely_declared_at_the_margin_itself(n):
    """Found by audit: rare one-directional loss made the plain Wald version pass up to five times too often."""
    from math import comb
    passes = sum(comb(n, k) * 0.1 ** k * 0.9 ** (n - k) for k in range(n + 1)
                 if bounded({"m": {str(i): -float(i < k) for i in range(n)}}))
    assert passes <= 0.0145                                  # nominal 0.0125


def test_no_variation_is_not_enough_with_few_templates():
    zeros = {"m": {str(i): 0.0 for i in range(60)}}
    assert not bounded(zeros, {str(i): str(i % 6) for i in range(60)})
    assert bounded({"m": {str(i): 0.0 for i in range(400)}}, {str(i): str(i % 36) for i in range(400)})


def test_few_usable_worlds_in_one_model_do_not_raise_false_alarms():
    rng, wrong = np.random.default_rng(5), 0
    draw = lambda n: {str(i): float(x) for i, x in enumerate(rng.choice([-1, 0, 1], n, p=[.15, .7, .15]))}
    for _ in range(1500):
        wrong += wald({"a": draw(120), "b": draw(10)}).p < 0.05
    assert wrong / 1500 <= 0.065


def test_intervals_never_collapse_when_nothing_varied():
    x = rate({str(i): 0.0 for i in range(42)})
    assert x.low == 0 and x.high == pytest.approx(exact_upper(0, 42))
    y = rate({str(i): 1.0 for i in range(42)})
    assert y.high == 1 and y.low == pytest.approx(1 - exact_upper(0, 42))
    z = bootstrap({"m": {str(i): 0.0 for i in range(42)}})
    assert z.low == -z.high < 0


def test_without_variation_between_clusters_the_limit_counts_clusters():
    zero = {"m": {str(i): 0.0 for i in range(42)}}
    six = {str(i): str(i % 6) for i in range(42)}
    limit = exact_upper(0, 6)
    for x in (bootstrap(zero, six), wald(zero, six).interval):
        assert (x.low, x.high) == (pytest.approx(-limit), pytest.approx(limit))
    inside_only = {"m": {str(i): (-1.0) ** (i // 6) for i in range(36)}}            # cancels out within each of 6 groups
    x = bootstrap(inside_only, {str(i): str(i % 6) for i in range(36)})
    assert x.estimate == 0 and x.high == pytest.approx(limit)


def test_models_that_cancel_exactly_do_not_give_an_interval_without_width():
    a = {str(i): float(i % 2) for i in range(4)}
    x = bootstrap({"a": a, "b": {w: 1 - v for w, v in a.items()}})
    assert x.estimate == 0.5 and x.low < 0 and x.high == 1
