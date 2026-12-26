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


def main(key: str, a: str, b: str, out: str, *reports: str) -> None:
    keys = {int(n): (c, tuple(map(tuple, cited))) for n, (c, cited) in json.loads(Path(key).read_text()).items()}
    readers = {}
    for name, f in (("A", a), ("B", b)):
        rows = json.loads(Path(f).read_text())
        assert sorted(r["n"] for r in rows) == sorted(keys) and all(isinstance(r["enough"], bool) for r in rows), f
        readers[name] = {keys[r["n"]]: r["enough"] for r in rows}
    A, B = readers["A"], readers["B"]
    readers["either says enough"] = {k: A[k] or B[k] for k in A}
    readers["both say enough"] = {k: A[k] and B[k] for k in A}
    answers = {m: d["answers"] for r in reports for m, d in json.loads(Path(r).read_text()).items()}
    full = {(x["claim"], tuple(map(tuple, x["declared"]))) for xs in answers.values() for x in xs if x["declared complete"]}
    result = {"packets": len(A), "readers agree": sum(A[k] == B[k] for k in A),
              "lists with a complete annotated set, read as enough": {n: wilson(sum(readers[n][k] for k in A if k in full), sum(k in full for k in A)) for n in ("A", "B")},
              "other lists, read as enough": {n: wilson(sum(readers[n][k] for k in A if k not in full), sum(k not in full for k in A)) for n in ("A", "B")}}
    for n, enough in readers.items():
        cells = {m: {arm: wilson(sum(lacking(x, enough) for x in counted(xs, arm)), len(counted(xs, arm))) for arm in ARMS} for m, xs in answers.items()}
        kinds = {m: {arm: {k: wilson(sum(lacking(x, enough) for x in counted(xs, arm, k)), len(counted(xs, arm, k))) for k in KINDS} for arm in ARMS} for m, xs in answers.items()}
        inline = {m: {"direct": c["inline"], "structured": c["inline"]} for m, c in cells.items()}
        result[n] = {"verdict": verdict(cells), "verdict, inline alone": verdict(inline), "lacking evidence among right labels": cells, "by kind": kinds}
    Path(out).write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
