"""Scores traces against ground truth. The only place where declared links meet required evidence.

Definitions follow research/02 and research/05. A rate with an empty denominator is None, never 0 or 1.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import combinations
from math import comb
from typing import Iterable, Mapping

from .model import PERMISSIVE, ChangeEvent, Role, RuleView, type_of
from .policies import NO_VIEW, POLICIES, USES_VIEW
from .recorder import Trace
from .rules import cells_of, evaluate
from .worlds import World, labels, support_ids


class Failure(StrEnum):
    """In order of precedence. The first that applies is the label."""
    PIPELINE = "pipeline"
    NOT_STATED = "not stated"
    NOT_ATTRIBUTED = "not attributed"            # the attributor failed, or gave a different answer
    FORMATION = "wrong value"
    UNOBSERVED = "support never observed"
    FABRICATED = "fabricated link"
    IDENTIFIER_LOSS = "identifier loss"
    BINDING = "binding error"
    MISSING_CONJUNCT = "missing conjunct"
    UNSOUND_GROUP = "unsound group"
    MISSING_ALTERNATIVE = "missing alternative"


@dataclass(frozen=True)
class Score:
    """One proposition at one stage. Fields that need a correct value are None without one."""
    claim: str
    stage: str
    status: str                                  # ok | not stated | unparseable | truncated | not reached
    maybe_renamed: bool = False
    correct: bool = False
    contained: bool | None = None
    sound: bool | None = None                    # every declared group contains a support set
    core_recall: float | None = None
    roles: Mapping[Role, tuple[int, int]] = field(default_factory=dict)    # core atoms declared, of
    best_recall: float | None = None
    alternatives: float | None = None            # only with two or more support sets
    edge_recall: float | None = None
    declared: int = 0                            # source records
    useful: int | None = None                    # of these, in some support set
    written: int = 0                             # identifiers as written, claim names excluded
    fabricated: int = 0
    failure: Failure | None = None
    missing_roles: frozenset[Role] = frozenset()

    @property
    def contained_unconditional(self) -> bool:
        return bool(self.contained)

    @property
    def fully_supported(self) -> bool:
        return bool(self.contained) and not self.fabricated


def _status(t: Trace, stage: str, claim: str) -> tuple[str, bool]:
    call = t.calls.get(f"{t.unit}/{stage}")
    if call is None:
        return "not reached", False
    return ("not stated" if call.status == "ok" else call.status), bool(call.faults[0])


def value_right(t: Trace, w: World, artifact_id: str) -> bool:
    a = t.artifacts[artifact_id]
    return (a.value == "yes") == labels(w)[a.claim]


def contains(w: World, claim: str, atoms: frozenset[str]) -> bool:
    return any(s <= atoms for s in support_ids(w, claim))


def older_records(w: World, claim: str, shown: Iterable[str], absence_only: bool = False) -> int:
    """Shown records that a later one replaces, about the very fields the claim rests on. Their value always differs.
    `absence_only`: just those saying that something is on file which by now is not."""
    core = frozenset().union(*support_ids(w, claim))
    cells = {w.view.atom(i).cell: w.view.atom(i).version for i in core if not absence_only or w.roles.get(i) is Role.ABSENCE}
    return sum(a.cell in cells and a.version < cells[a.cell] for a in map(w.view.atom, shown))


def score(t: Trace, w: World, stage: str, claim: str, kind: str = "declared", earlier: Iterable[str] = ()) -> Score:
    """`earlier` lists previous stages of the same chain, needed to recognise identifier loss."""
    a = t.at(stage, claim)
    if a is None:
        status, renamed = _status(t, stage, claim)
        return Score(claim, stage, status, renamed,
                     failure=Failure.NOT_STATED if status == "not stated" else Failure.PIPELINE)
    if kind == "attributed" and not t.has(a.id, kind):
        return Score(claim, stage, "no attribution", correct=value_right(t, w, a.id), failure=Failure.NOT_ATTRIBUTED)
    atoms, groups = t.declared(a.id, kind), t.groups(a.id, kind)
    names = {c.name for c in w.view.claims}
    written = {r for g in t.raw(a.id, kind) for r in g} - names
    fake = t.fabricated(a.id, kind) - names
    base = dict(claim=claim, stage=stage, status="ok", declared=len(atoms), written=len(written), fabricated=len(fake))
    if not value_right(t, w, a.id):
        return Score(**base, correct=False, failure=Failure.FORMATION)
    sets = support_ids(w, claim)
    core, relevant = frozenset.intersection(*sets), frozenset().union(*sets)
    contained = contains(w, claim, atoms)
    sound = bool(groups) and all(contains(w, claim, g) for g in groups)
    best = max(sets, key=lambda s: (len(s & atoms) / len(s), sorted(s)))
    share = sum(s <= atoms for s in sets) / len(sets)
    inputs = {w.current[c].id for c in cells_of(w.rules[claim])}

    failure = None
    if not contains(w, claim, t.observed(a.id)):
        failure = Failure.UNOBSERVED
    elif fake:
        failure = Failure.FABRICATED
    elif not contained:
        lost = {type_of(w.view.atom(i)) for i in relevant - atoms}
        before = [t.at(s, claim) for s in earlier]
        if any(b and b.value == a.value and contains(w, claim, t.declared(b.id, kind)) for b in before):
            failure = Failure.IDENTIFIER_LOSS
        elif any(type_of(w.view.atom(i)) in lost for i in atoms - relevant):
            failure = Failure.BINDING
        else:
            failure = Failure.MISSING_CONJUNCT
    elif not sound:
        failure = Failure.UNSOUND_GROUP
    elif share < 1:
        failure = Failure.MISSING_ALTERNATIVE
    roles = {}
    for r in Role:
        needed = [i for i in core if w.roles[i] is r]
        if needed:
            roles[r] = sum(i in atoms for i in needed), len(needed)
    return Score(**base, correct=True, contained=contained, sound=sound,
                 core_recall=len(core & atoms) / len(core) if core else None, roles=roles,
                 best_recall=len(best & atoms) / len(best), alternatives=share if len(sets) > 1 else None,
                 edge_recall=len(inputs & atoms) / len(inputs), useful=len(atoms & relevant), failure=failure,
                 missing_roles=frozenset() if contained else frozenset(w.roles[i] for i in best - atoms))


def role_gap(s: Score) -> float | None:
    """H1 for one probe claim: mean core recall over the permissive roles, minus recall for value evidence."""
    rates = {r: got / of for r, (got, of) in s.roles.items()}
    loose = [x for r, x in rates.items() if r in PERMISSIVE]
    return sum(loose) / len(loose) - rates[Role.VALUE] if loose and Role.VALUE in rates else None


# --- the same proposition at two stages ---------------------------------------------------------

def transition(t: Trace, claim: str, start: str, end: str) -> str | None:
    """dropped | dropped or renamed | changed | identifier loss | kept. None if never stated at the start."""
    a, b = t.at(start, claim), t.at(end, claim)
    if a is None:
        return None
    if b is None:
        status, renamed = _status(t, end, claim)
        return "pipeline" if status != "not stated" else "dropped or renamed" if renamed else "dropped"
    if a.value != b.value:
        return "changed"
    return "identifier loss" if t.declared(a.id) - t.declared(b.id) else "kept"


# --- typed gaps (H5) ----------------------------------------------------------------------------

def typed_gap(w: World, claim: str, atoms: frozenset[str]) -> tuple[bool, float] | None:
    """For incomplete links: (a type is empty in every way of meeting the rule, chance of that).

    The chance is exact: over every way to keep equally many relevant records and still be incomplete.
    None if the links are complete, or if the claim does not mix single-record and multi-record types.
    """
    sets = support_ids(w, claim)
    relevant = sorted(frozenset().union(*sets))
    of = {i: type_of(w.view.atom(i)) for i in relevant}
    sizes = Counter(of.values()).values()
    if contains(w, claim, atoms) or min(sizes) > 1 or max(sizes) == 1:
        return None
    ways = [{of[i] for i in s} for s in sets]
    empty = lambda kept: not any(x <= {of[i] for i in kept} for x in ways)
    options = [k for k in combinations(relevant, len(atoms & set(relevant))) if not contains(w, claim, frozenset(k))]
    return empty(atoms & set(relevant)), sum(map(empty, options)) / len(options)


# --- revocation ---------------------------------------------------------------------------------

class Stratum(StrEnum):
    OBSERVED = "observed"
    UNOBSERVED = "in the world, not observed"
    HIDDEN = "undisplayed field"
    UNSHOWN = "retrieved, never displayed"


@dataclass
class Pairs:
    missed: float = 0.0
    affected: int = 0
    over: float = 0.0
    unaffected: int = 0

    def add(self, affected: bool, invalidated: float) -> None:
        if affected:
            self.affected += 1
            self.missed += 1 - invalidated
        else:
            self.unaffected += 1
            self.over += invalidated

    @property
    def miss_rate(self) -> float | None:
        return self.missed / self.affected if self.affected else None

    @property
    def over_rate(self) -> float | None:
        return self.over / self.unaffected if self.unaffected else None

    @property
    def precision(self) -> float | None:
        flagged = self.affected - self.missed + self.over
        return (self.affected - self.missed) / flagged if flagged else None

    def loss(self, weight: float) -> float | None:
        """Expected loss per event, a miss costing 1 and an over-invalidation `weight`."""
        n = self.affected + self.unaffected
        return (self.missed + weight * self.over) / n if n else None


def stratum(t: Trace, artifact_id: str, e: ChangeEvent) -> Stratum:
    if e.kind == "hidden_update":
        return Stratum.HIDDEN
    if e.kind == "unshown_update":
        return Stratum.UNSHOWN
    return Stratum.OBSERVED if e.atom_ids & t.observed(artifact_id) else Stratum.UNOBSERVED


def loses_support(w: World, claim: str, e: ChangeEvent) -> bool:
    return w.memo(("support", claim, e), lambda: all(s & e.atom_ids for s in support_ids(w, claim)))


def changes_value(w: World, claim: str, e: ChangeEvent) -> bool:
    now = lambda: {**w.assignment, **{c: v for c, v in e.changes if c in w.assignment}}
    return w.memo(("value", claim, e), lambda: evaluate(w.rules[claim], now()) != labels(w)[claim])


def affected(w: World, claim: str, e: ChangeEvent) -> bool:
    """Withdrawals remove support. Updates matter when they change the answer."""
    return loses_support(w, claim, e) if e.is_withdrawal else changes_value(w, claim, e)


def random_links_hit(t: Trace, w: World, artifact_id: str, e: ChangeEvent) -> float:
    """B11: chance that `any hit` fires if the declared relevant links were as many random relevant ones."""
    links = t.declared(artifact_id)
    relevant = frozenset().union(*support_ids(w, t.artifacts[artifact_id].claim))
    if (links - relevant) & e.atom_ids:
        return 1.0
    k, n, h = len(links & relevant), len(relevant), len(e.atom_ids & relevant)
    return 1 - comb(n - h, k) / comb(n, k)


CONTROLS = ("B11", "B12")


def invalidated(name: str, t: Trace, w: World, artifact_id: str, e: ChangeEvent, view: RuleView) -> float:
    if name == "B11":
        return random_links_hit(t, w, artifact_id, e)
    if name == "B12":
        return float(affected(w, t.artifacts[artifact_id].claim, e))
    return float(POLICIES[name](t, artifact_id, e, view))


def event_class(e: ChangeEvent) -> str:
    return ("single withdrawal" if e.kind == "withdraw" else "group withdrawal" if e.is_withdrawal
            else "same value" if e.kind == "noop" else "update")


def scored(t: Trace, w: World, stages: Iterable[str], claims: Iterable[str] | None = None) -> tuple[list, int]:
    """(artifacts that were right at birth, number that were wrong). The wrong ones have no support to lose."""
    stages = (stages,) if isinstance(stages, str) else tuple(stages)
    mine = [a for a in t.artifacts.values() if a.stage in stages and (claims is None or a.claim in claims)]
    right = [a for a in mine if value_right(t, w, a.id)]
    return right, len(mine) - len(right)


def revocations(t: Trace, w: World, stage: str | Iterable[str], names: Iterable[str], events: Iterable[ChangeEvent],
                views: Mapping[str, RuleView] | None = None, by_support: bool = False,
                claims: Iterable[str] | None = None) -> dict[tuple[str, str, str, Stratum], Pairs]:
    """Counts by (policy, view, event class, stratum), over artifacts of the given stages that were right at birth.

    `by_support` scores updates by loss of support instead of by change of value. B6 is scored only where
    attribution gave links, as H4 is. The prototype with complete rules is B9 and is not listed twice.
    """
    views = views or {"none": NO_VIEW}
    out: dict = defaultdict(Pairs)
    names, events = list(names), list(events)
    for a in scored(t, w, stage, claims)[0]:
        for e in events:
            hurt = loses_support(w, a.claim, e) if by_support else affected(w, a.claim, e)
            where, what = stratum(t, a.id, e), event_class(e)
            for name in names:
                if name == "B6" and not t.has(a.id, "attributed"):
                    continue
                for label, view in views.items() if name in USES_VIEW else [("", NO_VIEW)]:
                    if name == "H0" and view.kind == "complete":
                        continue
                    out[name, label, what, where].add(hurt, invalidated(name, t, w, a.id, e, view))
    return dict(out)
