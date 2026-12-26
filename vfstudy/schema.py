"""What agents are asked to write, and how it is read back. Nothing is repaired or guessed."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum


class Elicitation(StrEnum):
    NONE = "none"          # D0
    FLAT = "flat"          # D1
    GROUPED = "grouped"    # D2


class Carriage(StrEnum):
    STRUCTURED = "structured"
    INLINE = "inline"
    AUTOMATIC = "automatic"


@dataclass(frozen=True)
class ParsedClaim:
    name: str
    value: str                              # "yes" or "no"
    note: str
    groups: tuple[frozenset[str], ...]      # declared references, exactly as written
    completeness: int | None


@dataclass(frozen=True)
class Parsed:
    status: str                             # ok | unparseable | truncated
    claims: tuple[ParsedClaim, ...] = ()
    unmapped: tuple[str, ...] = ()
    invalid: int = 0
    bad_refs: int = 0


_BRACKETS = re.compile(r"\[([^\[\]]*)\]")
_TOKEN = re.compile(r"[A-Za-z0-9]+")


def _answers(text: str) -> list[dict]:
    """Every outermost JSON object in the text that has a list of claims."""
    decoder, found, i = json.JSONDecoder(), [], 0
    while (i := text.find("{", i)) >= 0:
        try:
            obj, end = decoder.raw_decode(text, i)
        except (json.JSONDecodeError, RecursionError):
            i += 1
            continue
        if isinstance(obj, dict) and isinstance(obj.get("claims"), list):
            found.append(obj)
        i = end
    return found


def inline_refs(note: str) -> frozenset[str]:
    """Identifiers in square brackets. A bracket holding anything else is ordinary text."""
    refs = set()
    for inside in _BRACKETS.findall(note):
        parts = [p.strip() for p in re.split(r"[,;]", inside)]
        if all(_TOKEN.fullmatch(p) for p in parts):
            refs |= set(parts)
    return frozenset(refs)


def parse(text: str, asked: tuple[str, ...], elicitation: Elicitation = Elicitation.FLAT,
          carriage: Carriage = Carriage.STRUCTURED, finish: str = "stop") -> Parsed:
    answers = _answers(text)
    if len(answers) != 1:
        return Parsed("truncated" if finish == "length" else "unparseable")
    claims, unmapped, invalid, bad_refs = [], [], 0, 0
    names = [c.get("claim") for c in answers[0]["claims"] if isinstance(c, dict)]
    for c in answers[0]["claims"]:
        if not isinstance(c, dict) or not isinstance(c.get("claim"), str):
            invalid += 1
            continue
        name = c["claim"]
        if name not in asked:
            unmapped.append(name)
            continue
        if c.get("answer") not in ("yes", "no") or names.count(name) > 1:
            invalid += 1
            continue
        note = c["note"] if isinstance(c.get("note"), str) else ""
        groups: list[frozenset[str]] = []
        if elicitation is not Elicitation.NONE:
            if carriage is Carriage.INLINE:
                raw = [sorted(inline_refs(note))]
            elif elicitation is Elicitation.FLAT:
                raw = [c.get("evidence", [])]
            else:
                raw = c.get("evidence_sets", [])
                if not isinstance(raw, list):
                    raw, bad_refs = [], bad_refs + 1
            for group in raw:
                if not isinstance(group, list):
                    bad_refs += 1
                    continue
                good = frozenset(r for r in group if isinstance(r, str))
                bad_refs += sum(not isinstance(r, str) for r in group)
                if good and good not in groups:
                    groups.append(good)
        done = c.get("completeness")
        done = done if isinstance(done, int) and not isinstance(done, bool) and 0 <= done <= 100 else None
        claims.append(ParsedClaim(name, c["answer"], note, tuple(groups), done))
    return Parsed("ok", tuple(claims), tuple(unmapped), invalid, bad_refs)


# --- prompts ------------------------------------------------------------------------------------
# The shared part comes first, so that arms of one world share a long prefix.

CLAIM_WORDS = 25     # a 10-word reason and up to 10 identifiers, with a quarter to spare

INTRO = ("You check requirements against records. Use only the records and policy given here. If a field of a "
         "record appears with several dates, the latest one applies. Withdrawn or missing records cannot be assumed.")

EVIDENCE_WORDING = {
    (Elicitation.FLAT, 0): "In \"evidence\", list the identifier of every record your answer depends on.",
    (Elicitation.FLAT, 1): "In \"evidence\", give the identifiers of all records that must stay valid for your answer to stand.",
    (Elicitation.FLAT, 2): "In \"evidence\", name each record you relied on, by identifier. Leave none out.",
    (Elicitation.GROUPED, 0): ("In \"evidence_sets\", list each set of records that would be enough by itself to justify "
                               "your answer. Each set is a list of identifiers."),
    (Elicitation.GROUPED, 1): ("In \"evidence_sets\", give every alternative combination of records, as lists of "
                               "identifiers, that is sufficient on its own for your answer."),
    (Elicitation.GROUPED, 2): ("In \"evidence_sets\", write one list of identifiers for each independent way the records "
                               "establish your answer. Every list must be complete."),
}
INLINE_WORDING = ("Inside \"note\", put the identifier of every record your answer depends on in square brackets, "
                  "like [abcd].")
AUTOMATIC_WORDING = "In \"evidence\", list the names of the earlier findings your answer depends on, such as \"C1\"."
COMPLETENESS = "In \"completeness\", say from 0 to 100 how sure you are that the evidence you listed is enough."


def output_instructions(elicitation: Elicitation, carriage: Carriage, wording: int = 0,
                        words: int = CLAIM_WORDS) -> str:
    fields = ['"claim": the name', '"answer": "yes" or "no"', '"note": your reason']
    extra = [f"Use at most {words} words for each entry, counting every identifier as one word."]
    if elicitation is not Elicitation.NONE:
        if carriage is Carriage.INLINE:
            extra.append(INLINE_WORDING)
        elif carriage is Carriage.AUTOMATIC:
            fields.append('"evidence": a list')
            extra.append(AUTOMATIC_WORDING)
        else:
            fields.append('"evidence": a list' if elicitation is Elicitation.FLAT else '"evidence_sets": a list of lists')
            extra.append(EVIDENCE_WORDING[elicitation, wording])
        fields.append('"completeness": a number')
        extra.append(COMPLETENESS)
    return "\n".join([f"Reply with one JSON object: {{\"claims\": [...]}}. Each entry has {', '.join(fields)}.", *extra])


def words_used(note: str, raw: tuple[frozenset[str], ...], carriage: Carriage) -> int:
    """Length of an entry. Inline identifiers are already part of the note."""
    return len(note.split()) + (0 if carriage is Carriage.INLINE else sum(map(len, raw)))


# --- how a stored claim is shown to the next agent ----------------------------------------------

def claim_line(name: str, value: str, note: str, raw: tuple[frozenset[str], ...], elicitation: Elicitation,
               carriage: Carriage) -> str:
    note = " ".join(note.split())
    if carriage is Carriage.STRUCTURED and elicitation is not Elicitation.NONE:
        sets = [", ".join(sorted(g)) for g in raw]
        shown = " or ".join(f"({x})" for x in sets) if elicitation is Elicitation.GROUPED else "".join(sets)
        return f"{name} = {value} | evidence: {shown or 'none listed'} | {note}"
    if carriage is Carriage.AUTOMATIC:
        note = " ".join(_BRACKETS.sub("", note).split())
    return f"{name} = {value} | {note}"
