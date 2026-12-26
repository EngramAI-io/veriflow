"""The fixed experimental pipeline. Three shapes, no planning, no tools, no retries.

Each shape is a generator that yields requests and receives responses, so many of them can advance
in lockstep and every step can be answered as one batch.
"""
from __future__ import annotations

import random
from typing import Generator, Iterable, Sequence, TypeVar

from .backend import Backend, Decoding, Request, Response, ResponseStore, Usage, run_batch
from .model import TaskView
from .recorder import Artifact, ContextBuilder, Trace
from .schema import CLAIM_WORDS, INTRO, Carriage, Elicitation, claim_line, output_instructions, parse, question_line

T = TypeVar("T")
Unit = Generator[Request, Response, T]


def opening(view: TaskView) -> ContextBuilder:
    """The part every prompt about a world shares."""
    return (ContextBuilder(view).instruction(INTRO)
            .instruction(f"Fields and their possible values:\n{view.dictionary}")
            .instruction(f"Policy:\n{view.policy_text}"))


def questions(view: TaskView, names: Sequence[str]) -> str:
    lines = question_lines(view, names)
    return "\n".join(["Decide whether each of these is so:", *(f"- {lines[n]}" for n in names)])


def question_lines(view: TaskView, names: Sequence[str]) -> dict[str, str]:
    title = {c.name: c.statement for c in view.claims}
    return {n: question_line(n, title[n]) for n in names}


def _finish(trace: Trace, stage: str, builder: ContextBuilder, asked, elicitation, carriage, decoding,
            wording=0, words=CLAIM_WORDS) -> Unit[list[Artifact]]:
    builder.instruction(questions(trace.view, asked)).instruction(output_instructions(elicitation, carriage, wording, words))
    lines = question_lines(trace.view, asked)
    request = builder.build(decoding, stage=stage, asked=tuple(asked), lines=lines, elicitation=elicitation, carriage=carriage,
                            world=trace.view.world_id, kind="agent")
    response = yield request
    known = frozenset(a.id for a in trace.view.atoms)
    if carriage is Carriage.AUTOMATIC:                # names of findings, always as one flat list
        parsed = parse(response.text, tuple(asked), Elicitation.FLAT, Carriage.STRUCTURED, response.finish, known, lines)
    else:
        parsed = parse(response.text, tuple(asked), elicitation, carriage, response.finish, known, lines)
    call = trace.record(stage, request, response, parsed.status,
                        (len(parsed.unmapped), parsed.invalid, parsed.bad_refs, parsed.tidied), parsed.normalized, parsed.missing)
    shown = {trace.artifacts[a].claim: trace.artifacts[a] for a in trace.calls[call].artifacts}
    out = []
    for c in parsed.claims:
        groups = c.groups
        before = shown.get(c.name)
        if carriage is Carriage.AUTOMATIC and before is not None and before.value == c.value:
            groups = (frozenset({c.name}),)           # unchanged claim: the harness keeps its stored links
        out.append(trace.add_artifact(call, c.name, c.value, c.note, groups, c.completeness))
    return out


def one_call(view: TaskView, unit: str, elicitation: Elicitation, wording: int = 0, words: int = CLAIM_WORDS,
             decoding: Decoding = Decoding(), records: bool = True) -> Unit[Trace]:
    """T0: all records at once, every claim and the decision in one answer. Without records it is a guessing control."""
    trace = Trace(view, unit)
    builder = opening(view).instruction("Records:")
    if records:
        builder.atoms(view.shown(), retrieved=[a.id for a in view.atoms if not a.shown])
    else:
        builder.instruction("(none available)\nGive your best guess for each question.")
    yield from _finish(trace, "once", builder, [c.name for c in view.claims], elicitation, Carriage.STRUCTURED,
                       decoding, wording, words)
    return trace


def chain(view: TaskView, unit: str, carriage: Carriage, elicitation: Elicitation, handoff: bool = True,
          wording: int = 0, words: int = CLAIM_WORDS, decoding: Decoding = Decoding()) -> Unit[Trace]:
    """T2: two memory writes, a handoff, a decision. T1 leaves out the handoff."""
    trace = Trace(view, unit, harness_carries=carriage is Carriage.AUTOMATIC)
    writing = Carriage.STRUCTURED if carriage is Carriage.AUTOMATIC else carriage
    claims = [c for c in view.claims if c.batch is not None]
    memory: list[Artifact] = []
    for b in (0, 1):
        builder = (opening(view).instruction("Records:")
                   .atoms(view.shown(b), retrieved=[a.id for a in view.atoms if a.batch == b and not a.shown])
                   .instruction("Your findings will be stored and read later by someone who cannot see these records."))
        memory += yield from _finish(trace, f"write{b}", builder, [c.name for c in claims if c.batch == b],
                                     elicitation, writing, decoding, wording, words)
    # Only findings that arrived are asked for. Asking for one that was dropped would invite a guess, which
    # would then look like a claim that survived and lost its links.
    arrived = lambda: [c.name for c in claims if any(a.claim == c.name for a in memory)]
    if handoff and memory:
        builder = _with_findings(trace, opening(view), memory, elicitation, carriage).instruction(
            "Pass these findings on to a colleague who will decide. Restate each finding you were given.")
        memory = yield from _finish(trace, "handoff", builder, arrived(), elicitation, carriage, decoding, wording, words)
    builder = _with_findings(trace, opening(view), memory, elicitation, carriage).instruction(
        "Restate each finding you were given, then decide.")
    yield from _finish(trace, "decide", builder, [*arrived(), view.decision], elicitation, carriage, decoding, wording, words)
    return trace


def _with_findings(trace, builder, artifacts, elicitation, carriage) -> ContextBuilder:
    builder.instruction("Earlier findings:")
    for a in artifacts:
        builder.artifact(a, claim_line(a.claim, a.value, a.note, trace.raw(a.id), elicitation, carriage))
    if not artifacts:
        builder.instruction("(none)")
    return builder


def run_units(units: Iterable[Unit[T]], backend: Backend, store: ResponseStore, usage: Usage | None = None,
              batch_size: int = 4096, order_seed: int = 0) -> list[T]:
    """Advance all units step by step. Each step is one shuffled batch."""
    units = list(units)
    results: list = [None] * len(units)
    waiting: dict[int, Request] = {}

    def advance(i, response=None):
        try:
            waiting[i] = units[i].send(response)
        except StopIteration as done:
            waiting.pop(i, None)
            results[i] = done.value

    for i in range(len(units)):
        advance(i)
    rng = random.Random(order_seed)
    while waiting:
        now = sorted(waiting)
        rng.shuffle(now)
        for i, response in zip(now, run_batch([waiting[i] for i in now], backend, store, batch_size, usage)):
            advance(i, response)
    return results
