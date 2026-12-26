"""Q1/Q7: true dependency edges in the FINAL Tether store, by relation timing:
held on a verdict record (derived_from) / only stated by a fact record / absent.
usage: q1_edges.py <run> [extractor ...]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter, defaultdict
from fo_lib import *

run = sys.argv[1]
exs = sys.argv[2:] or ["strict", "loose", "loose_x", "order"]
T = ["same", "before", "after", "isolated", "all"]
gold_n = Counter(); held = Counter(); held_exact = Counter(); spur = 0; npred = 0
dangling = Counter()
fact = {e: Counter() for e in exs}; absent = {e: Counter() for e in exs}
fact_pred = {e: 0 for e in exs}; fact_false = {e: [] for e in exs}
absent_cases = []
for w in worlds(run):
    ge = gold_edges(run, w); tim = timing_of(run, w)
    recs = store(run, w, final_session(run, w))
    pred = {((bare(r["object_id"]), r["version"]), (bare(p["object_id"]), p["version"]))
            for r in recs if r["kind"] == "check" and r["version"] is not None for p in r["derived_from"]}
    # does the edge resolve under the EXACT-string matching the serving code uses?
    check_keys = {(r["object_id"], r["version"]) for r in recs if r["kind"] == "check" and r["version"] is not None}
    exact_ok = set()
    for r in recs:
        if r["kind"] == "check" and r["version"] is not None:
            for p in r["derived_from"]:
                e = ((bare(r["object_id"]), r["version"]), (bare(p["object_id"]), p["version"]))
                if (p["object_id"], p["version"]) in check_keys:
                    exact_ok.add(e)
                else:
                    dangling[w] += 1
    npred += len(pred); spur += len(pred - ge)
    fe = {e: {x for x, _ in fact_edges(recs, e)} for e in exs}
    for e in exs:
        fact_pred[e] += len(fe[e])
        for x in sorted(fe[e] - ge):
            fact_false[e].append((w, x))
    for c, p in ge:
        t = tim[c]
        for tt in (t, "all"):
            gold_n[tt] += 1
            if (c, p) in pred:
                held[tt] += 1
                held_exact[tt] += (c, p) in exact_ok
            else:
                for e in exs:
                    if (c, p) in fe[e]:
                        fact[e][tt] += 1
                    else:
                        absent[e][tt] += 1
                        if tt == "all" and e == exs[0]:
                            absent_cases.append((w, t, c, p))
print(f"== {run}: gold edges, final store ==")
print("timing | gold | held on verdict (bare) | recall | of which parent ref resolves by exact string | " +
      " | ".join(f"not held: stated by fact [{e}] / absent" for e in exs))
for t in T:
    if not gold_n[t]:
        continue
    print(f"{t:8s} | {gold_n[t]} | {held[t]} | {held[t]/gold_n[t]:.3f} | {held_exact[t]} | " +
          " | ".join(f"{fact[e][t]} / {absent[e][t]}" for e in exs))
print(f"derived_from edges recorded (distinct, bare): {npred}; not in gold (spurious): {spur}")
print("derived_from refs whose parent has no check record under exact-string match, per world:", dict(dangling))
for e in exs:
    print(f"fact-edge extractor {e}: distinct extracted edges {fact_pred[e]}, not in gold {len(fact_false[e])}")
print("absent under", exs[0], ":", len(absent_cases))
for a in absent_cases[:40]:
    print("  ", a)
