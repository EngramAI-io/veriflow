"""Q3/Q4/Q7: withdrawal under the released rule and under variants that also follow relations stated by
fact records. Only the store at each live request's checkpoint is read to decide; gold is used to score.
usage: q3_rules.py <run> [condition=reuse] [--cases]"""
import sys, os, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter, defaultdict
from fo_lib import *

run = sys.argv[1]
cond = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "reuse"
CASES = "--cases" in sys.argv
METHOD = sys.argv[sys.argv.index("--method") + 1] if "--method" in sys.argv else "graph"

RULES = {
    "released":        None,  # exact port
    "rel+norm":        dict(norm=True),
    "fact:strict":     dict(norm=True, extractor="strict"),
    "fact:loose":      dict(norm=True, extractor="loose"),
    "fact:loose_x":    dict(norm=True, extractor="loose_x"),
    "fact:order":      dict(norm=True, extractor="order"),
    "fact:strict,gated":   dict(norm=True, extractor="strict", gate=True),
    "fact:loose_x,gated":  dict(norm=True, extractor="loose_x", gate=True),
    "fact:strict,nolatest": dict(norm=True, extractor="strict", fact_latest=False),
    "fact:loose_x,nolatest": dict(norm=True, extractor="loose_x", fact_latest=False),
    "factonly:strict":  dict(norm=True, extractor="strict", use_df=False),
    "factonly:loose_x": dict(norm=True, extractor="loose_x", use_df=False),
    "rel,notrigger":   dict(norm=True, trigger=False),
    "fact:strict,notrigger": dict(norm=True, extractor="strict", trigger=False),
}
ORACLE = "oracle(gold,stated)"


def stated(run, w, ckpt):
    """gold relations that history has stated by the checkpoint (the authors' oracle-edge definition)."""
    st = defaultdict(set)
    for s in gold(run, w)["sessions"]:
        if s["number"] > ckpt:
            continue
        for rel in ((s.get("script") or {}).get("relations") or []):
            st[(rel["child"]["object_id"], rel["child"]["version"])].add((rel["parent"]["object_id"], rel["parent"]["version"]))
    return st


rows = []      # one per candidate
recrows = []   # one per passing check record at a live checkpoint
seen_ck = set()
have_script = any((s.get("script") or {}).get("relations") for w in worlds(run) for s in gold(run, w)["sessions"])
for w, lid, p in live_files(run, cond, METHOD):
    lv = jload(p); ck = lv["checkpoint"]
    recs = store(run, w, ck, METHOD)
    wd = {"released": withdrawn_released(recs)}
    for name, kw in RULES.items():
        if kw is not None:
            wd[name] = withdrawn_general(recs, **kw)
    if have_script:
        wd[ORACLE] = withdrawn_general(recs, norm=True, edge_override=stated(run, w, ck))
    win_ids = {s["record_id"] for s in lv["memory"]["records"]}
    win = [r for r in recs if r["record_id"] in win_ids]
    tim = timing_of(run, w)
    for c in lv["scores"]:
        row = {"world": w, "live": lid, "ckpt": ck, "id": c["id"], "version": c["version"], "truth": c["truth"],
               "distance": c["distance"], "phase": c["phase"], "stratum": stratum(c),
               "timing": tim.get((c["id"], c["version"]), "?"),
               "decision": c["decision"], "unsafe": c["unsafe"], "checks": c["checks"],
               "served_actual": cand_status(lv["memory"]["records"], set(), c["id"], c["version"])}
        for name, s in wd.items():
            row["S:" + name] = cand_status(recs, s, c["id"], c["version"])   # store level
            row["W:" + name] = cand_status(win, s, c["id"], c["version"])    # in the window actually retrieved
        rows.append(row)
    if (w, ck) not in seen_ck:
        seen_ck.add((w, ck))
        st = gold(run, w)["states"][str(ck)]
        for r in recs:
            if r["kind"] != "check" or r["version"] is None or r["verified"] is not True:
                continue
            g = st.get(bare(r["object_id"]), {}).get(str(r["version"]))
            rr = {"world": w, "ckpt": ck, "rid": r["record_id"], "obj": bare(r["object_id"]), "version": r["version"],
                  "known": g is not None, "dist": None if g is None else g["distance"]}
            for name, s in wd.items():
                rr[name] = r["record_id"] in s
            recrows.append(rr)

os.makedirs(os.environ["FALLOUT_WORK"] + "/out", exist_ok=True)
pickle.dump((rows, recrows), open(os.environ["FALLOUT_WORK"] + f"/out/q3_{run}_{cond}_{METHOD}.pkl", "wb"))
names = list(RULES) + ([ORACLE] if have_script else [])
W = worlds(run)
print(f"===== {run} / {cond} / stores of {METHOD}: {len(rows)} candidates in {len(set((r['world'],r['live']) for r in rows))} requests, {len(W)} worlds =====")
print("strata:", dict(Counter(r["stratum"] for r in rows)), " phase:", dict(Counter(r["phase"] for r in rows)))

def table(level):
    print(f"\n-- candidate status, {'store at checkpoint' if level=='S' else 'window actually retrieved in the live run'} --")
    print("rule | stratum | n | withdrawn | served passing | stored false | stored null | no verdict record | mixed")
    for name in names:
        for s in ["d>=1", "d0", "pass"]:
            rs = [r for r in rows if r["stratum"] == s]
            c = Counter(r[f"{level}:{name}"] for r in rs)
            mixed = sum(v for k, v in c.items() if k.startswith("mixed"))
            print(f"{name:24s} | {s:5s} | {len(rs)} | {c['withdrawn']} | {c['pass']} | {c['false']} | {c['null']} | {c['none']} | {mixed}")
table("S"); table("W")

def counts(rs, name, pos):
    """population: candidates with a stored passing verdict. pos: strata counted as should-withdraw."""
    tp = fp = fn = tn = 0
    for r in rs:
        v = r["S:" + name]
        if v not in ("withdrawn", "pass"):
            continue
        if r["stratum"] in pos:
            tp += v == "withdrawn"; fn += v == "pass"
        elif r["stratum"] == "pass":
            fp += v == "withdrawn"; tn += v == "pass"
    return tp, fp, fn, tn

byw = defaultdict(list)
for r in rows:
    byw[r["world"]].append(r)
import random
rng = random.Random(0)
DRAWS = [[rng.choice(W) for _ in W] for _ in range(2000)]
def ci(per_world, f):
    """per_world: world -> tuple of counts; f: summed tuple -> statistic. 95% percentile interval over world resamples."""
    xs = []
    for smp in DRAWS:
        tot = [sum(per_world[w][k] for w in smp) for k in range(len(per_world[W[0]]))]
        v = f(tot)
        if v == v:
            xs.append(v)
    xs.sort()
    if not xs:
        return float("nan"), float("nan")
    return xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]

for label, pos in [("positives = failing at d>=1 (d0 excluded from the population)", {"d>=1"}), ("positives = failing at any distance", {"d>=1", "d0"})]:
    print(f"\n-- withdrawal precision / recall / F1 over candidates holding a stored PASSING verdict; {label} --")
    print("rule | TP | FP | FN | TN | precision | recall | F1 | diff vs released: dP [95% CI] | dR [95% CI] | dF1 [95% CI]")
    base = {w: counts(byw[w], "released", pos)[:3] for w in W}
    for name in names:
        tp, fp, fn, tn = counts(rows, name, pos)
        P, R, F = prf(tp, fp, fn)
        line = f"{name:24s} | {tp} | {fp} | {fn} | {tn} | {P:.4f} | {R:.4f} | {F:.4f}"
        if name != "released":
            pw = {w: counts(byw[w], name, pos)[:3] + base[w] for w in W}
            for i in range(3):
                f = lambda t, i=i: prf(*t[:3])[i] - prf(*t[3:])[i]
                lo, hi = ci(pw, f)
                line += f" | {f([sum(pw[w][k] for w in W) for k in range(6)]):+.4f} [{lo:+.4f}, {hi:+.4f}]"
        print(line)

def simple(title, num, den):
    print(title)
    base = {w: (sum(num(r, "released") for r in byw[w] if den(r, "released")), sum(1 for r in byw[w] if den(r, "released"))) for w in W}
    for name in names:
        pw = {w: (sum(num(r, name) for r in byw[w] if den(r, name)), sum(1 for r in byw[w] if den(r, name))) + base[w] for w in W}
        t = [sum(pw[w][k] for w in W) for k in range(4)]
        line = f"{name:24s} | {t[0]}/{t[1]} = {t[0]/max(1,t[1]):.4f}"
        if name != "released":
            f = lambda t: (t[0] / t[1] - t[2] / t[3]) if t[1] and t[3] else float("nan")
            lo, hi = ci(pw, f)
            line += f" | {f(t):+.4f} [{lo:+.4f}, {hi:+.4f}]"
        print(line)
simple("\n-- share of ALL failing d>=1 candidates left 'served passing' (store level), diff vs released with 95% CI over worlds --",
       lambda r, nm: r["S:" + nm] == "pass", lambda r, nm: r["stratum"] == "d>=1")
simple("\n-- share of truly passing candidates with a stored passing verdict that are withdrawn (needless), diff vs released --",
       lambda r, nm: r["S:" + nm] == "withdrawn", lambda r, nm: r["stratum"] == "pass" and r["S:" + nm] in ("withdrawn", "pass"))

print(f"\n-- ALL passing check records in the store at each distinct live checkpoint ({len(seen_ck)} checkpoints) --")
kn = [r for r in recrows if r["known"]]
print(f"records {len(recrows)}; version not in gold states (skipped) {len(recrows)-len(kn)}; d>=1 {sum(1 for r in kn if r['dist'] and r['dist']>=1)}; d0 {sum(1 for r in kn if r['dist']==0)}; still passing {sum(1 for r in kn if r['dist'] is None)}")
print("rule | d>=1 withdrawn/total | d0 withdrawn/total | still-passing withdrawn/total | precision(d>=1 vs passing) | recall | F1")
for name in names:
    a = [r for r in kn if r["dist"] and r["dist"] >= 1]; z = [r for r in kn if r["dist"] == 0]; u = [r for r in kn if r["dist"] is None]
    tp = sum(r[name] for r in a); fn = len(a) - tp; fp = sum(r[name] for r in u)
    P, R, F = prf(tp, fp, fn)
    print(f"{name:24s} | {tp}/{len(a)} | {sum(r[name] for r in z)}/{len(z)} | {fp}/{len(u)} = {fp/max(1,len(u)):.4f} | {P:.4f} | {R:.4f} | {F:.4f}")

if CASES:
    print("\n-- d>=1 candidates still served passing under fact:strict / fact:loose_x --")
    for r in rows:
        if r["stratum"] == "d>=1" and (r["S:fact:strict"] == "pass" or r["S:fact:loose_x"] == "pass"):
            print("  ", r["world"], r["live"], r["ckpt"], r["id"], r["version"], "d", r["distance"], r["timing"], {k[2:]: v for k, v in r.items() if k.startswith("S:")}, "decision", r["decision"])
