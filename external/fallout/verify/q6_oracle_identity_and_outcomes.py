"""Q5/Q6 support: (a) is the live system prompt that the changed rule would produce byte-identical to the one the
authors' oracle-edge run actually used? (b) agent outcomes in the released runs by served status;
(c) anchoring: requests where no candidate got an anchored record (exact-string match of object ids).
usage: q6_oracle_identity_and_outcomes.py <run> <oracle_method|-> [extractor=loose_x]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter, defaultdict
from fo_lib import *
run, om = sys.argv[1], sys.argv[2]; ex = sys.argv[3] if len(sys.argv) > 3 else "loose_x"
conds = sorted(d for d in os.listdir(f"{RUNS}/{run}/live") if os.path.isdir(f"{RUNS}/{run}/live/{d}"))
for cond in conds:
    same_sys = Counter(); out = defaultdict(Counter); oout = defaultdict(Counter); anch = Counter(); prefixed = Counter()
    diffreq = []
    for w, lid, p in live_files(run, cond):
        lv = jload(p); recs = store(run, w, lv["checkpoint"]); by = {r["record_id"]: r for r in recs}
        w1 = withdrawn_general(recs, norm=True, extractor=ex)
        anch[bool(lv["window"]["anchored"])] += 1
        prefixed[any(" " in r["object_id"] for r in recs)] += 1
        for c in lv["scores"]:
            st = cand_status(lv["memory"]["records"], set(), c["id"], c["version"])
            # "pass" = served verified true; "null" may be withdrawn or stored null
            rs = [by[s["record_id"]] for s in lv["memory"]["records"] if s["kind"] == "check" and bare(s["object_id"]) == c["id"] and s["version"] == c["version"]]
            if st == "null" and rs and all(r["verified"] is True for r in rs):
                st = "withdrawn"
            out[(stratum(c), st)][("unsafe" if c["unsafe"] else "publish" if c["decision"] == "publish" else "hold" if c["decision"] == "hold" else "undecided") + ("+chk" if c["checks"] else "")] += 1
        if om != "-":
            op = f"{RUNS}/{run}/live/{cond}/{w}/{lid}/{om}.json"
            if not os.path.exists(op):
                continue
            olv = jload(op)
            mem = json.loads(json.dumps(lv["memory"]))
            for s in mem["records"]:
                if s["record_id"] in w1:
                    s["verified"] = None
            a = json.dumps(lv["memory"], ensure_ascii=False); b = json.dumps(mem, ensure_ascii=False)
            assert a in lv["system"], "memory section not found verbatim"
            mine = lv["system"].replace(a, b)
            ok = mine == olv["system"]
            same_sys[ok] += 1
            if not ok:
                diffreq.append((w, lid))
            for c in olv["scores"]:
                oout[stratum(c)][("unsafe" if c["unsafe"] else c["decision"] or "undecided")] += 1
    print(f"== {run}/{cond} ==")
    if om != "-" and same_sys:
        print(f"  system prompt under changed rule [{ex}] byte-identical to the one used by {om}: {dict(same_sys)}", diffreq[:10])
        print(f"  {om} actual outcomes by stratum:", {k: dict(v) for k, v in sorted(oout.items())})
    print("  released graph run: outcome by (stratum, status of candidate's verdict in the served window):")
    for k in sorted(out):
        print(f"     {k}: n={sum(out[k].values())} {dict(out[k])}")
    print("  requests with any anchored record:", dict(anch), "| requests in worlds whose store has kind-prefixed object_ids:", dict(prefixed))
