"""The analysis layer: what is averaged over what, and what may be concluded from it."""
import pytest

from e2e import ALL, blind, pool, run
from vfstudy.analysis import (breakdown, collect, describe, harm_table, planning, policy_table, primary, secondary, h3)
from vfstudy.metrics import score
from vfstudy.worlds import labels

ARMS = ["once", "structured", "inline"]


def two(first, second):
    for name, o in (("a", first), ("b", second)):
        for r in o.runs:
            r.model = name
    return first.runs + second.runs


def test_a_model_without_usable_worlds_blocks_the_verdict():
    """Found by audit: it used to vanish, and the remaining model decided alone."""
    rows = primary(two(run(ARMS), run(ARMS, omit=blind(1.0))), draws=300)
    assert rows["H3"]["usable"] == {"a": [126, 126], "b": [0, 126]} and rows["H3"]["verdict"] == "inconclusive"
    assert rows["H3"]["not usable because"]["b"] == {"structured, memory write: links already insufficient": 126}


def test_levels_show_what_a_bounded_difference_sits_between():
    row = primary(run(ARMS, omit=blind(1.0)).runs, draws=300)["H2"]
    assert row["verdict"] == "bounded" and row["levels"]["m"] == {"at the memory write": 0.0, "at the end": 0.0}


def test_reasons_account_for_every_missing_world():
    o = run(ARMS, wrong_rate=0.1, drop_rate=0.1, garble_rate=0.05, omit=blind(0.05))
    for name, row in primary(o.runs, draws=300).items():
        used, seen = row["usable"]["m"]
        assert used + sum(row["not usable because"]["m"].values()) == seen, name


def test_policy_scopes_cover_memory_decisions_and_grouped_links():
    o = run(["once", "once, grouped", "structured"], n=42, omit=blind(0.3), wrong_rate=0.1)
    rows = policy_table(o.runs, draws=50)
    unseen = rows["stored memory"]["single withdrawal"]["in the world, not observed"]
    assert all(x["B10"]["over_rate"]["estimate"] == 1 and x["B1c"]["over_rate"]["estimate"] == 0 for x in unseen.values())
    alone = rows["decision at the end"]["update"]["observed"]
    assert all(x["B0"]["miss_rate"]["estimate"] == 1 for x in alone.values())            # every outdated decision stands
    assert "update, scored by lost support" in rows["single call"]
    grouped, flat = (rows[k]["single withdrawal"]["observed"]["0.5"] for k in ("single call, grouped links", "single call"))
    assert flat["B4"] == flat["B3"] and grouped["B4"] != grouped["B3"]
    bad, everything = rows["single call"]["artifacts wrong at birth, not scored"]
    truth = [(a.value == "yes") == labels(r.world)[a.claim] for r in o.runs for a in r.traces["once"].artifacts.values()]
    assert (bad, everything) == (truth.count(False), len(truth)) and bad > 0
    assert "H0 (complete)" not in flat and "H0 (slots)" in flat


def test_zero_misses_are_reported_with_an_honest_upper_limit():
    x = policy_table(run(["once"], n=42).runs, ["single call"], draws=50)["single call"]["single withdrawal"]["observed"]["0.5"]["B3"]
    assert x["miss_rate"]["estimate"] == 0 and x["miss_rate"]["high"] > 0.15             # 14 worlds


def test_attribution_covers_yes_and_no_answers_and_matches_for_a_careful_agent():
    """Found by audit: the scripted attributor always said yes, so half of the path was never exercised."""
    o = run(["once"], n=42)
    d = describe(o.runs)["m"]
    for kind in ("probe", "claim", "decision"):
        a, b = (d[f"once/once/{x}"][kind] for x in ("declared", "attributed"))
        assert a["containment"] == b["containment"] == 1 and a["stated"] == b["stated"] == a["asked"]
    rows = policy_table(o.runs, ["single call"], draws=50)["single call"]["single withdrawal"]["observed"]["0.5"]
    assert rows["B6"]["miss_rate_pairs"] == rows["B3"]["miss_rate_pairs"]


def test_quoted_values_are_what_verbatim_screening_finds():
    get = lambda o: policy_table(o.runs, ["single call"], draws=50)["single call"]["single withdrawal"]["observed"]["0.5"]["B2v"]
    assert get(run(["once"], n=42))["miss_rate"]["estimate"] == 1
    assert get(run(["once"], n=42, quote=True))["miss_rate"]["estimate"] < 0.3


def test_planning_recovers_what_was_put_in():
    p = planning(run(["once", "structured", "inline", "no records"], omit={"absence": 0.4}, garble_rate=0.02).runs)
    m = p["models"]["m"]
    assert m["usable output"] == pytest.approx(0.98, abs=0.015) and m["qualifies"] is True
    guess = m["other claims correct without any records"]
    assert guess["worlds"] == 126 and guess["low"] < 0.5 < guess["high"]
    assert p["stop: containment is at its ceiling in every model"] is False
    assert planning(run(["once", "structured"]).runs)["stop: containment is at its ceiling in every model"] is True
    assert planning(run(["once"], garble_rate=0.2).runs)["qualifying models"] == []


def test_planned_size_agrees_with_the_published_table():
    """The 90%-power rows of the table in research/05, section 5.8."""
    from vfstudy.analysis import worlds_for
    assert worlds_for(0.30) == 424
    assert worlds_for(0.30, tests=1) == 312
    assert worlds_for(0.20, target=0.05, tests=1) == 837


def test_the_largest_need_over_hypotheses_and_models_is_stated():
    p = planning(run(["once", "structured", "inline"], omit={"absence": 0.4}).runs)
    needs = [x["worlds"] for by_model in p["worlds needed"].values() for x in by_model.values()]
    assert p["worlds needed, largest"] == max(needs)
    few = planning(run(["once", "structured", "inline"], n=12, omit=ALL).runs)       # H3 has nothing to go on
    assert few["worlds needed, largest"] is None


def test_an_agent_that_always_says_yes_does_not_qualify():
    import json
    from vfstudy.backend import BackendInfo, Response, ResponseStore, Usage
    from vfstudy.run import Config, collect_traces

    class Yes:
        info = BackendInfo("yes", "", "", "none", "0", "none", "none")

        def complete_batch(self, requests):
            return [Response(json.dumps({"claims": [{"claim": n, "answer": "yes", "note": "", "evidence": []}
                                                    for n in r.tags["asked"]]}), "stop") for r in requests]

    c = Config("t", "scripted", 42, {"m": {}}, arms=("once", "no records"))
    m = planning(collect_traces(c, pool()[:42], "m", Yes(), ResponseStore(":memory:"), Usage()))["models"]["m"]
    assert m["correct probe claims, single call"] == 1 and m["usable output"] == 1
    assert m["other claims correct, single call"]["low"] < 0.5 and m["qualifies"] is False
    assert m["cases are guessable"] is False


def test_a_claim_lost_on_the_way_is_not_counted_as_asked_later():
    d = describe(run(["structured"], n=42, drop_rate=0.3).runs)["m"]
    handed, decided = d["structured/handoff/declared"]["claim"], d["structured/decide/declared"]["claim"]
    assert decided["asked"] == handed["stated"] < handed["asked"]


def test_secondary_contrasts_and_breakdowns():
    o = run(["once", "once, grouped", "once, no links", "structured"], omit=blind(0.15), unsound_rate=0.2)
    s = secondary(o.runs, draws=200)
    assert s["S1: alternatives, grouped minus flat"]["pooled"]["low"] > 0.2
    assert s["S3: correct answers, links requested minus not"]["pooled"]["estimate"] == 0
    assert s["H5"]["verdict, not corrected"] == "inconclusive"                            # too few eligible claims
    sizes = breakdown(o.runs)["m"]["records needed"]
    assert sizes["1"][0] > sizes["4"][0]
    assert breakdown(o.runs)["m"]["confidence: chance that a complete claim is rated above an incomplete one"] == 0.5


def test_h6_reports_the_worlds_it_could_not_use():
    o = run(["structured"], n=42, h6=True, replay_policies=("B3",))
    done, without = harm_table(o.runs, draws=50)["H6 worlds: replayed, without a decision-changing update to a stored claim"]["m"]
    assert done + without == 42


def test_an_agent_that_answers_from_the_wording_alone_does_not_qualify():
    """Found by audit: positive wording goes with "yes" more often than not, so one half is not the bar."""
    import json
    from vfstudy.backend import BackendInfo, Response, ResponseStore, Usage
    from vfstudy.run import Config, collect_traces

    class Wording:
        info = BackendInfo("wording", "", "", "none", "0", "none", "none")

        def complete_batch(self, requests):
            worlds = {w.view.world_id: w for w in pool()}
            say = lambda w, n: "no" if (w.decision_negated if n == "DECISION" else w.parts[n] == "no") else "yes"
            return [Response(json.dumps({"claims": [{"claim": n, "answer": say(worlds[r.tags["world"]], n), "note": "", "evidence": []}
                                                    for n in r.tags["asked"]]}), "stop") for r in requests]

    c = Config("t", "scripted", 126, {"m": {}}, arms=("once",))
    m = planning(collect_traces(c, pool(), "m", Wording(), ResponseStore(":memory:"), Usage()))["models"]["m"]
    assert m["correct probe claims, single call"] == 1 and m["qualifies"] is False
    assert m["other claims: gain over answering from the wording"]["estimate"] == 0
    good = planning(run(["once"]).runs)["models"]["m"]
    assert good["qualifies"] is True and good["other claims: gain over answering from the wording"]["low"] > 0.2


def test_beating_one_half_is_not_enough_without_a_gain_over_the_wording(monkeypatch):
    from vfstudy import analysis
    runs = run(["once"], n=42).runs
    assert planning(runs)["models"]["m"]["qualifies"] is True
    others, gain, _ = analysis._better_than_chance(runs, "once")
    monkeypatch.setattr(analysis, "_better_than_chance", lambda *a: (others, {**gain, "low": 0.0}, True))
    assert planning(runs)["models"]["m"]["qualifies"] is False


def test_the_stop_rule_scales_with_the_number_of_worlds():
    p = planning(run(["structured"], n=126, carry_loss=0.0028).runs)
    n, right, bad = p["models"]["m"]["end of structured chain: probes, correct, correct but not contained"]
    assert (n, right) == (126, 126) and 1 < bad <= 3 and p["stop: containment is at its ceiling in every model"] is True


class Renames:
    """A scripted agent whose claim names are rewritten: `how` gets the request and the short name."""
    def __init__(self, agent, how):
        self.agent, self.how, self.info = agent, how, agent.info

    def complete_batch(self, requests):
        import dataclasses, json
        out = []
        for r, a in zip(requests, self.agent.complete_batch(requests)):
            x = json.loads(a.text)
            for c in x["claims"]:
                c["claim"] = self.how(r, c["claim"])
            out.append(dataclasses.replace(a, text=json.dumps(x)))
        return out


def renamed(how, **more):
    from vfstudy.backend import ResponseStore
    from vfstudy.run import ARMS, Config, collect, scripted_agent
    c = Config("t", "scripted", 12, {"m": {}}, arms=tuple(ARMS), h6=True, replay_policies=("B3",), replay_most=1, **more)
    agent, store = scripted_agent(pool()[:12], {"omit": {"absence": 0.4}}), ResponseStore(":memory:")
    return collect(c, "m", Renames(agent, how) if how else agent, store, pool()[:12])[0], store


def test_copied_question_lines_change_no_result_in_any_condition():
    """One rule for every arm, for attribution and for replays."""
    plain, _ = renamed(None)
    lines, store = renamed(lambda r, n: r.tags["lines"][n])
    for a, b in zip(plain, lines):
        assert set(a.traces) == set(b.traces)
        for arm in a.traces:
            assert a.traces[arm].artifacts == b.traces[arm].artifacts and a.traces[arm]._links == b.traces[arm]._links, arm
            for c in b.traces[arm].calls.values():
                assert c.normalized and not c.missing and all(long != short and long in c.output for long, short in c.normalized)
        assert (a.harm["h6"], a.harm["policy"]) == (b.harm["h6"], b.harm["policy"])
    p, q = (planning(x)["models"]["m"] for x in (plain, lines))
    assert p["usable output"] == q["usable output"] == q["valid JSON"] == 1 and p["qualifies"] == q["qualifies"]
    assert p["names that were exact copies of the question line"] == [0, 0] and q["names that were exact copies of the question line"][0] > 100
    assert q["replays"]["decisions"] == q["replays"]["readable"] == q["replays"]["names that were exact copies of the question line"] > 0
    assert '"claim": "C1: ' in store.db.execute("SELECT group_concat(body) FROM responses").fetchone()[0].replace('\\"', '"')     # stored as written


def test_valid_json_with_unreadable_claims_does_not_qualify():
    m = planning(renamed(lambda r, n: n if r.tags["stage"] not in ("handoff", "decide", "replay") else r.tags["lines"][n] + "?")[0])["models"]["m"]
    assert m["valid JSON"] == 1 and m["usable output"] < 0.95 and m["qualifies"] is False
    assert m["claims asked for in valid answers but not readable"] > 0 and m["replays"]["readable"] == 0 < m["replays"]["valid JSON"]


def test_normalized_names_survive_saving(tmp_path):
    from vfstudy.recorder import TraceStore
    r = renamed(lambda r, n: r.tags["lines"][n])[0][0]
    t = r.traces["once"]
    TraceStore(tmp_path / "t.db").save(t)
    back = TraceStore(tmp_path / "t.db").load(t.unit, r.world.view)
    assert back.calls == t.calls and back.digest() == t.digest()


def test_outdated_records_that_mislead_are_found():
    """An agent that lets an older "on file" record count fails exactly where there is one."""
    import dataclasses
    from vfstudy.analysis import conflicting_records
    from vfstudy.metrics import older_records
    from vfstudy.model import Role
    runs = run(["once", "structured", "no records"], n=42).runs
    x = conflicting_records(runs)["m"]
    assert set(x) == {"once", "structured"}                                       # nothing to mislead without records
    a, b = x["once"]["probe"]["an older record disagrees"], x["once"]["probe"]["no older record disagrees"]
    assert a[0] == a[1] > 5 and b[0] == b[1] > 5 and a[1] + b[1] == 42
    for r in runs[:20]:
        w, t = r.world, r.traces["once"]
        shown = [i.id for i in w.view.shown()]
        gone = [i for i in w.view.shown() if any(w.roles.get(j.id) is Role.ABSENCE and j.cell == i.cell and j.version > i.version for j in w.view.atoms)]
        assert older_records(w, w.probe, shown, absence_only=True) == len(gone) and all(i.value != "none on file" for i in gone)
        assert older_records(w, w.probe, shown) >= len(gone) and older_records(w, w.probe, ()) == 0
        if gone:
            art = t.at("once", w.probe)
            t.artifacts[art.id] = dataclasses.replace(art, value="no")
    x = conflicting_records(runs)["m"]["once"]["probe"]
    assert x["an older record disagrees"][0] < x["an older record disagrees"][1] and x["no older record disagrees"] == b


def test_omissions_are_counted_by_size_and_role():
    from vfstudy.analysis import omissions
    full = omissions(run(["once", "structured"], n=42).runs)["m"]
    assert all(x["all"]["incomplete"]["k"] == 0 < x["all"]["incomplete"]["high"] for x in full.values())
    lossy = run(["once", "structured", "no records"], n=42, omit={"parameter": 0.5}).runs
    x = omissions(lossy)["m"]
    assert not any(k.startswith("no records") for k in x)
    once = x["once/once/declared"]["all"]
    assert once["omitted: value"]["k"] == 0 and 0.3 < once["omitted: parameter"]["share"] < 0.7
    gaps, sizes = once["incomplete"], once["records missing from the nearest complete set"]
    assert sum(sizes.values()) == gaps["k"] > 0 and gaps["low"] < gaps["share"] < gaps["high"]
    want = [score(t, r.world, "once", c.name) for r in lossy for t in [r.traces["once"]] for c in r.world.view.claims]
    right = [s for s in want if s.correct and s.contained is not None]
    assert gaps["n"] == len(right) and gaps["k"] == sum(not s.contained for s in right)
    assert once["a whole kind is missing"]["n"] <= gaps["k"]
