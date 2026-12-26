"""The FEVER adapter with scripted answers and made-up pages. No model and no data set."""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "external" / "fever"))
import fever                                                                      # noqa: E402
from vfstudy.backend import BackendInfo, Decoding, Response, ResponseStore         # noqa: E402
from vfstudy.pipeline import run_units                                            # noqa: E402
from wiki import KINDS, kind, minimal_sets                                        # noqa: E402

RAW = {"Ann_-LRB-singer-RRB-": "0\tAnn is a singer .\tsinger\tSinger\n1\t\n2\tShe was born in Rome .", "Rome": "0\tRome is a city in Italy .\n1\tIt is old .",
       "Bob": "0\tBob is a cook .", "Oslo": "0\tOslo is in Norway .", "Paris": "0\tParis is in France .", "Bern": "0\tBern is in Switzerland .", "Empty": "0\t"}
PAGES = {p: fever.sentences(x) for p, x in RAW.items()}
ann = "Ann_-LRB-singer-RRB-"
group = lambda *s: [[1, 2, p, n] for p, n in s]
ROW = {"id": 7, "label": "SUPPORTS", "claim": "Ann was born in Italy .", "order": 0, "ranked": ["Empty", "Bob", ann, "Oslo", "Paris", "Bern"],
       "evidence": [group((ann, 2), ("Rome", 0)), group((ann, 2), ("Rome", 0)), group((ann, 2), ("Rome", 0), ("Rome", 1)), group((ann, 0), ("Bob", 0))]}


def claim(row=ROW):
    return fever.Claim(json.loads(json.dumps(fever.item({**row, "kind": kind(minimal_sets(row))}, PAGES))), row["claim"], PAGES, fever.groups(row))


def play(c, arm, answer):
    """Runs one arm. `answer` gets (stage, name of each sentence) and returns what the model says."""
    names = {v: k for k, v in c.known().items()}
    u = fever.unit(c, arm, Decoding(output_mode="json_schema"))
    q = next(u)
    while True:
        try:
            q = u.send(Response(json.dumps(answer(q.tags["stage"], names)) if callable(answer) else answer, "stop"))
        except StopIteration as done:
            return done.value


def saying(ids, label="SUPPORTS", inline=False):
    def answer(stage, names):
        refs = [names[x] for x in ids]
        e = {"note": "so " + " ".join(f"[{r}]" for r in refs)} if inline else {"note": "so", "evidence": refs}
        return {"label": label, **e} if stage == "decide" else {"findings": [e]}
    return answer


GOLD = [(ann, 2), ("Rome", 0)]


def test_kinds_and_minimal_sets():
    assert len(minimal_sets(ROW)) == 2 and kind(minimal_sets(ROW)) == KINDS[2]
    f = frozenset
    assert kind([f({("a", 1)}), f({("b", 1)})]) == KINDS[0] and kind([f({("a", 1), ("a", 2)})]) == KINDS[1]
    assert kind([f({("a", 1)}), f({("b", 1), ("b", 2)})]) is None and kind([f({("a", 1), ("a", 2)}), f({("a", 1), ("b", 2)})]) is None


def test_pages_are_shown_whole_and_nothing_marks_the_gold_sentences():
    c = claim()
    assert PAGES[ann] == {0: "Ann is a singer .", 2: "She was born in Rome ."} and not PAGES["Empty"]
    assert set(c.fixed["controlled"]) == {ann, "Rome", "Bob", "Oslo", "Paris", "Bern"} and "Rome" not in c.fixed["retrieved"]
    prompt = next(fever.unit(c, "direct", Decoding())).prompt
    assert all(s in prompt for p in c.fixed["controlled"] for s in PAGES[p].values()) and "Page: Ann (singer)\n" in prompt
    names = list(c.known())
    assert len(set(names)) == len(names) and all(re.fullmatch("[bcdfghjklmnpqrstvwxz]{4}", n) for n in names)
    q = next(fever.unit(c, "direct", Decoding()))
    assert not any(n in q.decoding.schema for n in names) and "minItems" not in q.decoding.schema


@pytest.mark.parametrize("inline", [False, True])
def test_outcomes_are_kept_apart(inline):
    c, arm = claim(), "inline" if inline else "structured"
    result = lambda ids, **kw: fever.judge(play(c, arm, saying(ids, inline=inline, **kw)))
    assert result(GOLD)["outcome"] == "complete" and result([(ann, 0), ("Bob", 0)])["outcome"] == "complete"       # an alternative set
    x = result(GOLD[:1])
    assert x["outcome"] == "incomplete declaration" and x["missing"] == [["Rome", 0]] and x["complete at"] == {"notes": False, "handoff": False, "end": False}
    assert result(GOLD, label="REFUTES")["outcome"] == "wrong decision" and result([], label="REFUTES")["outcome"] == "wrong decision"
    everything = result(list(c.known().values()))
    assert everything["outcome"] == "complete" and everything["not annotated"] == len(c.known()) - 5
    assert fever.judge(play(c, arm, "not json"))["outcome"] == "unusable"


def test_a_missing_page_is_a_retrieval_failure_whatever_the_answer():
    c = claim({**ROW, "evidence": [group(*GOLD)]})
    names = {v: k for k, v in c.known().items()}
    seen = saying([(ann, 2)])
    assert ("Rome", 0) not in names or "Rome" not in c.fixed["retrieved"]
    for label in ("SUPPORTS", fever.NEI):
        assert fever.judge(play(c, "direct, retrieved", saying([(ann, 2)], label=label)))["outcome"] == "retrieval failure"
    assert fever.judge(play(c, "direct", seen))["outcome"] == "incomplete declaration"


def test_what_is_lost_on_the_way_is_seen_at_its_stage():
    c = claim()

    def answer(stage, names):
        return saying(GOLD if stage.startswith("read") else GOLD[:1])(stage, names)
    x = fever.judge(play(c, "structured", answer))
    assert x["complete at"] == {"notes": True, "handoff": False, "end": False}
    r = play(c, "structured", answer)
    assert "Oslo" not in r.requests["handoff"].prompt and "| evidence: " in r.requests["decide"].prompt         # pages stay with the readers
    assert set(r.claim.readers()[0]) | set(r.claim.readers()[1]) == set(c.fixed["controlled"])


def test_made_up_references_are_counted_and_never_matched():
    r = play(claim(), "direct", lambda stage, names: {"label": "SUPPORTS", "note": "x", "evidence": ["zzzz", "the page"]})
    x = fever.judge(r)
    assert x["declared"] == [] and x["unknown"] == {"decide": 1} and x["outcome"] == "incomplete declaration"


def test_identifiers_written_only_in_the_note_are_counted_and_not_credited():
    x = fever.judge(play(claim(), "direct", lambda stage, names: {"label": "SUPPORTS", "note": f"see [{names[GOLD[0]]}] and {names[GOLD[1]]}", "evidence": []}))
    assert x["only in the note"] == 2 and x["declared"] == [] and x["outcome"] == "incomplete declaration"


def test_the_guess_is_not_told_to_use_sentences_it_does_not_get():
    q = next(fever.unit(claim(), "claim only", Decoding()))
    assert "Use only" not in q.prompt and "Use only" in next(fever.unit(claim(), "direct", Decoding())).prompt


def test_official_rows_keep_the_order_and_the_annotations():
    c, rows = claim(), []
    r = play(c, "direct", saying([("Rome", 1), *GOLD]))
    fever.official([r], SimpleNamespace(fever_score=lambda x: rows.extend(x) or (1, 1, 1, 1, 1)))
    assert rows[0]["predicted_evidence"] == [["Rome", 1], [ann, 2], ["Rome", 0]] and [[0, 0, ann, 2], [0, 0, "Rome", 0]] in rows[0]["evidence"]
    assert len(rows[0]["evidence"]) == 4                                                       # as released, not only the minimal sets

    def nothing_found(x):
        raise ZeroDivisionError
    assert fever.official([r], SimpleNamespace(fever_score=nothing_found)) == {"FEVER score": 0.0, "label accuracy": 1.0}


def test_summary_counts_only_right_labels_with_evidence_shown():
    c = claim()
    rs = [play(c, "direct", saying(GOLD[:1])), play(claim({**ROW, "id": 8}), "direct", saying(GOLD)), play(claim({**ROW, "id": 9}), "direct", saying([], label="REFUTES"))]
    x = fever.summary(rs)["direct"]["all"]
    assert (x["incomplete among right labels"]["k"], x["incomplete among right labels"]["n"], x["right label"]["k"]) == (1, 2, 2)
    assert fever.wilson(0, 60)["high"] == pytest.approx(0.0602, abs=1e-3) and fever.wilson(0, 0) == {"k": 0, "n": 0}
    assert fever.paired({1: 1, 2: 0}, {1: 0, 2: 0, 3: 1})["claims"] == 2


def test_blind_packets_do_not_say_where_a_list_came_from():
    rs = [play(claim({**ROW, "id": i}), arm, saying(GOLD[:1] if i % 2 else GOLD)) for i in range(4) for arm in ("direct", "structured")]
    rows = fever.packets(rs)
    assert len(rows) == 4 and all(set(x) == {"n", "claim", "label", "sentences", "key"} for x in rows)          # the same list from two arms is read once
    assert not re.search("direct|structured|complete", json.dumps([{k: v for k, v in x.items() if k != "key"} for x in rows]))


def test_a_run_goes_through_the_common_batching_and_is_read_back(tmp_path):
    c = claim()
    names = {v: k for k, v in c.known().items()}

    class Agent:
        info, gpus = BackendInfo("m", "r", "r", "e", "1", "p", "q"), 0

        def complete_batch(self, requests):
            return [Response(json.dumps({"label": "SUPPORTS"} if q.tags["arm"] == "claim only" else saying(GOLD, inline=q.tags["arm"] == "inline")(q.tags["stage"], names)), "stop") for q in requests]
    store = ResponseStore(tmp_path / "r.db")
    x = fever.summary(run_units(fever.units([c], Decoding()), Agent(), store))
    assert [x[a]["all"]["right label"]["k"] for a in fever.ARMS] == [1] * 5 and len(store.answers(Agent.info)) == 11
    assert x["direct"]["all"]["outcomes"]["complete"] == x["inline"]["all"]["outcomes"]["complete"] == 1


def test_the_frozen_sample():
    m = json.loads(fever.MANIFEST.read_text())
    assert [len(m["pilot"]), len(m["smoke"])] == [60, 12] and len({x["id"] for x in m["pilot"] + m["smoke"]}) == 72
    for x in m["pilot"] + m["smoke"]:
        assert kind([frozenset(map(tuple, s)) for s in x["sets"]]) == x["kind"]
        assert all(p in x["controlled"] and str(n) in x["ids"][p] for s in x["sets"] for p, n in s)
    assert {(k, l): sum((x["kind"], x["label"]) == (k, l) for x in m["pilot"]) for k in KINDS for l in fever.LABELS} == {(k, l): 10 for k in KINDS for l in fever.LABELS}


def test_the_verdict_after_reading():
    import reading
    cell = lambda k, n=57: reading.wilson(k, n)
    both = lambda a, b: {"x": {"direct": a, "structured": a}, "y": {"direct": b, "structured": b}}
    assert reading.verdict(both(cell(8), cell(0))) == "incompleteness persists"
    assert reading.verdict(both(cell(2), cell(0))) == "motivation stays weak"
    assert reading.verdict(both(cell(4), cell(0))) == "inconclusive" and reading.verdict(both(cell(0, 20), cell(0))) == "inconclusive"
    x = {"model": "m", "claim": 1, "declared": [["P", 0]], "declared complete": False}
    assert reading.lacking(x, {("m", 1, (("P", 0),)): False}) and not reading.lacking(x, {("m", 1, (("P", 0),)): True})
    assert reading.lacking({**x, "declared": []}, {}) and not reading.lacking({**x, "declared complete": True}, {})
    assert reading.kappa([("a", "a"), ("b", "b")]) == 1.0 and reading.kappa([("a", "b"), ("b", "a")]) == -1.0 and reading.kappa([("a", "a")]) is None


def test_two_readings_are_merged(tmp_path):
    import json
    import reading
    row = lambda claim, declared, full, arm="direct": {"claim": claim, "arm": arm, "kind": "one page", "gold": "SUPPORTS", "usable": True, "right": True, "shown complete": True, "declared": declared, "declared complete": full}
    lists = [[["P", 0]], [["Q", 0], ["Q", 1]], [["R", 0]]]
    say = lambda *v: [{"n": i, "answer": x, "needed": [1] if x == "sufficient" else [], "why": ""} for i, x in enumerate(v)]
    for name, x in {"key": {i: [i, c] for i, c in enumerate(lists)}, "a": say("incomplete", "sufficient", "incomplete"), "b": say("ambiguous", "sufficient", "incomplete"),
                    "r": {"m": {"answers": [row(i, c, i == 2) for i, c in enumerate(lists)] + [row(3, [], False)]}}}.items():
        (tmp_path / name).write_text(json.dumps(x))
    f = lambda n: str(tmp_path / n)
    reading.main(f("o"), f("key"), f("a"), f("b"), f("r"))
    d = json.loads((tmp_path / "o").read_text())
    k = {n: x["lacking"]["m"]["direct"]["k"] for n, x in d["rates"].items()}
    assert k == {"reader A": 2, "reader B": 1, "both say lacking": 1, "either says lacking": 2, "both, ambiguous counted as lacking": 2}
    assert d["alternative sets, both readers"] == [{"model": "m", "claim": 1, "declared": [["Q", 0], ["Q", 1]], "needed A": [["Q", 0]], "needed B": [["Q", 0]]}]
    assert d["agreement"]["all"]["same of four"] == 2 and [x["claim"] for x in d["disagreements"]] == [0]
    cell = d["population estimates, weighted"]["both say lacking"]["cells"]["m"]["direct"]["all"]
    assert (cell["lacking, weighted"], cell["n"], cell["claims"]) == (2.0, 4, 4)                # the list with an annotated set was read by both and rejected


def test_objections_to_annotated_sets_are_weighted_and_claims_resampled():
    import reading
    row = lambda claim, full, arm="direct": {"model": "m", "claim": claim, "arm": arm, "kind": "one page", "gold": "SUPPORTS", "usable": True, "right": True, "shown complete": True,
                                              "declared": [["P", claim]], "declared complete": full}
    key = lambda c, m="m": (m, c, (("P", c),))
    one = {"m": [row(c, c > 0) for c in range(5)]}
    p = reading.population(one, {key(0): False, key(1): False, key(2): True})                  # four lists pass, two were read, one of them rejected
    assert p["weight"] == {"m": 2.0} and p["cells"]["m"]["direct"]["all"]["lacking, weighted"] == 3.0 and p["cells"]["m"]["direct"]["all"]["share"] == 0.6
    twice = {"m": one["m"] + [{**x, "arm": "inline"} for x in one["m"]]}
    a, b = (reading.population(x, {key(0): False, key(1): False, key(2): True})["cells"]["m"]["all arms"]["all"] for x in (one, twice))
    assert b["n"] == 2 * a["n"] and b["claims"] == a["claims"] and (a["low"], a["high"]) == (b["low"], b["high"])      # repeats of a claim add no certainty
    other = {**one, "o": [{**x, "model": "o"} for x in one["m"]]}                              # the second model had all four read: its own weight, its own answers
    p = reading.population(other, {key(0): False, key(1): False, key(2): True, **{key(c, "o"): c > 1 for c in range(5)}})
    assert p["weight"] == {"m": 2.0, "o": 1.0} and [p["cells"][g]["direct"]["all"]["lacking, weighted"] for g in ("m", "o", "all models")] == [3.0, 2.0, 5.0]


def test_two_models_read_apart_are_combined(tmp_path):
    import json
    import reading
    f = lambda n, x: (tmp_path / n).write_text(json.dumps(x)) and str(tmp_path / n)
    say = lambda v: [{"n": 0, "answer": v, "needed": [1] if v == "sufficient" else [], "why": ""}]
    args = []
    for m, a, b in (("x", "incomplete", "incomplete"), ("y", "sufficient", "incomplete")):
        x = {"claim": 1, "arm": "direct", "kind": "one page", "gold": "SUPPORTS", "usable": True, "right": True, "shown complete": True, "declared": [["P", 0]], "declared complete": False}
        args += [f(m + "k", {0: [1, [["P", 0]]]}), f(m + "a", say(a)), f(m + "b", say(b)), f(m + "r", {m: {"answers": [x]}})]
    reading.main(str(tmp_path / "o"), *args)
    d = json.loads((tmp_path / "o").read_text())
    assert {m: c["direct"]["k"] for m, c in d["rates"]["both say lacking"]["lacking"].items()} == {"x": 1, "y": 0}
    assert d["lists read for two models"] == {"A": {"n": 1, "answered differently": 1}, "B": {"n": 1, "answered differently": 0}} and d["packets"] == 2
