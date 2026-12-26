"""Builds the restricted knowledge of rules that policies B9 and H0 receive. Reads ground truth."""
from __future__ import annotations

import random

from .model import RuleView, type_of
from .worlds import World, support_ids

KINDS = ("none", "slots", "slots_missing", "slots_wrong", "complete")


def build_view(w: World, kind: str, seed: int = 0) -> RuleView:
    """One type is removed or added per proposition, the same for every way of meeting the rule."""
    if kind not in KINDS:
        raise ValueError(f"unknown view {kind}")
    if kind == "none":
        return RuleView()
    names = [c.name for c in w.view.claims]
    if kind == "complete":
        return RuleView(kind, supports={n: support_ids(w, n) for n in names})
    everything = sorted({type_of(a) for a in w.view.shown()})
    slots = {}
    for n in names:
        rng = random.Random(f"view|{seed}|{w.view.world_id}|{kind}|{n}")
        ways = {frozenset(type_of(w.view.atom(a)) for a in s) for s in support_ids(w, n)}
        listed = sorted(frozenset().union(*ways))
        if kind == "slots_missing":
            gone = rng.choice(listed)
            ways = {x - {gone} for x in ways} - {frozenset()}
        elif kind == "slots_wrong":
            needless = [t for t in everything if t not in listed]
            if needless:
                extra = rng.choice(needless)
                ways = {x | {extra} for x in ways}
        slots[n] = tuple(sorted(ways, key=sorted))
    return RuleView(kind, slots=slots)
