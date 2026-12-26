"""Post-hoc attribution: the same model, asked afterwards for the evidence behind its own answers.

The request repeats the rule text and records of the original call, in the same order, and asks with
the same wording as self-declaration. The answers are shown without the links declared for them.
"""
from __future__ import annotations

import re

from .backend import Decoding
from .pipeline import Unit, opening, question_lines, questions
from .recorder import Trace
from .schema import CLAIM_WORDS, Carriage, Elicitation, claim_line, output_instructions, parse

_WORD = re.compile(r"[A-Za-z0-9]+")


def without_links(note: str, ids: frozenset[str]) -> str:
    """The reason as written, minus every record identifier in any spelling, and brackets left empty by that."""
    text = _WORD.sub(lambda m: "" if m[0].lower() in ids else m[0], note)
    return " ".join(re.sub(r"[\[(][\s,;]*[\])]", "", text).split())


def attribute(trace: Trace, stage: str, wording: int = 0, words: int = CLAIM_WORDS,
              decoding: Decoding = Decoding()) -> Unit[Trace]:
    """Adds `attributed` links to the claims of one call.

    A claim gets links only if the attributor repeats its answer. Otherwise the links would belong to
    a different statement, and the claim is left without any, which `trace.has` shows.
    """
    call = trace.calls[f"{trace.unit}/{stage}"]
    answers = [a for a in trace.artifacts.values() if a.call == call.id]
    if not call.atoms or not answers:
        return trace
    ids = frozenset(a.id for a in trace.view.atoms)
    builder = opening(trace.view).instruction("Records:").atoms(trace.view.atom(a) for a in call.atoms)
    builder.instruction("These questions were asked about the records:\n"
                        + questions(trace.view, [a.claim for a in answers]).split("\n", 1)[1])
    builder.instruction("These answers were given:")
    for a in answers:
        builder.artifact(a, claim_line(a.claim, a.value, without_links(a.note, ids), (), Elicitation.NONE,
                                       Carriage.STRUCTURED))
    builder.instruction("Repeat each answer unchanged and give the evidence behind it.")
    builder.instruction(output_instructions(Elicitation.FLAT, Carriage.STRUCTURED, wording, words))
    asked = tuple(a.claim for a in answers)
    lines = question_lines(trace.view, asked)
    request = builder.build(decoding, stage=f"attribute-{stage}", asked=asked, lines=lines, elicitation=Elicitation.FLAT,
                            carriage=Carriage.STRUCTURED, world=trace.view.world_id, kind="attribute")
    response = yield request
    parsed = parse(response.text, asked, Elicitation.FLAT, Carriage.STRUCTURED, response.finish,
                   frozenset(a.id for a in trace.view.atoms), lines)
    trace.record(f"attribute-{stage}", request, response, parsed.status,
                 (len(parsed.unmapped), parsed.invalid, parsed.bad_refs, parsed.tidied), parsed.normalized, parsed.missing)
    given = {a.claim: a for a in answers}
    for c in parsed.claims:
        if c.value == given[c.name].value:
            trace.add_links(given[c.name].id, c.groups, "attributed")
    return trace


def then_attribute(unit: Unit[Trace], stage: str, **settings) -> Unit[Trace]:
    trace = yield from unit
    return (yield from attribute(trace, stage, **settings))
