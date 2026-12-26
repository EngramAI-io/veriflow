"""Builds the restricted knowledge of rules that policies B9 and H0 receive.

Slot views come from the rule alone, never from the facts of the case. A checklist written in advance
cannot know which requirement failed. Only the complete view reads the support sets.
"""
from __future__ import annotations

import random

from itertools import combinations, product

from .model import EvidenceType, RuleView, type_of
from .rules import All, Any, AtLeast, Choose, Not, Rule, cells_of
from .worlds import World, support_ids

KINDS = ("none", "slots", "slots_missing", "slots_wrong", "complete")


def ways(rule: Rule) -> set[frozenset[EvidenceType]]:
    """The evidence types used by each way of meeting the rule. Negative wording makes no difference."""
    match rule:
        case Not(part):
            return ways(part)
        case All(parts):
            groups = [parts]
        case Any(parts):
            groups = [(p,) for p in parts]
        case AtLeast(k, parts):
            groups = combinations(parts, k)
        case Choose(condition, first, second):
            groups = [(condition, first), (condition, second)]
        case _:
            return {frozenset((c.source, c.field) for c in cells_of(rule))}
    return {frozenset().union(*pick) for g in groups for pick in product(*map(ways, g))}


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
        listing = ways(w.rules[n])
        listed = sorted(frozenset().union(*listing))
        if kind == "slots_missing":
            gone = rng.choice(listed)
            listing = {x - {gone} for x in listing} - {frozenset()}
        elif kind == "slots_wrong":
            needless = [t for t in everything if t not in listed]
            if needless:
                extra = rng.choice(needless)
                listing = {x | {extra} for x in listing}
        slots[n] = tuple(sorted(listing, key=sorted))
    return RuleView(kind, slots=slots)
