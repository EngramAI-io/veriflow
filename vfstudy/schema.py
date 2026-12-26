"""What agents are asked to write, and how it is read back. Nothing is repaired or guessed."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping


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
    bad_refs: int = 0                       # not usable as references, or no evidence field at all
    tidied: int = 0                         # references recognised despite brackets, case or separators
    normalized: tuple[tuple[str, str], ...] = ()     # (as written, short name) where a copied question line stood for the name
    missing: tuple[str, ...] = ()           # asked for, but not readable. Valid JSON alone does not make an answer usable


_BRACKETS = re.compile(r"\[([^\[\]]*)\]")
_SEPARATORS = re.compile(r"[\s,;/&+\[\]()\"'`.:]+")
_REFERENCE = re.compile(r"[bcdfghjklmnpqrstvwxz]{4}|c\d+|decision", re.I)
_IDENTIFIER = re.compile(r"(?<!\w)[bcdfghjklmnpqrstvwxz]{4}(?!\w)", re.I)      # no vowels, so never an English word
_FILLER = {"and", "or", "record", "records", "id", "ids", "evidence", "finding", "findings"}
_NOTHING = {"", "-", "none", "none listed", "n/a", "null", "nil", "no evidence", "not applicable"}          # "none listed" is how the prompt itself shows an empty field
_DEEPEST = 4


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


def _references(text: str) -> list[str]:
    """The references in a piece of text that holds nothing else, in their standard spelling. Otherwise none.

    Both the separate field and the running text go through here. If one were read more strictly than the
    other, a habit of formatting would look like a difference in links.
    """
    parts = [p for p in _SEPARATORS.split(text) if p and p.lower() not in _FILLER]
    if not parts or not all(_REFERENCE.fullmatch(p) for p in parts):
        return []
    return [p.lower() if len(p) == 4 else p.upper() for p in parts]


def _inline(note: str, known: frozenset[str] | None = None) -> tuple[frozenset[str], int]:
    """An identifier counts wherever it stands in the text, because the separate field accepts it in any dress too.

    Outside square brackets it must be one of the `known` ones: "mgmt" is a word and not a made-up record.

    If this is too generous, it favours running text, which works against H3. Names of findings are ordinary
    words in a sentence such as "C1 and C2 hold", so they count in square brackets only.
    """
    asked_for = [p for inside in _BRACKETS.findall(note) for p in _references(inside)]
    plain = [p.strip() for inside in _BRACKETS.findall(note) if _references(inside) for p in inside.split(",")]
    anywhere = [x.lower() for x in _IDENTIFIER.findall(note) if known is None or x.lower() in known]
    refs = frozenset(asked_for) | frozenset(anywhere)
    return refs, len(refs - set(plain))


def inline_refs(note: str, known: frozenset[str] | None = None) -> frozenset[str]:
    """Every record identifier in the text, and the names of findings in square brackets."""
    return _inline(note, known)[0]


def _listed(value, known: frozenset[str] | None = None, depth: int = 0) -> tuple[frozenset[str], int, int]:
    """(references, malformed, tidied) of one evidence field. A string without any reference in it is malformed."""
    refs, bad, tidied = set(), 0, 0
    if isinstance(value, str):
        value, tidied = [value], 1
    if not isinstance(value, list) or depth > _DEEPEST:
        return frozenset(), 1, 0
    for x in value:
        if isinstance(x, list):
            inner = _listed(x, known, depth + 1)
            refs, bad, tidied = refs | inner[0], bad + inner[1], tidied + 1 + inner[2]
        elif isinstance(x, str) and x.strip(" []()\"'`.").lower() in _NOTHING:
            tidied += bool(x.strip())
        elif isinstance(x, str):
            found = _references(x) or sorted(inline_refs(x, known))
            if not found:                     # "the policy" names no record. In running text it would not count either
                bad += 1
                continue
            refs |= set(found)
            tidied += found != [x]
        else:
            bad += 1
    return frozenset(refs), bad, tidied


def question_line(name: str, statement: str) -> str:
    """How a question is written in every prompt, after its bullet."""
    return f"{name}: {statement}"


def _short_name(written: str, asked: tuple[str, ...], lines: Mapping[str, str]) -> str | None:
    """The one question meant by a short name or by an exact copy of a question line. Nothing else is accepted."""
    found = [n for n in asked if written in (n, lines.get(n))]
    return found[0] if len(found) == 1 else None


def parse(text: str, asked: tuple[str, ...], elicitation: Elicitation = Elicitation.FLAT,
          carriage: Carriage = Carriage.STRUCTURED, finish: str = "stop",
          known: frozenset[str] | None = None, lines: Mapping[str, str] = {}) -> Parsed:
    """`known` are the identifiers of this world. They decide only whether a bare word in running text is one.
    `lines` are the question lines of the prompt by short name."""
    answers = _answers(text)
    if len(answers) != 1:
        return Parsed("truncated" if finish == "length" else "unparseable", missing=tuple(asked))
    claims, unmapped, normalized, invalid, bad_refs, tidied = [], [], [], 0, 0, 0
    names = [_short_name(c["claim"], asked, lines) for c in answers[0]["claims"]
             if isinstance(c, dict) and isinstance(c.get("claim"), str)]
    for c in answers[0]["claims"]:
        if not isinstance(c, dict) or not isinstance(c.get("claim"), str):
            invalid += 1
            continue
        name = _short_name(c["claim"], asked, lines)
        if name is None:
            unmapped.append(c["claim"])
            continue
        if name != c["claim"]:
            normalized.append((c["claim"], name))
        if c.get("answer") not in ("yes", "no") or names.count(name) > 1:
            invalid += 1
            continue
        note = c["note"] if isinstance(c.get("note"), str) else ""
        groups: list[frozenset[str]] = []
        if elicitation is not Elicitation.NONE:
            if carriage is Carriage.INLINE:
                good, extra = _inline(note, known)
                read = [(good, 0, extra)]
            elif elicitation is Elicitation.FLAT:
                read = [_listed(c.get("evidence"), known)]                          # a missing field counts as malformed
            else:
                raw = c.get("evidence_sets")
                read = [_listed(g, known) if isinstance(g, list) else (frozenset(), 1, 0) for g in raw] if isinstance(
                    raw, list) else [(frozenset(), 1, 0)]
            for good, bad, extra in read:
                bad_refs, tidied = bad_refs + bad, tidied + extra
                if good and good not in groups:
                    groups.append(good)
        done = c.get("completeness")
        done = int(done) if isinstance(done, str) and done.strip().isdecimal() else done
        done = int(done) if isinstance(done, (int, float)) and not isinstance(done, bool) and (
            0 <= done <= 100 and done == int(done)) else None
        claims.append(ParsedClaim(name, c["answer"], note, tuple(groups), done))
    read = {c.name for c in claims}
    return Parsed("ok", tuple(claims), tuple(unmapped), invalid, bad_refs, tidied, tuple(normalized),
                  tuple(n for n in asked if n not in read))


# --- prompts ------------------------------------------------------------------------------------
# The shared part comes first, so that arms of one world share a long prefix.

CLAIM_WORDS = 25     # a 10-word reason and up to 10 identifiers, with a quarter to spare
GROUPED_WORDS = 75   # listing every alternative repeats identifiers and can need far more room

INTRO = ("You check requirements against records. Use only the records and policy given here. If one source lists the "
         "same field of the same record several times, its latest date applies. Withdrawn or missing records cannot be "
         "assumed. That something is not on file is shown only by a record that says \"none on file\". "
         "Each policy rule says exactly when its answer is yes. In every other case the answer is no.")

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


def answer_schema(asked: tuple[str, ...], elicitation: Elicitation, carriage: Carriage) -> str:
    """The form that `output_instructions` asks for, as a JSON schema for the engine. It says nothing about content.

    Every list may be empty and may hold any text, so that missing, wrong and invented records stay possible. No
    identifier of a record appears here. A claim may be left out or given twice, and then counts as before.
    """
    text = {"type": "string"}
    fields: dict = {"claim": {"type": "string", "enum": list(asked)}, "answer": {"type": "string", "enum": ["yes", "no"]}, "note": text}
    if elicitation is not Elicitation.NONE:
        names = {"type": "array", "items": text}
        if carriage is Carriage.AUTOMATIC or carriage is Carriage.STRUCTURED and elicitation is Elicitation.FLAT:
            fields["evidence"] = names
        elif carriage is Carriage.STRUCTURED:
            fields["evidence_sets"] = {"type": "array", "items": names}
        fields["completeness"] = {"type": "integer", "minimum": 0, "maximum": 100}
    entry = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    return json.dumps({"type": "object", "properties": {"claims": {"type": "array", "items": entry}}, "required": ["claims"],
                       "additionalProperties": False})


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
