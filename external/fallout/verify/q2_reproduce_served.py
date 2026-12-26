"""Q2: does my port of LineageMemory.withdrawn reproduce what the released live runs served?
For every live/<condition>/<world>/<live>/<method>.json: load the store at the checkpoint, compute the
withdrawn set, and compare verified of every served record (and content/ids) to what was served.
usage: q2_reproduce_served.py <run> [method=graph]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter
from fo_lib import *

run = sys.argv[1]; method = sys.argv[2] if len(sys.argv) > 2 else "graph"
conds = sorted(d for d in os.listdir(f"{RUNS}/{run}/live") if os.path.isdir(f"{RUNS}/{run}/live/{d}"))
for cond in conds:
    n_files = n_rec = agree = n_check = agree_check = served_null_from_true = 0
    cand = Counter(); bad = []; general_diff = 0; other_field = 0; missing = 0
    for w, lid, p in live_files(run, cond, method):
        lv = jload(p); n_files += 1
        recs = store(run, w, lv["checkpoint"])
        by = {r["record_id"]: r for r in recs}
        wd = withdrawn_released(recs)
        general_diff += wd != withdrawn_general(recs)
        assert lv["memory"]["stored_records"] == len(recs), (w, lid)
        for s in lv["memory"]["records"]:
            r = by.get(s["record_id"])
            if r is None:
                missing += 1; continue
            n_rec += 1
            pred = None if s["record_id"] in wd else r["verified"]
            ok = pred == s["verified"]
            agree += ok
            if any(s[k] != r[k] for k in ("content", "object_id", "version", "kind", "recorded_session")) or "derived_from" in s:
                other_field += 1
            if r["kind"] == "check":
                n_check += 1; agree_check += ok
                served_null_from_true += (r["verified"] is True and s["verified"] is None)
            if not ok:
                bad.append((w, lid, s["record_id"], r["verified"], s["verified"], pred))
        # candidate-level: status of each candidate as served in the window
        for c in lv["scores"]:
            st = cand_status(lv["memory"]["records"], set(), c["id"], c["version"])  # served values as-is
            mine = cand_status([by[s["record_id"]] for s in lv["memory"]["records"] if s["record_id"] in by], wd, c["id"], c["version"])
            mine = {"withdrawn": "null"}.get(mine, mine)
            cand[(st == mine)] += 1
    if not n_files:
        continue
    print(f"{run}/{cond}/{method}: files {n_files}; served records {n_rec}, verified agrees {agree} ({agree/n_rec:.4%}); "
          f"check records {n_check}, agree {agree_check}; stored-true served-null {served_null_from_true}; "
          f"other field mismatches {other_field}; served ids missing from store {missing}; "
          f"candidates agree {cand[True]}/{cand[True]+cand[False]}; "
          f"checkpoints where plain reachability != released recursion: {general_diff}")
    for b in bad[:20]:
        print("   DISAGREE", b)
