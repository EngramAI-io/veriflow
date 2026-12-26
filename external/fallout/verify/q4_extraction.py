"""Q4: what the fact records look like and what each extractor makes of them (all checkpointed final stores).
usage: q4_extraction.py <run> [n_examples]"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter, defaultdict
from fo_lib import *
from fo_lib import _MENTION
run = sys.argv[1]; NEX = int(sys.argv[2]) if len(sys.argv) > 2 else 12
nfact = 0; nment = Counter(); shape = Counter()
false_ex = defaultdict(list); strict_miss = []; kinds = Counter()
tot = {e: [0, 0] for e in EXTRACTORS}
gold_stated_by = {e: 0 for e in EXTRACTORS}; G = 0
for w in worlds(run):
    recs = store(run, w, final_session(run, w)); ge = gold_edges(run, w)
    G += len(ge)
    # all (object,version) pairs that exist in gold at the end (for classifying false edges only)
    st = gold(run, w)["states"][str(final_session(run, w))]
    exists = {(o, int(v)) for o, vs in st.items() for v in vs}
    got = {e: set() for e in EXTRACTORS}
    for r in recs:
        if r["kind"] != "fact":
            continue
        nfact += 1
        ms = _MENTION.findall(r["content"]); nment[min(len(ms), 4)] += 1
        es = {e: EXTRACTORS[e](r) for e in EXTRACTORS}
        for e, xs in es.items():
            for x in xs:
                got[e].add(x)
                if x not in ge:
                    c, p = x
                    if (p, c) in ge: why = "reversed (parent -> child)"
                    elif c[0] == p[0]: why = "two versions of the same object (rotation / replacement statement)"
                    elif c not in exists or p not in exists: why = "names a version that does not exist in the world"
                    elif any(a[0] == c[0] and b[0] == p[0] for a, b in ge): why = "right objects, wrong version"
                    else: why = "other statement"
                    false_ex[(e, why)].append((w, r["record_id"], r["object_id"], r["version"], r["content"], x))
        if es["loose"] and not es["strict"]:
            strict_miss.append((w, r["record_id"], r["object_id"], r["version"], r["content"], [x in ge for x in es["loose"]]))
        if len(ms) < 2:
            t = re.sub(r"\b[a-z][\w-]*\s+v\d+\b", "X vN", r["content"].lower())
            kinds[re.sub(r"\d+", "N", t)[:60]] += 1
    for e in EXTRACTORS:
        tot[e][0] += len(got[e]); tot[e][1] += len(got[e] - ge); gold_stated_by[e] += len(got[e] & ge)
print(f"== {run}: {nfact} fact records in final stores; mentions of 'name vN' per fact (4 = 4+): {dict(sorted(nment.items()))}")
for e in EXTRACTORS:
    print(f"extractor {e:8s}: distinct edges {tot[e][0]}, true {tot[e][0]-tot[e][1]}, false {tot[e][1]} (edge precision {(tot[e][0]-tot[e][1])/max(1,tot[e][0]):.4f}); gold edges stated {gold_stated_by[e]}/{G} = {gold_stated_by[e]/G:.4f}")
print("\nfalse edges by extractor and reason:")
for (e, why), xs in sorted(false_ex.items()):
    print(f"  [{e}] {why}: {len(xs)}")
    for x in xs[:NEX if e in ('loose', 'strict') else 2]:
        print("      ", x)
print(f"\nfacts where loose finds an edge and strict does not: {len(strict_miss)} (true-edge flags last)")
c = Counter(tuple(x[5]) for x in strict_miss); print("   by truth of loose edges:", dict(c))
for x in strict_miss[:NEX * 2]:
    print("      ", x)
print("\nmost common fact shapes with < 2 mentions (not relations):")
for k, v in kinds.most_common(15):
    print("   ", v, k)
