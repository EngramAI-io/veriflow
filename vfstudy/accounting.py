"""What a run used: tokens, GPU time, failures, service units.

    python -m vfstudy.accounting DIR [DIR ...]
    python -m vfstudy.accounting --jobs jobs.tsv --request HOURS --limit UNITS    (exit code 3 if over, 2 if unreadable)

`jobs.tsv` is written by the SLURM scripts: "start <job> <time> <units per hour> <hours asked for>", once when the job is
submitted and again when it starts, and "end <job> <time>".
One service unit is one GPU for one hour, and the interactive partition costs double. The cluster's own figures decide in case of doubt.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Sequence

from .backend import ResponseStore, Usage


def summary(folder: Path) -> dict:
    store = ResponseStore(folder / "responses.db", read_only=True)
    sessions, batches, usage = store.log("session"), store.log("batch"), Usage()
    infos = store.infos()
    used = [i for i in infos if not sessions or asdict(i) == sessions[-1].get("info", asdict(i))]      # what the run rests on
    answers = [x for i in used for x in store.answers(i)]
    for key, r in answers:
        usage.add_once(key, r)
    seconds, load = sum(b["seconds"] for b in batches), sum(s["load_seconds"] for s in sessions)
    lost = sum(f.get("seconds", 0) for f in store.log("failure"))
    gpu = sum(b["seconds"] * b["gpus"] for b in batches) + sum(s["load_seconds"] * s["gpus"] for s in sessions) + sum(
        f.get("seconds", 0) * f.get("gpus", 0) for f in store.log("failure"))
    return {"requests": usage.requests, "prompt_tokens": usage.prompt_tokens, "cached_prompt_tokens": usage.cached_prompt_tokens,
            "generated_tokens": usage.generated_tokens, "truncated": usage.truncated, "failures": len(store.log("failure")),
            "answers under other settings, not used": sum(len(store.answers(i)) for i in infos if i not in used),
            "preemptions": sum(r.detail.get("preemptions") or 0 for _, r in answers),
            "sessions": len(sessions), "jobs": [s.get("SLURM_JOB_ID") for s in sessions], "load_seconds": load,
            "batch_seconds": round(seconds, 3), "lost_seconds": round(lost, 3), "gpu_seconds": round(gpu, 3),
            "generated_tokens_per_second": round(sum(b["generated_tokens"] for b in batches) / seconds, 3) if seconds else None}


def service_units(jobs: Path) -> float:
    """A job without an end was killed, still runs or still waits, and counts with all the time it asked for."""
    started, used = {}, {}
    for line in jobs.read_text().splitlines() if jobs.exists() else []:
        kind, job, at, *more = line.split("\t")
        if kind == "start":
            started[job] = int(at), int(more[0])
            used[job] = int(more[0]) * float(more[1])
        elif job not in started:
            raise ValueError(f"{jobs}: job {job} ended but has no start line")
        else:
            used[job] = (int(at) - started[job][0]) * started[job][1] / 3600
    return sum(used.values())


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vfstudy.accounting")
    p.add_argument("runs", type=Path, nargs="*")
    p.add_argument("--jobs", type=Path)
    p.add_argument("--request", type=float, default=0.0)
    p.add_argument("--limit", type=float)
    a = p.parse_args(argv)
    out = {str(d): summary(d) for d in a.runs}
    if a.jobs:
        try:
            used = service_units(a.jobs)
        except (ValueError, IndexError) as e:
            print(f"error: the job list cannot be read: {e}", file=sys.stderr)
            return 2
        out["service_units"] = {"used": round(used, 3), "asked": a.request, "limit": a.limit}
    print(json.dumps(out, indent=1))
    return 3 if a.jobs and a.limit is not None and used + a.request > a.limit else 0


if __name__ == "__main__":
    raise SystemExit(main())
