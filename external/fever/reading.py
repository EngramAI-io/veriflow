"""Merges the two blind readings with the scored answers and applies the preset verdict.

python3 reading.py OUT.json PACKETS.key.json READER_A.json READER_B.json REPORT.json [the same four for the next model ...]
"""
import json
import sys
from math import sqrt
from pathlib import Path

import numpy as np

SEED, DRAWS = 20261226, 10_000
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
    return not x["declared"] or not enough[listed(x)]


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


def listed(x: dict) -> tuple:
    return x["model"], x["claim"], tuple(map(tuple, x["declared"]))


def population(answers: dict, enough: dict) -> dict:
    """Estimated share lacking evidence among all right labels, objections to complete annotated sets included.

    Lists without a complete annotated set were all read (weight 1), as were empty ones by rule. The others were drawn with equal chance
    from the model's distinct lists, so an objection counts distinct/drawn times (Horvitz-Thompson). Denominators are all right labels.
    Intervals resample claims within kind and label, each with all its answers from every model and arm."""
    rows = [(m, x) for m, xs in answers.items() for a in ARMS for x in counted(xs, a)]
    assert all(listed(x) in enough for _, x in rows if x["declared"] and not x["declared complete"]), "a list without an annotated set was not read"
    passing = {m: {listed(x) for of, x in rows if of == m and x["declared complete"]} for m in answers}
    drawn = {m: {k for k in ks if k in enough} for m, ks in passing.items()}
    weight = {m: len(ks) / len(drawn[m]) if drawn[m] else 0.0 for m, ks in passing.items()}

    def value(x):
        if x["declared complete"]:
            return weight[x["model"]] * (listed(x) in drawn[x["model"]] and not enough[listed(x)])
        return float(lacking(x, enough))
    stratum = {x["claim"]: (x["kind"], x["gold"]) for _, x in rows}
    ids = sorted(stratum)
    at = {c: i for i, c in enumerate(ids)}
    rng, times = np.random.default_rng(SEED), np.zeros((DRAWS, len(ids)))
    for s in sorted(set(stratum.values())):
        members = [at[c] for c in ids if stratum[c] == s]
        times[:, members] = rng.multinomial(len(members), [1 / len(members)] * len(members), size=DRAWS)

    def cell(models, arms, kinds):
        over, under = np.zeros(len(ids)), np.zeros(len(ids))
        for m, x in rows:
            if m in models and x["arm"] in arms and x["kind"] in kinds:
                over[at[x["claim"]]] += value(x)
                under[at[x["claim"]]] += 1
        if not under.sum():
            return {"n": 0}
        low, high = np.nanpercentile((times @ over) / np.where(times @ under > 0, times @ under, np.nan), [2.5, 97.5])
        return {"lacking, weighted": round(float(over.sum()), 2), "n": int(under.sum()), "claims": int((under > 0).sum()),
                "share": round(float(over.sum() / under.sum()), 4), "low": round(float(low), 4), "high": round(float(high), 4)}
    groups = {**{m: (m,) for m in answers}, "all models": tuple(answers)}
    return {"distinct lists with a complete annotated set": {m: len(k) for m, k in passing.items()}, "of these read": {m: len(k) for m, k in drawn.items()},
            "weight": {m: round(w, 4) for m, w in weight.items()},
            "cells": {g: {a: {k: cell(ms, arms, ks) for k, ks in (("all", KINDS), *((k, (k,)) for k in KINDS))}
                          for a, arms in (("all arms", ARMS), *((a, (a,)) for a in ARMS))} for g, ms in groups.items()}}


def rates(answers: dict, enough: dict) -> dict:
    def cell(xs, arm, kind=None):
        c = counted(xs, arm, kind)
        return wilson(sum(lacking(x, enough) for x in c), len(c))
    cells = {m: {a: cell(xs, a) for a in ARMS} for m, xs in answers.items()}
    return {"verdict": verdict(cells), "verdict, inline alone": verdict({m: {"direct": c["inline"], "structured": c["inline"]} for m, c in cells.items()}),
            "lacking": cells, "by kind": {m: {a: {k: cell(xs, a, k) for k in KINDS} for a in ARMS} for m, xs in answers.items()}}


def load_reader(path: str, keys: dict) -> dict:
    rows = json.loads(Path(path).read_text())
    assert sorted(r["n"] for r in rows) == sorted(keys), f"{path}: packets missing or repeated"
    for r in rows:
        size = len(keys[r["n"]][2])
        assert r["answer"] in ANSWERS and all(isinstance(i, int) and 1 <= i <= size for i in r["needed"]) and bool(r["needed"]) == (r["answer"] == "sufficient"), r
    return {keys[r["n"]]: r for r in rows}


def main(out: str, *files: str) -> None:
    A, B, answers, keys = {}, {}, {}, {}
    for key, a, b, report in zip(*[iter(files)] * 4, strict=True):
        (model, d), = json.loads(Path(report).read_text()).items()
        mine = {int(n): (model, c, tuple(map(tuple, cited))) for n, (c, cited) in json.loads(Path(key).read_text()).items()}
        A |= load_reader(a, mine)
        B |= load_reader(b, mine)
        keys |= {(model, n): k for n, k in mine.items()}
        answers[model] = [{**x, "model": model} for x in d["answers"]]
    full = {listed(x) for xs in answers.values() for x in xs if x["declared complete"]}
    twice = [k for k in A if any(m != k[0] and (m, *k[1:]) in A for m in answers)]
    said = lambda R, k: R[k]["answer"]
    fine = lambda v: v in ("sufficient", "ambiguous")
    result = {"readers": "two language models, no people", "packets": len(keys),
              "agreement": {name: {"n": len(ks), "same of four": sum(said(A, k) == said(B, k) for k in ks), "kappa of four": kappa([(said(A, k), said(B, k)) for k in ks]),
                                   "same on lacking or not": sum(fine(said(A, k)) == fine(said(B, k)) for k in ks), "kappa on lacking or not": kappa([(fine(said(A, k)), fine(said(B, k))) for k in ks])}
                            for name, ks in (("all", list(A)), ("complete annotated set", [k for k in A if k in full]), ("no complete annotated set", [k for k in A if k not in full])) if ks},
              "sample of read lists, unweighted": {name: {g: {v: sum(said(R, k) == v for k in R if (k in full) == f) for v in ANSWERS} for g, f in (("complete annotated set", True), ("no complete annotated set", False))} for name, R in (("A", A), ("B", B))},
              "lists read for two models": {name: {"n": len(twice) // 2, "answered differently": sum(said(R, k) != said(R, (m, *k[1:])) for k in twice for m in answers if m > k[0] and (m, *k[1:]) in R)}
                                            for name, R in (("A", A), ("B", B))},
              "disagreements": [{"model": n[0], "n": n[1], "claim": k[1], "complete annotated set": k in full, "A": A[k], "B": B[k]} for n, k in keys.items() if said(A, k) != said(B, k)],
              "alternative sets, both readers": [{"model": k[0], "claim": k[1], "declared": k[2], "needed A": [k[2][i - 1] for i in A[k]["needed"]], "needed B": [k[2][i - 1] for i in B[k]["needed"]]}
                                                 for k in A if k not in full and said(A, k) == said(B, k) == "sufficient"]}
    a1, b1 = ({k: fine(said(R, k)) for k in R} for R in (A, B))
    a2, b2 = ({k: said(R, k) == "sufficient" for k in R} for R in (A, B))
    result["rates"] = {"reader A": rates(answers, a1), "reader B": rates(answers, b1), "both say lacking": rates(answers, {k: a1[k] or b1[k] for k in A}),
                       "either says lacking": rates(answers, {k: a1[k] and b1[k] for k in A}),
                       "both, ambiguous counted as lacking": rates(answers, {k: a2[k] or b2[k] for k in A})}
    result["population estimates, weighted"] = {"reader A": population(answers, a1), "reader B": population(answers, b1),
                                                "both say lacking": population(answers, {k: a1[k] or b1[k] for k in A}),
                                                "either says lacking": population(answers, {k: a1[k] and b1[k] for k in A})}
    Path(out).write_text(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
