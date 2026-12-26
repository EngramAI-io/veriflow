"""Intervals, tests and verdicts. Standard library and numpy only.

Data for one contrast is `{model: {world: difference}}`. Models get equal weight, and a world may be
usable for one model and not for another. Worlds (or groups of worlds) are the independent units.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Mapping, Sequence

import numpy as np

Differences = Mapping[str, Mapping[str, float]]
FAMILY = 4
ALPHA = 0.05
MARGIN = 0.10
MIN_WORLDS = 30          # usable worlds needed in every model before any verdict other than "inconclusive"


@dataclass(frozen=True)
class Interval:
    estimate: float | None
    low: float | None
    high: float | None
    worlds: int
    clusters: int

    def inside(self, margin: float) -> bool:
        return self.estimate is not None and self.low is not None and -margin < self.low and self.high < margin


# --- distributions ------------------------------------------------------------------------------

def _beta_cf(a, b, x):
    tiny, c, d = 1e-300, 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 1000):
        for top in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                    -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 + top * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + top / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1) < 1e-14:
            break
    return h


def beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0 or x >= 1:
        return float(x >= 1)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    return front * _beta_cf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - front * _beta_cf(b, a, 1 - x) / b


def tail(z: float, df: int | None = None) -> float:
    """Two-sided p-value of a normal statistic, or of a t statistic with `df`."""
    return math.erfc(abs(z) / math.sqrt(2)) if df is None else beta_cdf(df / (df + z * z), df / 2, 0.5)


def critical(alpha: float, df: int | None = None) -> float:
    lo, hi = 0.0, 1e6
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tail(mid, df) > alpha else (lo, mid)
    return hi


def exact_upper(k: int, n: int, level: float = 0.95) -> float:
    """Upper end of the two-sided Clopper–Pearson interval."""
    if n == 0 or k == n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(100):                                  # P(X <= k | p) falls as p grows
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if 1 - beta_cdf(mid, k + 1, n - k) > (1 - level) / 2 else (lo, mid)
    return hi


# --- one contrast -------------------------------------------------------------------------------

def _tables(data: Differences, groups: Mapping[str, str] | None):
    models = [m for m in sorted(data) if data[m]]
    group = lambda w: w if groups is None else groups[w]
    names = sorted({group(w) for m in models for w in data[m]})
    at = {g: i for i, g in enumerate(names)}
    total, count = np.zeros((len(names), len(models))), np.zeros((len(names), len(models)))
    for j, m in enumerate(models):
        for w, x in data[m].items():
            total[at[group(w)], j] += x
            count[at[group(w)], j] += 1
    worlds = len({w for m in models for w in data[m]})
    return total, count, worlds, len(names), len(models)


@dataclass(frozen=True)
class Test:
    interval: Interval                # 95%, or as asked
    se: float
    p: float | None
    df: int | None


def _exact_reach(estimate: float, units: int, level: float, span: tuple[float, float]) -> tuple[float, float]:
    """When nothing varied: the exact limit on the share of independent units that could still differ, inside the possible range."""
    reach = exact_upper(0, units, level)
    return max(span[0], estimate - reach), min(span[1], estimate + reach)


def wald(data: Differences, groups: Mapping[str, str] | None = None, level: float = 0.95) -> Test:
    """Mean over models of mean over usable worlds, with a standard error clustered by world or group.

    Compared with a t distribution whose degrees of freedom follow the smaller of the number of clusters
    and the usable worlds of the smallest model, because that model's share of the variance is estimated
    from those worlds alone.
    """
    total, count, worlds, g, m = _tables(data, groups)
    if m == 0:
        return Test(Interval(None, None, None, 0, 0), 0.0, None, None)
    n = count.sum(0)
    means = total.sum(0) / n
    estimate = float(means.mean())
    if g < 2:
        return Test(Interval(estimate, None, None, worlds, g), 0.0, None, None)
    influence = ((total - count * means) / n).mean(1)
    se = float(math.sqrt(g / (g - 1) * (influence ** 2).sum()))
    df = min(g, int(n.min())) - 1
    if df < 1:
        return Test(Interval(estimate, None, None, worlds, g), se, None, None)
    if se < 1e-12:
        p = 1.0 if abs(estimate) < 1e-12 else min(1.0, 2.0 ** (1 - g))
        low, high = _exact_reach(estimate, g, level, (-1.0, 1.0))
        return Test(Interval(estimate, low, high, worlds, g), 0.0, p, df)
    reach = critical(1 - level, df) * se
    return Test(Interval(estimate, estimate - reach, estimate + reach, worlds, g), se, tail(estimate / se, df), df)


@lru_cache(maxsize=16)
def _weights(g: int, n: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).multinomial(g, np.full(g, 1 / g), size=n).astype(float)


def bootstrap(data: Differences, groups: Mapping[str, str] | None = None, level: float = 0.95, n: int = 10_000,
              seed: int = 0, span: tuple[float, float] = (-1.0, 1.0)) -> Interval:
    """Percentile interval. Resamples whole worlds, or whole groups of worlds, with all their models.

    If the average over models does not vary across worlds or groups, resampling would give an interval without width, so the exact
    limit is used instead. `span` is the range the quantity can take.
    """
    total, count, worlds, g, m = _tables(data, groups)
    if m == 0:
        return Interval(None, None, None, 0, 0)
    means = total.sum(0) / count.sum(0)
    estimate = float(means.mean())
    if g < 2:
        return Interval(estimate, None, None, worlds, g)
    if np.abs(((total - count * means) / count.sum(0)).mean(1)).max() < 1e-12:
        return Interval(estimate, *_exact_reach(estimate, g, level, span), worlds, g)
    draws = _weights(g, n, seed)
    top, bottom = draws @ total, draws @ count
    ok = (bottom > 0).all(1)
    values = (top[ok] / bottom[ok]).mean(1)
    low, high = np.quantile(values, [(1 - level) / 2, (1 + level) / 2])
    return Interval(estimate, float(low), float(high), worlds, g)


def rate(values: Mapping[str, float], **kw) -> Interval:
    """Interval for one average over worlds."""
    return bootstrap({"": values}, span=(0.0, 1.0), **kw)


# --- verdicts -----------------------------------------------------------------------------------

def holm(p: Sequence[float]) -> list[float]:
    order, out, worst = sorted(range(len(p)), key=lambda i: p[i]), [0.0] * len(p), 0.0
    for rank, i in enumerate(order):
        worst = max(worst, min(1.0, (len(p) - rank) * p[i]))
        out[i] = worst
    return out


def bounded(data: Differences, groups=None, margin: float = MARGIN) -> bool:
    """Equivalence for the pooled effect and for every model, each at ALPHA / FAMILY.

    The standard error is never taken to be smaller than it would be if the effect sat exactly on the
    margin, with losses in one direction only: sqrt(margin (1 - margin) / worlds). Without that floor a
    few lost claims among many worlds give a tiny standard error and equivalence is declared too often.
    """
    def inside(d):
        t = wald(d, groups)
        if t.df is None:
            return False
        floor = sum(math.sqrt(margin * (1 - margin) / len(x)) for x in d.values()) / len(d)
        return abs(t.interval.estimate) + critical(2 * ALPHA / FAMILY, t.df) * max(t.se, floor) < margin
    return bool(data) and all(data.values()) and all(inside(d) for d in [data, *({m: x} for m, x in data.items())])


def enough(data: Differences, models: Sequence[str]) -> bool:
    return all(len(data.get(m, {})) >= MIN_WORLDS for m in models)


def verdict(estimate: float | None, adjusted_p: float | None, is_bounded: bool, direction: int) -> str:
    """`direction` is -1 or +1, or 0 when either sign supports the hypothesis."""
    if estimate is None or adjusted_p is None:
        return "inconclusive"
    said = []
    if adjusted_p < ALPHA:
        said.append("supported" if direction == 0 or estimate * direction > 0 else "contradicted")
    if is_bounded:
        said.append("bounded")
    return " and ".join(said) or "inconclusive"


# --- curves -------------------------------------------------------------------------------------

def lower_band(rows: np.ndarray, level: float = 0.975, n: int = 4000, seed: int = 0) -> np.ndarray:
    """Simultaneous lower limits for the column means of a worlds x points table (studentised bootstrap maximum)."""
    rows = np.asarray(rows, float)
    g = len(rows)
    if g < 2:
        return np.full(rows.shape[1], -np.inf)
    mean, se = rows.mean(0), rows.std(0, ddof=1) / math.sqrt(g)
    draws = np.random.default_rng(seed).multinomial(g, np.full(g, 1 / g), size=n) / g
    shift = draws @ rows - mean
    with np.errstate(divide="ignore", invalid="ignore"):
        scaled = np.where(se > 1e-12, shift / se, 0.0)
    cut = np.quantile(scaled.max(1), level)
    return np.where(se > 1e-12, mean - cut * se, mean - exact_upper(0, g, level))
