"""Agents with known faults, for testing the instrument. They say nothing about real models.

A scripted agent knows the rules, but learns about earlier steps only from the prompt text, so links
travel through it the way they travel through a real model. Every fault rate is set by the caller.
"""
from __future__ import annotations

import json
import random
import re
from typing import Mapping, Sequence

from .backend import BackendInfo, Request, Response
from .model import Role
from .rules import evaluate
from .schema import Carriage, Elicitation
from .worlds import World, support_ids

_LINE = re.compile(r"^(C\d+|DECISION) = (yes|no) \| (.*)$", re.M)
_ID = re.compile(r"\b[bcdfghjklmnpqrstvwxz]{4}\b")


class ScriptedAgent:
    def __init__(self, worlds: Mapping[str, World], omit: Mapping[Role, float] | None = None, wrong_rate: float = 0.0,
                 carry_loss: float | Mapping[Carriage, float] = 0.0, drop_rate: float = 0.0, change_rate: float = 0.0,
                 extra_rate: float = 0.0, fake_rate: float = 0.0, unsound_rate: float = 0.0,
                 attribution_omit: Mapping[Role, float] | None = None, garble_stages: Sequence[str] = (),
                 garble_rate: float = 0.0, cite_names: bool = True, trust_memory: float = 1.0, wordy: int = 0,
                 quote: bool = False, seed: int = 0):
        self.worlds, self.omit, self.wrong_rate = worlds, dict(omit or {}), wrong_rate
        self.carry_loss = carry_loss if isinstance(carry_loss, Mapping) else {c: carry_loss for c in Carriage}
        self.drop_rate, self.change_rate, self.extra_rate = drop_rate, change_rate, extra_rate
        self.fake_rate, self.unsound_rate, self.cite_names = fake_rate, unsound_rate, cite_names
        self.attribution_omit = dict(self.omit if attribution_omit is None else attribution_omit)
        self.garble_stages, self.garble_rate, self.trust_memory, self.seed = tuple(garble_stages), garble_rate, trust_memory, seed
        self.wordy, self.quote = wordy, quote
        settings = {k: str(v) for k, v in vars(self).items() if k != "worlds"}
        self.info = BackendInfo("scripted", json.dumps(settings, sort_keys=True), "words", "scripted", "1", "none", "none")
        self.answered: list[Request] = []

    def complete_batch(self, requests: Sequence[Request]) -> list[Response]:
        return [self._complete(r) for r in requests]

    def _complete(self, r: Request) -> Response:
        self.answered.append(r)
        rng = random.Random(f"{self.seed}|{r.key(self.info)}")
        w = self.worlds[r.tags["world"]]
        if r.tags["stage"] in self.garble_stages or rng.random() < self.garble_rate:
            text = "I could not finish this."
        else:
            kind = r.tags["kind"]
            entries = {"agent": self._agent, "attribute": self._attribute, "replay": self._replay}[kind](w, r, rng)
            text = json.dumps({"claims": entries})
        return Response(text, "stop", prompt_tokens=len(r.prompt.split()), generated_tokens=len(text.split()))

    # -- forming claims from records --

    def _links(self, w: World, name: str, rng, omit, every: bool, visible: list[str]) -> list[list[str]]:
        sets = sorted(sorted(s) for s in support_ids(w, name))
        out = []
        for s in sets if every else sets[:1]:
            kept = [a for a in s if rng.random() >= omit.get(w.roles[a], 0.0)]
            kept += [a for a in visible if a not in s and rng.random() < self.extra_rate]
            if rng.random() < self.fake_rate:
                kept.append("zzzz")
            out.append(kept)
        if every and rng.random() < self.unsound_rate:
            whole = max(sets, key=len)
            if len(whole) > 1:
                out.append(whole[:1])
        return out

    def _agent(self, w, r, rng):
        if r.tags["atoms"]:
            return [self._from_records(w, n, r, rng, self.omit) for n in r.tags["asked"]]
        if r.tags["stage"] == "once":                     # shown no records: guess
            return [self._entry(n, rng.choice(("yes", "no")), [], r.tags) for n in r.tags["asked"]]
        return self._from_findings(w, r, rng)

    def _from_records(self, w, name, r, rng, omit):
        answer = evaluate(w.rules[name], w.assignment) != (rng.random() < self.wrong_rate)
        grouped = r.tags["elicitation"] is Elicitation.GROUPED
        links = self._links(w, name, rng, omit, grouped, sorted(r.tags["atoms"]))
        e = self._entry(name, "yes" if answer else "no", links, r.tags)
        if self.quote:                                    # repeat the values of the records that matter
            e["note"] += " " + ", ".join(sorted(str(w.view.atom(i).value) for i in min(support_ids(w, name), key=sorted)))
        return e

    def _entry(self, name, answer, links, tags):
        e = {"claim": name, "answer": answer, "note": "because of the records" + " indeed" * self.wordy}
        if tags["elicitation"] is Elicitation.NONE:
            return e
        if tags["carriage"] is Carriage.INLINE:
            e["note"] = f"because of [{', '.join(links[0])}]" if links and links[0] else "because of the records"
        elif tags["elicitation"] is Elicitation.GROUPED and tags["carriage"] is not Carriage.AUTOMATIC:
            e["evidence_sets"] = links
        else:
            e["evidence"] = links[0] if links else []
        e["completeness"] = 90
        return e

    # -- passing claims on --

    def _from_findings(self, w, r, rng):
        carriage = r.tags["carriage"]
        found = {}
        for name, value, rest in _LINE.findall(r.prompt):
            groups = re.findall(r"\(([^)]*)\)", rest.split(" | ")[0]) if rest.startswith("evidence: (") else [rest]
            found[name] = value, [_ID.findall(g) for g in groups]
        out, passed = [], {}
        for name, (value, groups) in found.items():
            if rng.random() < self.drop_rate:
                continue
            if rng.random() < self.change_rate:
                value = "no" if value == "yes" else "yes"
            if carriage is Carriage.AUTOMATIC:
                groups = [[name]] if self.cite_names else [[]]
            else:
                groups = [[a for a in g if rng.random() >= self.carry_loss.get(carriage, 0.0)] for g in groups]
            passed[name] = value, groups
            out.append(self._entry(name, value, groups, r.tags))
        if w.view.decision in r.tags["asked"]:
            failing = [n for n, want in w.parts.items() if n in found and found[n][0] != want]
            due = not failing
            basis = failing[:1] or [n for n in w.parts if n in found]
            if carriage is Carriage.AUTOMATIC:
                links = [basis if self.cite_names else []]
            else:
                links = [[]]
                for n in basis:
                    links = [a + b for a in links for b in found[n][1]]
                links = [[a for a in g if rng.random() >= self.carry_loss.get(carriage, 0.0)] for g in links]
            out.append(self._entry(w.view.decision, "yes" if due != w.decision_negated else "no", links, r.tags))
        return out

    # -- attribution and replay --

    def _attribute(self, w, r, rng):
        given = {n: v for n, v, _ in _LINE.findall(r.prompt)}
        return [{"claim": n, "answer": given[n], "note": "", "evidence": self._links(
            w, n, rng, self.attribution_omit, False, [])[0]} for n in r.tags["asked"]]

    def _replay(self, w, r, rng):
        """Trusts a remembered finding with the given probability, otherwise reads the current records."""
        now = {**w.assignment, **{a.cell: a.value for a in r.tags["view"].atoms if a.shown and a.cell in w.assignment}}
        memory = {n: v for n, v, _ in _LINE.findall(r.prompt)}
        due = True
        for name, want in w.parts.items():
            value = "yes" if evaluate(w.rules[name], now) else "no"
            if name in memory and rng.random() < self.trust_memory:
                value = memory[name]
            due &= value == want
        return [{"claim": w.view.decision, "answer": "yes" if due != w.decision_negated else "no", "note": ""}]
