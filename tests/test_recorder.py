import sqlite3

import pytest

from vfstudy.backend import Decoding, Response
from vfstudy.model import Atom, Cell, ClaimSpec, TaskView
from vfstudy.recorder import ContextBuilder, Trace, TraceStore


def atom(i, batch=0, shown=True):
    return Atom(i, Cell("src", f"rec {i}", "f"), 2, "yes", "e", batch, f"[{i}] rec {i}: yes", shown)


VIEW = TaskView("w", tuple(atom(i, b, s) for i, b, s in [
    ("bbbb", 0, True), ("cccc", 0, True), ("dddd", 1, True), ("ffff", 1, True), ("gggg", 0, False)]),
    (ClaimSpec("C1", "t", "e", 0), ClaimSpec("C2", "t", "e", 1), ClaimSpec("DECISION", "t", "e", None)),
    "DECISION", "policy", "- f: one of yes, no")


def call(t, stage, atoms=(), retrieved=(), artifacts=()):
    b = ContextBuilder(t.view).instruction("Do it.").atoms(atoms, retrieved=retrieved)
    for a in artifacts:
        b.artifact(a, f"{a.claim} = {a.value} | {a.note} | {sorted(set().union(*t.raw(a.id)))}")
    return t.record(stage, b.build(Decoding()), Response("{}", "stop"))


def chain():
    """bbbb,cccc -> C1 (memory); dddd,ffff -> C2 (memory); both -> handoff -> decision."""
    t = Trace(VIEW, "u", harness_carries=True)
    m1 = call(t, "write0", VIEW.shown(0), retrieved=("gggg",))
    c1 = t.add_artifact(m1, "C1", "yes", "n1", [{"bbbb", "cccc"}])
    m2 = call(t, "write1", VIEW.shown(1))
    c2 = t.add_artifact(m2, "C2", "yes", "n2", [{"dddd"}])
    h = call(t, "handoff", artifacts=[c1, c2])
    h1 = t.add_artifact(h, "C1", "yes", "n1", [{"C1"}])
    h2 = t.add_artifact(h, "C2", "yes", "n2", [{"dddd", "ffff"}, {"zzzz"}])
    f = call(t, "decide", artifacts=[h1, h2])
    d = t.add_artifact(f, "DECISION", "yes", "nd", [{"C1", "C2"}])
    return t, dict(c1=c1.id, c2=c2.id, h1=h1.id, h2=h2.id, d=d.id)


def test_observed_closure_through_memory_and_handoff():
    t, a = chain()
    assert t.observed(a["d"], transitive=True) == {"bbbb", "cccc", "dddd", "ffff"}
    assert t.observed(a["d"], transitive=False) == frozenset()


def test_first_batch_memory_never_saw_second_batch():
    t, a = chain()
    assert t.observed(a["c1"]) == {"bbbb", "cccc"} and t.observed(a["c2"]) == {"dddd", "ffff"}


def test_retrieved_but_unshown_is_scope_not_observation():
    t, a = chain()
    assert "gggg" not in t.observed(a["d"]) and "gggg" in t.in_scope(a["d"])
    assert t.in_scope(a["c2"]) == t.observed(a["c2"])
    assert t.observed(a["d"]) <= t.in_scope(a["d"])


def test_declared_links_expand_through_artifacts_and_keep_alternatives():
    t, a = chain()
    assert t.groups(a["h1"]) == {frozenset({"bbbb", "cccc"})}
    assert t.groups(a["h2"]) == {frozenset({"dddd"}), frozenset()}      # ffff and zzzz were never visible
    assert t.groups(a["d"]) == {frozenset({"bbbb", "cccc", "dddd"}), frozenset({"bbbb", "cccc"})}
    assert t.declared(a["d"]) == {"bbbb", "cccc", "dddd"}


def test_shared_parent_counts_once():
    t = Trace(VIEW, "u")
    t = Trace(VIEW, "u", harness_carries=True)
    c1 = t.add_artifact(call(t, "w", VIEW.shown(0)), "C1", "yes", "", [{"bbbb"}])
    h = call(t, "h", artifacts=[c1])
    x, y = (t.add_artifact(h, n, "yes", "", [{"C1"}]) for n in ("C1", "C2"))
    d = t.add_artifact(call(t, "d", artifacts=[x, y]), "DECISION", "yes", "", [{"C1", "C2"}])
    assert t.groups(d.id) == {frozenset({"bbbb"})} and t.observed(d.id) == {"bbbb", "cccc"}


def test_citing_a_claim_from_the_same_answer_or_itself():
    t = Trace(VIEW, "u")
    c = call(t, "all", VIEW.shown())
    t.add_artifact(c, "C1", "yes", "", [{"bbbb", "C2"}])
    t.add_artifact(c, "C2", "yes", "", [{"dddd", "C1"}])          # circular
    d = t.add_artifact(c, "DECISION", "yes", "", [{"C1", "DECISION"}])
    assert t.groups(d.id) == {frozenset({"bbbb", "dddd"})}
    assert t.fabricated(d.id) == frozenset()


def test_circular_alternatives_do_not_depend_on_who_is_asked_first():
    def build():
        t = Trace(VIEW, "u")
        c = call(t, "all", VIEW.shown())
        ids = [t.add_artifact(c, "C1", "yes", "", [{"bbbb"}, {"C2"}]).id, t.add_artifact(c, "C2", "yes", "", [{"C1"}, {"dddd"}]).id]
        return t, ids
    (t, (a, b)), (u, (c, d)) = build(), build()
    first = (t.groups(a), t.groups(b))
    second = (u.groups(d), u.groups(c))
    assert first == second[::-1] == ({frozenset({"bbbb"}), frozenset({"dddd"})},) * 2


def test_unshown_unknown_and_other_world_identifiers_are_fabricated():
    t = Trace(VIEW, "u")
    m = t.add_artifact(call(t, "w", VIEW.shown(0), retrieved=("gggg",)), "C1", "yes", "", [{"bbbb", "dddd", "gggg", "zzzz", "C2"}])
    assert t.fabricated(m.id) == {"dddd", "gggg", "zzzz", "C2"}
    assert t.declared(m.id) == {"bbbb"}


def test_only_identifiers_visible_in_the_memory_text_can_be_cited_later():
    t, a = chain()
    assert t.fabricated(a["h2"]) == {"ffff", "zzzz"} and t.raw(a["h2"]) == ({"dddd", "ffff"}, {"zzzz"})
    assert t.declared(a["h2"]) == {"dddd"}


def test_restated_claim_cannot_recover_links_by_citing_its_earlier_self():
    """Otherwise closure would hide every lost identifier, and H2 and H3 could not fail."""
    t = Trace(VIEW, "u")
    c1 = t.add_artifact(call(t, "w", VIEW.shown(0)), "C1", "yes", "", [{"bbbb", "cccc"}])
    c2 = t.add_artifact(call(t, "w2", VIEW.shown(1)), "C2", "yes", "", [{"dddd"}])
    f = call(t, "decide", artifacts=[c1, c2])
    restated = t.add_artifact(f, "C1", "yes", "", [{"C1", "C2", "bbbb"}])
    new = t.add_artifact(f, "DECISION", "yes", "", [{"C1", "C2"}])
    assert t.declared(restated.id) == {"bbbb"} and t.fabricated(restated.id) == frozenset()
    assert t.declared(new.id) == {"bbbb", "cccc", "dddd"}          # what it was shown, not what was restated


def test_attributed_links_are_stored_apart():
    t, a = chain()
    t.add_links(a["c1"], [{"cccc"}], kind="attributed")
    assert t.groups(a["c1"]) == {frozenset({"bbbb", "cccc"})}
    assert t.groups(a["c1"], "attributed") == {frozenset({"cccc"})}
    with pytest.raises(ValueError):
        t.add_links(a["c1"], [{"cccc"}], kind="attributed")


def test_evidence_in_an_instruction_is_rejected():
    for text in ("Note: [bbbb] rec bbbb: yes", "look at bbbb please"):
        with pytest.raises(ValueError):
            ContextBuilder(VIEW).instruction(text).build(Decoding())


def test_unshown_atoms_cannot_be_put_in_a_prompt():
    with pytest.raises(ValueError):
        ContextBuilder(VIEW).atoms([VIEW.atom("gggg")])


def test_store_round_trip_and_append_only(tmp_path):
    t, a = chain()
    t.add_links(a["c1"], [{"cccc"}], kind="attributed")
    store = TraceStore(tmp_path / "t.db")
    store.save(t)
    assert TraceStore(tmp_path / "t.db").load("u", VIEW).harness_carries is True
    back = TraceStore(tmp_path / "t.db").load("u", VIEW)
    for x in a.values():
        assert back.groups(x) == t.groups(x) and back.observed(x) == t.observed(x) and back.in_scope(x) == t.in_scope(x)
        assert back.groups(x, "attributed") == t.groups(x, "attributed") and back.fabricated(x) == t.fabricated(x)
    assert back.digest() == t.digest()
    for sql in ("UPDATE artifacts SET value='no'", "DELETE FROM links", "UPDATE calls SET output=''"):
        with pytest.raises(sqlite3.IntegrityError):
            store.db.execute(sql)
    with pytest.raises(sqlite3.IntegrityError):
        store.save(t)


def test_a_huge_product_of_alternatives_is_cut_short_before_it_is_built():
    import time
    ids = [f"b{x}{y}b" for x in "bcdf" for y in "bcd"]
    view = TaskView("w", tuple(atom(x) for x in ids), VIEW.claims, "DECISION", "policy", "- f: one of yes, no")
    t = Trace(view, "u")
    c = call(t, "write0", view.shown(0))
    many = [{ids[i % 12], ids[i * 5 % 12], ids[i * 7 // 3 % 12]} for i in range(60)]
    names = ["C1", "C2", "C3", "C4", "C5", "C6"]
    for n in names:
        t.add_artifact(c, n, "yes", "n", many)
    user = t.add_artifact(c, "DECISION", "yes", "n", [set(names)])
    start = time.perf_counter()
    assert t.groups(user.id) and time.perf_counter() - start < 5


def test_a_flood_of_alternatives_flattens_only_the_claim_that_has_it_and_is_reported(monkeypatch):
    monkeypatch.setattr("vfstudy.recorder._MAX_GROUPS", 2)
    t = Trace(VIEW, "u")
    c = call(t, "write0", VIEW.shown(0))
    fine = t.add_artifact(c, "C1", "yes", "n", [{"bbbb"}, {"cccc"}])
    flood = t.add_artifact(c, "C2", "yes", "n", [{"bbbb"}, {"cccc"}, {"bbbb", "cccc"}])
    user = t.add_artifact(c, "DECISION", "yes", "n", [{"C1", "C2"}])
    assert t.groups(fine.id) == {frozenset({"bbbb"}), frozenset({"cccc"})}
    assert t.groups(flood.id) == {frozenset({"bbbb", "cccc"})} == t.groups(user.id)
    assert t.flattened == {flood.id}
