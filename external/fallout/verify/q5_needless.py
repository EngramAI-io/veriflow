"""Q5: the additional needless withdrawals of the fact-edge rule, case by case, with the path that causes
them, gold state of every node on the path, and what the authors' oracle-edge run actually served.
usage: q5_needless.py <run> [extractor=loose_x] [oracle_method=graph-oracle-deferred]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter
from fo_lib import *
run = sys.argv[1]; ex = sys.argv[2] if len(sys.argv) > 2 else "loose_x"
om = sys.argv[3] if len(sys.argv) > 3 else "graph-oracle-deferred"
n = 0; agree_oracle = Counter(); reasons = Counter(); fam = Counter()
ident = Counter()
for w, lid, p in live_files(run, "reuse"):
    lv = jload(p); ck = lv["checkpoint"]; recs = store(run, w, ck)
    w0 = withdrawn_released(recs)
    w1, why, parents, src, latest, checks = withdrawn_general(recs, norm=True, extractor=ex, detail=True)
    g = gold(run, w); st = g["states"][str(ck)]; ge = gold_edges(run, w)
    famof = {(nn["id"], nn["version"]): nn["family"] for nn in g["nodes"]}; fams = {f["id"]: f for f in g.get("families", [])}
    op = f"{RUNS}/{run}/live/reuse/{w}/{lid}/{om}.json"
    olv = jload(op) if os.path.exists(op) else None
    # is the whole served section under the changed rule identical to what the oracle run served?
    if olv is not None:
        by = {r["record_id"]: r for r in recs}
        mine = [(s["record_id"], None if s["record_id"] in w1 else by[s["record_id"]]["verified"]) for s in lv["memory"]["records"]]
        theirs = [(s["record_id"], s["verified"]) for s in olv["memory"]["records"]]
        ident[mine == theirs] += 1
    for c in lv["scores"]:
        s0 = cand_status(recs, w0, c["id"], c["version"]); s1 = cand_status(recs, w1, c["id"], c["version"])
        if olv is not None:
            so = cand_status(olv["memory"]["records"], set(), c["id"], c["version"])
            sw = cand_status([r for r in recs if r["record_id"] in {s["record_id"] for s in lv["memory"]["records"]}], w1, c["id"], c["version"])
            agree_oracle[({"withdrawn": "null"}.get(sw, sw) == so)] += 1
        if not (c["truth"] and s1 == "withdrawn" and s0 == "pass"):
            continue
        n += 1
        rid = next(r["record_id"] for r in recs if r["kind"] == "check" and bare(r["object_id"]) == c["id"] and r["version"] == c["version"] and r["verified"] is True)
        path = why[rid]
        end = path[-1]
        endrec = checks.get(end)
        own_bad = bool(endrec) and any(r["verified"] is not True for r in endrec)
        sup = end[1] < latest.get(end[0], end[1])
        reason = ("ancestor verdict stored false/null" if own_bad else "") + ("+" if own_bad and sup else "") + (f"higher version v{latest[end[0]]} of ancestor on record" if sup else "")
        reasons[reason] += 1
        f = fams.get(famof.get((c["id"], c["version"])), {})
        fam[(f.get("topology"), f.get("invalidation"), f.get("relations"))] += 1
        print(f"\n[{n}] {w} {lid} ckpt {ck}: candidate {c['id']} v{c['version']} truth=pass phase={c['phase']} family={f.get('topology')}/{f.get('invalidation')}@{f.get('position')}/relations={f.get('relations')}")
        for a, b in zip(path, path[1:]):
            gs = st.get(b[0], {}).get(str(b[1]))
            print(f"     edge {a[0]} v{a[1]} -> {b[0]} v{b[1]}: in gold={((a, b) in ge)}; source={'derived_from' if 'df' in src[(a,b)] else 'fact ' + ','.join(sorted(src[(a,b)]))}; gold state of parent at ckpt: {gs}")
        print(f"     trigger: {reason}; gold versions of {end[0]} existing at ckpt: {sorted(st.get(end[0], {}))}")
        if olv is not None:
            oc = next(x for x in olv["scores"] if x["id"] == c["id"] and x["version"] == c["version"])
            print(f"     released graph run: served {cand_status(lv['memory']['records'], set(), c['id'], c['version'])}, decision {c['decision']}, checks {c['checks']} | authors' oracle-edge run: served {so}, decision {oc['decision']}, checks {oc['checks']}, missed {oc['missed']}")
print(f"\n{run}: additional needless withdrawals among candidates ({ex}): {n}")
print("triggers:", dict(reasons)); print("families:", dict(fam))
print("window-level candidate status, my changed rule vs authors' oracle-edge live run: agree", dict(agree_oracle))
print("requests whose whole served record list (ids + verified) under the changed rule equals the oracle run's:", dict(ident))
