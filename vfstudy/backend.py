"""Where responses come from: scripted agents, stored responses, or a local engine (`local.py`).

Nothing here starts an engine, and no hosted service is supported.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Protocol, Sequence


@dataclass(frozen=True)
class Decoding:
    temperature: float = 0.0
    top_p: float = 1.0
    seed: int = 0
    max_tokens: int = 1500
    output_mode: str = "free"        # free | json_schema. Always recorded, because it can hide format failures
    schema: str = ""
    top_k: int = -1                  # -1: no limit


@dataclass(frozen=True)
class BackendInfo:
    """Everything needed to say exactly what produced a response."""
    checkpoint: str
    checkpoint_revision: str
    tokenizer_revision: str
    engine: str
    engine_version: str
    precision: str
    quantization: str
    template: str = ""                # hash of the chat template and its settings
    settings: str = ""                # engine settings that can change an answer


@dataclass(frozen=True)
class Request:
    prompt: str
    decoding: Decoding
    tags: Mapping[str, object] = field(default_factory=dict, compare=False)   # bookkeeping, never sent

    def key(self, info: BackendInfo) -> str:
        known = {k: v for k, v in asdict(info).items() if v != ""}
        how = {k: v for k, v in asdict(self.decoding).items() if (k, v) != ("top_k", -1)}      # answers from before it existed
        body = json.dumps([self.prompt, how, known], sort_keys=True)
        return hashlib.sha256(body.encode()).hexdigest()


@dataclass(frozen=True)
class Response:
    text: str
    finish: str                       # stop | length. An engine failure must raise, and "error" is refused
    prompt_tokens: int = 0
    cached_prompt_tokens: int = 0
    generated_tokens: int = 0
    detail: Mapping[str, object] = field(default_factory=dict)   # exact input and raw output of a real engine


class Backend(Protocol):
    info: BackendInfo

    def complete_batch(self, requests: Sequence[Request]) -> list[Response]: ...


class CacheMiss(KeyError):
    pass


class ResponseStore:
    """Append-only, content-addressed store of responses. Doubles as the checkpoint of a campaign.

    A log beside the answers holds what happened: engine sessions, timed batches and failures.
    """

    def __init__(self, path: Path | str, read_only: bool = False):
        self.db = sqlite3.connect(f"{Path(path).absolute().as_uri()}?mode=ro", uri=True) if read_only else sqlite3.connect(path)
        if read_only:
            return
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, body TEXT NOT NULL, info TEXT NOT NULL,
                                                  decoding TEXT NOT NULL, prompt TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS log (n INTEGER PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS log_no_update BEFORE UPDATE ON log
                BEGIN SELECT RAISE(ABORT, 'append only'); END;
            CREATE TRIGGER IF NOT EXISTS log_no_delete BEFORE DELETE ON log
                BEGIN SELECT RAISE(ABORT, 'append only'); END;
            CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON responses
                BEGIN SELECT RAISE(ABORT, 'append only'); END;
            CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON responses
                BEGIN SELECT RAISE(ABORT, 'append only'); END;""")

    def get(self, key: str) -> Response | None:
        row = self.db.execute("SELECT body FROM responses WHERE key=?", (key,)).fetchone()
        return Response(**json.loads(row[0])) if row else None

    def put(self, request: Request, info: BackendInfo, response: Response) -> None:
        self.db.execute("INSERT INTO responses VALUES (?,?,?,?,?)", (
            request.key(info), json.dumps(asdict(response)), json.dumps(asdict(info)),
            json.dumps(asdict(request.decoding)), request.prompt))

    def note(self, kind: str, body: Mapping) -> None:
        self.db.execute("INSERT INTO log (kind, body) VALUES (?,?)", (kind, json.dumps(body, sort_keys=True)))
        self.db.commit()

    def log(self, kind: str) -> list[dict]:
        return [json.loads(b) for b, in self.db.execute("SELECT body FROM log WHERE kind=? ORDER BY n", (kind,))]

    def infos(self) -> list[BackendInfo]:
        """Everything that has produced an answer in this store."""
        return [BackendInfo(**json.loads(i)) for i, in self.db.execute("SELECT DISTINCT info FROM responses ORDER BY info")]

    def answers(self, info: BackendInfo) -> list[tuple[str, Response]]:
        rows = self.db.execute("SELECT key, body FROM responses WHERE info=? ORDER BY key", (json.dumps(asdict(info)),))
        return [(k, Response(**json.loads(b))) for k, b in rows]

    def merge(self, other: "ResponseStore", info: BackendInfo | None = None) -> int:
        """Take over answers from another store, or only those `info` produced. A key answered twice keeps the first answer."""
        wanted = json.dumps(asdict(info)) if info else None
        before = self.db.total_changes
        for row in other.db.execute("SELECT key, body, info, decoding, prompt FROM responses ORDER BY key"):
            if wanted in (None, row[2]):
                self.db.execute("INSERT OR IGNORE INTO responses VALUES (?,?,?,?,?)", row)
        self.db.commit()
        return self.db.total_changes - before

    def commit(self) -> None:
        self.db.commit()


class CachedBackend:
    def __init__(self, store: ResponseStore, info: BackendInfo):
        self.store, self.info = store, info

    def complete_batch(self, requests: Sequence[Request]) -> list[Response]:
        out = []
        for r in requests:
            found = self.store.get(r.key(self.info))
            if found is None:
                raise CacheMiss(r.key(self.info))
            out.append(found)
        return out


@dataclass
class Usage:
    requests: int = 0
    prompt_tokens: int = 0
    cached_prompt_tokens: int = 0
    generated_tokens: int = 0
    truncated: int = 0
    wall_seconds: float = field(default=0.0, compare=False)
    gpu_seconds: float = field(default=0.0, compare=False)
    by_step: dict = field(default_factory=dict)      # step -> [requests, prompt tokens, generated tokens]

    def __post_init__(self):
        self._counted: set[str] = set()              # answers already included

    def add_once(self, key: str, r: Response, step: str = "") -> None:
        if key not in self._counted:
            self._counted.add(key)
            self.add(r, step)

    def add(self, r: Response, step: str = "") -> None:
        self.requests += 1
        self.prompt_tokens += r.prompt_tokens
        self.cached_prompt_tokens += r.cached_prompt_tokens
        self.generated_tokens += r.generated_tokens
        self.truncated += r.finish == "length"
        mine = self.by_step.setdefault(step, [0, 0, 0])
        for i, x in enumerate((1, r.prompt_tokens, r.generated_tokens)):
            mine[i] += x

    def add_wall(self, seconds: float, gpus: int) -> None:
        self.wall_seconds += seconds
        self.gpu_seconds += seconds * gpus

    @property
    def gpu_hours(self) -> float:
        return self.gpu_seconds / 3600

    @property
    def generated_per_second(self) -> float:
        return self.generated_tokens / self.wall_seconds if self.wall_seconds else 0.0


def run_batch(requests: Sequence[Request], backend: Backend, store: ResponseStore, batch_size: int = 4096,
              usage: Usage | None = None, clock: Callable[[], float] = time.monotonic) -> list[Response]:
    """Answer requests, skipping finished ones and saving after every sub-batch.

    Good answers are kept even if others in the sub-batch failed. A failure is logged and stops the run: it is
    never stored as an answer, because it would then be served forever, and never retried in silence.
    `usage` covers every distinct answer the run rests on, including those stored by an earlier session.
    """
    keys = [r.key(backend.info) for r in requests]
    pending = list({k: r for k, r in zip(keys, requests) if store.get(k) is None}.items())
    gpus = getattr(backend, "gpus", 0)
    for i in range(0, len(pending), batch_size):
        part = pending[i:i + batch_size]
        start = clock()
        try:
            answers = backend.complete_batch([r for _, r in part])
            if len(answers) != len(part):
                raise RuntimeError(f"backend returned {len(answers)} answers for {len(part)} requests")
        except CacheMiss:                     # a question about stored answers, not a failure of an engine
            raise
        except Exception as e:
            store.note("failure", {"error": f"{type(e).__name__}: {e}", "requests": len(part), "seconds": clock() - start, "gpus": gpus})
            raise
        seconds, failed = clock() - start, []
        for (k, r), a in zip(part, answers):
            if a.finish in ("stop", "length"):
                store.put(r, backend.info, a)
            else:
                failed.append((k, r, a))
        good = [a for a in answers if a.finish in ("stop", "length")]
        # The order sent, since greedy answers can depend on it. `limit` is the most requests sent at once.
        store.note("batch", {"keys": [k for k, _ in part], "limit": batch_size, "requests": len(part), "seconds": seconds, "gpus": gpus,
                             **{x: sum(getattr(a, x) for a in good) for x in ("prompt_tokens", "cached_prompt_tokens", "generated_tokens")}})
        if usage is not None:
            usage.add_wall(seconds, gpus)
        for k, r, a in failed:
            store.note("failure", {"key": k, "finish": a.finish, "detail": dict(a.detail), "prompt": r.prompt})
        if failed:
            raise RuntimeError(f"the engine failed on {len(failed)} of {len(part)} requests. The other answers are stored")
    out = [store.get(k) for k in keys]
    if usage is not None:
        for k, r, a in zip(keys, requests, out):
            usage.add_once(k, a, str(r.tags.get("stage", "")))
    return out


def shard(world_ids: Sequence[str], index: int, count: int) -> list[str]:
    """Deterministic split of worlds, for independent array jobs. Shared steps of one world stay together."""
    where = lambda w: int(hashlib.sha256(w.encode()).hexdigest(), 16) % count
    return sorted(w for w in world_ids if where(w) == index)
