"""Runs one configured experiment: worlds, traces, replays, analysis, manifest.

Scripted agents, in one go:
    python -m vfstudy.run --config configs/scripted.toml --out runs/scripted
Counting requests, for any configuration:
    python -m vfstudy.run --config configs/pilot.toml --dry-run
A local model, in two steps. The first needs a GPU node and collects answers only, one model at a time.
The second needs no GPU and can run on another machine:
    python -m vfstudy.run --config configs/pilot.toml --model larger --weights DIR --out DIR/larger
    python -m vfstudy.run --config configs/pilot.toml --answers DIR/larger DIR/smaller --out DIR/analysis
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
import tomllib
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Iterable, Mapping, Sequence

import numpy as np

from .analysis import Run, analyse
from .attribution import then_attribute
from .backend import Backend, CachedBackend, CacheMiss, Decoding, Request, ResponseStore, Usage
from .harm import DECISIVE, plan_h6, plan_policy, run_job, stale, updates
from .local import LocalModel, NotAllocated, load, session
from .metrics import changes_value, value_right
from .model import Role
from .pipeline import chain, one_call, run_units
from .policies import POLICIES, select
from .recorder import Trace, TraceStore
from .replay import memory
from .rule_views import build_view
from .schema import GROUPED_WORDS, Carriage, Elicitation
from .scripted import ScriptedAgent
from .worlds import DILUTIONS, SKELETONS, World, admitted_world, enumerate_events, to_json, with_probe

ROOT = Path(__file__).parent.parent
FLAT = Elicitation.FLAT


class ConfigError(ValueError):
    pass


ARMS = {
    "once": lambda v, u, d: then_attribute(one_call(v, u, FLAT, decoding=d), "once", decoding=d),
    "structured": lambda v, u, d: chain(v, u, Carriage.STRUCTURED, FLAT, decoding=d),
    "inline": lambda v, u, d: chain(v, u, Carriage.INLINE, FLAT, decoding=d),
    "automatic": lambda v, u, d: chain(v, u, Carriage.AUTOMATIC, FLAT, decoding=d),
    "structured, 40 words": lambda v, u, d: chain(v, u, Carriage.STRUCTURED, FLAT, words=40, decoding=d),
    "inline, 40 words": lambda v, u, d: chain(v, u, Carriage.INLINE, FLAT, words=40, decoding=d),
    "once, wording 1": lambda v, u, d: one_call(v, u, FLAT, wording=1, decoding=d),
    "once, wording 2": lambda v, u, d: one_call(v, u, FLAT, wording=2, decoding=d),
    "once, grouped": lambda v, u, d: one_call(v, u, Elicitation.GROUPED, words=GROUPED_WORDS, decoding=d),
    "once, no links": lambda v, u, d: one_call(v, u, Elicitation.NONE, decoding=d),
    "no records": lambda v, u, d: one_call(v, u, Elicitation.NONE, decoding=d, records=False),
    "short chain": lambda v, u, d: chain(v, u, Carriage.STRUCTURED, FLAT, handoff=False, decoding=d),
}
CORE = ("once", "structured", "inline")


@dataclass(frozen=True)
class Config:
    name: str
    backend: str
    worlds: int
    models: Mapping[str, Mapping]                  # scripted agents: their faults. Otherwise: facts about the checkpoint
    split: str = "dev"
    first: int = 0
    domains: tuple[str, ...] = ("refund", "covenant", "appraisal")
    skeletons: tuple[str, ...] = SKELETONS
    dilutions: tuple[float, ...] = DILUTIONS
    arms: tuple[str, ...] = CORE
    arm_worlds: Mapping[str, int] = field(default_factory=dict)      # arms run on the first so many worlds only
    h6: bool = False
    replay_policies: tuple[str, ...] = ()
    replay_most: int = 3                           # differing updates replayed per policy, stratum and world
    replay_worlds: int = 0                         # 0: all worlds
    seed: int = 0
    draws: int = 10_000
    max_tokens: int = 1500
    output_mode: str = "free"                      # free | json_schema: the engine enforces the form of the answer
    smoke_first: int = -1                          # first world of the smoke test. -1: the pilot's own worlds
    batch: int = 256                               # requests sent at once. An interruption loses at most this many

    def local(self, name: str) -> LocalModel:
        return LocalModel(**self.models[name])

    def decoding(self, model: str) -> Decoding:
        """For every request of the model: traces, attributions and replays alike."""
        return Decoding(max_tokens=self.max_tokens, output_mode=self.output_mode, **self.models.get(model, {}).get("sampling", {}))


def load_config(source: Path | str | Mapping) -> Config:
    raw = dict(source) if isinstance(source, Mapping) else tomllib.loads(Path(source).read_text())
    known = {f.name for f in fields(Config)}
    if set(raw) - known or {"name", "backend", "worlds", "models"} - set(raw):
        raise ConfigError(f"unknown or missing settings: {sorted(set(raw) ^ known)}")
    c = Config(**{k: tuple(v) if isinstance(v, list) else v for k, v in raw.items()})
    problems = [f"unknown arm {a}" for a in (*c.arms, *c.arm_worlds) if a not in ARMS]
    problems += [f"unknown policy {p}" for p in c.replay_policies if p.split(":")[0] not in POLICIES]
    problems += [f"unknown output_mode {c.output_mode}"] if c.output_mode not in ("free", "json_schema") else []
    problems += ["a count must be positive"] if c.worlds < 1 or not c.models else []
    problems += ["replay_most must be at least 1"] if c.replay_most < 1 else []
    problems += ["replays need the structured arm"] if (c.h6 or c.replay_policies) and "structured" not in c.arms else []
    problems += ["unknown backend"] if c.backend not in ("scripted", "local") else []
    if c.backend == "local":
        for name in c.models:
            try:
                c.local(name)
            except (TypeError, ValueError) as e:
                problems.append(f"model {name}: {e}")
    if problems:
        raise ConfigError("; ".join(problems))
    return c


def design(c: Config) -> list[tuple]:
    """Balanced over domain, skeleton, dilution and rule delivery. Any prefix is close to balanced."""
    out = []
    for i in range(c.first, c.first + c.worlds):
        out.append((i, c.domains[i % len(c.domains)], with_probe(c.skeletons[i % len(c.skeletons)]),
                    c.dilutions[(i + i // len(c.domains)) % len(c.dilutions)], ("formula", "prose")[i % 2], c.split))
    return out


def make_worlds(c: Config) -> list[World]:
    return [admitted_world(*d) for d in design(c)]


def scripted_agent(worlds: Sequence[World], settings: Mapping, seed: int = 0) -> ScriptedAgent:
    s = dict(settings)
    for k in ("omit", "attribution_omit"):
        if k in s:
            s[k] = {Role(r): x for r, x in s[k].items()}
    if isinstance(s.get("carry_loss"), Mapping):
        s["carry_loss"] = {Carriage(k): x for k, x in s["carry_loss"].items()}
    return ScriptedAgent({w.view.world_id: w for w in worlds}, **{"seed": seed, **s})


# --- running ------------------------------------------------------------------------------------

def collect_traces(c: Config, worlds: Sequence[World], model: str, backend: Backend, store: ResponseStore,
                   usage: Usage) -> list[Run]:
    if len(worlds) != c.worlds and (c.arm_worlds or c.replay_worlds):
        raise ConfigError("a limit on the first worlds needs all worlds in one run")
    units, where = [], []
    runs = [Run(w, model, {}) for w in worlds]
    for i, r in enumerate(runs):
        for arm in c.arms:
            if i < c.arm_worlds.get(arm, len(runs)):
                units.append(ARMS[arm](r.world.view, f"{model}/{r.id}/{arm}", c.decoding(model)))
                where.append((r, arm))
    for (r, arm), t in zip(where, run_units(units, backend, store, usage, c.batch, order_seed=c.seed)):
        r.traces[arm] = t
    return runs


def replay(c: Config, runs: Sequence[Run], backend: Backend, store: ResponseStore, usage: Usage) -> None:
    """Everything to be replayed is chosen before the first replay is sent."""
    chosen = {}
    for r in runs[:c.replay_worlds or None]:
        w, t = r.world, r.traces["structured"]
        events = enumerate_events(w)
        pair = plan_h6(t, w, events, c.seed) if c.h6 else None
        plans = {}
        for p in c.replay_policies:
            name, _, view = p.partition(":")
            plans[p] = plan_policy(name, t, w, events, build_view(w, view or "none", c.seed), c.replay_most, c.seed)
        chosen[r.id] = pair, plans
        r.harm["missed"] = {p: _missed_share(t, w, events, p, c.seed) for p in c.replay_policies}
    jobs, seen = {}, {r.id: [] for r in runs}
    for r in runs[:c.replay_worlds or None]:
        pair, plans = chosen[r.id]
        for j in [*(pair or ()), *(j for ps in plans.values() for p in ps for two in p.pairs for j in two)]:
            jobs[r.id, j] = r
    done = run_units([run_job(r.traces["structured"], r.world, j, seen[i], c.decoding(r.model)) for (i, j), r in jobs.items()], backend, store, usage,
                     c.batch, order_seed=c.seed)
    wrong = dict(zip(jobs, done))
    for r in runs[:c.replay_worlds or None]:
        pair, plans = chosen[r.id]
        r.harm["replays"] = seen[r.id]
        mine = {j: x for (i, j), x in wrong.items() if i == r.id}
        r.harm["h6"] = float(mine[pair[0]]) - mine[pair[1]] if pair else None
        r.harm["policy"] = {(p, s.stratum): {"harm": s.estimate(mine), "total": s.total, "differing": s.differing,
                                             "replayed": len(s.pairs)} for p, ps in plans.items() for s in ps}


def _missed_share(t: Trace, w: World, events, policy: str, seed: int) -> float | None:
    """Average miss rate on stored claims over decision-changing updates."""
    name, _, view = policy.partition(":")
    v, rates = build_view(w, view or "none", seed), []
    for e in updates(events):
        gone = stale(t, w, e)
        if gone and changes_value(w, w.view.decision, e):
            rates.append(1 - len(select(name, t, e, v, gone)) / len(gone))
    return sum(rates) / len(rates) if rates else None


@dataclass
class Outcome:
    config: Config
    worlds: list[World]
    runs: list[Run]
    usage: dict[str, Usage]
    results: dict
    infos: dict[str, dict]


def collect(c: Config, model: str, backend: Backend, store: ResponseStore, worlds: Sequence[World]) -> tuple[list[Run], Usage]:
    """Every request of one model: traces, then replays."""
    usage = Usage()
    runs = collect_traces(c, worlds, model, backend, store, usage)
    if c.h6 or c.replay_policies:
        replay(c, runs, backend, store, usage)
    return runs, usage


def execute(c: Config, store: ResponseStore | None = None, worlds: Sequence[World] | None = None,
            analysis: bool = True, answered: Mapping[str, tuple[Backend, ResponseStore]] | None = None) -> Outcome:
    """Scripted agents answer on the spot. For local models, `answered` holds what was collected earlier."""
    if c.backend != "scripted" and set(answered or ()) != set(c.models):
        raise ConfigError("a local model is not run here: collect its answers on a GPU node first")
    worlds = list(make_worlds(c) if worlds is None else worlds)
    store = store or ResponseStore(":memory:")
    runs, usage, infos = [], {}, {}
    for model, settings in c.models.items():
        backend, mine = answered[model] if answered else (scripted_agent(worlds, settings, c.seed), store)
        found, usage[model] = collect(c, model, backend, mine, worlds)
        infos[model] = asdict(backend.info)
        runs += found
    for r in runs:                       # a broken pipeline must not look like a finding
        for t in r.traces.values():
            assert all(value in ("yes", "no") for value in (a.value for a in t.artifacts.values()))
    return Outcome(c, worlds, runs, usage, analyse(runs, seed=c.seed, draws=c.draws) if analysis else {}, infos)


# --- counting -----------------------------------------------------------------------------------

def example_requests(c: Config, model: str = "example") -> list[Request]:
    """All requests of one model, as they come out when a scripted agent with moderate omissions answers them."""
    return _example(c, model)[0]


def _example(c: Config, model: str = "example") -> tuple[list[Request], int]:
    worlds, omit = make_worlds(c), {"omit": {"parameter": 0.3, "absence": 0.3, "join": 0.3}}
    agent, store, usage = scripted_agent(worlds, omit, c.seed), ResponseStore(":memory:"), Usage()
    runs = collect_traces(c, worlds, model, agent, store, usage)
    main = len(agent.answered)
    if c.h6 or c.replay_policies:
        replay(c, runs, agent, store, usage)
    return agent.answered, main


def dry_run(c: Config) -> dict:
    """Exact number of distinct requests if every answer is usable, found by running a scripted agent.

    Prompt sizes are in characters. `preflight` counts tokens where a tokenizer is available. Replays depend on
    which updates the policies disagree about, so their number is an example and `replay_limit` a bound.
    """
    requests, main = _example(c)
    size = [len(r.prompt) for r in requests]
    replayed = min(c.worlds, c.replay_worlds or c.worlds)
    return {"models": len(c.models), "worlds": c.worlds, "calls_per_model": main,
            "calls_by_stage": _count(r.tags["stage"] for r in requests[:main]),
            "replays_per_model_example": len(requests) - main,
            "replay_limit_per_model": replayed * (2 * c.h6 + 3 * 2 * c.replay_most * len(c.replay_policies)),
            "calls_example": len(requests) * len(c.models), "prompt_characters_per_model": sum(size),
            "longest_prompt_characters": max(size), "output_limit_tokens": c.max_tokens}


def _count(items: Iterable[str]) -> dict:
    out: dict = {}
    for x in items:
        out[x] = out.get(x, 0) + 1
    return dict(sorted(out.items()))


# --- files --------------------------------------------------------------------------------------

def _digest(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()


def git_commit(root: Path = ROOT) -> str:
    """Read from the files, so that no other program is started."""
    head = root / ".git" / "HEAD"
    if not head.exists():
        return "unknown"
    text = head.read_text().strip()
    if not text.startswith("ref: "):
        return text
    ref = root / ".git" / text[5:]
    if ref.exists():
        return ref.read_text().strip()
    packed = root / ".git" / "packed-refs"
    lines = packed.read_text().splitlines() if packed.exists() else []
    return next((line.split()[0] for line in lines if line.endswith(" " + text[5:])), "unknown")


def code_digest() -> str:
    return _digest(*(p.name + "\n" + p.read_text() for p in sorted((ROOT / "vfstudy").glob("*.py"))))


def _traces_digest(runs: Sequence[Run]) -> str:
    return _digest(*(f"{t.unit} {t.digest()}" for r in runs for t in r.traces.values()))


def _tokens(u: Usage) -> dict:
    return {k: v for k, v in asdict(u).items() if not k.endswith("seconds")}


def manifest(o: Outcome, config_text: str) -> dict:
    return {
        "config": asdict(o.config), "config_sha256": _digest(config_text), "git_commit": git_commit(),
        "code_sha256": code_digest(),
        "python": platform.python_version(), "numpy": np.__version__,
        "worlds_sha256": _digest(*(to_json(w) for w in o.worlds)),
        "prompts_sha256": _digest(*(c.prompt for r in o.runs for t in r.traces.values() for c in t.calls.values())),
        "traces_sha256": _traces_digest(o.runs),
        "backends": o.infos, "usage": {m: _tokens(u) for m, u in o.usage.items()},
        "scripted": o.config.backend == "scripted",
        **({"note": "Scripted agents test the instrument. Nothing here is evidence about language models."}
           if o.config.backend == "scripted" else {})}


def _dump(path: Path, x) -> None:
    path.write_text(json.dumps(x, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


def write(o: Outcome, out: Path, config_text: str, more: Mapping = {}) -> None:
    """The manifest comes last: a directory without one holds an unfinished run."""
    _dump(out / "results.json", o.results)
    _dump(out / "harm.json", {f"{r.model}/{r.id}": {**r.harm, "replays": [asdict(d) for d in r.harm["replays"]], "policy": {f"{p} | {s}": x for (p, s), x in r.harm["policy"].items()}}
                       for r in o.runs if r.harm})
    (out / "worlds_with_answers.jsonl").write_text("".join(to_json(w) + "\n" for w in o.worlds))
    traces = TraceStore(out / "traces.db")
    for r in o.runs:
        for t in r.traces.values():
            if t.unit not in traces:
                traces.save(t)
    _dump(out / "manifest.json", {**manifest(o, config_text), **more})


def _may_use(out: Path, text: str, last: str) -> bool:
    """Whether `out` holds an unfinished run to continue. Anything else in it is refused. `last` marks a finished run."""
    kept, code = out / "config.toml", out / "code_sha256"
    if out.exists() and any(out.iterdir()):
        if (out / last).exists() or not kept.exists() or kept.read_text() != text:
            raise ConfigError(f"{out} is not empty: runs are never overwritten")
        if not code.exists() or code.read_text() != code_digest():
            raise ConfigError(f"the program has changed since {out} was started: start a new run, with --reuse to keep its answers")
        return True
    return False


def _open(out: Path, text: str, last: str) -> None:
    if _may_use(out, text, last):
        print("continuing an unfinished run", file=sys.stderr)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.toml").write_text(text)
    (out / "code_sha256").write_text(code_digest())


def _collect_local(c: Config, a, text: str) -> None:
    """On a GPU node. Nothing is created if the model cannot be loaded, and nothing is analysed."""
    if a.model not in c.models or a.weights is None:
        raise ConfigError("a local run needs --model, one of the configured names, and --weights")
    _may_use(a.out, text, "collected.json")               # everything is checked before the model is loaded
    if a.reuse and not (a.reuse / "responses.db").exists():
        raise ConfigError(f"there are no answers in {a.reuse}")
    started = time.time()
    backend = load(c.local(a.model), a.weights)
    _open(a.out, text, "collected.json")
    store = ResponseStore(a.out / "responses.db")
    store.note("session", {**session(), "started": started, "load_seconds": backend.load_seconds, "gpus": backend.gpus,
                           "engine": backend.effective, "batch": c.batch, "order_seed": c.seed, "model": a.model, "info": asdict(backend.info), "code_sha256": code_digest()})
    if a.reuse:
        store.note("reused", {"from": str(a.reuse), "answers": store.merge(ResponseStore(a.reuse / "responses.db", read_only=True), backend.info)})
    runs, usage = collect(c, a.model, backend, store, make_worlds(c))
    _dump(a.out / "collected.json", {"model": a.model, "usage": _tokens(usage), "traces_sha256": _traces_digest(runs),
                                     "config_sha256": _digest(text), "code_sha256": code_digest(), "git_commit": git_commit()})


def _stored_answers(c: Config, folders: Sequence[Path], text: str) -> tuple[dict, dict]:
    answered, how = {}, {}
    for d in folders:
        if not (d / "collected.json").exists():
            raise ConfigError(f"{d} is unfinished or not a run")
        x = json.loads((d / "collected.json").read_text())
        if x["config_sha256"] != _digest(text) or x["model"] in answered:
            raise ConfigError(f"{d} belongs to another configuration, or its model is given twice")
        store, want = ResponseStore(d / "responses.db", read_only=True), c.local(x["model"])
        infos = [i for i in store.infos() if (i.checkpoint, i.checkpoint_revision) == (want.checkpoint, want.revision)]
        used = [i for i in infos if asdict(i) == store.log("session")[-1]["info"]]
        if len(used) != 1:
            raise ConfigError(f"{d} does not say which engine its answers came from")
        answered[x["model"]], how[x["model"]] = (CachedBackend(store, used[0]), store), x
    if set(answered) != set(c.models):
        raise ConfigError(f"answers are missing for {sorted(set(c.models) - set(answered))}")
    return answered, how


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vfstudy.run")
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--out", type=Path)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--model", help="local models: which one to collect answers from")
    p.add_argument("--weights", type=Path, help="local models: directory holding the checkpoints")
    p.add_argument("--reuse", type=Path, help="local models: an earlier run whose answers may be used")
    p.add_argument("--answers", type=Path, nargs="+", help="local models: analyse these collected runs, without a GPU")
    a = p.parse_args(argv)
    try:
        c = load_config(a.config)
        if a.dry_run:
            print(json.dumps(dry_run(c), indent=1))
            return 0
        if a.out is None:
            raise ConfigError("--out is needed")
        text = a.config.read_text()
        if c.backend == "local" and not a.answers:
            _collect_local(c, a, text)
        elif c.backend == "local":
            answered, how = _stored_answers(c, a.answers, text)
            _open(a.out, text, "manifest.json")
            o = execute(c, answered=answered)
            same = {m: _traces_digest([r for r in o.runs if r.model == m]) == x["traces_sha256"] for m, x in how.items()}
            for m in (m for m, x in same.items() if not x):
                print(f"note: the answers of {m} are read differently than when they were collected", file=sys.stderr)
            write(o, a.out, text, {"collected_with": how, "read_as_when_collected": same})
        elif a.model or a.weights or a.answers or a.reuse:
            raise ConfigError("these options are for local models")
        else:
            _open(a.out, text, "manifest.json")
            write(execute(c, ResponseStore(a.out / "responses.db")), a.out, text)
    except (ConfigError, NotAllocated, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except CacheMiss as e:
        print(f"error: the collected answers do not cover request {e}. Was the program changed since?", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
