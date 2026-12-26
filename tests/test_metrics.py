"""Expected scores are worked out by hand on the toy world: truth is {A,B} or {C,D} unless stated."""
import pytest

from helpers import FILE, YN, ids, told, toy, withdrawn
from vfstudy.metrics import (Failure, Pairs, Stratum, changes_value, event_class, random_links_hit, revocations, role_gap,
                             score, transition, typed_gap)
from vfstudy.model import Cell, ChangeEvent, Role
from vfstudy.recorder import Trace
from vfstudy.rules import All, Any, Is

yes = lambda f: Is(Cell(f"src{f}", "S1", f), "y")
W = toy()
AX = toy(All(yes("A"), yes("X")), roles={"X": Role.ABSENCE})


def s(declared, w=W, **kw):
    return score(told(w, declared, **kw), w, "once", "C1")


def test_containment_accepts_any_one_support_set():
    assert s(["AB"]).contained and s(["CDZ"]).contained and s(["ABCD"]).contained
    assert s(["AC"]).contained is False and s([]).contained is False


def test_containment_and_group_soundness_differ():
    x = s(["AB", "C"])
    assert x.contained is True and x.sound is False
    assert s(["AB", "CD"]).sound is True
    assert s([]).sound is False
    assert s(["A", "B"]).contained is True and s(["A", "B"]).sound is False     # union is enough, no group is


def test_wrong_values_are_left_out_of_conditional_scores_and_counted_in_the_other():
    x = s(["AB"], value="no")
    assert (x.contained, x.core_recall, x.useful, x.contained_unconditional) == (None, None, None, False)
    assert x.failure is Failure.FORMATION


def test_recalls():
    x = s(["AC"], w=AX)                              # truth {A,X}. C is not in this world: use Z instead
    x = s(["AZ"], w=AX)
    assert x.core_recall == 0.5 and x.best_recall == 0.5 and x.edge_recall == 0.5
    assert x.roles == {Role.VALUE: (1, 1), Role.ABSENCE: (0, 1)} and role_gap(x) == -1.0
    assert x.declared == 2 and x.useful == 1 and x.alternatives is None
    y = s(["ABC"])
    assert y.core_recall is None and y.roles == {} and role_gap(y) is None      # no atom is in both alternatives
    assert y.alternatives == 0.5 and y.best_recall == 1 and y.edge_recall == 0.75


def test_fabrication_counts_identifiers_never_shown():
    x = s(["9x9x"])
    assert (x.written, x.fabricated, x.declared) == (1, 1, 0) and not x.fully_supported
    assert s(["E"]).fabricated == 1                  # exists, but only the other batch saw it
    assert s(["AB"]).fabricated == 0 and s(["AB"]).fully_supported


@pytest.mark.parametrize("x,label", [
    (s([], status="truncated"), Failure.PIPELINE),
    (score(told(W, ["AB"]), W, "once", "DECISION"), Failure.NOT_STATED),
    (score(told(W, ["AB"]), W, "later", "C1"), Failure.PIPELINE),
    (s(["AB"], value="no"), Failure.FORMATION),
    (s([], batch=1), Failure.UNOBSERVED),
    (s(["9x9x"]), Failure.FABRICATED),
    (s(["WB"]), Failure.BINDING), (s(["OB"]), Failure.BINDING),
    (s(["ZB"]), Failure.MISSING_CONJUNCT), (s([]), Failure.MISSING_CONJUNCT),
    (s(["AB", "C"]), Failure.UNSOUND_GROUP),
    (s(["AB"]), Failure.MISSING_ALTERNATIVE), (s(["AB", "CD"]), None), (s(["ABCD"]), None)])
def test_failure_labels(x, label):
    assert x.failure is label


def test_missing_roles_are_named():
    assert s(["A"], w=AX).missing_roles == {Role.ABSENCE}


def passed_on(first, second, value="yes", stated=True, faults=(0, 0, 0)):
    from vfstudy.backend import Decoding, Response
    from vfstudy.recorder import ContextBuilder
    t = told(W, first, stage="write0")
    r = ContextBuilder(W.view).artifact(t.at("write0", "C1"), "C1 = yes | " + " ".join(sorted(ids("ABCD")))).build(Decoding())
    c = t.record("decide", r, Response("", "stop"), "ok", faults)
    if stated:
        t.add_artifact(c, "C1", value, "", [ids(g) for g in second])
    return t


@pytest.mark.parametrize("t,state", [
    (passed_on(["AB"], ["AB"]), "kept"), (passed_on(["AB"], ["ABC"]), "kept"),
    (passed_on(["AB"], ["A"]), "identifier loss"), (passed_on(["AB"], []), "identifier loss"),
    (passed_on(["AB"], ["AB"], value="no"), "changed"),
    (passed_on(["AB"], [], stated=False), "dropped"),
    (passed_on(["AB"], [], stated=False, faults=(1, 0, 0)), "dropped or renamed")])
def test_transitions(t, state):
    assert transition(t, "C1", "write0", "decide") == state
    assert transition(t, "DECISION", "write0", "decide") is None


def test_identifier_loss_is_told_apart_from_links_that_were_never_there():
    look = lambda t: score(t, W, "decide", "C1", earlier=["write0"]).failure
    assert look(passed_on(["AB"], ["A"])) is Failure.IDENTIFIER_LOSS
    assert look(passed_on(["A"], ["A"])) is Failure.MISSING_CONJUNCT


# --- typed gaps ---

def sums(n=3):
    """One clause P and n line items of one type, all required."""
    from vfstudy.model import Atom
    from dataclasses import replace
    cells = [Cell("inv", f"item {i}", "amount") for i in range(n)]
    w = toy(All(yes("A"), *(Is(c, "y") for c in cells)), values={"amount": "y"})
    keep = [a for a in w.view.atoms if a.cell.field != "amount"]
    items = [Atom(f"n{i}n{i}", c, 2, "y", "S1", 0, f"n{i}n{i} | item") for i, c in enumerate(cells)]
    given = {w.view.atom("aaaa").cell: "y", **{c: "y" for c in cells}}
    return replace(w, view=replace(w.view, atoms=(*keep, *items)), assignment=given, domains={c: YN for c in given},
                   current={a.cell: a for a in (*keep, *items) if a.id != "oooo"},
                   roles={"aaaa": Role.PARAMETER, **{i.id: Role.VALUE for i in items}}, _supports={})


def test_typed_gap_and_its_chance():
    w = sums()
    items = frozenset({"n0n0", "n1n1", "n2n2"})
    assert typed_gap(w, "C1", items) == (True, pytest.approx(1 / 4))                       # the clause is the one left out
    assert typed_gap(w, "C1", frozenset({"aaaa", "n0n0", "n1n1"})) == (False, pytest.approx(1 / 4))
    # two left out of four: 3 of 6 choices include the clause; no choice of two empties the items
    assert typed_gap(w, "C1", frozenset({"aaaa", "n0n0"})) == (False, pytest.approx(1 / 2))
    assert typed_gap(w, "C1", items | {"aaaa"}) is None                                    # complete
    assert typed_gap(W, "C1", ids("A")) is None                                            # every type has one record


# --- revocation ---

def rates(policy, declared, events, w=W, **kw):
    t = told(w, declared)
    out = {}
    for (p, v, c, st), n in revocations(t, w, "once", [policy], events, **kw).items():
        out[st] = n.miss_rate, n.over_rate
    return out


def test_no_affected_pairs_is_undefined_not_zero():
    assert Pairs().miss_rate is None and Pairs().over_rate is None and Pairs().loss(1) is None
    assert Pairs(0, 0, 1, 5).miss_rate is None and Pairs(0, 0, 1, 5).over_rate == 0.2


def test_counts_by_hand():
    ev = [withdrawn(x) for x in ("A", "AC", "AD", "Z", "ABCD")]     # affected: AC, AD, ABCD
    assert rates("B3", ["AB"], ev)[Stratum.OBSERVED] == (0, 1 / 2)   # A is a needless hit, Z is not hit
    assert rates("B3", ["Z"], ev)[Stratum.OBSERVED] == (1, 1 / 2)
    assert rates("B4", ["AB", "C"], ev)[Stratum.OBSERVED] == (1 / 3, 0)
    assert rates("B1c", ["AB"], ev)[Stratum.OBSERVED] == (0, 1)      # by construction
    assert rates("B12", [], ev)[Stratum.OBSERVED] == (0, 0)


def test_strata():
    ev = [withdrawn("E"), ChangeEvent("hidden_update", ids("H")), ChangeEvent("unshown_update", ids("V"))]
    assert rates("B10", ["AB"], ev) == {k: (None, 1) for k in (Stratum.UNOBSERVED, Stratum.HIDDEN, Stratum.UNSHOWN)}
    assert rates("B1r", ["AB"], ev) == {Stratum.UNOBSERVED: (None, 0), Stratum.HIDDEN: (None, 1), Stratum.UNSHOWN: (None, 0)}


def test_updates_are_scored_by_value_and_withdrawals_by_support():
    a = W.view.atom("aaaa").cell
    gone, changed = withdrawn("A"), ChangeEvent("update", ids("A"), ((a, "n"),))
    assert not changes_value(W, "C1", changed) and changes_value(AX, "C1", changed)
    assert rates("B0", [], [changed], AX) == {Stratum.OBSERVED: (1, None)}
    assert rates("B0", [], [ChangeEvent("noop", ids("A"), ((a, "y"),))], AX) == {Stratum.OBSERVED: (None, 0)}
    assert rates("B0", [], [ChangeEvent("noop", ids("A"), ((a, "y"),))], AX, by_support=True) == {Stratum.OBSERVED: (1, None)}
    assert rates("B0", [], [gone], AX) == {Stratum.OBSERVED: (1, None)}


def test_artifacts_wrong_at_birth_are_not_scored():
    assert revocations(told(W, ["AB"], value="no"), W, "once", ["B3"], [withdrawn("A")]) == {}


def test_matched_random_control():
    t = told(W, ["AZ"])
    a = "u/once/C1"
    assert random_links_hit(t, W, a, withdrawn("B")) == pytest.approx(1 / 4)      # one random link among four
    assert random_links_hit(t, W, a, withdrawn("CD")) == pytest.approx(1 / 2)
    assert random_links_hit(t, W, a, withdrawn("Z")) == 1                         # links outside the truth stay
    assert random_links_hit(told(W, ["ABCD"]), W, a, withdrawn("C")) == 1
    assert random_links_hit(told(W, []), W, a, withdrawn("ABCD")) == 0


def test_expected_loss():
    n = Pairs(missed=1, affected=2, over=3, unaffected=8)
    assert n.loss(0.5) == pytest.approx((1 + 1.5) / 10)
    assert n.precision == pytest.approx(1 / 4)
    assert event_class(withdrawn("AB", "withdraw_many")) == "group withdrawal"
