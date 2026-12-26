"""Every expected answer is worked out by hand from the definitions in research/06."""
import pytest

from helpers import ids, told, toy, withdrawn
from vfstudy.model import ChangeEvent, RuleView, type_of
from vfstudy.policies import POLICIES, select, types_filled, verified
from vfstudy.rule_views import KINDS, build_view
from vfstudy.rules import All, Is
from vfstudy.model import Cell

W = toy()                                              # truth: {A,B} or {C,D}
AX = toy(All(Is(Cell("srcA", "S1", "A"), "y"), Is(Cell("srcX", "S1", "X"), "y")))


def hit(policy, trace, event, view=RuleView()):
    return bool(select(policy, trace, event, view))


FULL = told(W, ["AB"])
EMPTY = told(W, [])


def test_exposure_policies_differ_exactly_where_they_should():
    hidden, unshown = ChangeEvent("hidden_update", ids("H")), ChangeEvent("unshown_update", ids("V"))
    later = withdrawn("E")                             # shown only to the other batch
    expected = {"B0": (0, 0, 0, 0), "B1s": (1, 1, 0, 1), "B1r": (1, 0, 0, 1), "B1c": (0, 0, 0, 1), "B10": (1, 1, 1, 1)}
    for p, want in expected.items():
        assert tuple(map(int, (hit(p, FULL, e) for e in (hidden, unshown, later, withdrawn("Z"))))) == want, p


def test_verbatim_needs_the_old_value_as_a_word_in_the_text():
    seen = told(W, [], note="Z was blue, so fine")
    assert hit("B2v", seen, withdrawn("Z"))
    assert not hit("B2v", told(W, [], note="bluebird"), withdrawn("Z"))
    assert not hit("B2v", told(W, [], note="green"), withdrawn("E"))          # never observed


def test_flat_links_over_invalidate_a_surviving_alternative():
    t = told(W, ["AB", "CD"])
    assert hit("B3", t, withdrawn("A")) and not hit("B4", t, withdrawn("A"))
    assert hit("B4", t, withdrawn("AC")) and not hit("B3s", t, withdrawn("AC"))
    assert hit("B3s", t, withdrawn("ABCD"))


def test_an_unsound_group_keeps_an_unsupported_artifact():
    t = told(W, ["AB", "C"])
    assert not hit("B4", t, withdrawn("AD"))           # truth: both real alternatives are broken
    assert hit("B3", t, withdrawn("AD"))


def test_missing_conjunct_is_missed_by_links_and_caught_by_exposure():
    t = told(AX, ["A"])
    assert not hit("B3", t, withdrawn("X")) and hit("B1c", t, withdrawn("X"))


def test_raw_policies_keep_an_artifact_that_declares_nothing():
    for p in ("B3", "B3s", "B4", "B6"):
        assert not hit(p, EMPTY, withdrawn("ABCD")), p


@pytest.mark.parametrize("declared,ok", [
    (["AB"], True), ([], False), (["AW"], False),      # W is about someone else
    (["OB"], False),                                    # O is outdated and the current version was shown
    (["AZ"], True),                                     # irrelevant but about the subject: these checks cannot tell
    (["A"], True),                                      # incomplete: these checks cannot tell
    (["9x9x"], False)])                                 # never shown
def test_verification(declared, ok):
    t = told(W, declared)
    a = next(iter(t.artifacts))
    assert verified(t, a) is ok and verified(t, a, by_group=True) is ok
    for p, plain in (("B5f", "B3"), ("B5g", "B4")):
        for e in (withdrawn("A"), withdrawn("C"), withdrawn("E")):
            assert hit(p, t, e) == hit(plain if ok else "B1c", t, e), (p, e)


def test_one_bad_group_sends_the_whole_artifact_to_exposure():
    t = told(W, ["AB", "CW"])
    assert hit("B5g", t, withdrawn("Z")) and not hit("B4", t, withdrawn("Z"))


def test_verification_follows_cited_artifacts():
    from vfstudy.backend import Decoding, Response
    from vfstudy.recorder import ContextBuilder
    for links, ok in ((ids("AB"), True), ({"9x9x", "aaaa"}, False)):
        t = told(W, [], stage="write0", status="none")
        r = ContextBuilder(W.view).atoms(W.view.shown(0)).build(Decoding())
        m = t.add_artifact(t.record("w", r, Response("", "stop")), "C1", "yes", "", [links])
        r = ContextBuilder(W.view).artifact(m, "C1 = yes").build(Decoding())
        d = t.add_artifact(t.record("d", r, Response("", "stop")), "DECISION", "yes", "", [{"C1"}])
        assert t.cited(d.id) == {m.id} and verified(t, d.id) is ok


def test_attributed_links_are_used_only_by_their_policy():
    t = told(W, ["AB"], attributed=["CD"])
    assert hit("B6", t, withdrawn("C")) and not hit("B6", t, withdrawn("A"))
    assert hit("B3", t, withdrawn("A")) and not hit("B3", t, withdrawn("C"))


# --- rule views ---

T = lambda f: (f"src{f}", f)


def test_views_say_what_they_should():
    assert build_view(W, "none") == RuleView()
    assert build_view(W, "complete").supports["C1"] == {ids("AB"), ids("CD")}
    assert set(build_view(W, "slots").slots["C1"]) == {frozenset({T("A"), T("B")}), frozenset({T("C"), T("D")})}
    for seed in range(20):
        (short,) = build_view(AX, "slots_missing", seed).slots["C1"]
        assert len(short) == 1 and short < {T("A"), T("X")}
        (long,) = build_view(AX, "slots_wrong", seed).slots["C1"]
        assert long > {T("A"), T("X")} and long - {T("A"), T("X")} <= {("srcZ", "Z"), ("srcE", "E")} and len(long) == 3
    assert build_view(AX, "slots_wrong", 1) == build_view(AX, "slots_wrong", 1)


def test_rules_only_by_view():
    t = told(AX, ["A"])
    go = lambda e, k: hit("B9", t, e, build_view(AX, k))
    assert not go(withdrawn("AX"), "none")
    assert go(withdrawn("W"), "slots") and not go(withdrawn("W"), "complete")   # right type, wrong subject
    assert go(withdrawn("X"), "slots") and go(withdrawn("X"), "complete")
    assert not go(withdrawn("Z"), "slots")
    alt = told(W, [])
    assert hit("B9", alt, withdrawn("A"), build_view(W, "slots"))
    assert not hit("B9", alt, withdrawn("A"), build_view(W, "complete"))
    assert hit("B9", alt, withdrawn("AD"), build_view(W, "complete"))


def test_prototype_adds_only_the_empty_listed_types():
    gap, full, slots = told(AX, ["A"]), told(AX, ["AX"]), build_view(AX, "slots")
    assert types_filled(gap, "u/once/C1", slots) is False and types_filled(full, "u/once/C1", slots) is True
    assert hit("H0", gap, withdrawn("X"), slots)
    assert not hit("H0", gap, withdrawn("Z"), slots) and not hit("H0", gap, withdrawn("W"), slots)  # type A was declared
    for e in map(withdrawn, "AXZW"):
        assert hit("H0", full, e, slots) == hit("B3", full, e)
        assert hit("H0", gap, e) == hit("B3", gap, e)                                                # no view
        assert hit("H0", gap, e, build_view(AX, "complete")) == hit("B9", gap, e, build_view(AX, "complete"))


def test_prototype_is_quiet_once_one_alternative_is_filled():
    t, slots = told(W, ["AB"]), build_view(W, "slots")
    assert not hit("H0", t, withdrawn("C"), slots)


def test_a_no_answer_is_held_to_the_whole_checklist():
    """The checklist cannot know that one failing part settles a 'no', so the prototype pays for being unsure."""
    no = toy(All(Is(Cell("srcA", "S1", "A"), "y"), Is(Cell("srcX", "S1", "X"), "y")), values={"X": "n"})
    t = told(no, ["X"], value="no")
    assert hit("H0", t, withdrawn("A"), build_view(no, "slots")) and not hit("B3", t, withdrawn("A"))


def test_a_wrong_type_costs_only_that_type():
    v = next(build_view(AX, "slots_wrong", s) for s in range(50) if ("srcZ", "Z") in build_view(AX, "slots_wrong", s).slots["C1"][0])
    full = told(AX, ["AX"])
    assert hit("H0", full, withdrawn("Z"), v) and not hit("H0", full, withdrawn("W"), v)


def test_a_trace_does_not_change_when_policies_read_it():
    t = told(W, ["AB", "CD"], attributed=["AB"])
    before = t.digest()
    for p in POLICIES:
        for k in KINDS:
            assert select(p, t, withdrawn("A"), build_view(W, k)) == select(p, t, withdrawn("A"), build_view(W, k))
    assert t.digest() == before


def test_clean_view_does_not_reveal_the_outcome():
    """Found by audit: built from realised support sets, it named the failing part of a 'no' answer."""
    from dataclasses import replace
    no = toy(All(Is(Cell("srcA", "S1", "A"), "y"), Is(Cell("srcX", "S1", "X"), "y")), values={"X": "n"})
    assert build_view(no, "complete").supports["C1"] == {ids("X")}
    for k in ("slots", "slots_missing", "slots_wrong"):
        assert build_view(no, k, 3).slots == build_view(AX, k, 3).slots


def test_ways_of_meeting_each_kind_of_rule():
    from vfstudy.rule_views import ways
    from vfstudy.rules import Any, AtLeast, Choose, Not
    y = lambda f: Is(Cell(f"src{f}", "S1", f), "y")
    got = lambda r: {"".join(sorted(f for _, f in w)) for w in ways(r)}
    assert got(All(y("A"), Any(y("B"), y("C")))) == {"AB", "AC"}
    assert got(Not(All(y("A"), y("B")))) == {"AB"}                    # negative wording changes nothing
    assert got(Choose(y("A"), y("B"), y("C"))) == {"AB", "AC"}
    assert got(AtLeast(2, y("A"), y("B"), y("C"))) == {"AB", "AC", "BC"}
