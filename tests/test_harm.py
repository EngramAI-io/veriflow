from functools import lru_cache

import pytest

from vfstudy.backend import ResponseStore
from vfstudy.harm import DECISIVE, HARMLESS, PARTIAL, kind_of, plan_h6, plan_policy, run_job, stale, updates
from vfstudy.model import Role
from vfstudy.pipeline import chain, run_units
from vfstudy.replay import memory
from vfstudy.schema import Carriage, Elicitation
from vfstudy.scripted import ScriptedAgent
from vfstudy.worlds import admitted_world, after_event, enumerate_events, labels


@lru_cache
def setup(i, omit=0.0):
    w = admitted_world(i, "refund", ("S4", "S1"), 0.5, "formula")
    agent = ScriptedAgent({w.view.world_id: w}, omit={r: omit for r in Role})
    (t,) = run_units([chain(w.view, "a", Carriage.STRUCTURED, Elicitation.FLAT)], agent, ResponseStore(":memory:"))
    return w, t, enumerate_events(w)


def replay(w, t, jobs, **faults):
    jobs = sorted(set(jobs), key=lambda j: (sorted(j.event.atom_ids), str(j.event.changes), sorted(j.kept)))
    agent = ScriptedAgent({w.view.world_id: w}, **faults)
    out = run_units([run_job(t, w, j) for j in jobs], agent, ResponseStore(":memory:"))
    return dict(zip(jobs, out)), agent


def harm(w, t, ev, name, most=None, **faults):
    plans = plan_policy(name, t, w, ev, most=most)
    wrong, _ = replay(w, t, [j for p in plans for pair in p.pairs for j in pair], **faults)
    return {p.stratum: p.estimate(wrong) for p in plans}


def test_event_strata_follow_the_truth():
    w, t, ev = setup(0)
    for e in updates(ev):
        now = after_event(w, e)[1]
        moved = {c for c in now if now[c] != labels(w)[c]}
        assert kind_of(t, w, e) == (DECISIVE if "DECISION" in moved else PARTIAL if moved else HARMLESS)
        assert {t.artifacts[a].claim for a in stale(t, w, e)} == moved - {"DECISION"}
    assert not any(e.is_withdrawal or e.kind == "noop" for e in updates(ev))


def test_never_revoking_misleads_exactly_a_trusting_agent():
    w, t, ev = setup(0)
    assert harm(w, t, ev, "B0", trust_memory=1.0)[DECISIVE] == 1.0
    assert harm(w, t, ev, "B0", trust_memory=0.0)[DECISIVE] == 0.0


def test_perfect_links_do_no_harm_here_and_need_few_replays():
    w, t, ev = setup(1)
    out = harm(w, t, ev, "B3")
    assert all(x in (None, 0.0) for x in out.values())


def test_identical_memories_need_no_replay():
    w, t, ev = setup(0)
    for p in plan_policy("B3", t, w, ev):
        assert all(a.kept != b.kept and a.event is b.event for a, b in p.pairs) and p.differing == len(p.pairs)
    flush = {p.stratum: p for p in plan_policy("B10", t, w, ev)}
    assert flush[HARMLESS].differing == flush[HARMLESS].total > 0        # needless loss is measured too


def test_sampling_is_unbiased_and_shared():
    w, t, ev = setup(0, omit=0.5)
    whole = next(p for p in plan_policy("B10", t, w, ev) if p.stratum == HARMLESS)
    wrong = {j: sum(map(ord, f"{sorted(j.kept)}{j.event.changes}")) % 3 == 0 for pair in whole.pairs for j in pair}
    truth = whole.estimate(wrong)
    got = [next(p for p in plan_policy("B10", t, w, ev, most=4, seed=s) if p.stratum == HARMLESS).estimate(wrong) for s in range(400)]
    assert sum(got) / len(got) == pytest.approx(truth, abs=0.08)
    a, b = (plan_policy(n, t, w, ev, most=3)[0].pairs for n in ("B0", "B10"))
    assert len({j for pair in a + b for j in pair}) < 12


def test_h6_pair():
    w, t, ev = setup(0)
    kept, removed = plan_h6(t, w, ev)
    assert kept.event == removed.event and kept.kept == {a.id for a in memory(t)}
    assert kept.kept - removed.kept == stale(t, w, kept.event) != frozenset()
    assert plan_h6(t, w, ev) == (kept, removed)
    wrong, _ = replay(w, t, [kept, removed])
    assert (wrong[kept], wrong[removed]) == (True, False)


def test_unusable_answers_count_as_wrong():
    w, t, ev = setup(0)
    wrong, _ = replay(w, t, plan_h6(t, w, ev), garble_stages=("replay",))
    assert set(wrong.values()) == {True}


def test_a_policy_gets_no_credit_for_removing_claims_that_were_wrong_from_the_start():
    """Found by audit: otherwise discarding everything looks better than the oracle."""
    seen = 0
    for i in range(12):
        w = admitted_world(i, "refund", ("S4", "S1"), 0.5, "formula")
        agent = ScriptedAgent({w.view.world_id: w}, wrong_rate=0.4, seed=i)
        (t,) = run_units([chain(w.view, "a", Carriage.STRUCTURED, Elicitation.FLAT)], agent, ResponseStore(":memory:"))
        wrong = {a.id for a in memory(t) if (a.value == "yes") != labels(w)[a.claim]}
        seen += bool(wrong)
        for name in ("B10", "B1c", "B3"):
            for p in plan_policy(name, t, w, enumerate_events(w)):
                assert all(wrong <= a.kept and wrong <= b.kept for a, b in p.pairs)
        assert all(x is None or x >= 0 for x in harm(w, t, enumerate_events(w), "B10").values())
    assert seen >= 5


def test_sampled_updates_stand_for_all_differing_ones():
    """Ten updates, four of them differing, two replayed, one of those harmful: 1/2 of 4 in 10."""
    from vfstudy.harm import Job, Plan
    from vfstudy.model import ChangeEvent
    jobs = [Job(ChangeEvent("update", frozenset({c})), frozenset({m})) for c in "ab" for m in "xy"]
    pairs = ((jobs[0], jobs[1]), (jobs[2], jobs[3]))
    wrong = {jobs[0]: True, jobs[1]: False, jobs[2]: False, jobs[3]: False}
    assert Plan("p", DECISIVE, 10, 4, pairs).estimate(wrong) == pytest.approx(0.2)
    assert Plan("p", DECISIVE, 10, 4, pairs).estimate({**wrong, jobs[3]: True}) == 0
    assert Plan("p", DECISIVE, 10, 0, ()).estimate({}) == 0 and Plan("p", DECISIVE, 0, 0, ()).estimate({}) is None
