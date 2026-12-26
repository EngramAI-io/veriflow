"""Reads FEVER's own Wikipedia snapshot: ranks its pages for a list of claims and copies out the pages needed. CPU only.

    python wiki.py --data FOLDER --out FOLDER [--workers 8]

The ranking is plain BM25 (k1 1.2, b 0.75) over title and text, with the title counted three times. It sees the claim and
nothing else. No annotation reaches it.
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import random
import re
import unicodedata
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SEED, POOL, KEEP = 20261226, 40, 30
KINDS = ("one sentence", "one page", "several pages")
LABELS = ("SUPPORTS", "REFUTES")
K1, B, TITLE = 1.2, 0.75, 3
STOP = frozenset("a an and are as at be been being by did do does for from had has have he her his in into is it its not of on only or "
                 "she that the their them there they this to was were which who whose will with".split())
nfc = lambda s: unicodedata.normalize("NFC", s)


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower().replace("-lrb-", " ").replace("-rrb-", " ").replace("_", " "))


def minimal_sets(row: dict) -> list[frozenset]:
    """The annotated evidence sets as (page, line), without repeats and without sets that contain another."""
    sets = {frozenset((nfc(e[2]), e[3]) for e in group) for group in row["evidence"]}
    return sorted((s for s in sets if not any(o < s for o in sets)), key=sorted)


def kind(sets: list[frozenset]) -> str | None:
    """None if the annotated sets of a claim are of different kinds."""
    pages = [len({p for p, _ in s}) for s in sets]
    if all(len(s) == 1 for s in sets):
        return KINDS[0]
    if all(len(s) > 1 for s in sets):
        return KINDS[1] if set(pages) == {1} else KINDS[2] if min(pages) > 1 else None
    return None


def pool(path: Path) -> list[dict]:
    """The same number of claims per kind and label, in a seeded order. Later steps take the first that fit."""
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    rows = [r for r in rows if r["label"] in LABELS]
    out = []
    for k in KINDS:
        for label in LABELS:
            mine = sorted((r for r in rows if r["label"] == label and kind(minimal_sets(r)) == k), key=lambda r: r["id"])
            random.Random(f"{SEED}|{k}|{label}").shuffle(mine)
            out += [{**r, "kind": k, "order": i} for i, r in enumerate(mine[:POOL])]
    return out


def _pages(archive: str, member: str):
    with zipfile.ZipFile(archive) as z, z.open(member) as f:
        for line in f:
            page = json.loads(line)
            if page["id"]:
                yield page


def _count(archive: str, member: str, terms: frozenset) -> tuple[int, int, Counter]:
    n = total = 0
    df: Counter = Counter()
    for page in _pages(archive, member):
        w = words(page["text"])
        title = words(page["id"])
        n, total = n + 1, total + len(w) + TITLE * len(title)
        df.update(terms.intersection(w).union(terms.intersection(title)))
    return n, total, df


def _rank(archive: str, member: str, queries: dict, idf: dict, mean: float, wanted: frozenset) -> tuple[dict, dict]:
    """The best pages of one file for every claim, and every page that is wanted by name."""
    terms, best, kept = frozenset(idf), {q: [] for q in queries}, {}
    by_term: dict[str, list] = {}
    for q, ts in queries.items():
        for t in ts:
            by_term.setdefault(t, []).append(q)
    for page in _pages(archive, member):
        name, w, title = nfc(page["id"]), words(page["text"]), words(page["id"])
        here = terms.intersection(w).union(terms.intersection(title))
        if here:
            length, tf, scores = len(w) + TITLE * len(title), Counter(x for x in w if x in here), Counter()
            for x in title:
                if x in here:
                    tf[x] += TITLE
            for t in here:
                s = idf[t] * tf[t] * (K1 + 1) / (tf[t] + K1 * (1 - B + B * length / mean))
                for q in by_term[t]:
                    scores[q] += s
            for q, s in scores.items():
                item = (s, name)
                if len(best[q]) < KEEP:
                    heapq.heappush(best[q], item)
                    kept[name] = page["lines"]
                elif item > best[q][0]:
                    heapq.heapreplace(best[q], item)
                    kept[name] = page["lines"]
        if name in wanted:
            kept[name] = page["lines"]
    still = wanted.union(n for h in best.values() for _, n in h)
    return best, {n: x for n, x in kept.items() if n in still}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=8)
    a = p.parse_args()
    claims = pool(a.data / "paper_dev.jsonl")
    archive = str(a.data / "wiki-pages.zip")
    members = sorted(m for m in zipfile.ZipFile(archive).namelist() if re.fullmatch(r"wiki-pages/wiki-\d+\.jsonl", m))
    queries = {c["id"]: sorted(set(words(c["claim"])) - STOP) for c in claims}
    terms = frozenset(t for q in queries.values() for t in q)
    gold = frozenset(p for c in claims for s in minimal_sets(c) for p, _ in s)
    with ProcessPoolExecutor(a.workers) as run:
        parts = list(run.map(_count, [archive] * len(members), members, [terms] * len(members)))
        n, total, df = sum(x[0] for x in parts), sum(x[1] for x in parts), sum((x[2] for x in parts), Counter())
        idf = {t: math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in terms}
        found = list(run.map(_rank, *zip(*[(archive, m, queries, idf, total / n, gold) for m in members])))
    ranked = {q: [name for _, name in heapq.nlargest(KEEP, (x for best, _ in found for x in best[q]))] for q in queries}
    lines = {name: x for _, kept in found for name, x in kept.items()}
    need = gold.union(*ranked.values())
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "pool.json").write_text(json.dumps([{**c, "ranked": ranked[c["id"]]} for c in claims], ensure_ascii=False, indent=1))
    (a.out / "pages.json").write_text(json.dumps({k: lines[k] for k in sorted(need) if k in lines}, ensure_ascii=False, indent=0))
    print(json.dumps({"files": len(members), "pages": n, "claims": len(claims), "pages kept": len(need & set(lines)), "gold pages not found": sorted(gold - set(lines))}))


if __name__ == "__main__":
    main()
