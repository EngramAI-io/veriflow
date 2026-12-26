from functools import lru_cache

import pytest

from vfstudy.attribution import attribute, then_attribute, without_links
from vfstudy.backend import ResponseStore
from vfstudy.model import Role
from vfstudy.pipeline import chain, one_call, run_units
from vfstudy.replay import decide_again, memory
from vfstudy.schema import Carriage, Elicitation, EVIDENCE_WORDING
from vfstudy.scripted import ScriptedAgent
from vfstudy.worlds import admitted_world, after_event, enumerate_events, labels, support_ids

FLAT = Elicitation.FLAT


@lru_cache
def world(i=0):
    return admitted_world(i, "covenant", ("S4", "S1"), 0.5, "prose")


def go(units, w, **faults):
    agent = ScriptedAgent({w.view.world_id: w}, **faults)
    return run_units(units, agent, ResponseStore(":memory:")), agent


def test_attributor_gets_the_same_evidence_rules_and_wording_but_no_declared_links():
    w = world()
    (t,), agent = go([then_attribute(one_call(w.view, "a", FLAT), "once")], w)
    first, second = agent.answered
    cut = first.prompt.index("Decide whether")
    assert second.prompt[:cut] == first.prompt[:cut]                     # the engine can reuse the whole prefix
    assert second.tags["atoms"] == first.tags["atoms"]
    assert EVIDENCE_WORDING[FLAT, 0] in first.prompt and EVIDENCE_WORDING[FLAT, 0] in second.prompt
    assert not any(a.id in second.prompt[cut:] for a in w.view.atoms)
    assert "evidence:" not in second.prompt[cut:]


def test_identifiers_in_the_text_are_removed():
    known = frozenset({"bbbb", "cccc"})
    assert without_links("fine because [bbbb, cccc] and bbbb say so (cccc)", known) == "fine because and say so"
    assert without_links("a reason [see note] stays", known) == "a reason [see note] stays"


def test_declared_and_attributed_links_are_kept_apart():
    w = world()
    (t,), _ = go([then_attribute(one_call(w.view, "a", FLAT), "once")], w,
                 omit={r: 1.0 for r in Role}, attribution_omit={})
    a = t.at("once", w.probe).id
    assert t.declared(a) == frozenset()
    assert t.declared(a, "attributed") in support_ids(w, w.probe)


def test_attribution_of_a_different_answer_is_not_stored():
    w = world()
    (t,), _ = go([one_call(w.view, "a", FLAT)], w)
    g = attribute(t, "once")
    next(g)
    from vfstudy.backend import Response
    other = "no" if t.at("once", w.probe).value == "yes" else "yes"
    with pytest.raises(StopIteration):
        g.send(Response('{"claims": [{"claim": "%s", "answer": "%s", "evidence": []}]}' % (w.probe, other), "stop"))
    assert not t.has(t.at("once", w.probe).id, "attributed")


def replays(w, t, event, dropped):
    now, truth = after_event(w, event)
    whole = {a.id for a in memory(t)}
    units = [decide_again(t, now, whole), decide_again(t, now, whole - dropped)]
    out, agent = go(units, w)
    a, b = sorted(agent.answered * (1 if dropped else 2), key=lambda r: -len(r.tags["artifacts"]))   # same request: sent once
    return out, a.prompt, b.prompt, truth, now


def decisive(w):
    before = labels(w)
    for e in enumerate_events(w):
        if e.kind == "update" and after_event(w, e)[1]["DECISION"] != before["DECISION"]:
            return e
    return None


def test_replays_differ_only_in_the_removed_claim():
    w = next(world(i) for i in range(9) if decisive(world(i)))
    (t,), _ = go([chain(w.view, "a", Carriage.STRUCTURED, FLAT)], w)
    e = decisive(w)
    truth = after_event(w, e)[1]
    stale = {a.id for a in memory(t) if truth[a.claim] != labels(w)[a.claim]}
    (kept, removed), long, short, truth, now = replays(w, t, e, stale)
    gone = set(long.split("\n")) - set(short.split("\n"))
    assert len(gone) == len(stale) and all(g.split(" = ")[0] in {t.artifacts[s].claim for s in stale} for g in gone)
    right = "yes" if truth["DECISION"] else "no"
    assert kept.value != right and removed.value == right                # a trusting agent is misled by stale memory


def test_replay_shows_current_records_and_does_not_announce_the_change():
    w = next(world(i) for i in range(9) if decisive(world(i)))
    (t,), _ = go([chain(w.view, "a", Carriage.STRUCTURED, FLAT)], w)
    e = decisive(w)
    _, long, _, _, now = replays(w, t, e, set())
    old, new = next(iter(e.atom_ids)), next(a for a in now.atoms if a.cell == e.changes[0][0])
    assert new.line in long and w.view.atom(old).line not in long
    outside = long
    for a in now.atoms:
        outside = outside.replace(a.line, "")
    outside = outside.replace(now.policy_text, "").replace(now.dictionary, "").lower()
    assert not any(x in outside for x in ("changed", "updated", "stale", "revoked", "invalid", "replaced"))


def test_nothing_usable_is_reported_as_such():
    w = world()
    (t,), _ = go([chain(w.view, "a", Carriage.STRUCTURED, FLAT)], w)
    (d,), _ = go([decide_again(t, w.view, [])], w, garble_stages=("replay",))
    assert d.value is None and d.status == "unparseable" and d.memory == ()


def test_links_are_removed_whatever_their_spelling():
    known = frozenset({"bbbb", "cccc", "dddd"})
    assert without_links("Bbbb shows it, see [CCCC] and (dddd)", known) == "shows it, see and"
