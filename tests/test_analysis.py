"""The analysis layer: what is averaged over what, and what may be concluded from it."""
import pytest

from e2e import blind, pool, run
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
    share, n = m["correct without any records"]
    assert n > 400 and share == pytest.approx(0.5, abs=0.08)
    assert p["stop: containment is at its ceiling in every model"] is False
    assert planning(run(["once", "structured"]).runs)["stop: containment is at its ceiling in every model"] is True
    assert planning(run(["once"], garble_rate=0.2).runs)["qualifying models"] == []


def test_planned_size_agrees_with_the_published_table():
    """research/05 table: 30% discordance needs 424 usable worlds. Same quantity from a slightly different formula."""
    from vfstudy.analysis import _z
    z = _z(1 - 0.0125 / 2) + _z(0.9)
    assert z * z * (0.3 - 0.01) / 0.01 == pytest.approx(424, rel=0.03)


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
