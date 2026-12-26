"""First contact with a model on a GPU node: a few requests, twice, in different orders and batch sizes.

    python -m vfstudy.smoke --config configs/pilot.toml --model larger --weights DIR --out DIR

It shows whether answers parse, whether reasoning is really off, how often greedy answers depend on the batch,
and how fast the engine is. It says nothing about the hypotheses, and its answers are not used in the pilot.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Sequence

from .backend import Backend, Request, ResponseStore, Usage, run_batch
from .local import load, session
from .run import example_requests, load_config
from .schema import Carriage, parse


def _status(r: Request, text: str, finish: str) -> str:
    t = r.tags
    carriage = Carriage.STRUCTURED if t["carriage"] is Carriage.AUTOMATIC else t["carriage"]
    return parse(text, tuple(t["asked"]), t["elicitation"], carriage, finish).status


def spread(requests: Sequence[Request], n: int) -> list[Request]:
    """`n` requests spread evenly over all kinds and stages. Replays look like decisions and are left out."""
    fit = sorted((r for r in requests if r.tags["kind"] in ("agent", "attribute")), key=lambda r: r.tags["stage"])
    return [fit[i * len(fit) // n] for i in range(n)]


def compare(backend: Backend, requests: Sequence[Request], first: ResponseStore, second: ResponseStore, n: int = 20) -> dict:
    """`n` requests, once as one batch and once reversed in batches of five."""
    chosen = spread(requests, n)
    usage = Usage()
    a = run_batch(chosen, backend, first, n, usage)
    b = run_batch(chosen[::-1], backend, second, 5, Usage())[::-1]
    return {"requests": n, "same text in both orders": sum(x.text == y.text for x, y in zip(a, b)),
            "status": dict(Counter(_status(r, x.text, x.finish) for r, x in zip(chosen, a))),
            "reasoning tags": sum("<think" in x.text or "</think" in x.text for x in a),
            "answers checked for corrupted numbers": sum(bool(x.detail.get("corruption_checked")) for x in a),
            "longest answer in tokens": max(x.generated_tokens for x in a), "truncated": usage.truncated,
            "prompt_tokens": usage.prompt_tokens, "generated_tokens": usage.generated_tokens,
            "seconds": round(usage.wall_seconds, 3), "example": a[0].text}


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vfstudy.smoke")
    for name in ("config", "weights", "out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--model", required=True)
    a = p.parse_args(argv)
    c = load_config(a.config)
    backend = load(c.local(a.model), a.weights)
    a.out.mkdir(parents=True)
    stores = [ResponseStore(a.out / f"{x}.db") for x in ("first", "second")]
    result = {**compare(backend, example_requests(c), *stores), "load_seconds": backend.load_seconds, **session()}
    (a.out / "smoke.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
