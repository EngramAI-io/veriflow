"""First contact with a model on a GPU node: a few requests, twice in one order and once in another.

    python -m vfstudy.smoke --config configs/pilot.toml --model larger --weights DIR --out DIR
    python -m vfstudy.smoke --config configs/pilot.toml --answers DIR        # read stored answers again, without a GPU

It shows whether answers parse, whether reasoning is really off, how often greedy answers depend on the batch,
and how fast the engine is. It says nothing about the hypotheses, and its answers are not used in the pilot.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Sequence

from .analysis import USABLE_OUTPUT
from .backend import Backend, Request, Response, ResponseStore, Usage, run_batch
from .local import load, session
from .metrics import older_records
from .run import Config, example_requests, load_config, make_worlds
from .schema import Carriage, Parsed, parse
from .worlds import World, labels


def _parsed(r: Request, a: Response) -> Parsed:
    t = r.tags
    carriage = Carriage.STRUCTURED if t["carriage"] is Carriage.AUTOMATIC else t["carriage"]
    return parse(a.text, tuple(t["asked"]), t["elicitation"], carriage, a.finish, lines=t["lines"])


def readability(requests: Sequence[Request], answers: Sequence[Response]) -> dict:
    """Valid JSON and readable claims, counted apart. An answer is usable if every claim asked for can be read."""
    read, asked = [_parsed(r, a) for r, a in zip(requests, answers, strict=True)], sum(len(r.tags["asked"]) for r in requests)
    valid, usable = sum(p.status == "ok" for p in read), sum(p.status == "ok" and not p.missing for p in read)
    return {"status": dict(Counter(p.status for p in read)), "valid JSON": valid, "usable answers": usable,
            "claims asked": asked, "claims readable": asked - sum(len(p.missing) for p in read),
            "names not accepted": [n for p in read for n in p.unmapped], "names normalized": [list(x) for p in read for x in p.normalized],
            "format qualifies": min(valid, usable) >= USABLE_OUTPUT * len(read)}


def smoke_config(c: Config) -> Config:
    """The same kinds of requests about other worlds, if the configuration names some: the pilot's stay unseen."""
    return c if c.smoke_first < 0 else replace(c, first=c.smoke_first)


def dated(requests: Sequence[Request], answers: Sequence[Response], worlds: Sequence[World]) -> dict:
    """[correct, stated] for claims answered from records, by whether an outdated record in the prompt disagrees."""
    by_id, out = {w.view.world_id: w for w in worlds}, {}
    for r, a in zip(requests, answers, strict=True):
        w = by_id[r.tags["world"]]
        if r.tags["kind"] != "agent" or not r.tags["atoms"]:
            continue
        for c in _parsed(r, a).claims:
            if c.name != w.view.decision:
                n = older_records(w, c.name, r.tags["atoms"], absence_only=c.name == w.probe)
                x = out.setdefault("probe" if c.name == w.probe else "claim", {}).setdefault(
                    "an older record disagrees" if n else "no older record disagrees", [0, 0])
                x[0] += (c.value == "yes") == labels(w)[c.name]
                x[1] += 1
    return out


def _lengths(values: Sequence[int]) -> dict:
    v = sorted(values)
    return {"median": v[len(v) // 2], "95%": v[min(len(v) - 1, int(0.95 * len(v)))], "longest": v[-1]}


def spread(requests: Sequence[Request], n: int) -> list[Request]:
    """`n` requests spread evenly over all kinds and stages. Replays look like decisions and are left out."""
    fit = sorted((r for r in requests if r.tags["kind"] in ("agent", "attribute")), key=lambda r: r.tags["stage"])
    return [fit[i * len(fit) // n] for i in range(n)]


def compare(backend: Backend, requests: Sequence[Request], first: ResponseStore, second: ResponseStore, again: ResponseStore,
            n: int = 20) -> dict:
    """`n` requests as one batch, the same once more, and reversed in batches of a quarter."""
    chosen = spread(requests, n)
    usage = Usage()
    a = run_batch(chosen, backend, first, n, usage)
    c = run_batch(chosen, backend, again, n, Usage())
    b = run_batch(chosen[::-1], backend, second, max(1, n // 4), Usage())[::-1]
    return {"requests": n, "same text in both orders": sum(x.text == y.text for x, y in zip(a, b)),
            "same text when repeated in the same order": sum(x.text == y.text for x, y in zip(a, c)),
            "same tokens when repeated in the same order": sum(x.detail.get("ids") == y.detail.get("ids") for x, y in zip(a, c)),
            **readability(chosen, a),
            "reasoning finished": sum(bool(x.detail.get("reasoning_closed")) for x in a),
            "reasoning tokens": _lengths([x.detail.get("reasoning_tokens", 0) for x in a]),
            "generated tokens each": _lengths([x.generated_tokens for x in a]),
            "preemptions": sum(x.detail.get("preemptions") or 0 for x in a),
            "reasoning tags": sum("<think" in x.text or "</think" in x.text for x in a),
            "answers checked for corrupted numbers": sum(bool(x.detail.get("corruption_checked")) for x in a),
            "longest answer in tokens": max(x.generated_tokens for x in a), "truncated": usage.truncated,
            "prompt_tokens": usage.prompt_tokens, "generated_tokens": usage.generated_tokens,
            "seconds": round(usage.wall_seconds, 3), "example": a[0].text}


def read_again(requests: Sequence[Request], store: ResponseStore, n: int = 20) -> dict:
    """Stored answers under the present reading rule. Nothing is sent to a model and nothing is changed."""
    info, = store.infos()
    chosen = spread(requests, n)
    answers = [store.get(r.key(info)) for r in chosen]
    if None in answers:
        raise SystemExit("the stored answers belong to other prompts")
    return readability(chosen, answers)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vfstudy.smoke")
    p.add_argument("--config", type=Path, required=True)
    for name in ("weights", "out", "answers"):
        p.add_argument(f"--{name}", type=Path)
    p.add_argument("--model")
    p.add_argument("--requests", type=int, default=20)
    a = p.parse_args(argv)
    c = smoke_config(load_config(a.config))
    if a.answers:
        print(json.dumps({x.stem: read_again(example_requests(c, a.model or "example"), ResponseStore(x, read_only=True), a.requests) for x in sorted(a.answers.glob("*.db"))}, indent=1))
        return 0
    if not (a.model and a.weights and a.out):
        p.error("--model, --weights and --out are needed to run a model")
    backend = load(c.local(a.model), a.weights)
    a.out.mkdir(parents=True)
    stores = [ResponseStore(a.out / f"{x}.db") for x in ("first", "second", "again")]
    requests = example_requests(c, a.model)
    result = {**compare(backend, requests, *stores, n=a.requests)}
    chosen = spread(requests, a.requests)
    result |= {"outdated records": dated(chosen, [stores[0].get(r.key(backend.info)) for r in chosen], make_worlds(c)),
              "load_seconds": backend.load_seconds, "engine": backend.effective,
              "modes": json.loads(backend.info.settings)["modes"], **session()}
    (a.out / "smoke.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
