"""Where responses come from. Phase 1B has stored responses and scripted agents only.

A local engine on DeltaAI would implement `Backend`. Nothing here starts one, and no hosted service
is supported.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Mapping, Protocol, Sequence


@dataclass(frozen=True)
class Decoding:
    temperature: float = 0.0
    top_p: float = 1.0
    seed: int = 0
    max_tokens: int = 1500
    output_mode: str = "free"        # free | json_schema. Always recorded, because it can hide format failures
    schema: str = ""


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


@dataclass(frozen=True)
class Request:
    prompt: str
    decoding: Decoding
    tags: Mapping[str, object] = field(default_factory=dict, compare=False)   # bookkeeping, never sent

    def key(self, info: BackendInfo) -> str:
        body = json.dumps([self.prompt, asdict(self.decoding), asdict(info)], sort_keys=True)
        return hashlib.sha256(body.encode()).hexdigest()


@dataclass(frozen=True)
class Response:
    text: str
    finish: str                       # stop | length. An engine failure must raise, and "error" is refused
    prompt_tokens: int = 0
    cached_prompt_tokens: int = 0
    generated_tokens: int = 0
    latency_s: float = 0.0


class Backend(Protocol):
    info: BackendInfo

    def complete_batch(self, requests: Sequence[Request]) -> list[Response]: ...


class CacheMiss(KeyError):
    pass


class ResponseStore:
    """Append-only, content-addressed store of responses. Doubles as the checkpoint of a campaign."""

    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, body TEXT NOT NULL, info TEXT NOT NULL,
                                                  decoding TEXT NOT NULL, prompt TEXT NOT NULL);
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

    def merge(self, other: "ResponseStore") -> int:
        """Take over answers from another shard's store. A key answered twice keeps the first answer."""
        before = self.db.total_changes
        for row in other.db.execute("SELECT key, body, info, decoding, prompt FROM responses ORDER BY key"):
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
    wall_seconds: float = 0.0
    gpu_seconds: float = 0.0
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
              usage: Usage | None = None) -> list[Response]:
    """Answer requests, skipping finished ones and saving after every sub-batch.

    `usage` covers every distinct answer the run rests on, including those stored by an earlier session.
    """
    keys = [r.key(backend.info) for r in requests]
    todo = {k: r for k, r in zip(keys, requests) if store.get(k) is None}
    pending = list(todo.values())
    for i in range(0, len(pending), batch_size):
        part = pending[i:i + batch_size]
        answers = backend.complete_batch(part)
        if len(answers) != len(part):
            raise RuntimeError(f"backend returned {len(answers)} answers for {len(part)} requests")
        if any(a.finish == "error" for a in answers):          # a stored error would be served forever
            raise RuntimeError("the engine reported an error: nothing from this batch was stored")
        for r, a in zip(part, answers):
            store.put(r, backend.info, a)
        store.commit()
    out = [store.get(k) for k in keys]
    if usage is not None:
        for k, r, a in zip(keys, requests, out):
            usage.add_once(k, a, str(r.tags.get("stage", "")))
    return out


def shard(world_ids: Sequence[str], index: int, count: int) -> list[str]:
    """Deterministic split of worlds, for independent array jobs. Shared steps of one world stay together."""
    where = lambda w: int(hashlib.sha256(w.encode()).hexdigest(), 16) % count
    return sorted(w for w in world_ids if where(w) == index)
