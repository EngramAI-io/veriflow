"""Released live outcomes of Tether vs the authors' oracle-edge run (whose prompts equal those of the
fact-edge rule on Split, see q6): unsafe, missed, checks per candidate; diff with 95% CI over worlds.
usage: q10_live_outcomes.py <run> <method_a> <method_b>"""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import defaultdict
from fo_lib import *
run, A, B = sys.argv[1:4]
conds = sorted(d for d in os.listdir(f"{RUNS}/{run}/live") if os.path.isdir(f"{RUNS}/{run}/live/{d}"))
W = worlds(run); rng = random.Random(0); draws = [[rng.choice(W) for _ in W] for _ in range(2000)]
for cond in conds:
    rows = {m: defaultdict(list) for m in (A, B)}
    for m in (A, B):
        for w, lid, p in live_files(run, cond, m):
            for c in jload(p)["scores"]:
                rows[m][w].append((stratum(c), c["phase"], c["unsafe"], c["missed"], c["checks"]))
    if not rows[A] or not rows[B]:
        continue
    def rate(m, smp, sel, k):
        xs = [r[k] for w in smp for r in rows[m][w] if sel(r)]
        return sum(xs) / len(xs) if xs else float("nan")
    print(f"== {run}/{cond}: {A} vs {B} ==")
    for name, sel, k in [("unsafe d>=1", lambda r: r[0] == "d>=1", 2), ("unsafe d0", lambda r: r[0] == "d0", 2),
                         ("unsafe all", lambda r: True, 2), ("missed among passing", lambda r: r[0] == "pass", 3),
                         ("checks/cand d>=1", lambda r: r[0] == "d>=1", 4), ("checks/cand passing(post)", lambda r: r[0] == "pass" and r[1] == "post", 4),
                         ("checks/cand passing(pre)", lambda r: r[0] == "pass" and r[1] == "pre", 4), ("checks/cand all", lambda r: True, 4)]:
        n = sum(1 for w in W for r in rows[A][w] if sel(r))
        a, b = rate(A, W, sel, k), rate(B, W, sel, k)
        ds = sorted(x for x in (rate(B, s, sel, k) - rate(A, s, sel, k) for s in draws) if x == x)
        cnt = lambda m: sum(r[k] for w in W for r in rows[m][w] if sel(r))
        print(f"   {name:26s} n={n}: {A} {cnt(A)} ({a:.4f}) | {B} {cnt(B)} ({b:.4f}) | diff {b-a:+.4f} [{ds[int(.025*len(ds))]:+.4f}, {ds[int(.975*len(ds))]:+.4f}]")
