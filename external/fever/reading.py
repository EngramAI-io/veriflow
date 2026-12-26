"""Merges the two blind readings with the scored answers and applies the preset verdict.

python3 reading.py PACKETS.key.json READER_A.json READER_B.json OUT.json REPORT.json...
"""
import json
import sys
from math import sqrt
from pathlib import Path

ARMS = ("direct", "direct, retrieved", "structured", "inline")
KINDS = ("one sentence", "one page", "several pages")


def wilson(k: int, n: int, z: float = 1.959964) -> dict:
    if not n:
        return {"k": 0, "n": 0}
    p, d = k / n, 1 + z * z / n
    m, h = (p + z * z / (2 * n)) / d, z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"k": k, "n": n, "share": round(p, 4), "low": round(max(0.0, m - h), 4), "high": round(min(1.0, m + h), 4)}


def lacking(x: dict, enough: dict) -> bool:
    """Empty lists lack evidence; a complete annotated set suffices; the rest is what the reader said."""
    if x["declared complete"]:
        return False
    return not x["declared"] or not enough[x["claim"], tuple(map(tuple, x["declared"]))]


def counted(answers: list, arm: str, kind: str | None = None) -> list:
    return [x for x in answers if x["arm"] == arm and x["usable"] and x["right"] and x["shown complete"] and kind in (None, x["kind"])]


def verdict(cells: dict) -> str:
    main = [c[a] for c in cells.values() for a in ("direct", "structured")]
    if any(c["n"] >= 30 and c["share"] >= 0.10 and c["low"] >= 0.05 for c in main):
        return "incompleteness persists"
    if len(cells) == 2 and all(c["n"] >= 30 and c["share"] <= 0.05 for c in main):
        return "motivation stays weak"
    return "inconclusive"


ANSWERS = ("sufficient", "incomplete", "irrelevant", "ambiguous")


def kappa(pairs: list) -> float | None:
    """Cohen's kappa."""
    n = len(pairs)
    seen = sum(a == b for a, b in pairs) / n
    chance = sum(sum(a == v for a, _ in pairs) * sum(b == v for _, b in pairs) for v in {x for p in pairs for x in p}) / n**2
    return None if chance == 1 else round((seen - chance) / (1 - chance), 3)


def rates(answers: dict, enough: dict, strict: bool = False) -> dict:
    """``strict``: a list with a complete annotated set lacks evidence too if it was read and found lacking."""
    def lacks(x):
        k = x["claim"], tuple(map(tuple, x["declared"]))
        return not enough[k] if strict and k in enough else lacking(x, enough)

    def cell(xs, arm, kind=None):
        c = counted(xs, arm, kind)
        return wilson(sum(map(lacks, c)), len(c))
    cells = {m: {a: cell(xs, a) for a in ARMS} for m, xs in answers.items()}
    return {"verdict": verdict(cells), "verdict, inline alone": verdict({m: {"direct": c["inline"], "structured": c["inline"]} for m, c in cells.items()}),
            "lacking": cells, "by kind": {m: {a: {k: cell(xs, a, k) for k in KINDS} for a in ARMS} for m, xs in answers.items()}}


def load_reader(path: str, keys: dict) -> dict:
    rows = json.loads(Path(path).read_text())
    assert sorted(r["n"] for r in rows) == sorted(keys), f"{path}: packets missing or repeated"
    for r in rows:
        size = len(keys[r["n"]][1])
        assert r["answer"] in ANSWERS and all(isinstance(i, int) and 1 <= i <= size for i in r["needed"]) and bool(r["needed"]) == (r["answer"] == "sufficient"), r
    return {keys[r["n"]]: r for r in rows}


def main(key: str, a: str, b: str, out: str, *reports: str) -> None:
    keys = {int(n): (c, tuple(map(tuple, cited))) for n, (c, cited) in json.loads(Path(key).read_text()).items()}
    A, B = load_reader(a, keys), load_reader(b, keys)
    answers = {m: d["answers"] for r in reports for m, d in json.loads(Path(r).read_text()).items()}
    full = {(x["claim"], tuple(map(tuple, x["declared"]))) for xs in answers.values() for x in xs if x["declared complete"]}
    said = lambda R, k: R[k]["answer"]
    fine = lambda v: v in ("sufficient", "ambiguous")
    result = {"readers": "two language models, no people", "packets": len(keys),
              "agreement": {name: {"n": len(ks), "same of four": sum(said(A, k) == said(B, k) for k in ks), "kappa of four": kappa([(said(A, k), said(B, k)) for k in ks]),
                                   "same on lacking or not": sum(fine(said(A, k)) == fine(said(B, k)) for k in ks), "kappa on lacking or not": kappa([(fine(said(A, k)), fine(said(B, k))) for k in ks])}
                            for name, ks in (("all", list(A)), ("complete annotated set", [k for k in A if k in full]), ("no complete annotated set", [k for k in A if k not in full])) if ks},
              "answers": {name: {g: {v: sum(said(R, k) == v for k in R if (k in full) == f) for v in ANSWERS} for g, f in (("complete annotated set", True), ("no complete annotated set", False))} for name, R in (("A", A), ("B", B))},
              "disagreements": [{"n": n, "claim": k[0], "complete annotated set": k in full, "A": A[k], "B": B[k]} for n, k in keys.items() if said(A, k) != said(B, k)],
              "alternative sets, both readers": [{"claim": k[0], "declared": k[1], "needed A": [k[1][i - 1] for i in A[k]["needed"]], "needed B": [k[1][i - 1] for i in B[k]["needed"]]}
                                                 for k in A if k not in full and said(A, k) == said(B, k) == "sufficient"]}
    a1, b1 = ({k: fine(said(R, k)) for k in R} for R in (A, B))
    a2, b2 = ({k: said(R, k) == "sufficient" for k in R} for R in (A, B))
    result["rates"] = {"reader A": rates(answers, a1), "reader B": rates(answers, b1), "both say lacking": rates(answers, {k: a1[k] or b1[k] for k in A}),
                       "either says lacking": rates(answers, {k: a1[k] and b1[k] for k in A}),
                       "both, ambiguous counted as lacking": rates(answers, {k: a2[k] or b2[k] for k in A}),
                       "both, objections to annotated sets included": rates(answers, {k: a1[k] or b1[k] for k in A}, strict=True)}
    Path(out).write_text(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
