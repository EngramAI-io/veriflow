"""Policies, harm, reproducibility and the command line, on agents with known faults."""
import json
from itertools import product
from math import prod

import pytest

from e2e import blind, run
from vfstudy.analysis import harm_table, h6, collect, loss_curves, policy_table
from vfstudy.run import ConfigError, execute, make_worlds, dry_run, load_config, main, git_commit, design, Config
from vfstudy.harm import plan_h6, stale
from vfstudy.stats import wald
from vfstudy.worlds import after_event, enumerate_events, labels

GONE = ("single withdrawal", "group withdrawal")


CALL, GROUPED, CHAIN = "single call", "single call, grouped links", "end of structured chain"


def table(o, scope):
    rows = policy_table(o.runs, [scope], draws=50)[scope]
    return lambda policy, what, where="observed": {
        rho: (x[policy]["miss_rate"]["estimate"], x[policy]["over_rate"]["estimate"]) for rho, x in rows[what][where].items()}


def test_a_perfect_grouped_agent_makes_group_tracking_exact():
    get = table(run(["once, grouped"], n=63), GROUPED)
    for what in GONE:
        for exact in ("B4", "B9 (complete)", "B12"):
            assert set(get(exact, what).values()) == {(0.0, 0.0)}, (exact, what)
        assert set(get("B1c", what).values()) == {(0.0, 1.0)} and set(get("B0", what).values()) == {(1.0, 0.0)}
        assert all(miss == 0 and over > 0 for miss, over in get("B3", what).values())
        assert all(miss == 0 for miss, _ in get("B9 (slots)", what).values())
        # The binding check rejects sound evidence about an entity that only the policy text names (S5).
        assert all(miss == 0 and over < 0.05 for miss, over in get("B5g", what).values())
    assert all(over == 0 for _, over in get("B12", "update").values())


def test_exposure_costs_more_when_there_is_more_clutter():
    rows = policy_table(run(["once"], n=126).runs, [CALL], draws=50)[CALL]["single withdrawal"]["observed"]
    needless = {rho: x["B1c"]["over_rate_pairs"][1] / (x["B1c"]["over_rate_pairs"][1] + x["B1c"]["miss_rate_pairs"][1])
                for rho, x in rows.items()}
    assert needless["0.25"] < needless["0.5"] < needless["0.8"]


def test_missed_revocations_match_the_omission_rate():
    q = 0.25
    rows = policy_table(run(["once"], omit=blind(q)).runs, [CALL], draws=50)[CALL]["single withdrawal"]["observed"]
    missed, n = map(sum, zip(*(x["B3"]["miss_rate_pairs"] for x in rows.values())))
    assert n > 500 and missed / n == pytest.approx(q, abs=0.05)      # a single withdrawal hurts only through a core record
    random_missed = sum(x["B11"]["miss_rate_pairs"][0] for x in rows.values())
    assert random_missed / n == pytest.approx(q, abs=0.06)           # random omission is what the control imitates


def test_the_prototype_fills_empty_types_only_and_its_gate_can_fail():
    o = run(["structured"], omit={"parameter": 0.5, "absence": 0.5, "join": 0.5})
    get = table(o, CHAIN)
    miss = lambda p: sum(m for m, _ in get(p, "single withdrawal").values())
    assert miss("H0 (none)") == miss("B3") > miss("H0 (slots_missing)") > miss("H0 (slots)")
    key = "models where the prototype beats every part under both imperfect views"
    assert loss_curves(o.runs, draws=500)[key] == ["m"]
    careful = run(["structured"])
    for r in careful.runs:
        r.model = "careful"
    assert loss_curves(o.runs + careful.runs, draws=500)[key] == ["m"]            # an average would hide this


@pytest.fixture(scope="module")
def misled():
    return run(["structured"], n=63, omit=blind(0.3), trust_memory=0.6, h6=True, replay_policies=("B0", "B3", "B10"))


def test_harm_of_stale_claims_matches_the_trust_in_memory(misled):
    # Expected harm in each world: every outdated claim is believed with probability 0.6, independently.
    chances = []
    for r in misled.runs:
        w, t = r.world, r.traces["structured"]
        if pair := plan_h6(t, w, enumerate_events(w)):
            now, gone = after_event(w, pair[0].event)[1], {t.artifacts[a].claim for a in stale(t, w, pair[0].event)}
            chance = 0
            for trusted in product((True, False), repeat=len(gone)):
                believed = dict(zip(sorted(gone), trusted))
                says = {n: labels(w)[n] if believed.get(n) else now[n] for n in w.parts}
                holds = all(("yes" if v else "no") == w.parts[n] for n, v in says.items()) != w.decision_negated
                chance += (holds != now["DECISION"]) * prod(0.6 if x else 0.4 for x in trusted)
            chances.append(chance)
    x = wald(collect(misled.runs, h6), level=0.99).interval
    assert x.worlds == len(chances) > 50 and x.low <= sum(chances) / len(chances) <= x.high
    print("expected", sum(chances) / len(chances), "measured", x)
    harm = harm_table(misled.runs, draws=200)
    decisive = {p: harm[p]["changes the decision"]["estimate"] for p in ("B0", "B3", "B10")}
    assert decisive["B0"] == pytest.approx(0.6, abs=0.12) and 0 < decisive["B3"] < decisive["B0"] and decisive["B10"] == 0


def test_replays_are_planned_before_any_is_sent_and_stay_within_their_limit(misled):
    for r in misled.runs:
        for x in r.harm["policy"].values():
            assert x["replayed"] == min(3, x["differing"]) and x["differing"] <= x["total"]


CONFIG = '''name = "small"
backend = "scripted"
worlds = 6
arms = ["once", "structured", "inline"]
h6 = true
replay_policies = ["B3", "H0:slots"]
draws = 200
[models.a]
omit = { absence = 0.5 }
[models.b]
carry_loss = 0.2
'''


def test_runs_are_reproducible_to_the_byte_and_never_overwritten(tmp_path, capsys):
    f = tmp_path / "c.toml"
    f.write_text(CONFIG)
    for d in "xy":
        assert main(["--config", str(f), "--out", str(tmp_path / d)]) == 0
    for name in ("results.json", "manifest.json", "harm.json", "worlds_with_answers.jsonl"):
        assert (tmp_path / "x" / name).read_bytes() == (tmp_path / "y" / name).read_bytes(), name
    m = json.loads((tmp_path / "x" / "manifest.json").read_text())
    assert m["scripted"] is True and m["git_commit"] == git_commit() and len(git_commit()) == 40
    assert main(["--config", str(f), "--out", str(tmp_path / "x")]) == 2 and "never overwritten" in capsys.readouterr().err
    f.write_text(CONFIG.replace('draws = 200', 'draws = 200\nseed = 1'))
    assert main(["--config", str(f), "--out", str(tmp_path / "z")]) == 0
    assert (tmp_path / "x" / "results.json").read_bytes() != (tmp_path / "z" / "results.json").read_bytes()


def test_an_unfinished_run_continues_from_its_stored_answers(tmp_path, capsys):
    f, whole, broken = tmp_path / "c.toml", tmp_path / "whole", tmp_path / "broken"
    f.write_text(CONFIG)
    assert main(["--config", str(f), "--out", str(whole)]) == 0
    broken.mkdir()
    for name in ("config.toml", "code_sha256", "responses.db", "traces.db"):
        (broken / name).write_bytes((whole / name).read_bytes())
    assert main(["--config", str(f), "--out", str(broken)]) == 0 and "continuing" in capsys.readouterr().err
    assert (whole / "results.json").read_bytes() == (broken / "results.json").read_bytes()
    a, b = (json.loads((d / "manifest.json").read_text()) for d in (whole, broken))
    assert a["traces_sha256"] == b["traces_sha256"] and a["usage"] == b["usage"]
    (broken / "manifest.json").unlink()
    f.write_text(CONFIG.replace("worlds = 6", "worlds = 7"))
    assert main(["--config", str(f), "--out", str(broken)]) == 2                    # not the same experiment
    f.write_text(CONFIG)
    (broken / "code_sha256").write_text("older program")
    assert main(["--config", str(f), "--out", str(broken)]) == 2 and "changed" in capsys.readouterr().err


def test_a_model_run_without_a_model_is_refused(tmp_path, capsys):
    assert main(["--config", "configs/pilot.toml", "--out", str(tmp_path / "o")]) == 2
    assert "--weights" in capsys.readouterr().err and not (tmp_path / "o").exists()
    for bad in ({"backend": "openai"}, {"arms": ["nonsense"]}, {"surprise": 1}, {"replay_policies": ["B99"]}, {"models": {}},
                {"replay_most": 0}):
        with pytest.raises(ConfigError):
            load_config({"name": "x", "backend": "scripted", "worlds": 1, "models": {"m": {}}, **bad})


def test_pilot_calls_add_up():
    d = dry_run(load_config("configs/pilot.toml"))
    # 42 worlds: once 1, attribution 1, structured 4, inline 4, automatic 2, no links 1, no records 1. 21 worlds: 4 + 4 + 1 + 1 + 1
    assert d["calls_per_model"] == 42 * 14 + 21 * 11 == 819
    assert d["replays_per_model_example"] <= d["replay_limit_per_model"] == 21 * (2 + 3 * 2 * 1 * 2)


def test_design_is_balanced():
    rows = design(Config("t", "scripted", 126, {"m": {}}))
    # S1 and S4 share one pair of claims, so 6 pairs x 3 domains x 3 dilutions x 2 deliveries
    assert len({r[1:5] for r in rows}) == 108
    for k in (1, 3, 4):
        counts = [sum(r[k] == v for r in rows[:42]) for v in {r[k] for r in rows}]
        assert max(counts) - min(counts) <= 1
    assert sorted(sum(r[2] == v for r in rows[:42]) for v in {r[2] for r in rows}) == [6, 6, 6, 6, 6, 12]


def test_a_part_of_the_worlds_cannot_take_over_limits_meant_for_all():
    """Found by audit: "the first 21 worlds" would mean other worlds in every shard."""
    c = Config("t", "scripted", 6, {"m": {}}, arm_worlds={"inline": 3})
    with pytest.raises(ConfigError, match="all worlds"):
        execute(c, worlds=make_worlds(c)[2:4], analysis=False)
