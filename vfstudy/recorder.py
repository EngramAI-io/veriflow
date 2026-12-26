"""Records what every model call saw and wrote, and follows links back to source records.

Prompts can only be built through ContextBuilder, so nothing reaches a model unrecorded. Observed,
declared and attributed links are kept apart. This module knows nothing about what was required.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path
from typing import Iterable, Sequence

from .backend import Decoding, Request, Response
from .model import Atom, TaskView
from .schema import answer_schema

_WORD = re.compile(r"[A-Za-z0-9]+")
_MAX_GROUPS = 5000


class _TooMany(Exception):
    pass
KINDS = ("declared", "attributed")


@dataclass(frozen=True)
class Artifact:
    """One claim as stated in one call."""
    id: str
    call: str
    stage: str
    claim: str
    value: str
    note: str
    completeness: int | None = None


@dataclass(frozen=True)
class Call:
    id: str
    stage: str
    prompt: str
    output: str
    finish: str
    atoms: tuple[str, ...]
    retrieved: tuple[str, ...]          # in scope but not in the prompt
    artifacts: tuple[str, ...]
    status: str = ""
    faults: tuple[int, int, int, int] = (0, 0, 0, 0)    # unknown names, invalid entries, malformed and tidied references
    normalized: tuple[tuple[str, str], ...] = ()        # (as written, short name). The output itself stays as it came
    missing: tuple[str, ...] = ()                       # claims asked for that could not be read


class ContextBuilder:
    """Assembles a prompt and remembers exactly which evidence and artifacts went into it."""

    def __init__(self, view: TaskView):
        self.view, self.parts = view, []
        self._atoms: list[str] = []
        self._retrieved: list[str] = []
        self._artifacts: list[str] = []

    def instruction(self, text: str) -> "ContextBuilder":
        words = set(_WORD.findall(text))
        for a in self.view.atoms:
            if a.id in words or a.line in text:
                raise ValueError(f"instruction text contains evidence {a.id}")
        self.parts.append(text)
        return self

    def atoms(self, atoms: Iterable[Atom], retrieved: Iterable[str] = ()) -> "ContextBuilder":
        for a in atoms:
            if not a.shown:
                raise ValueError(f"{a.id} is not available for display")
            self._atoms.append(a.id)
            self.parts.append(a.line)
        self._retrieved += list(retrieved)
        return self

    def artifact(self, artifact: Artifact, line: str) -> "ContextBuilder":
        """A finding may quote a record its author saw. That is the author's choice, so it is passed on as written."""
        self._artifacts.append(artifact.id)
        self.parts.append(line)
        return self

    def build(self, decoding: Decoding, **tags) -> Request:
        if decoding.output_mode == "json_schema":
            decoding = replace(decoding, schema=answer_schema(tags["asked"], tags["elicitation"], tags["carriage"]))
        return Request("\n".join(self.parts), decoding, dict(
            tags, atoms=tuple(self._atoms), retrieved=tuple(self._retrieved), artifacts=tuple(self._artifacts)))


class Trace:
    """Everything one agent chain did in one world."""

    def __init__(self, view: TaskView, unit: str, harness_carries: bool = False):
        self.view, self.unit = view, unit
        self.harness_carries = harness_carries      # automatic carriage: links of restated claims are kept for them
        self.calls: dict[str, Call] = {}
        self.artifacts: dict[str, Artifact] = {}
        self._links: dict[tuple[str, str], tuple[frozenset[str], ...]] = {}
        self._siblings: dict[str, dict[str, str]] = {}
        self._visible: dict[str, frozenset[str]] = {}
        self.flattened: set[str] = set()            # claims whose many alternatives had to be read as one group
        self._cache: dict = {}

    # -- writing --

    def record(self, stage: str, request: Request, response: Response, status: str = "",
               faults: tuple[int, int, int, int] = (0, 0, 0, 0), normalized: tuple[tuple[str, str], ...] = (),
               missing: tuple[str, ...] = ()) -> str:
        call_id = f"{self.unit}/{stage}"
        if call_id in self.calls:
            raise ValueError(f"{call_id} already recorded")
        t = request.tags
        self._put_call(Call(call_id, stage, request.prompt, response.text, response.finish, tuple(t["atoms"]),
                            tuple(t["retrieved"]), tuple(t["artifacts"]), status, faults, normalized, missing))
        return call_id

    def _put_call(self, call: Call) -> None:
        missing = [a for a in call.artifacts if a not in self.artifacts]
        if missing:
            raise ValueError(f"unknown artifacts in prompt: {missing}")
        self.calls[call.id] = call
        self._siblings[call.id] = {}
        words = {x.lower() for x in _WORD.findall(call.prompt)}           # an author may write a record's name in capitals
        self._visible[call.id] = frozenset(a.id for a in self.view.atoms if a.id in words)

    def add_artifact(self, call_id: str, claim: str, value: str, note: str, groups: Sequence[Iterable[str]],
                     completeness: int | None = None) -> Artifact:
        call = self.calls[call_id]
        a = Artifact(f"{call_id}/{claim}", call_id, call.stage, claim, value, note, completeness)
        if a.id in self.artifacts:
            raise ValueError(f"{a.id} already recorded")
        self.artifacts[a.id] = a
        self._siblings[call_id][claim] = a.id
        self._links[a.id, "declared"] = tuple(frozenset(g) for g in groups)
        self._cache.clear()
        return a

    def add_links(self, artifact_id: str, groups: Sequence[Iterable[str]], kind: str) -> None:
        if kind not in KINDS or artifact_id not in self.artifacts:
            raise ValueError("unknown artifact or kind of link")
        if (artifact_id, kind) in self._links:
            raise ValueError(f"{kind} links of {artifact_id} already recorded")
        self._links[artifact_id, kind] = tuple(frozenset(g) for g in groups)
        self._cache.clear()

    # -- what was seen --

    def _seen(self, artifact_id: str, transitive: bool, field: str) -> frozenset[str]:
        key = (field, artifact_id, transitive)
        if key not in self._cache:
            call = self.calls[self.artifacts[artifact_id].call]
            out = set(call.atoms) | (set(call.retrieved) if field == "scope" else set())
            if transitive:
                for parent in call.artifacts:
                    out |= self._seen(parent, True, field)
            self._cache[key] = frozenset(out)
        return self._cache[key]

    def observed(self, artifact_id: str, transitive: bool = True) -> frozenset[str]:
        """Records that were in a prompt leading to this artifact."""
        return self._seen(artifact_id, transitive, "observed")

    def in_scope(self, artifact_id: str) -> frozenset[str]:
        """Records retrieved on the way to this artifact, whether or not a prompt contained them."""
        return self._seen(artifact_id, True, "scope")

    def memo(self, key, compute):
        """Remember something derived from this trace. Forgotten whenever the trace grows."""
        if key not in self._cache:
            self._cache[key] = compute()
        return self._cache[key]

    # -- what was declared --

    def raw(self, artifact_id: str, kind: str = "declared") -> tuple[frozenset[str], ...]:
        """References exactly as written."""
        return self._links.get((artifact_id, kind), ())

    def has(self, artifact_id: str, kind: str) -> bool:
        return (artifact_id, kind) in self._links

    def _resolve(self, artifact_id: str, ref: str):
        """('atom', id), ('artifact', id), ('nothing', None) or None if the reference was never visible.

        A restated claim has only the identifiers written with it. If it could borrow links by citing
        an earlier claim, a lost identifier could never be seen.
        """
        call = self.calls[self.artifacts[artifact_id].call]
        if ref in self._visible[call.id]:
            return "atom", ref
        claim = self.artifacts[artifact_id].claim
        known = {self.artifacts[p].claim for p in call.artifacts}
        if claim in known and not self.harness_carries:
            return ("nothing", None) if ref in known or ref in self._siblings[call.id] else None
        for parent in call.artifacts:
            if self.artifacts[parent].claim == ref:
                return "artifact", parent
        sibling = self._siblings[call.id].get(ref)
        if sibling == artifact_id:
            return "nothing", None
        return ("artifact", sibling) if sibling else None

    def fabricated(self, artifact_id: str, kind: str = "declared") -> frozenset[str]:
        return frozenset(r for g in self.raw(artifact_id, kind) for r in g if self._resolve(artifact_id, r) is None)

    def groups(self, artifact_id: str, kind: str = "declared") -> frozenset[frozenset[str]]:
        """Declared alternatives as sets of source records, followed through cited artifacts.

        A reference to an artifact stands for that artifact's own declared alternatives. References
        that were never visible, and references to oneself, add nothing. A group left with no real
        record stays as an empty group: the agent claimed an alternative it did not back up.
        """
        key = ("groups", kind, artifact_id)
        if key not in self._cache:
            self._solve(self.artifacts[artifact_id].call, kind)
        return self._cache[key]

    def _solve(self, call_id: str, kind: str) -> None:
        """Claims in one answer may cite each other, so they are solved together."""
        own = list(self._siblings[call_id].values())
        fixed: dict[str, frozenset] = {}
        wanted = {a: [[self._resolve(a, r) for r in sorted(g)] for g in self.raw(a, kind)] for a in own}

        def value(target, current):
            if target in wanted:
                return current[target] if wanted[target] else frozenset({frozenset()})
            return self.groups(target, kind) or frozenset({frozenset()})

        def least(fixed):
            current = {a: fixed.get(a, frozenset()) for a in own}
            while True:
                after = {}
                for a in own:
                    found = set(current[a])
                    if a not in fixed:
                        for group in wanted[a]:
                            families = [[frozenset({x})] if how == "atom" else value(x, current)
                                        for how, x in filter(None, group) if how != "nothing"]
                            built = {frozenset()}
                            for family in families:                # step by step, so that a flood is noticed early
                                built = {x | y for x, y in product(built, family)}
                                if len(built) > _MAX_GROUPS:
                                    raise _TooMany(a)
                            found |= built
                            if len(found) > _MAX_GROUPS:
                                raise _TooMany(a)
                    after[a] = frozenset(found)
                if after == current:
                    return current
                current = after

        def bounded():
            while True:
                try:
                    return least(fixed)
                except _TooMany as e:      # combining alternatives of alternatives can explode: read this claim's as one group
                    a, = e.args
                    fixed[a] = frozenset({self._mentioned(a, wanted, kind)})
                    self.flattened.add(a)

        solved = bounded()
        stuck = [a for a in own if wanted[a] and not solved[a]]
        circular = [a for a in stuck if self._reach(a, a, wanted)]
        for a in circular:                 # pure circles: everything they mention, as one group
            fixed[a] = frozenset({self._mentioned(a, wanted, kind)})
        if circular:
            solved = bounded()
        for a in own:
            self._cache["groups", kind, a] = solved[a]

    def _reach(self, start, goal, wanted) -> bool:
        seen, stack = set(), [start]
        while stack:
            for group in wanted[stack.pop()]:
                for how, x in filter(None, group):
                    if how == "artifact" and x in wanted and x not in seen:
                        if x == goal:
                            return True
                        seen.add(x)
                        stack.append(x)
        return False

    def _mentioned(self, start, wanted, kind) -> frozenset[str]:
        atoms, seen, stack = set(), {start}, [start]
        while stack:
            for group in wanted[stack.pop()]:
                for how, x in filter(None, group):
                    if how == "atom":
                        atoms.add(x)
                    elif how == "artifact" and x not in wanted:
                        atoms |= set().union(*self.groups(x, kind))
                    elif how == "artifact" and x not in seen:
                        seen.add(x)
                        stack.append(x)
        return frozenset(atoms)

    def cited(self, artifact_id: str, kind: str = "declared") -> frozenset[str]:
        """Other artifacts this one cites directly."""
        found = (self._resolve(artifact_id, r) for g in self.raw(artifact_id, kind) for r in g)
        return frozenset(x for how, x in filter(None, found) if how == "artifact")

    def declared(self, artifact_id: str, kind: str = "declared") -> frozenset[str]:
        """All records in any declared alternative."""
        return frozenset().union(*self.groups(artifact_id, kind))

    def at(self, stage: str, claim: str) -> Artifact | None:
        return self.artifacts.get(f"{self.unit}/{stage}/{claim}")

    def digest(self) -> str:
        body = json.dumps([[vars(c) for c in self.calls.values()], [vars(a) for a in self.artifacts.values()],
                           [[*k, [sorted(g) for g in v]] for k, v in sorted(self._links.items())]], sort_keys=True)
        return hashlib.sha256(body.encode()).hexdigest()


class TraceStore:
    """Append-only SQLite file holding many traces."""

    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(path)
        script = """
            CREATE TABLE IF NOT EXISTS units (unit TEXT PRIMARY KEY, harness_carries INTEGER);
            CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY, unit TEXT, n INTEGER, stage TEXT, prompt TEXT,
                output TEXT, finish TEXT, atoms TEXT, retrieved TEXT, artifacts TEXT, status TEXT, faults TEXT,
                normalized TEXT, missing TEXT);
            CREATE TABLE IF NOT EXISTS artifacts (id TEXT PRIMARY KEY, unit TEXT, n INTEGER, call TEXT, stage TEXT,
                claim TEXT, value TEXT, note TEXT, completeness INTEGER);
            CREATE TABLE IF NOT EXISTS links (artifact TEXT, kind TEXT, unit TEXT, groups TEXT, PRIMARY KEY (artifact, kind));"""
        for table in ("units", "calls", "artifacts", "links"):
            for verb in ("UPDATE", "DELETE"):
                script += (f"CREATE TRIGGER IF NOT EXISTS {table}_{verb} BEFORE {verb} ON {table} "
                           "BEGIN SELECT RAISE(ABORT, 'append only'); END;")
        self.db.executescript(script)

    def save(self, t: Trace) -> None:
        with self.db:
            self.db.execute("INSERT INTO units VALUES (?,?)", (t.unit, t.harness_carries))
            for n, c in enumerate(t.calls.values()):
                self.db.execute("INSERT INTO calls VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                    c.id, t.unit, n, c.stage, c.prompt, c.output, c.finish, json.dumps(c.atoms), json.dumps(c.retrieved),
                    json.dumps(c.artifacts), c.status, json.dumps(c.faults), json.dumps(c.normalized), json.dumps(c.missing)))
            for n, a in enumerate(t.artifacts.values()):
                self.db.execute("INSERT INTO artifacts VALUES (?,?,?,?,?,?,?,?,?)",
                                (a.id, t.unit, n, a.call, a.stage, a.claim, a.value, a.note, a.completeness))
            for (artifact, kind), groups in t._links.items():
                self.db.execute("INSERT INTO links VALUES (?,?,?,?)",
                                (artifact, kind, t.unit, json.dumps([sorted(g) for g in groups])))

    def load(self, unit: str, view: TaskView) -> Trace:
        flag = self.db.execute("SELECT harness_carries FROM units WHERE unit=?", (unit,)).fetchone()
        if flag is None:
            raise KeyError(unit)
        t = Trace(view, unit, bool(flag[0]))
        rows = self.db.execute("SELECT id, stage, prompt, output, finish, atoms, retrieved, artifacts, status, faults, normalized, missing "
                               "FROM calls WHERE unit=? ORDER BY n", (unit,)).fetchall()
        artifacts = self.db.execute("SELECT id, call, stage, claim, value, note, completeness FROM artifacts "
                                    "WHERE unit=? ORDER BY n", (unit,)).fetchall()
        for a in artifacts:
            t.artifacts[a[0]] = Artifact(*a)
        for r in rows:
            t._put_call(Call(*r[:5], *(tuple(json.loads(x)) for x in r[5:8]), r[8], tuple(json.loads(r[9])),
                              tuple(map(tuple, json.loads(r[10]))), tuple(json.loads(r[11]))))
        for a in t.artifacts.values():
            t._siblings[a.call][a.claim] = a.id
        for artifact, kind, groups in self.db.execute("SELECT artifact, kind, groups FROM links WHERE unit=?", (unit,)):
            t._links[artifact, kind] = tuple(frozenset(g) for g in json.loads(groups))
        return t

    def units(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT unit FROM units ORDER BY unit")]

    def __contains__(self, unit: str) -> bool:
        return self.db.execute("SELECT 1 FROM units WHERE unit=?", (unit,)).fetchone() is not None
