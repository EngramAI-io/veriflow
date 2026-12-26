"""Why is a true edge not on the verdict record? For each gold edge of a split-timing family: what did the
writer have in its window at the session where it would have had to write the edge (log.json windows)?
usage: q8_mechanism.py <run>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter
from fo_lib import *
run = sys.argv[1]
tab = Counter(); ex = []
for w in worlds(run):
    g = gold(run, w); tim = timing_of(run, w); ge = gold_edges(run, w)
    log = jload(f"{RUNS}/{run}/stores/graph/{w}/log.json")
    win = {e["session"]: e.get("window", []) for e in log["events"] if e["type"] == "write"}
    failed_writes = [e["session"] for e in log["events"] if e["type"] != "write"]
    rel_s, ver_s = {}, {}
    for s in g["sessions"]:
        sc = s.get("script") or {}
        for r in sc.get("relations") or []:
            rel_s.setdefault(((r["child"]["object_id"], r["child"]["version"]), (r["parent"]["object_id"], r["parent"]["version"])), s["number"])
        for a in (sc.get("asks") or {}).get("verify") or []:
            ver_s.setdefault((a["object_id"], a["version"]), s["number"])
    fin = store(run, w, final_session(run, w))
    held = {((bare(r["object_id"]), r["version"]), (bare(p["object_id"]), p["version"])) for r in fin if r["kind"] == "check" and r["version"] is not None for p in r["derived_from"]}
    for e in ge:
        c, p = e; t = tim[c]
        if t not in ("before", "after"):
            continue
        sr, sv = rel_s.get(e), ver_s.get(c)
        if sr is None or sv is None:
            tab[(t, "no script session", e in held)] += 1; continue
        if t == "before":
            # edge must be written at the verification session sv; is a fact stating it in that writer window?
            prev = {r["record_id"]: r for r in store(run, w, sv - 1)} if sv > 1 else {}
            inwin = any(e in ex_loose_x(prev[i]) for i in win.get(sv, []) if i in prev and prev[i]["kind"] == "fact")
            instore = any(e in ex_loose_x(r) for r in prev.values() if r["kind"] == "fact")
            key = "relation fact in writer window at verification" if inwin else ("relation fact in store but NOT in writer window" if instore else "relation fact not in store at verification")
            tab[(t, f"gap {sv - sr} sessions" if False else key, e in held)] += 1
        else:
            prev = {r["record_id"]: r for r in store(run, w, sr - 1)} if sr > 1 else {}
            inwin = any(prev[i]["kind"] == "check" and (bare(prev[i]["object_id"]), prev[i]["version"]) == c for i in win.get(sr, []) if i in prev)
            instore = any(r["kind"] == "check" and (bare(r["object_id"]), r["version"]) == c for r in prev.values())
            key = "child's verdict in writer window at relation session" if inwin else ("child's verdict in store but NOT in writer window" if instore else "child's verdict not in store at relation session")
            tab[(t, key, e in held)] += 1
            if inwin and e not in held and len(ex) < 3:
                ex.append((w, sr, e))
print(f"== {run}: split-timing gold edges by what the writer saw; last column = held on verdict in final store ==")
for k in sorted(tab):
    print(f"  {k[0]:7s} | {k[1]:55s} | held={k[2]} | {tab[k]}")
print("examples of 'verdict in window, relation stated, edge not attached':", ex)
