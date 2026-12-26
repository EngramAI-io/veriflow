"""What stale or missing memory does to a later decision. Uses ground truth to choose what to replay.

H6 compares keeping and removing the affected claims, for one random decision-changing update per world.
Policy harm compares the memory a policy leaves with the memory the oracle leaves, on the very updates
where the two differ. Nothing is multiplied from averages.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable, Mapping

from .metrics import changes_value, value_right
from .backend import Decoding
from .model import ChangeEvent, RuleView
from .pipeline import Unit
from .policies import NO_VIEW, select
from .recorder import Trace
from .replay import Decision, decide_again, memory
from .worlds import World, after_event, labels

DECISIVE, HARMLESS, PARTIAL = "changes the decision", "changes nothing stored", "changes a stored claim only"


def stale(t: Trace, w: World, e: ChangeEvent) -> frozenset[str]:
    """What the oracle removes: stored claims that were right and no longer are."""
    return frozenset(a.id for a in memory(t) if value_right(t, w, a.id) and changes_value(w, a.claim, e))


def kind_of(t: Trace, w: World, e: ChangeEvent) -> str:
    if changes_value(w, w.view.decision, e):
        return DECISIVE
    return PARTIAL if stale(t, w, e) else HARMLESS


def updates(events: Iterable[ChangeEvent]) -> list[ChangeEvent]:
    return [e for e in events if e.kind in ("update", "update_many")]


@dataclass(frozen=True)
class Job:
    event: ChangeEvent
    kept: frozenset[str]


def _wrong(w: World, e: ChangeEvent, value: str | None) -> bool:
    truth = after_event(w, e)[1][w.view.decision]
    return value != ("yes" if truth else "no")


def run_job(t: Trace, w: World, job: Job, seen: list[Decision] | None = None,
            decoding: Decoding = Decoding()) -> Unit[bool]:
    """True if the later decision is wrong. An unusable answer counts as wrong. `seen` collects the decisions."""
    now, _ = after_event(w, job.event)
    d = yield from decide_again(t, now, job.kept, decoding=decoding)
    if seen is not None:
        seen.append(d)
    return _wrong(w, job.event, d.value)


def plan_h6(t: Trace, w: World, events: Iterable[ChangeEvent], seed: int = 0) -> tuple[Job, Job] | None:
    """(keep all, remove the stale claims). None if no decision-changing update touches this memory."""
    usable = [e for e in updates(events) if changes_value(w, w.view.decision, e) and stale(t, w, e)]
    if not usable:
        return None
    e = random.Random(f"h6|{seed}|{w.view.world_id}").choice(usable)
    whole = frozenset(a.id for a in memory(t))
    return Job(e, whole), Job(e, whole - stale(t, w, e))


@dataclass(frozen=True)
class Plan:
    """Replays needed for one policy in one world and stratum. `total` events, `differing` of which matter."""
    policy: str
    stratum: str
    total: int
    differing: int
    pairs: tuple[tuple[Job, Job], ...]           # (after the policy, after the oracle)

    def estimate(self, wrong: Mapping[Job, bool]) -> float | None:
        """Mean harm over all events. Each sampled event stands for `differing / sampled` events."""
        if not self.total:
            return None
        if not self.pairs:
            return 0.0
        mean = sum(wrong[a] - wrong[b] for a, b in self.pairs) / len(self.pairs)
        return mean * self.differing / self.total


def plan_policy(name: str, t: Trace, w: World, events: Iterable[ChangeEvent], view: RuleView = NO_VIEW,
                most: int | None = None, seed: int = 0) -> list[Plan]:
    """A simple random sample of at most `most` differing events per stratum, drawn before any replay.

    Claims that were wrong from the start stay in memory in both arms. They are not tracking errors, and a
    policy that discards everything would otherwise look better than the oracle.

    All policies walk through one shuffled list, so they share replays where they can.
    """
    events = updates(events)
    random.Random(f"harm|{seed}|{w.view.world_id}").shuffle(events)
    if most is not None and most < 1:
        raise ValueError("at least one differing update must be replayed")
    whole = frozenset(a.id for a in memory(t))
    right = frozenset(a for a in whole if value_right(t, w, a))
    plans = []
    for s in (DECISIVE, HARMLESS, PARTIAL):
        mine = [e for e in events if kind_of(t, w, e) == s]
        pairs = []
        for e in mine:
            after_policy, after_oracle = whole - select(name, t, e, view, right), whole - stale(t, w, e)
            if after_policy != after_oracle:
                pairs.append((Job(e, after_policy), Job(e, after_oracle)))
        plans.append(Plan(name, s, len(mine), len(pairs), tuple(pairs if most is None else pairs[:most])))
    return plans
