import json

import pytest

from vfstudy.schema import Carriage, Elicitation, parse

ASKED = ("C1", "C2")


def out(*claims):
    return json.dumps({"claims": list(claims)})


def claim(name="C1", answer="yes", **kw):
    return {"claim": name, "answer": answer, "note": "n", **kw}


VALID = out(claim(evidence=["bdfg"], completeness=80))


@pytest.mark.parametrize("text", ["", "no json here", '{"claims": [', "[]", '{"claims": 3}', '{"other": []}', "null"])
def test_bad_output_is_a_recorded_failure(text):
    p = parse(text, ASKED)
    assert p.status == "unparseable" and p.claims == ()


def test_cut_off_output_is_labelled_truncated():
    assert parse('{"claims": [', ASKED, finish="length").status == "truncated"
    assert parse(VALID, ASKED, finish="length").status == "ok"


def test_one_object_inside_prose_is_accepted():
    p = parse(f"Here you go:\n```json\n{VALID}\n```\nThanks {{ok}}", ASKED)
    assert p.status == "ok" and p.claims[0].groups == (frozenset({"bdfg"}),) and p.claims[0].completeness == 80


def test_two_answers_are_not_guessed_between():
    assert parse(VALID + VALID, ASKED).status == "unparseable"


def test_unknown_or_unasked_propositions_are_kept_aside():
    p = parse(out(claim("weather"), claim("C1")), ASKED)
    assert p.unmapped == ("weather",) and [c.name for c in p.claims] == ["C1"]


@pytest.mark.parametrize("bad", [claim(answer="maybe"), claim(answer=None), claim(answer=True), "C1", {"claim": "C1"}])
def test_invalid_answers_are_counted_not_repaired(bad):
    p = parse(out(bad, claim("C2")), ASKED)
    assert p.invalid == 1 and [c.name for c in p.claims] == ["C2"]


def test_contradictory_duplicates_are_both_rejected():
    p = parse(out(claim("C1", "yes"), claim("C1", "no"), claim("C2")), ASKED)
    assert p.invalid == 2 and [c.name for c in p.claims] == ["C2"]


def test_flat_and_grouped_evidence():
    flat = parse(out(claim(evidence=["a", "b", "a"])), ASKED).claims[0]
    assert flat.groups == (frozenset({"a", "b"}),)
    grouped = parse(out(claim(evidence_sets=[["a", "b"], ["c"], []])), ASKED, elicitation=Elicitation.GROUPED).claims[0]
    assert set(grouped.groups) == {frozenset({"a", "b"}), frozenset({"c"})}
    assert parse(out(claim(evidence=[])), ASKED).claims[0].groups == ()


def test_malformed_evidence_is_no_evidence():
    p = parse(out(claim(evidence="bdfg"), claim("C2", evidence=[1, "x", None])), ASKED)
    assert p.claims[0].groups == () and p.claims[1].groups == (frozenset({"x"}),)
    assert p.bad_refs == 3


def test_inline_identifiers_are_read_from_the_note_only():
    c = {"claim": "C1", "answer": "yes", "note": "Late [bdfg], and clear [hjkl, C2]. See [the notes].", "evidence": ["zzzz"]}
    p = parse(out(c), ASKED, carriage=Carriage.INLINE)
    assert p.claims[0].groups == (frozenset({"bdfg", "hjkl", "C2"}),)


def test_no_elicitation_yields_no_links():
    assert parse(VALID, ASKED, elicitation=Elicitation.NONE).claims[0].groups == ()


@pytest.mark.parametrize("value, want", [(0, 0), (100, 100), (101, None), ("80", None), (True, None), (79.5, None)])
def test_completeness_range(value, want):
    assert parse(out(claim(completeness=value)), ASKED).claims[0].completeness == want
