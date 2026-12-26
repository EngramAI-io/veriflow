"""Agents with known faults go in, and the measured numbers must match what the faults imply."""
import pytest

from e2e import blind, pool, run
from vfstudy.analysis import collect, describe, h1, h2, h3, h4, h5, h2_unconditional, formation, primary, transitions
from vfstudy.model import Role
from vfstudy.stats import wald
from vfstudy.worlds import support_ids


def one(o, contrast, **kw):
    return wald(collect(o.runs, contrast), **kw).interval


def probe(o, where):
    return describe(o.runs)["m"][where]["probe"]


def size(w):
    (s,) = support_ids(w, w.probe)             # the probe claim has a single support set
    return len(s)


def test_known_omissions_are_recovered_by_role():
    o = run(["once"], omit={"absence": 0.3})
    got = probe(o, "once/once/declared")["core atoms declared, by role"]
    k, n = got["absence"]
    assert n > 100 and k / n == pytest.approx(0.7, abs=0.1)
    assert all(a == b for role, (a, b) in got.items() if role != "absence")
    assert one(o, h1).high < 0


def test_a_role_blind_agent_shows_no_role_effect_and_no_typed_gap():
    calm = calm5 = false_alarms = 0
    for seed in range(20):
        o = run(["once"], omit=blind(0.2), seed=seed)
        groups = {r.id: r.world.template_id for r in o.runs}
        t = wald(collect(o.runs, h1), groups)
        calm += t.interval.low <= 0 <= t.interval.high
        false_alarms += t.p < 0.0125
        x = one(o, h5)
        calm5 += x.low <= 0 <= x.high
    assert calm >= 16 and calm5 >= 16 and false_alarms <= 2          # 19, 19 and 0.25 expected


@pytest.mark.parametrize("arm", ["structured", "inline"])
def test_carriage_loss_matches_its_formula(arm):
    q = 0.1
    o = run([arm], carry_loss=q)
    expected = sum((1 - q) ** (2 * size(w)) for w in o.worlds) / len(o.worlds)      # every link survives two carries
    got = probe(o, f"{arm}/decide/declared")
    assert got["containment"] == pytest.approx(expected, abs=0.12)
    assert set(got["failures"]) == {"identifier loss"}
    assert probe(o, f"{arm}/{'write0'}/declared")["containment"] == 1


def test_carriage_contrasts_react_to_carriage_and_only_to_it():
    lossless = run(["structured", "inline"], omit=blind(0.3))
    assert one(lossless, h2).estimate == 0 and one(lossless, h3).estimate == 0      # bad links, but none lost on the way
    lossy = run(["structured", "inline"], carry_loss={"structured": 0.02, "inline": 0.2})
    assert one(lossy, h3).low > 0.2 and one(lossy, h2).high < 0
    assert one(lossy, formation).estimate == 0


def test_automatic_carriage_loses_no_identifier():
    o = run(["structured", "automatic"], carry_loss=0.5)
    t = transitions(o.runs)["m"]
    assert set(t["automatic"]["probe"]) == {"kept"} and t["structured"]["probe"].get("identifier loss", 0) > 60
    assert probe(o, "automatic/decide/declared")["containment"] == 1


def test_drops_and_changes_are_not_called_identifier_loss():
    o = run(["structured"], drop_rate=0.2, change_rate=0.1)
    t = transitions(o.runs)["m"]["structured"]
    n = {k: t["probe"].get(k, 0) + t["claim"].get(k, 0) for k in ("dropped", "changed", "kept", "identifier loss")}
    total = sum(n.values())
    assert n["dropped"] / total == pytest.approx(1 - 0.8 ** 2, abs=0.08)
    assert n["changed"] / total == pytest.approx(0.8 ** 2 * 2 * 0.1 * 0.9, abs=0.05)
    assert n["identifier loss"] == 0
    assert one(o, h2).estimate == 0 and one(o, h2_unconditional).high < -0.3


def test_attribution_difference_is_recovered_in_both_directions():
    worse = run(["once"], omit=blind(0.3), attribution_omit={})
    better = run(["once"], omit={}, attribution_omit=blind(0.3))
    assert one(worse, h4).high < 0 < one(better, h4).low
    n = [size(w) for w in pool()]
    assert one(better, h4).estimate == pytest.approx(1 - sum(0.7 ** k for k in n) / len(n), abs=0.12)


def test_fabrication_wrong_values_and_unusable_output_are_recovered():
    x = probe(run(["once"], fake_rate=0.25), "once/once/declared")
    assert x["failures"]["fabricated link"] / 126 == pytest.approx(0.25, abs=0.1) and x["containment"] == 1
    x = probe(run(["once"], wrong_rate=0.2), "once/once/declared")
    assert x["correct"] / 126 == pytest.approx(0.8, abs=0.1) and x["containment"] == 1
    assert x["containment, all asked"] == pytest.approx(x["correct"] / 126, abs=1e-5)
    x = probe(run(["once"], garble_rate=0.2), "once/once/declared")
    assert x["failures"]["pipeline"] / 126 == pytest.approx(0.2, abs=0.1) and x["asked"] == 126


def test_unsound_groups_are_recovered():
    o = run(["once, grouped"], unsound_rate=0.3)
    x = describe(o.runs)["m"]["once, grouped/once/declared"]["probe"]
    assert x["containment"] == 1 and x["group soundness (grouped links only)"] == pytest.approx(0.7, abs=0.1)
    assert x["alternative recall"] is None


def test_all_primary_hypotheses_get_a_verdict_and_a_careful_agent_none():
    rows = primary(run(["once", "structured", "inline"]).runs, draws=500)
    assert set(rows) == {"H1", "H2", "H3", "H4"}
    assert all(r["verdict"] == "bounded" and r["pooled"]["estimate"] == 0 for r in rows.values())
    few = primary(run(["once", "structured", "inline"], n=12).runs, draws=500)
    assert all(r["verdict"] == "inconclusive" for r in few.values())           # twelve worlds cannot bound anything
    bad = primary(run(["once", "structured", "inline"], omit={"parameter": 0.4, "absence": 0.4, "join": 0.4}).runs, draws=500)
    assert bad["H1"]["verdict"] == "supported" and bad["H3"]["verdict"] == "inconclusive"
    assert bad["H3"]["usable"]["m"][0] < 40
