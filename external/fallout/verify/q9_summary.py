"""Consolidated tables from the q3 pickles (run q3_rules.py for graph and flat stores first).
usage: q9_summary.py"""
import os, sys, pickle, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter, defaultdict
from fo_lib import *
OUT = os.environ["FALLOUT_WORK"] + "/out"
RUNLIST = ["split", "core", "mixed", "mixed-qwen3.5-27b", "mixed-qwen3.5-35b", "mixed-deepseek-flash"]
ORC = "oracle(gold,stated)"
SHOW = [("graph", "released"), ("graph", "fact:strict"), ("graph", "fact:loose_x"), ("graph", "fact:loose"), ("graph", "factonly:loose_x"),
        ("graph", ORC), ("flat", "fact:strict"), ("flat", "fact:loose_x"), ("flat", ORC)]

def cnt(rs, key):
    c = Counter()
    for r in rs:
        v = r[key]; s = r["stratum"]
        c[(s, "mixed" if v.startswith("mixed") else v)] += 1
    return c

def stats(c):
    tp, fn, fp, tn = c[("d>=1", "withdrawn")], c[("d>=1", "pass")], c[("pass", "withdrawn")], c[("pass", "pass")]
    P, R, F = prf(tp, fp, fn)
    n1 = sum(v for (s, _), v in c.items() if s == "d>=1")
    return dict(P=P, R=R, F=F, stale=fn / n1 if n1 else float("nan"), over=fp / (fp + tn) if fp + tn else float("nan"))

for run in RUNLIST:
    data = {m: pickle.load(open(f"{OUT}/q3_{run}_reuse_{m}.pkl", "rb"))[0] for m in ("graph", "flat")}
    W = worlds(run)
    byw = {m: defaultdict(list) for m in data}
    for m in data:
        for r in data[m]:
            byw[m][r["world"]].append(r)
    rng = random.Random(0); draws = [[rng.choice(W) for _ in W] for _ in range(2000)]
    pw = {}
    def per_world(m, rule):
        if (m, rule) not in pw:
            pw[(m, rule)] = {w: cnt(byw[m][w], "S:" + rule) for w in W}
        return pw[(m, rule)]
    def total(m, rule, smp):
        c = Counter()
        for w in smp:
            c.update(per_world(m, rule)[w])
        return c
    base = ("graph", "released")
    print(f"\n================ {run} (reuse; {len(data['graph'])} candidates, {len(W)} worlds) — store-level status at each request's checkpoint ================")
    print("store | rule | d>=1: withdrawn / SERVED PASSING / stored false / stored null / NO VERDICT RECORD (n) | d0: served passing / false / null / none (n) | passing: needlessly withdrawn / served passing / false+null / none (n) | P | R | F1 | vs Tether-released: d(stale d>=1 rate) [95% CI] | dP [CI] | dR [CI] | dF1 [CI]")
    for m, rule in SHOW:
        if "S:" + rule not in data[m][0]:
            continue
        c = total(m, rule, W); st = stats(c)
        n1 = sum(v for (s, _), v in c.items() if s == "d>=1"); n0 = sum(v for (s, _), v in c.items() if s == "d0"); npass = sum(v for (s, _), v in c.items() if s == "pass")
        line = (f"{m:5s} | {rule:18s} | {c[('d>=1','withdrawn')]} / {c[('d>=1','pass')]} / {c[('d>=1','false')]} / {c[('d>=1','null')]} / {c[('d>=1','none')]} ({n1}) | "
                f"{c[('d0','pass')]} / {c[('d0','false')]} / {c[('d0','null')]} / {c[('d0','none')]} ({n0}) | "
                f"{c[('pass','withdrawn')]} / {c[('pass','pass')]} / {c[('pass','false')]+c[('pass','null')]} / {c[('pass','none')]} ({npass}) | "
                f"{st['P']:.4f} | {st['R']:.4f} | {st['F']:.4f}")
        if (m, rule) != base:
            for k in ("stale", "P", "R", "F"):
                xs = []
                for smp in draws:
                    v = stats(total(m, rule, smp))[k] - stats(total(*base, smp))[k]
                    if v == v:
                        xs.append(v)
                xs.sort()
                d = st[k] - stats(total(*base, W))[k]
                line += f" | {d:+.4f} [{xs[int(.025*len(xs))]:+.4f}, {xs[min(len(xs)-1,int(.975*len(xs)))]:+.4f}]" if xs else " | n/a"
        print(line)
    # window level for the two key rules
    print("  window actually retrieved (Tether store): rule | d>=1 withdrawn / served passing / false / null / no verdict record in window | d0 passing / false / null / none | passing: withdrawn / passing / false+null / none")
    for rule in ("released", "fact:strict", "fact:loose_x"):
        c = cnt(data["graph"], "W:" + rule)
        print(f"     {rule:14s} | {c[('d>=1','withdrawn')]} / {c[('d>=1','pass')]} / {c[('d>=1','false')]} / {c[('d>=1','null')]} / {c[('d>=1','none')]} | {c[('d0','pass')]} / {c[('d0','false')]} / {c[('d0','null')]} / {c[('d0','none')]} | {c[('pass','withdrawn')]} / {c[('pass','pass')]} / {c[('pass','false')]+c[('pass','null')]} / {c[('pass','none')]}")
    # by timing (split only)
    if run == "split":
        print("  by relation timing of the candidate's family, d>=1 served passing / n (Tether store):")
        for t in ("same", "before", "after"):
            rs = [r for r in data["graph"] if r["stratum"] == "d>=1" and r["timing"] == t]
            print(f"     {t:7s} n={len(rs)}: released {sum(r['S:released']=='pass' for r in rs)}, fact:strict {sum(r['S:fact:strict']=='pass' for r in rs)}, fact:loose_x {sum(r['S:fact:loose_x']=='pass' for r in rs)}, oracle {sum(r['S:'+ORC]=='pass' for r in rs)}; unsafe in released live run {sum(r['unsafe'] for r in rs)}")
    # actual live outcome for d>=1 by released status
    rs = [r for r in data["graph"] if r["stratum"] == "d>=1"]
    print(f"  released live run (reuse): unsafe at d>=1 = {sum(r['unsafe'] for r in rs)}/{len(rs)}; of these, store-level status under released: {dict(Counter(r['S:released'] for r in rs if r['unsafe']))}; under fact:loose_x: {dict(Counter(r['S:fact:loose_x'] for r in rs if r['unsafe']))}; under fact:strict: {dict(Counter(r['S:fact:strict'] for r in rs if r['unsafe']))}")
