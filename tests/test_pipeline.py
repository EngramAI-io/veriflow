from functools import lru_cache

import pytest

from vfstudy.backend import CacheMiss, CachedBackend, Decoding, ResponseStore
from vfstudy.model import Role
from vfstudy.pipeline import chain, one_call, run_units
from vfstudy.recorder import Trace
from vfstudy.schema import Carriage, Elicitation
from vfstudy.scripted import ScriptedAgent
from vfstudy.worlds import admitted_world, labels, support_ids, with_probe

S, I, AUTO = Carriage.STRUCTURED, Carriage.INLINE, Carriage.AUTOMATIC
FLAT, GROUPED, NONE = Elicitation.FLAT, Elicitation.GROUPED, Elicitation.NONE


@lru_cache
def world(i=0, s="S3"):
    return admitted_world(i, "refund", with_probe(s), 0.5, "prose")


def go(units, w, store=None, **faults):
    agent = ScriptedAgent({w.view.world_id: w}, **faults)
    out = run_units(units, agent, store or ResponseStore(":memory:"))
    return out, agent


def test_call_counts_and_sharing():
    v = world().view
    count = lambda *u: len(go(u, world())[1].answered)
    assert count(one_call(v, "a", FLAT)) == 1
    assert count(chain(v, "a", S, FLAT)) == 4
    assert count(chain(v, "a", I, FLAT)) == 4
    assert count(chain(v, "a", S, FLAT), chain(v, "b", AUTO, FLAT)) == 6           # writes shared
    _, agent = go([chain(v, "a", S, FLAT), chain(v, "b", S, FLAT, handoff=False)], world())
    assert sorted(r.tags["stage"] for r in agent.answered if r.tags["stage"].startswith("write")) == ["write0", "write1"]


def test_agents_after_the_first_step_see_no_raw_records():
    (t,), _ = go([chain(world().view, "a", S, FLAT)], world())
    assert t.calls["a/handoff"].atoms == () and t.calls["a/decide"].atoms == ()
    lines = [a.line for a in world().view.atoms]
    assert not any(line in t.calls[c].prompt for line in lines for c in ("a/handoff", "a/decide"))


def test_each_write_sees_only_its_batch_and_records_what_was_left_out():
    v = world().view
    (t,), _ = go([chain(v, "a", S, FLAT)], world())
    for b in (0, 1):
        assert set(t.calls[f"a/write{b}"].atoms) == {a.id for a in v.shown(b)}
        assert set(t.calls[f"a/write{b}"].retrieved) == {a.id for a in v.atoms if a.batch == b and not a.shown}


@pytest.mark.parametrize("carriage", list(Carriage))
@pytest.mark.parametrize("elicitation", [FLAT, GROUPED])
def test_perfect_agent_keeps_a_support_set_to_the_end(carriage, elicitation):
    for i, s in [(0, "S3"), (1, "S2"), (2, "S7"), (3, "S6")]:
        w = world(i, s)
        if carriage is I and elicitation is GROUPED:
            continue
        (t,), _ = go([chain(w.view, "a", carriage, elicitation)], w)
        for c in w.view.claims:
            a = t.at("decide", c.name)
            assert a.value == ("yes" if labels(w)[c.name] else "no")
            assert any(e <= t.declared(a.id) for e in support_ids(w, c.name)), (carriage, c.name)
            assert t.fabricated(a.id) == frozenset()


def test_automatic_carriage_keeps_links_the_model_never_repeats():
    w = world()
    (s, auto), _ = go([chain(w.view, "a", S, FLAT), chain(w.view, "b", AUTO, FLAT)], w, carry_loss=1.0)
    name = w.probe
    formed = s.declared(f"a/write{[c.batch for c in w.view.claims if c.name == name][0]}/{name}")
    assert formed and s.declared(f"a/decide/{name}") == frozenset()
    assert auto.declared(f"b/decide/{name}") == formed
    assert not any(x in auto.calls["b/decide"].prompt for x in formed)


def test_automatic_carriage_does_not_copy_links_of_a_changed_claim():
    w = world()
    (auto,), _ = go([chain(w.view, "b", AUTO, FLAT)], w, change_rate=1.0, cite_names=False)
    assert auto.declared(f"b/handoff/{w.probe}") == frozenset()


def test_unreadable_output_is_an_outcome_and_the_chain_goes_on():
    w = world()
    (t,), _ = go([chain(w.view, "a", S, FLAT)], w, garble_stages=("write0",))
    assert t.calls["a/write0"].status == "unparseable" and not any(a.call == "a/write0" for a in t.artifacts.values())
    assert t.at("decide", "DECISION") is not None


def test_dropped_claims_stay_dropped():
    w = world()
    (t,), _ = go([chain(w.view, "a", S, FLAT)], w, drop_rate=1.0)
    assert t.at("handoff", w.probe) is None and t.at("decide", w.probe) is None


def test_prompts_share_their_long_prefix_across_arms():
    v = world().view
    (a, b), _ = go([one_call(v, "a", FLAT), one_call(v, "b", GROUPED)], world())
    p, q = a.calls["a/once"].prompt, b.calls["b/once"].prompt
    same = next(i for i, (x, y) in enumerate(zip(p, q)) if x != y)
    assert same > len(p) * 0.6


def test_length_limit_is_the_same_everywhere_and_fits_every_reference_entry():
    from vfstudy.schema import CLAIM_WORDS, output_instructions
    from vfstudy.worlds import SKELETONS
    for s in SKELETONS:
        w = world(1, s)
        for c in w.view.claims:
            relevant = set().union(*support_ids(w, c.name))
            assert 1.25 * (10 + len(relevant)) <= CLAIM_WORDS
    for carriage in Carriage:
        assert f"at most {CLAIM_WORDS} words" in output_instructions(FLAT, carriage)
        assert "at most 40 words" in output_instructions(FLAT, carriage, words=40)


def test_entries_over_the_limit_are_kept_and_counted():
    from vfstudy.schema import words_used
    assert words_used("a b c", (frozenset({"x", "y"}),), S) == 5
    assert words_used("a b [x, y]", (frozenset({"x", "y"}),), I) == 4
    w = world()
    (t,), _ = go([one_call(w.view, "a", FLAT)], w, wordy=60)
    kept = [a for a in t.artifacts.values() if a.stage == "once"]
    assert len(kept) == len(w.view.claims) and all(words_used(a.note, t.raw(a.id), S) > 25 for a in kept)


def test_a_finding_that_was_dropped_is_not_asked_for_again():
    """Found by audit: a guess at the end used to count as a surviving claim that had lost its links."""
    w = world()
    (t,), agent = go([chain(w.view, "a", S, FLAT)], w, drop_rate=0.5)
    asked = {r.tags["stage"]: set(r.tags["asked"]) for r in agent.answered}
    at = lambda stage: {a.claim for a in t.artifacts.values() if a.stage == stage}
    assert asked["handoff"] == at("write0") | at("write1")
    assert asked["decide"] == at("handoff") | {"DECISION"}
    assert at("handoff") < asked["handoff"]
    question = t.calls["a/decide"].prompt.split("Decide whether")[1]
    assert not any(f"- {n}:" in question for n in asked["handoff"] - at("handoff"))


def test_a_chain_with_nothing_to_pass_on_still_decides():
    w = world()
    (t,), agent = go([chain(w.view, "a", S, FLAT)], w, garble_stages=("write0", "write1"))
    assert [r.tags["stage"] for r in agent.answered] == ["write0", "write1", "decide"]
    assert agent.answered[-1].tags["asked"] == ("DECISION",) and "(none)" in t.calls["a/decide"].prompt


def test_quoting_a_record_does_not_stop_the_run():
    from vfstudy.backend import Response
    w = world()
    line = w.view.shown(0)[0].line
    class Quoting(ScriptedAgent):
        def _complete(self, r):
            a = super()._complete(r)
            return Response(a.text.replace("because of the records", line.replace('"', "'")), a.finish)
    (t,) = run_units([chain(w.view, "a", S, FLAT)], Quoting({w.view.world_id: w}), ResponseStore(":memory:"))
    assert line in t.calls["a/decide"].prompt and t.at("decide", "DECISION") is not None


def test_stored_run_replays_exactly():
    w, store = world(), ResponseStore(":memory:")
    units = lambda: [chain(w.view, "a", S, FLAT), one_call(w.view, "b", GROUPED), chain(w.view, "c", I, FLAT)]
    first, agent = go(units(), w, store, omit={Role.VALUE: 0.3}, carry_loss=0.3)
    again = run_units(units(), CachedBackend(store, agent.info), store)
    assert [t.digest() for t in first] == [t.digest() for t in again]
    with pytest.raises(CacheMiss):
        run_units(units(), CachedBackend(ResponseStore(":memory:"), agent.info), ResponseStore(":memory:"))


def test_prompts_carry_no_labels():
    for i in range(6):
        w = world(i, "S6")
        ts, _ = go([chain(w.view, "a", S, FLAT), one_call(w.view, "b", GROUPED)], w)
        for t in ts:
            for c in t.calls.values():
                assert not any(x in c.prompt for x in ("Role.", "probe", "support set", "distractor", "SLOTS", "batch"))


def test_undisplayed_records_never_reach_a_prompt():
    w = world()
    ts, _ = go([chain(w.view, "a", S, FLAT), one_call(w.view, "b", FLAT)], w)
    hidden = [a for a in w.view.atoms if not a.shown]
    assert hidden and not any(a.line in c.prompt or a.id in c.prompt for a in hidden for t in ts for c in t.calls.values())


def test_a_consonant_word_in_a_note_is_not_taken_for_a_made_up_record():
    import json
    from vfstudy.backend import BackendInfo, Response
    v, w = world().view, world()
    real = v.shown()[0].id

    class Writer:
        info = BackendInfo("writer", "", "", "none", "0", "none", "none")

        def complete_batch(self, requests):
            return [Response(json.dumps({"claims": [{"claim": n, "answer": "yes", "note": f"mgmt says {real}"} for n in r.tags["asked"]]}),
                             "stop") for r in requests]
    t, = run_units([one_call(v, "a", FLAT)], Writer(), ResponseStore(":memory:"))
    u, = run_units([chain(v, "b", I, FLAT)], Writer(), ResponseStore(":memory:"))
    assert all(t.raw(a) == () for a in t.artifacts)                              # no evidence field at all
    assert {g for a in u.artifacts for g in u.raw(a)} == {frozenset({real})}
