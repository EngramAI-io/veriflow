"""Checks before any GPU time is asked for: files, chat template and prompt lengths. No model is loaded.

    python -m vfstudy.preflight --config configs/pilot.toml --model larger --weights DIR --files deltaai/checkpoints.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Mapping, Sequence

from .backend import Request
from .local import LocalModel, load_tokenizer, model_folder, rendered
from .run import example_requests, load_config


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(1 << 24):
            h.update(block)
    return h.hexdigest()


def check(folder: Path, expected: Mapping[str, str]) -> list[str]:
    """Problems with the files of a checkpoint. `.cache` is where the download tool keeps its notes."""
    here = {str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file() and ".cache" not in p.relative_to(folder).parts}
    return ([f"missing: {n}" for n in sorted(set(expected) - here)] + [f"unexpected: {n}" for n in sorted(here - set(expected))]
            + [f"wrong content: {n}" for n in sorted(here & set(expected)) if _sha256(folder / n) != expected[n]])


def sizes(tokenizer, model: LocalModel, requests: Sequence[Request]) -> dict:
    texts = {r.prompt: rendered(tokenizer, model, r.prompt) for r in requests}
    n = sorted(len(texts[r.prompt][1]) for r in requests)
    most = max(r.decoding.max_tokens for r in requests)
    return {"requests": len(n), "tokens": sum(n), "median": n[len(n) // 2], "longest": n[-1], "output_limit": most,
            "too_long": sum(x + most > model.max_model_len for x in n), "max_model_len": model.max_model_len,
            "prompt_ends_with": texts[requests[0].prompt][0][-80:]}


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vfstudy.preflight")
    for name in ("config", "weights", "files"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--model", required=True)
    a = p.parse_args(argv)
    c = load_config(a.config)
    model = c.local(a.model)
    folder = model_folder(a.weights, model)
    problems = check(folder, json.loads(a.files.read_text())[f"{model.checkpoint}@{model.revision}"]["files"])
    print(json.dumps({"folder": str(folder), "file problems": problems}, indent=1))
    if problems:
        return 2
    x = sizes(load_tokenizer(folder), model, example_requests(c))
    print(json.dumps(x, indent=1))
    return 2 if x["too_long"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
