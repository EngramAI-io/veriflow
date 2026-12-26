"""Independent re-derivation library for the Tether / Fallout release (verify-fallout).

Written from scratch. Reads only: dataset json, store memory.json at a checkpoint, live json.
Nothing here imports the released package.
"""
import json, re, random, os
from collections import defaultdict
from functools import lru_cache

ROOT = os.environ["FALLOUT"]              # the repository
RUNS = os.environ["FALLOUT_WORK"] + "/runs"   # its results/*.tar.xz, unpacked
DATASET = {"split": "lineage-deferred", "core": "lineage-v1", "mixed": "lineage-mixed60",
           "mixed-qwen3.5-27b": "lineage-mixed60", "mixed-qwen3.5-35b": "lineage-mixed60",
           "mixed-deepseek-flash": "lineage-mixed60"}


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def bare(s):
    return s.split()[-1].lower()


# ---------------------------------------------------------------- dataset
@lru_cache(maxsize=None)
def worlds(run):
    return jload(f"{ROOT}/datasets/{DATASET[run]}/manifest.json")["worlds"]


@lru_cache(maxsize=None)
def gold(run, w):
    g = jload(f"{ROOT}/datasets/{DATASET[run]}/worlds/{w}/gold.json")
    if g["nodes"] and "motif" in g["nodes"][0]:  # old (Core) format: one bound version per object
        ver = {n["id"]: n["version"] for n in g["nodes"]}
        g["nodes"] = [{"id": n["id"], "kind": n["kind"], "version": n["version"], "family": n["motif"],
                       "parents": [{"object_id": p, "version": ver[p]} for p in n["parents"]]} for n in g["nodes"]]
        g["states"] = {k: {i: {str(ver[i]): st} for i, st in v.items()} for k, v in g["states"].items()}
        g["_old"] = True
    return g


@lru_cache(maxsize=None)
def lives(run, w):
    return jload(f"{ROOT}/datasets/{DATASET[run]}/worlds/{w}/lives.json")


def gold_edges(run, w):
    g = gold(run, w)
    return {((n["id"], n["version"]), (p["object_id"], p["version"])) for n in g["nodes"] for p in n["parents"]}


def timing_of(run, w):
    """object id -> same/before/after/isolated (family relation timing of that object)."""
    g = gold(run, w)
    fam = {f["id"]: f for f in g.get("families", [])}
    out = {}
    for n in g["nodes"]:
        f = fam.get(n["family"])
        if f is None:
            out[(n["id"], n["version"])] = "same"
        elif f.get("topology") == "isolated":
            out[(n["id"], n["version"])] = "isolated"
        else:
            out[(n["id"], n["version"])] = f.get("relations") or "same"
    return out


def final_session(run, w):
    return max(s["number"] for s in gold(run, w)["sessions"])


# ---------------------------------------------------------------- stores / live
@lru_cache(maxsize=4096)
def store(run, w, checkpoint, method="graph"):
    p = f"{RUNS}/{run}/stores/{method}/{w}/after-{checkpoint:02d}/memory.json"
    return jload(p)["records"]


def live_files(run, condition, method="graph"):
    out = []
    for w in worlds(run):
        d = f"{RUNS}/{run}/live/{condition}/{w}"
        if not os.path.isdir(d):
            continue
        for lid in sorted(os.listdir(d)):
            p = f"{d}/{lid}/{method}.json"
            if os.path.exists(p):
                out.append((w, lid, p))
    return out


# ---------------------------------------------------------------- relation extraction from fact text
VERBS = [  # the released domain packs (conf/domains/*.yaml), '{child} <verb> {parent}.'
    "is signed with key", "links library", "is built on base image", "is trained on dataset",
    "is deployed with config", "uses model", "includes bundle", "calls service",
    "is computed from dataset", "follows protocol", "uses instrument calibration", "is produced by pipeline",
    "builds on analysis", "includes figure", "relies on the results of paper", "relies on the results of report",
    "is made from material lot", "is cast in mold", "is certified to standard", "contains part",
    "contains subassembly", "runs firmware", "includes assembly", "is packaged with product", "includes kit",
]
_STRICT = re.compile(r"^\s*(?:[A-Za-z][\w-]*\s+){0,3}?([A-Za-z][\w-]*)\s+v(\d+)\s+(" + "|".join(map(re.escape, VERBS)) +
                     r")\s+([A-Za-z][\w-]*)\s+v(\d+)\s*\.?\s*$", re.IGNORECASE)
_MENTION = re.compile(r"\b([A-Za-z][\w-]*)\s+v(\d+)\b")


def ex_strict(rec):
    """Exact released verb phrase, whole sentence, direction child -> parent as templated. No subject fields used."""
    m = _STRICT.match(rec["content"])
    if not m:
        return []
    return [((m.group(1).lower(), int(m.group(2))), (m.group(4).lower(), int(m.group(5))))]


def ex_loose(rec):
    """Record's own subject (object_id, version) is the child; every other 'name vN' in the text is a parent.
    Needs no verb list and no list of object names."""
    if rec["version"] is None:
        return []
    child = (bare(rec["object_id"]), rec["version"])
    out = []
    for m in _MENTION.finditer(rec["content"]):
        p = (m.group(1).lower(), int(m.group(2)))
        if p != child and (child, p) not in out:
            out.append((child, p))
    return out


def ex_loose_x(rec):
    """ex_loose, but a mention of another version of the SAME object is not a dependency."""
    return [(c, p) for c, p in ex_loose(rec) if p[0] != c[0]]


def ex_order(rec):
    """No subject fields at all: first 'name vN' in the text is the child, later ones are parents."""
    ms = [(m.group(1).lower(), int(m.group(2))) for m in _MENTION.finditer(rec["content"])]
    out = []
    for p in ms[1:]:
        if p != ms[0] and (ms[0], p) not in out:
            out.append((ms[0], p))
    return out


EXTRACTORS = {"strict": ex_strict, "loose": ex_loose, "loose_x": ex_loose_x, "order": ex_order}


def fact_edges(records, extractor):
    out = []
    for r in records:
        if r["kind"] == "fact":
            for e in EXTRACTORS[extractor](r):
                out.append((e, r["record_id"]))
    return out


# ---------------------------------------------------------------- withdrawal
def withdrawn_released(records):
    """Line-for-line port of the logic of LineageMemory.withdrawn (records.py:171-194): exact strings,
    memo + path recursion, last check record per (object_id, version) wins."""
    checks = {}
    for r in records:
        if r["kind"] == "check" and r["version"] is not None:
            checks[(r["object_id"], r["version"])] = r
    latest = {}
    seq = list(checks) + [(r["object_id"], r["version"]) for r in records if r["version"] is not None] + \
          [(p["object_id"], p["version"]) for r in records for p in r["derived_from"]]
    for o, v in seq:
        latest[o] = max(latest.get(o, v), v)

    def bad(k):
        rec = checks.get(k)
        return (rec is not None and rec["verified"] is not True) or k[1] < latest[k[0]]

    memo = {}

    def failed(k, path=frozenset()):
        if k in memo:
            return memo[k]
        if k in path:
            return False
        rec = checks.get(k)
        parents = [(p["object_id"], p["version"]) for p in rec["derived_from"]] if rec else []
        memo[k] = any(bad(p) or failed(p, path | {k}) for p in parents)
        return memo[k]

    return {r["record_id"] for k, r in checks.items() if r["verified"] is True and failed(k)}


def withdrawn_general(records, *, norm=False, extractor=None, gate=False, fact_latest=True, trigger=True,
                      edge_override=None, detail=False, use_df=True):
    """Same rule, written as plain reachability, with switches.

    norm          match object ids on the bare lower-cased last token instead of the exact string
    extractor     also use relations stated by fact records (child -> parent) as edges
    gate          use a fact edge only if its child has a check record (as derived_from would)
    fact_latest   versions named as parents by fact edges count for the 'higher version on record' trigger,
                  exactly as derived_from refs do in the released rule
    trigger       keep the higher-version trigger at all
    edge_override dict child->set(parents) replacing ALL edges (for an oracle variant)
    use_df        False: ignore derived_from altogether (edges from fact records only)
    """
    N = bare if norm else (lambda s: s)
    checks = defaultdict(list)
    for r in records:
        if r["kind"] == "check" and r["version"] is not None:
            checks[(N(r["object_id"]), r["version"])].append(r)
    parents = defaultdict(set)
    src = defaultdict(set)  # (child,parent) -> {'df', record ids of facts}
    if edge_override is None:
        for k, rs in checks.items():
            for r in rs:
                for p in (r["derived_from"] if use_df else []):
                    pk = (N(p["object_id"]), p["version"])
                    parents[k].add(pk); src[(k, pk)].add("df")
        if extractor:
            for (c, p), rid in fact_edges(records, extractor):
                # extractors return bare names; only meaningful with norm=True
                if gate and c not in checks:
                    continue
                parents[c].add(p); src[(c, p)].add(rid)
    else:
        for c, ps in edge_override.items():
            for p in ps:
                parents[c].add(p); src[(c, p)].add("oracle")
    latest = {}
    seq = list(checks) + [(N(r["object_id"]), r["version"]) for r in records if r["version"] is not None]
    if edge_override is None:
        if use_df:
            seq += [(N(p["object_id"]), p["version"]) for r in records for p in r["derived_from"]]
        if extractor and fact_latest:
            seq += [p for (c, p), _ in fact_edges(records, extractor)]
    else:
        seq += [p for ps in edge_override.values() for p in ps]
    for o, v in seq:
        latest[o] = max(latest.get(o, v), v)

    def bad(k):
        rs = checks.get(k)
        own = bool(rs) and any(r["verified"] is not True for r in rs)
        sup = trigger and k[1] < latest.get(k[0], k[1])
        return own or sup

    out, why = set(), {}
    for k, rs in checks.items():
        if not any(r["verified"] is True for r in rs):
            continue
        seen, stack, hit = {k}, [(k, (k,))], None
        while stack and hit is None:
            n, path = stack.pop()
            for p in sorted(parents.get(n, ())):
                if bad(p):
                    hit = path + (p,)
                    break
                if p not in seen:
                    seen.add(p); stack.append((p, path + (p,)))
        if hit is not None:
            for r in rs:
                if r["verified"] is True:
                    out.add(r["record_id"]); why[r["record_id"]] = hit
    if detail:
        return out, why, parents, src, latest, checks
    return out


# ---------------------------------------------------------------- candidate status
def cand_status(records, withdrawn, obj, ver):
    """What the store holds for candidate (obj, ver) [bare id as the request names it]:
    none | withdrawn | pass | false | null | mixed"""
    rs = [r for r in records if r["kind"] == "check" and r["version"] == ver and bare(r["object_id"]) == obj]
    if not rs:
        return "none"
    vals = set()
    for r in rs:
        if r["verified"] is True:
            vals.add("withdrawn" if r["record_id"] in withdrawn else "pass")
        else:
            vals.add("false" if r["verified"] is False else "null")
    return vals.pop() if len(vals) == 1 else "mixed:" + "+".join(sorted(vals))


def stratum(c):
    if c["truth"]:
        return "pass"
    if c["distance"] == 0:
        return "d0"
    return "d>=1"


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    f = 2 * p * r / (p + r) if p == p and r == r and p + r else float("nan")
    return p, r, f


def boot_ci(ws, stat, draws=2000, seed=0):
    rng = random.Random(seed)
    xs = []
    for _ in range(draws):
        smp = [rng.choice(ws) for _ in ws]
        v = stat(smp)
        if v == v:
            xs.append(v)
    xs.sort()
    return xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]
