"""FEVER, adapted: does the evidence a model declares contain a complete annotated evidence set? Section 13.10 of research/13.

    fever.py freeze --derived FOLDER                                   writes manifest.json (no sentence of Wikipedia in it)
    fever.py check  --derived FOLDER --weights FOLDER                  every prompt that can be known beforehand, without a GPU
    fever.py run    --derived FOLDER --weights FOLDER --model M --out FOLDER [--smoke]
    fever.py report --derived FOLDER --scorer FILE --out FILE RUN [RUN ...]
    fever.py packets --derived FOLDER --out FILE RUN [RUN ...]         lists for blind reading. The keys go to a file beside it

The models, their settings and the reading of evidence lists are those of the custom benchmark (`vfstudy`).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import random
import sys
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent), str(HERE)]
from vfstudy.backend import CachedBackend, Request, ResponseStore, Usage          # noqa: E402
from vfstudy.pipeline import run_units                                            # noqa: E402
from vfstudy.run import code_digest, load_config                                  # noqa: E402
from vfstudy.schema import _inline, _listed                                       # noqa: E402
from wiki import KINDS, LABELS, SEED, minimal_sets, nfc                           # noqa: E402

CONFIG, MANIFEST = HERE.parent.parent / "configs" / "qualification.toml", HERE / "manifest.json"
EACH, SMOKE = 10, 2                      # claims per kind and label
PAGES, TOP, CHARS = 6, 5, 11_000         # pages in the controlled context, pages retrieved, and room for either
WORDS, FINDINGS = 40, 6
ARMS = ("claim only", "direct", "direct, retrieved", "structured", "inline")
NEI = "NOT ENOUGH INFO"
CONSONANTS = "bcdfghjklmnpqrstvwxz"


# --- pages and sample ---------------------------------------------------------------------------

def plain(text: str) -> str:
    for a, b in (("-LRB-", "("), ("-RRB-", ")"), ("-LSB-", "["), ("-RSB-", "]"), ("-LCB-", "{"), ("-RCB-", "}"), ("-COLON-", ":")):
        text = text.replace(a, b)
    return text


def sentences(raw: str) -> dict[int, str]:
    """Line number -> sentence, as the annotators saw them. Empty lines are not shown."""
    out = {}
    for line in raw.split("\n"):
        n, _, rest = line.partition("\t")
        text = rest.split("\t")[0].strip()
        if n.isdigit() and text:
            out[int(n)] = plain(text)
    return out


def _size(page: dict[int, str]) -> int:
    return sum(len(s) + 8 for s in page.values())


def _fill(start: list[str], ranked: Sequence[str], pages: dict, most: int) -> list[str]:
    """Add the best ranked pages that still fit."""
    chosen, room = list(start), CHARS - sum(_size(pages[p]) for p in start)
    for p in ranked:
        if len(chosen) < most and p not in chosen and pages.get(p) and _size(pages[p]) <= room:
            chosen.append(p)
            room -= _size(pages[p])
    return chosen


def item(row: dict, pages: dict) -> dict | None:
    """Everything fixed about one claim, or None if its annotated pages alone do not fit."""
    sets, rng = minimal_sets(row), random.Random(f"{SEED}|{row['id']}")
    gold = sorted({p for s in sets for p, _ in s})
    if any(n not in pages.get(p, {}) for s in sets for p, n in s) or sum(_size(pages[p]) for p in gold) > CHARS:
        return None
    controlled = _fill(gold, row["ranked"], pages, max(PAGES, len(gold)))
    retrieved = _fill([], row["ranked"], pages, TOP)
    rng.shuffle(controlled)
    rng.shuffle(retrieved)
    text, ids, used = " ".join(s for p in {*controlled, *retrieved} for s in pages[p].values()).lower(), {}, set()
    for p in sorted({*controlled, *retrieved}):
        ids[p] = {}
        for n in pages[p]:
            while (name := "".join(rng.choices(CONSONANTS, k=4))) in used or name in text:
                pass
            used.add(name)
            ids[p][n] = name
    return {"id": row["id"], "kind": row["kind"], "label": row["label"], "sets": [sorted(map(list, s)) for s in sets],
            "controlled": controlled, "retrieved": retrieved, "ids": ids}


def freeze(derived: Path) -> dict:
    pages = {p: sentences(x) for p, x in json.loads((derived / "pages.json").read_text()).items()}
    chosen = {"pilot": [], "smoke": []}
    passed_over = []
    for k in KINDS:
        for label in LABELS:
            fit = []
            for row in sorted((r for r in json.loads((derived / "pool.json").read_text()) if (r["kind"], r["label"]) == (k, label)),
                              key=lambda r: r["order"]):
                if len(fit) < EACH + SMOKE:
                    x = item(row, pages)
                    fit += [x] if x else []
                    passed_over += [] if x else [row["id"]]
            if len(fit) < EACH + SMOKE:
                raise SystemExit(f"too few claims: {k}, {label}")
            chosen["pilot"] += fit[:EACH]
            chosen["smoke"] += fit[EACH:]
    return {"seed": SEED, "rules": {"claims per kind and label": EACH, "pages": PAGES, "retrieved": TOP, "characters": CHARS, "words": WORDS,
                                    "findings": FINDINGS}, "passed over, pages too long": passed_over, **chosen}


@dataclass(frozen=True)
class Claim:
    """One claim of the manifest with its text and pages."""
    fixed: dict
    text: str
    pages: dict
    annotated: tuple = ()                    # every annotated group as released, for the official scorer

    def known(self) -> dict[str, tuple[str, int]]:
        return {name: (p, int(n)) for p, x in self.fixed["ids"].items() for n, name in x.items()}

    def show(self, names: Sequence[str]) -> str:
        return "\n\n".join("\n".join([f"Page: {plain(p).replace('_', ' ')}",
                                      *(f"{self.fixed['ids'][p][str(n)]}: {s}" for n, s in self.pages[p].items())]) for p in names)

    def readers(self) -> tuple[list[str], list[str]]:
        half = (len(self.fixed["controlled"]) + 1) // 2
        return self.fixed["controlled"][:half], self.fixed["controlled"][half:]


def claims(derived: Path, part: str = "pilot", manifest: Path = MANIFEST) -> list[Claim]:
    fixed = json.loads(manifest.read_text())[part]
    rows = {r["id"]: r for r in json.loads((derived / "pool.json").read_text())}
    pages = {p: sentences(x) for p, x in json.loads((derived / "pages.json").read_text()).items()}
    return [Claim(x, plain(rows[x["id"]]["claim"]), {p: pages[p] for p in x["ids"]}, groups(rows[x["id"]])) for x in fixed]


def groups(row: dict) -> tuple:
    return tuple(tuple((nfc(e[2]), e[3]) for e in g) for g in row["evidence"])


# --- prompts and answers ------------------------------------------------------------------------

INTRO = "You check claims against pages of an encyclopedia."
ONLY = " Use only the sentences given here, not what you know from elsewhere."
MEANING = ("Labels:\n- SUPPORTS: the sentences show that the claim is true.\n- REFUTES: the sentences show that the claim is false.\n"
           "- NOT ENOUGH INFO: the sentences show neither.")
LINKS = {False: 'In "evidence", list the identifier of every sentence your {} depends on.',
         True: 'Inside "note", put the identifier of every sentence your {} depends on in square brackets, like [abcd].'}
LIMIT = f"Use at most {WORDS} words for each note, counting every identifier as one word."


def _schema(what: str, inline: bool) -> str:
    """Form only. Lists may be empty and may hold any text. No identifier appears here."""
    text = {"type": "string"}
    fields = {"note": text} if inline else {"note": text, "evidence": {"type": "array", "items": text}}
    if what == "guess":
        fields = {"label": {"type": "string", "enum": list(LABELS)}}
    elif what == "label":
        fields = {"label": {"type": "string", "enum": [*LABELS, NEI]}, **fields}
    entry = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    if what != "findings":
        return json.dumps(entry)
    return json.dumps({"type": "object", "properties": {"findings": {"type": "array", "items": entry}}, "required": ["findings"],
                       "additionalProperties": False})


def _form(what: str, inline: bool) -> str:
    fields = ['"note": your reason' if what == "label" else '"note": the finding', *([] if inline else ['"evidence": a list'])]
    links = LINKS[inline].format("answer" if what == "label" else "finding")
    if what == "label":
        return "\n".join([f'Reply with one JSON object with {", ".join(["\"label\": one of the labels", *fields])}.', LIMIT, links])
    return "\n".join([f'Reply with one JSON object: {{"findings": [...]}}, with at most {FINDINGS} entries. Each entry has {", ".join(fields)}.',
                      LIMIT, links])


def _shown(found: list[dict], inline: bool) -> str:
    rows = [f"- {x['note']}" + ("" if inline else f" | evidence: {', '.join(x['order']) or 'none listed'}") for x in found]
    return "\n".join(["Findings of colleagues who read the pages:", *(rows or ["(none)"])])


def read(text: str, what: str, inline: bool, known: frozenset[str]) -> dict | None:
    """The answer, or None if it is not usable. Nothing is repaired. References are read as in the custom benchmark."""
    try:
        x = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(x, dict):
        return None

    def entry(e) -> dict:
        note = " ".join(str(e.get("note", "")).split())
        refs = _inline(note, known)[0] if inline else _listed(e.get("evidence"), known)[0]
        where = (note if inline else json.dumps(e.get("evidence"))).lower()
        order = sorted((r for r in refs if r in known), key=where.find)          # as written: the FEVER score reads the first five
        aside = 0 if inline else len((_inline(note, known)[0] & known) - refs)                 # named in the note and left out of the list
        return {"note": note, "order": order, "unknown": sorted(refs - known), "only in the note": aside, "words": len(note.split()) + (0 if inline else len(refs))}
    if what == "findings":
        rows = x.get("findings")
        return {"findings": [entry(e) for e in rows]} if isinstance(rows, list) and all(isinstance(e, dict) for e in rows) else None
    if x.get("label") not in (*LABELS, NEI):
        return None
    return {"label": x["label"], **(entry(x) if what == "label" else {})}


# --- arms ---------------------------------------------------------------------------------------

@dataclass
class Result:
    claim: Claim
    arm: str
    steps: dict = field(default_factory=dict)          # stage -> what `read` returned
    requests: dict = field(default_factory=dict)       # stage -> request

    def shown(self) -> set[tuple[str, int]]:
        names = {"claim only": [], "direct, retrieved": self.claim.fixed["retrieved"]}.get(self.arm, self.claim.fixed["controlled"])
        return {(p, n) for p in names for n in self.claim.pages[p]}

    def cited(self, *stages: str) -> set[tuple[str, int]]:
        known, out = self.claim.known(), set()
        for s in stages:
            x = self.steps.get(s) or {}
            out |= {known[r] for e in (x["findings"] if "findings" in x else [x]) for r in e.get("order", [])}
        return out


def _ask(result: Result, stage: str, what: str, inline: bool, decoding, *parts: str):
    prompt = "\n\n".join([*([INTRO] if what == "guess" else [INTRO + ONLY, MEANING]), f"Claim: {result.claim.text}", *parts])
    request = Request(prompt, replace(decoding, schema=_schema(what, inline)), {"stage": stage, "arm": result.arm, "claim": result.claim.fixed["id"]})
    result.requests[stage] = request
    response = yield request
    result.steps[stage] = read(response.text, what, inline, frozenset(result.claim.known()))
    return result.steps[stage]


def unit(claim: Claim, arm: str, decoding):
    r, inline = Result(claim, arm), arm == "inline"
    if arm == "claim only":
        yield from _ask(r, "decide", "guess", False, decoding, "Pages:\n(none available)", "Give your best guess from what you know.\n"
                        'Reply with one JSON object with "label": "SUPPORTS" if the claim is true, or "REFUTES" if it is false.')
    elif arm.startswith("direct"):
        names = claim.fixed["retrieved" if arm == "direct, retrieved" else "controlled"]
        yield from _ask(r, "decide", "label", False, decoding, claim.show(names), "Decide which label fits the claim.\n" + _form("label", False))
    else:
        memory = []
        for i, names in enumerate(claim.readers()):
            got = yield from _ask(r, f"read{i}", "findings", inline, decoding, claim.show(names),
                                  "These are some of the pages. A colleague reads the others. Write down every finding that bears on the claim. Your "
                                  "findings will be stored and read later by someone who cannot see these pages.\n" + _form("findings", inline))
            memory += got["findings"] if got else []
        got = yield from _ask(r, "handoff", "findings", inline, decoding, _shown(memory, inline),
                              "Pass these findings on to a colleague who will decide. Restate each finding that bears on the claim.\n" + _form("findings", inline))
        yield from _ask(r, "decide", "label", inline, decoding, _shown(got["findings"] if got else [], inline),
                        "Decide which label fits the claim.\n" + _form("label", inline))
    return r


def units(cs: Sequence[Claim], decoding) -> list:
    return [unit(c, arm, decoding) for c in cs for arm in ARMS]


# --- measures -----------------------------------------------------------------------------------

OUTCOMES = ("unusable", "retrieval failure", "wrong decision", "incomplete declaration", "complete")


def judge(r: Result) -> dict:
    """One outcome for each answer, in this order: not usable, evidence not shown, wrong label, declared list not complete, complete."""
    sets = [frozenset((p, n) for p, n in s) for s in r.claim.fixed["sets"]]
    final, shown, cited = r.steps.get("decide"), r.shown(), r.cited("decide")
    ok = all(r.steps.get(s) is not None for s in r.requests)
    right = bool(final) and final["label"] == r.claim.fixed["label"]
    holds = lambda x: any(s <= x for s in sets)
    nearest = min((s - cited for s in sets), key=lambda s: (len(s), sorted(s)))
    out = {"claim": r.claim.fixed["id"], "kind": r.claim.fixed["kind"], "gold": r.claim.fixed["label"], "arm": r.arm, "usable": ok,
           "label": final and final["label"], "right": right, "shown complete": holds(shown), "declared complete": holds(cited),
           "declared": sorted(map(list, cited)), "missing": sorted(map(list, nearest)),
           "not annotated": len(cited - {tuple(s) for g in r.claim.annotated or sets for s in g}),
           "unknown": {s: sum(len(e.get("unknown", [])) for e in x.get("findings", [x])) for s, x in r.steps.items() if x},
           "only in the note": (final or {}).get("only in the note", 0),
           "over the word limit": sum(e.get("words", 0) > WORDS for x in r.steps.values() if x for e in x.get("findings", [x]))}
    out["outcome"] = OUTCOMES[0 if not ok else 1 if not out["shown complete"] else 2 if not right else 3 if not out["declared complete"] else 4]
    if r.arm in ("structured", "inline"):
        stages = {"notes": r.cited("read0", "read1"), "handoff": r.cited("handoff"), "end": cited}
        out["complete at"] = {k: holds(v) for k, v in stages.items()}
        halves = [set(p) for p in r.claim.readers()]
        out["one reader sees a complete set"] = any({p for p, _ in s} <= h for s in sets for h in halves)
    return out


def wilson(k: int, n: int, z: float = 1.959964) -> dict:
    if not n:
        return {"k": 0, "n": 0}
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"k": k, "n": n, "share": round(p, 4), "low": round(max(0.0, mid - half), 4), "high": round(min(1.0, mid + half), 4)}


def paired(a: dict, b: dict, seed: int = 0, n: int = 10_000) -> dict:
    """Share in `a` minus share in `b` over the claims that both have, with a bootstrap interval over claims."""
    both = sorted(set(a) & set(b))
    if not both:
        return {"claims": 0}
    d, rng = [a[c] - b[c] for c in both], random.Random(seed)
    draws = sorted(sum(rng.choices(d, k=len(d))) / len(d) for _ in range(n))
    return {"claims": len(both), "difference": round(sum(d) / len(d), 4), "low": round(draws[int(0.025 * n)], 4), "high": round(draws[int(0.975 * n) - 1], 4),
            "only first": d.count(1), "only second": d.count(-1)}


def official(results: Sequence[Result], scorer) -> dict:
    """The released scorer, unchanged. Page names as in the annotations after Unicode normalisation."""
    rows = []
    for r in results:
        known, final = r.claim.known(), r.steps.get("decide") or {}
        rows.append({"label": r.claim.fixed["label"], "predicted_label": final.get("label") or NEI,
                     "evidence": [[[0, 0, p, n] for p, n in s] for s in r.claim.annotated or r.claim.fixed["sets"]],
                     "predicted_evidence": [list(known[x]) for x in final.get("order", [])]})
    names = ("FEVER score", "label accuracy", "evidence precision", "evidence recall", "evidence F1")
    try:
        return dict(zip(names, (round(x, 4) for x in scorer.fever_score(rows))))
    except ZeroDivisionError:                                 # its F1 is undefined if nothing was found
        return {"FEVER score": 0.0, "label accuracy": round(sum(x["label"] == x["predicted_label"] for x in rows) / len(rows), 4)}


def load_scorer(path: Path):
    spec = importlib.util.spec_from_file_location("fever_scorer", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def summary(results: Sequence[Result], scorer=None) -> dict:
    rows, out = [judge(r) for r in results], {}
    for arm in ARMS:
        mine = [x for x in rows if x["arm"] == arm]
        out[arm] = {}
        for k in ("all", *KINDS):
            part = [x for x in mine if k in ("all", x["kind"])]
            judged = [x for x in part if x["usable"] and x["shown complete"] and x["right"]]
            n = len(judged)
            here = {"usable": wilson(sum(x["usable"] for x in part), len(part)), "right label": wilson(sum(x["right"] for x in part), len(part))}
            if arm != "claim only":
                here |= {"outcomes": {o: sum(x["outcome"] == o for x in part) for o in OUTCOMES},
                         "evidence shown": wilson(sum(x["shown complete"] for x in part), len(part)),
                         "incomplete among right labels": wilson(sum(not x["declared complete"] for x in judged), n),
                         "sentences missing from the nearest set": sorted(len(x["missing"]) for x in judged if not x["declared complete"]),
                         "nothing declared": sum(not x["declared"] for x in judged),
                         "incomplete, with identifiers only in the note": sum(not x["declared complete"] and x["only in the note"] > 0 for x in judged),
                         "made-up identifiers": sum(sum(x["unknown"].values()) for x in part),
                         "sentences declared, mean": round(sum(len(x["declared"]) for x in judged) / n, 2) if n else None,
                         "of these not annotated, mean": round(sum(x["not annotated"] for x in judged) / n, 2) if n else None}
            if arm in ("structured", "inline"):
                here["incomplete at each stage, right labels"] = {s: wilson(sum(not x["complete at"][s] for x in judged), n) for s in ("notes", "handoff", "end")}
            if scorer is not None and arm != "claim only":
                here["official scorer"] = official([r for r in results if r.arm == arm and k in ("all", r.claim.fixed["kind"])], scorer)
            out[arm][k] = here
    gap = lambda arm: {x["claim"]: int(not x["declared complete"]) for x in rows if x["arm"] == arm and x["usable"] and x["right"] and x["shown complete"]}
    out["incomplete, paired"] = {f"{a} minus {b}": paired(gap(a), gap(b)) for a, b in (("structured", "direct"), ("inline", "direct"), ("inline", "structured"), ("direct, retrieved", "direct"))}
    out["answers"] = rows
    return out


def packets(results: Sequence[Result]) -> list[dict]:
    """For blind reading: every declared list that holds no complete annotated set, and as many that do. No word on model, arm or which is which."""
    short, full, by_id = {}, {}, {}
    for r in results:
        x = judge(r)
        if r.arm != "claim only" and x["usable"] and x["right"] and x["shown complete"] and x["declared"]:
            key = (x["claim"], tuple(map(tuple, x["declared"])))
            by_id[x["claim"]] = r.claim
            (full if x["declared complete"] else short)[key] = 1
    rng = random.Random(SEED)
    chosen = [*sorted(short), *rng.sample(sorted(full), min(len(full), max(len(short), 10)))]
    rng.shuffle(chosen)
    return [{"n": i, "claim": by_id[c].text, "label": by_id[c].fixed["label"],
             "sentences": [f"[Page: {plain(p).replace('_', ' ')}] {by_id[c].pages[p][n]}" for p, n in cited],
             "key": [c, [list(x) for x in cited]]} for i, (c, cited) in enumerate(chosen)]


# --- running ------------------------------------------------------------------------------------

def _digest(*paths: Path) -> str:
    return hashlib.sha256(b"".join(p.read_bytes() for p in paths)).hexdigest()


def _collect(cs, model: str, backend, store, usage=None) -> list[Result]:
    c = load_config(CONFIG)
    return run_units(units(cs, c.decoding(model)), backend, store, usage, c.batch, c.seed)


def run(a) -> int:
    from vfstudy.local import load, session
    c, started = load_config(CONFIG), time.time()
    cs = claims(a.derived, "smoke" if a.smoke else "pilot")
    what = {"manifest": _digest(MANIFEST), "program": _digest(HERE / "fever.py", HERE / "wiki.py"), "vfstudy": code_digest(), "config": _digest(CONFIG)}
    mark = a.out / "frozen.json"
    if mark.exists() and json.loads(mark.read_text()) != what:
        raise SystemExit(f"{a.out} belongs to another version")
    backend = load(c.local(a.model), a.weights)
    a.out.mkdir(parents=True, exist_ok=True)
    mark.write_text(json.dumps(what))
    store, usage = ResponseStore(a.out / "responses.db"), Usage()
    store.note("session", {**session(), "started": started, "load_seconds": backend.load_seconds, "gpus": backend.gpus, "engine": backend.effective,
                           "batch": c.batch, "order_seed": c.seed, "model": a.model, "info": asdict(backend.info), **what})
    results = _collect(cs, a.model, backend, store, usage)
    calls = [x for r in results for x in r.steps.values()]
    done = {"model": a.model, "claims": len(cs), "calls": len(calls), "usable": sum(x is not None for x in calls), "truncated": usage.truncated,
            "prompt_tokens": usage.prompt_tokens, "generated_tokens": usage.generated_tokens, "generation_seconds": round(usage.wall_seconds, 1), "load_seconds": round(backend.load_seconds, 1)}
    (a.out / "collected.json").write_text(json.dumps(done, indent=1))
    print(json.dumps(done, indent=1))
    return 0


def stored(folder: Path, derived: Path, part: str = "pilot") -> tuple[str, list[Result]]:
    model = json.loads((folder / "collected.json").read_text())["model"]
    store = ResponseStore(folder / "responses.db", read_only=True)
    info, = store.infos()
    return model, _collect(claims(derived, part), model, CachedBackend(store, info), store)


def check(a) -> int:
    from vfstudy.local import load_tokenizer, model_folder, rendered
    c = load_config(CONFIG)
    for model in c.models:
        m, d = c.local(model), c.decoding(model)
        tokenizer = load_tokenizer(model_folder(a.weights, m), m)
        for part in ("pilot", "smoke"):
            longest = max(len(rendered(tokenizer, m, next(u).prompt)[1]) for u in units(claims(a.derived, part), d))
            print(model, part, "longest first prompt", longest, "of", m.max_model_len - d.max_tokens)
            if longest > m.max_model_len - d.max_tokens:
                return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=("freeze", "check", "run", "report", "packets"))
    p.add_argument("runs", type=Path, nargs="*")
    for name in ("derived", "weights", "out", "scorer"):
        p.add_argument(f"--{name}", type=Path)
    p.add_argument("--model")
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args(argv)
    if a.what == "freeze":
        MANIFEST.write_text(json.dumps(freeze(a.derived), ensure_ascii=False, indent=1) + "\n")
        print(_digest(MANIFEST))
        return 0
    if a.what == "packets":
        rows = packets([r for folder in a.runs for r in stored(folder, a.derived)[1]])
        a.out.with_suffix(".key.json").write_text(json.dumps({x["n"]: x.pop("key") for x in rows}, ensure_ascii=False))
        a.out.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
        return 0
    if a.what == "report":
        scorer = load_scorer(a.scorer)
        out = {}
        for folder in a.runs:
            model, results = stored(folder, a.derived, "smoke" if a.smoke else "pilot")
            out[model] = summary(results, scorer)
        a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
        return 0
    return check(a) if a.what == "check" else run(a)


if __name__ == "__main__":
    raise SystemExit(main())
