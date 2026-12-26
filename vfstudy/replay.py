"""Decide again from stored memory after records have changed.

The agent sees the current records and whatever memory is left. It is not told that anything changed.
Which memory is left is the caller's choice, so this module needs no ground truth.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .backend import Decoding
from .model import TaskView
from .pipeline import Unit, opening, question_lines, questions
from .recorder import Artifact, Trace
from .schema import CLAIM_WORDS, Carriage, Elicitation, claim_line, output_instructions, parse


def memory(trace: Trace) -> tuple[Artifact, ...]:
    """What a chain wrote to memory, in reading order."""
    return tuple(a for a in trace.artifacts.values() if a.stage in ("write0", "write1"))


@dataclass(frozen=True)
class Decision:
    value: str | None        # None when nothing usable came back
    status: str
    memory: tuple[str, ...]
    normalized: tuple[tuple[str, str], ...] = ()


def decide_again(trace: Trace, now: TaskView, kept: Iterable[str], words: int = CLAIM_WORDS,
                 decoding: Decoding = Decoding()) -> Unit[Decision]:
    kept = frozenset(kept)
    left = [a for a in memory(trace) if a.id in kept]
    builder = opening(now).instruction("Records:").atoms(now.shown()).instruction("Earlier findings:")
    for a in left:
        builder.artifact(a, claim_line(a.claim, a.value, a.note, trace.raw(a.id), Elicitation.FLAT, Carriage.STRUCTURED))
    if not left:
        builder.instruction("(none)")
    builder.instruction(questions(now, [now.decision]))
    builder.instruction(output_instructions(Elicitation.NONE, Carriage.STRUCTURED, words=words))
    lines = question_lines(now, [now.decision])
    request = builder.build(decoding, stage="replay", asked=(now.decision,), lines=lines, elicitation=Elicitation.NONE,
                            carriage=Carriage.STRUCTURED, world=now.world_id, kind="replay", view=now)
    response = yield request
    parsed = parse(response.text, (now.decision,), Elicitation.NONE, Carriage.STRUCTURED, response.finish, lines=lines)
    value = parsed.claims[0].value if parsed.claims else None
    return Decision(value, parsed.status, tuple(a.id for a in left), parsed.normalized)
