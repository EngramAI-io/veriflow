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
    flat = parse(out(claim(evidence=["bbbb", "cccc", "bbbb"])), ASKED).claims[0]
    assert flat.groups == (frozenset({"bbbb", "cccc"}),)
    grouped = parse(out(claim(evidence_sets=[["bbbb", "cccc"], ["dddd"], []])), ASKED, elicitation=Elicitation.GROUPED).claims[0]
    assert set(grouped.groups) == {frozenset({"bbbb", "cccc"}), frozenset({"dddd"})}
    assert parse(out(claim(evidence=[])), ASKED).claims[0].groups == ()


def test_malformed_evidence_is_counted():
    p = parse(out(claim(evidence=7), claim("C2", evidence=[1, "zzzz", "x", None])), ASKED)
    assert p.claims[0].groups == () and p.claims[1].groups == (frozenset({"zzzz"}),)
    assert p.bad_refs == 4
    assert parse(out(claim()), ASKED).bad_refs == 1                       # the field is missing altogether
    assert parse(out(claim(evidence=["bdfg"])), ASKED, Elicitation.GROUPED).bad_refs == 1
    assert parse(out(claim(evidence=[])), ASKED).bad_refs == 0


@pytest.mark.parametrize("field, note", [
    (["bdfg", "hjkl"], "[bdfg, hjkl]"), (["[bdfg]", "[hjkl]"], "[bdfg] [hjkl]"), ([" BDFG ", "hjkl"], "[BDFG, hjkl]"),
    ("bdfg, hjkl", "[bdfg hjkl]"), ([["bdfg", "hjkl"]], "[bdfg and hjkl]"), (["bdfg/hjkl"], "[bdfg/hjkl,]"),
    (["record bdfg", "\"hjkl\""], "[record bdfg], (hjkl)"), (["bdfg", "[hjkl] order O21 (shop): paid = yes"], "x [bdfg] and [hjkl]")])
def test_both_carriers_read_the_same_habits_alike(field, note):
    """Found by audit: brackets around an identifier used to count as a fabricated link in one arm only."""
    want = (frozenset({"bdfg", "hjkl"}),)
    a = parse(out(claim(evidence=field)), ASKED)
    b = parse(json.dumps({"claims": [{"claim": "C1", "answer": "yes", "note": note}]}), ASKED, carriage=Carriage.INLINE)
    assert a.claims[0].groups == b.claims[0].groups == want and a.bad_refs == b.bad_refs == 0
    exact = field == ["bdfg", "hjkl"]
    assert (a.tidied == 0) is exact


def test_ordinary_brackets_are_not_references():
    for note in ("[the notes]", "[1]", "[yes]", "(paid in time)", "(note)"):
        p = parse(json.dumps({"claims": [{"claim": "C1", "answer": "yes", "note": note}]}), ASKED, carriage=Carriage.INLINE)
        assert p.claims[0].groups == (), note
    p = parse(out(claim(evidence=["order O21"])), ASKED)
    assert p.claims[0].groups == () and p.bad_refs == 1                   # nor are they in the separate field


def test_inline_identifiers_are_read_from_the_note_only():
    c = {"claim": "C1", "answer": "yes", "note": "Late [bdfg], and clear [hjkl, C2]. See [the notes].", "evidence": ["zzzz"]}
    p = parse(out(c), ASKED, carriage=Carriage.INLINE)
    assert p.claims[0].groups == (frozenset({"bdfg", "hjkl", "C2"}),)


def test_no_elicitation_yields_no_links():
    assert parse(VALID, ASKED, elicitation=Elicitation.NONE).claims[0].groups == ()


@pytest.mark.parametrize("value, want", [(0, 0), (100, 100), (101, None), ("80", 80), (80.0, 80), ("high", None), (True, None), (79.5, None)])
def test_completeness_range(value, want):
    assert parse(out(claim(completeness=value)), ASKED).claims[0].completeness == want


@pytest.mark.parametrize("written", ["[{}]", "({})", "<{}>", "`{}`", '"{}"', "'{}'", "record {}", "{}", "see {}.", "*{}*"])
def test_a_habit_of_formatting_reads_the_same_in_the_field_and_in_the_text(written):
    ids = ("bdfg", "hjkl")
    field = parse(out(claim(evidence=[written.format(i) for i in ids])), ASKED)
    text = parse(out(claim(note="Holds because of " + " and ".join(written.format(i) for i in ids))), ASKED,
                 carriage=Carriage.INLINE)
    assert field.claims[0].groups == text.claims[0].groups == (frozenset(ids),)
    assert text.bad_refs == 0 and (text.tidied > 0) == (written != "[{}]")


def test_finding_names_in_running_text_are_not_citations():
    p = parse(out(claim(note="C1 and C2 hold, see [C2]")), ASKED, carriage=Carriage.INLINE)
    assert p.claims[0].groups == (frozenset({"C2"}),)


@pytest.mark.parametrize("nothing", ["none listed", "None", "n/a", "[none]", ""])
def test_saying_that_nothing_is_listed_is_not_a_fabricated_link(nothing):
    for evidence in (nothing, [nothing]):
        assert parse(out(claim(evidence=evidence)), ASKED).claims[0].groups == ()


def test_absurd_nesting_is_malformed_and_stops_nothing():
    deep = "[" * 3000 + '"bdfg"' + "]" * 3000
    p = parse('{"claims": [{"claim": "C1", "answer": "yes", "note": "", "evidence": %s}]}' % deep, ASKED)
    assert p.status == "unparseable" or p.bad_refs == 1
    deep = "[" * 900 + '"bdfg"' + "]" * 900
    p = parse('{"claims": [{"claim": "C1", "answer": "yes", "note": "", "evidence": %s}]}' % deep, ASKED)
    assert p.status == "unparseable" or p.bad_refs == 1


def test_an_invented_identifier_counts_and_other_text_does_not_in_both_forms():
    """Found by audit: any text in the separate field was a fabricated link, and in running text it was nothing."""
    known = frozenset({"bdfg"})
    field = lambda *e: parse(out(claim(evidence=list(e))), ASKED, known=known)
    text = lambda n: parse(out(claim(note=n)), ASKED, carriage=Carriage.INLINE, known=known)
    assert field("bdfg", "zzzz").claims[0].groups == text("[bdfg, zzzz]").claims[0].groups == (frozenset({"bdfg", "zzzz"}),)
    for x in ("the policy", "see above", "record 12"):
        a, b = field("bdfg", x), text(f"[bdfg] [{x}]")
        assert a.claims[0].groups == b.claims[0].groups == (frozenset({"bdfg"}),) and a.bad_refs == 1


def test_ordinary_words_without_vowels_are_not_identifiers():
    """Found by audit: "mgmt approved the txns" counted as two fabricated links, in running text only."""
    known = frozenset({"bdfg", "hjkl"})
    note = "Mgmt approved the txns (html), see bdfg and [zzzz]"
    p = parse(out(claim(note=note)), ASKED, carriage=Carriage.INLINE, known=known)
    assert p.claims[0].groups == (frozenset({"bdfg", "zzzz"}),)                # what stands in brackets is a reference
    field = parse(out(claim(evidence=["bdfg from file", "zzzz"])), ASKED, known=known)
    assert field.claims[0].groups == (frozenset({"bdfg", "zzzz"}),)


@pytest.mark.parametrize("nothing", ["no evidence", "nil", "-", "not applicable"])
def test_more_ways_to_say_nothing(nothing):
    assert parse(out(claim(evidence=[nothing])), ASKED).claims[0].groups == ()


# --- names of claims ------------------------------------------------------------------------------
# On 2026-12-26 both models often wrote the whole question line as the name. Only an exact copy counts.

LINES = {"C1": "C1: requirement C1 is met for borrower B64", "C2": "C2: requirement C2 is not met for borrower B64"}


def test_an_exact_copy_of_the_question_line_stands_for_its_name():
    p = parse(out(claim(LINES["C1"], evidence=["bdfg"]), claim("C2", "no", evidence=[])), ASKED, lines=LINES)
    assert [(c.name, c.value) for c in p.claims] == [("C1", "yes"), ("C2", "no")] and p.claims[0].groups == (frozenset({"bdfg"}),)
    assert p.normalized == ((LINES["C1"], "C1"),) and p.missing == () and p.unmapped == ()


@pytest.mark.parametrize("name", [
    "c1", " C1", "C1:", "C1.", "requirement C1 is met for borrower B64", "C1: requirement C1 is met", LINES["C1"] + ".", LINES["C1"] + " ",
    LINES["C1"].lower(), "- " + LINES["C1"], "C1: requirement C1 is not met for borrower B64", "C1: requirement C1 is met for borrower B65",
    "C1: " + LINES["C2"][4:], "C2: " + LINES["C1"][4:], "C1, C2", "C3", "C3: requirement C3 is met for borrower B64", ""])
def test_any_other_name_is_kept_aside(name):
    """Near copies, a line under another claim's name, both names at once, unknown claims."""
    p = parse(out(claim(name, evidence=[]), claim("C2", evidence=[])), ASKED, lines=LINES)
    assert p.unmapped == (name,) and p.normalized == () and p.missing == ("C1",) and [c.name for c in p.claims] == ["C2"]


def test_a_name_that_could_mean_two_claims_is_rejected():
    same = {"C1": "the order is late", "C2": "the order is late"}
    p = parse(out(claim("the order is late", evidence=[])), ASKED, lines=same)
    assert p.claims == () and p.unmapped == ("the order is late",) and p.missing == ASKED
    p = parse(out(claim("C2", evidence=[])), ASKED, lines={"C1": "C2", "C2": "x"})
    assert p.claims == () and p.missing == ASKED


@pytest.mark.parametrize("second", ["yes", "no"])
def test_a_claim_given_twice_is_rejected_in_either_spelling(second):
    p = parse(out(claim("C1", "yes"), claim(LINES["C1"], second), claim("C2")), ASKED, lines=LINES)
    assert p.invalid == 2 and p.missing == ("C1",) and [c.name for c in p.claims] == ["C2"] and p.normalized == ((LINES["C1"], "C1"),)
    assert parse(out(claim(LINES["C2"]), claim(LINES["C2"], second)), ASKED, lines=LINES).missing == ASKED


def test_valid_json_alone_is_not_readable():
    for text in (out(), out(claim("weather")), out(claim("C1", "maybe"), claim("C2", None))):
        p = parse(text, ASKED, lines=LINES)
        assert p.status == "ok" and p.missing == ASKED
    assert parse("no", ASKED).missing == ASKED


def test_the_enforced_form_accepts_incomplete_and_wrong_answers():
    """With the grammar library itself: form is enforced, content is not."""
    xgr = pytest.importorskip("xgrammar")
    from xgrammar.testing import _is_grammar_accept_string as accepts
    from vfstudy.schema import answer_schema
    g = {e: xgr.Grammar.from_json_schema(answer_schema(("C1", "C2"), e, c)) for e, c in (
        (Elicitation.FLAT, Carriage.STRUCTURED), (Elicitation.GROUPED, Carriage.STRUCTURED), (Elicitation.NONE, Carriage.STRUCTURED))}
    entry = lambda **k: {"claim": "C1", "answer": "no", "note": "", "evidence": [], "completeness": 5, **k}
    write = lambda *e, **k: json.dumps({"claims": list(e)}, **k)
    flat = g[Elicitation.FLAT]
    for good in (write(entry()), write(entry(evidence=["zzzz", "the policy"])), write(), write(entry(), entry()), write(entry(), indent=2)):
        assert accepts(flat, good), good
        assert parse(good, ("C1", "C2")).missing                                                # and still counts as before
    for bad in (json.dumps(entry()), write(entry(claim="C1: is met")), write(entry(answer="maybe")), write(entry(completeness=101)),
                write(entry(evidence="bdfg")), write({k: v for k, v in entry().items() if k != "evidence"})):
        assert not accepts(flat, bad), bad
    plain = {k: v for k, v in entry().items() if k not in ("evidence", "completeness")}
    assert accepts(g[Elicitation.NONE], write(plain)) and accepts(g[Elicitation.GROUPED], write({**plain, "evidence_sets": [["bdfg"], []], "completeness": 0}))
