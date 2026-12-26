"""Offline tracking policies: given a frozen trace and a change, which artifacts are invalidated?

Pure functions of the trace, the event and a rule view. None of them can see ground truth. The two
controls that can, matched random links and the oracle, belong to the scorer (`metrics`).
"""
from __future__ import annotations

import re
from typing import Callable, Iterable

from .model import POLICY_ENTITY, ChangeEvent, RuleView, type_of
from .recorder import Trace

Test = Callable[[Trace, str, ChangeEvent, RuleView], bool]
NO_VIEW = RuleView()


# --- exposure -----------------------------------------------------------------------------------

def _records(t: Trace, ids: Iterable[str]) -> set:
    return {t.view.atom(i).record for i in ids}


def _seen_records(t: Trace, a: str, everything: bool) -> set:
    return t.memo(("records", a, everything), lambda: _records(t, t.in_scope(a) if everything else t.observed(a)))


def never(t, a, e, v):
    return False


def scope(t, a, e, v):
    return bool(_records(t, e.atom_ids) & _seen_records(t, a, True))


def prompt_records(t, a, e, v):
    return bool(_records(t, e.atom_ids) & _seen_records(t, a, False))


def prompt_cells(t, a, e, v):
    return bool(e.atom_ids & t.observed(a))


def verbatim(t, a, e, v):
    """The artifact saw the changed record and repeats its old value."""
    note = t.artifacts[a].note
    return any(re.search(rf"(?<!\w){re.escape(str(t.view.atom(i).value))}(?!\w)", note)
               for i in e.atom_ids & t.observed(a))


def flush(t, a, e, v):
    return True


# --- links --------------------------------------------------------------------------------------

def any_hit(t, a, e, v, kind="declared"):
    return bool(t.declared(a, kind) & e.atom_ids)


def no_survivor(t, a, e, v):
    links = t.declared(a)
    return bool(links) and links <= e.atom_ids


def every_group_hit(t, a, e, v):
    groups = t.groups(a)
    return bool(groups) and all(g & e.atom_ids for g in groups)


def attributed(t, a, e, v):
    return any_hit(t, a, e, v, "attributed")


# --- verification -------------------------------------------------------------------------------

def bound(t: Trace, a: str, atom_id: str) -> bool:
    """The record is about the claim's subject, something its records link to, or a policy, and is not outdated."""
    atom = t.view.atom(atom_id)
    subject = next(c.entity for c in t.view.claims if c.name == t.artifacts[a].claim)
    fits = atom.entity in (subject, POLICY_ENTITY, *t.view.links.get(subject, ()))
    seen = (t.view.atom(i) for i in t.observed(a))
    return fits and not any(o.cell == atom.cell and o.version > atom.version for o in seen)


def verified(t: Trace, a: str, by_group: bool = False) -> bool:
    """Existence and binding, for this artifact and every artifact it cites. Cannot detect a missing link."""
    return t.memo(("verified", a, by_group), lambda: _verify(t, a, by_group, frozenset()))


def _verify(t: Trace, a: str, by_group: bool, _seen: frozenset) -> bool:
    groups = t.groups(a) if by_group else frozenset({t.declared(a)})
    if not groups or not all(groups) or t.fabricated(a) or not all(bound(t, a, i) for g in groups for i in g):
        return False
    seen = _seen | {a}
    return all(_verify(t, c, by_group, seen) for c in t.cited(a) - seen)


def verified_any_hit(t, a, e, v):
    return any_hit(t, a, e, v) if verified(t, a) else prompt_cells(t, a, e, v)


def verified_groups(t, a, e, v):
    return every_group_hit(t, a, e, v) if verified(t, a, by_group=True) else prompt_cells(t, a, e, v)


# --- required evidence --------------------------------------------------------------------------

def _listed(t, a, v):
    return v.slots.get(t.artifacts[a].claim, ())


def types_filled(t: Trace, a: str, v: RuleView) -> bool | None:
    """Whether some listed way of meeting the rule has a declared record of every type. None: nothing listed."""
    ways = _listed(t, a, v)
    if not ways:
        return None
    have = {type_of(t.view.atom(i)) for i in t.declared(a)}
    return any(w <= have for w in ways)


def rules_only(t, a, e, v):
    if v.kind == "complete":
        return all(s & e.atom_ids for s in v.supports[t.artifacts[a].claim])
    wanted = frozenset().union(*_listed(t, a, v))
    return any(type_of(t.view.atom(i)) in wanted for i in e.atom_ids & t.observed(a))


def prototype(t, a, e, v):
    """Declared links, plus the listed types for which nothing was declared."""
    if v.kind == "complete":
        return rules_only(t, a, e, v)
    if any_hit(t, a, e, v):
        return True
    if types_filled(t, a, v) is not False:
        return False
    gaps = frozenset().union(*_listed(t, a, v)) - {type_of(t.view.atom(i)) for i in t.declared(a)}
    return any(type_of(t.view.atom(i)) in gaps for i in e.atom_ids & t.observed(a))


POLICIES: dict[str, Test] = {
    "B0": never, "B1s": scope, "B1r": prompt_records, "B1c": prompt_cells, "B2v": verbatim, "B3": any_hit,
    "B3s": no_survivor, "B4": every_group_hit, "B5f": verified_any_hit, "B5g": verified_groups, "B6": attributed,
    "B9": rules_only, "B10": flush, "H0": prototype}
USES_VIEW = frozenset({"B9", "H0"})


def select(name: str, trace: Trace, event: ChangeEvent, view: RuleView = NO_VIEW,
           among: Iterable[str] | None = None) -> frozenset[str]:
    test = POLICIES[name]
    return frozenset(a for a in (trace.artifacts if among is None else among) if test(trace, a, event, view))
