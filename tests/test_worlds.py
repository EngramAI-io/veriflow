import json
from dataclasses import replace
from functools import lru_cache
from itertools import product
from statistics import mean

import pytest

from vfstudy.lexicon import DOMAINS, FILLER, LAYOUTS, PHRASING
from vfstudy.model import PERMISSIVE, Role, type_of
from vfstudy.oracle import core
from vfstudy.rules import Not, UnsupportedRule, cells_of, evaluate
from vfstudy.worlds import (DILUTIONS, SKELETONS, admit, admitted_world, enumerate_events, generate, labels,
                            support_ids, to_json, with_probe)

CFG = ("refund", ("S4", "S3"), 0.5, "prose")


@lru_cache
def world(i=0, domain="refund", skeleton="S3", rho=0.5, delivery="prose"):
    return admitted_world(i, domain, with_probe(skeleton), rho, delivery)


def test_same_seed_is_byte_identical():
    assert to_json(generate(7, *CFG)) == to_json(generate(7, *CFG))
    assert to_json(generate(7, *CFG)) != to_json(generate(8, *CFG))


@pytest.mark.parametrize("d, s, rho, how", list(product(DOMAINS, SKELETONS, DILUTIONS, ("formula", "prose"))))
def test_every_condition_can_be_admitted(d, s, rho, how):
    assert any(admit(generate(i, d, with_probe(s), rho, how)) == [] for i in range(20))


def test_size_follows_from_dilution():
    for rho, s in product(DILUTIONS, SKELETONS):
        w = world(3, "covenant", s, rho)
        relevant = len(cells_of(w.rules[w.view.decision]))
        assert 6 <= relevant <= 10
        assert abs(1 - relevant / len(w.view.shown()) - rho) <= 0.05


def test_probe_claim_holds_and_has_both_kinds_of_core_evidence():
    for i, s in product(range(5), SKELETONS):
        w = world(i, "appraisal", s)
        assert evaluate(w.rules[w.probe], w.assignment) is True
        roles = {w.roles[a] for a in core(support_ids(w, w.probe))}
        assert Role.VALUE in roles and roles & PERMISSIVE


def test_answers_and_outcomes_are_balanced():
    ws = [world(i, d, s) for i, d, s in product(range(20), DOMAINS, SKELETONS)]
    assert 0.45 <= mean(v for w in ws for v in labels(w).values()) <= 0.55
    assert 0.42 <= mean(w.outcome for w in ws) <= 0.58


def test_ids_do_not_depend_on_values():
    w = generate(5, *CFG)
    assert [a.id for a in w.view.atoms] == [a.id for a in generate(5, *CFG, value_seed=99).view.atoms]
    assert {a.value for a in w.view.atoms} != {a.value for a in generate(5, *CFG, value_seed=99).view.atoms}
    assert all(len(a.id) == 4 and a.id.isalpha() for a in w.view.atoms)


def test_repeated_report_is_not_an_alternative():
    for i in range(10):
        w = world(i, "refund", "S7")
        echoes = {a.id for a in w.view.atoms if a.id in w.echo_of}
        assert echoes
        for name in w.rules:
            assert not any(e & echoes for e in support_ids(w, name))


def test_splits_share_no_wording():
    assert not set(LAYOUTS["dev"]) & set(LAYOUTS["confirmatory"])
    assert not set(FILLER["dev"]) & set(FILLER["confirmatory"])
    assert not {v for p in PHRASING["dev"] for v in p.values()} & {v for p in PHRASING["confirmatory"] for v in p.values()}
    a, b = (admitted_world(1, *CFG[:1], with_probe("S3"), 0.5, "prose", split=s) for s in ("dev", "confirmatory"))
    assert a.template_id.startswith("dev") and b.template_id.startswith("confirmatory")
    assert not {x.line for x in a.view.atoms} & {x.line for x in b.view.atoms}


def test_events_cover_atoms_seen_and_unseen():
    w = world()
    ev = enumerate_events(w)
    assert {e.atom_ids for e in ev if e.kind == "withdraw"} == {frozenset({a.id}) for a in w.view.shown()}
    assert {e.kind for e in ev} == {"withdraw", "withdraw_source", "withdraw_many", "update", "noop",
                                    "hidden_update", "unshown_update"} | ({"update_many"} if any(
                                        e.kind == "update_many" for e in ev) else set())
    assert {a.batch for a in w.view.shown()} == {0, 1}


def test_updates_include_changing_and_harmless_ones():
    w = world()
    changing = [e for e in enumerate_events(w) if e.kind == "update"
                and evaluate(w.rules[w.view.decision], {**w.assignment, **dict(e.changes)}) != evaluate(
                    w.rules[w.view.decision], w.assignment)]
    assert 0 < len(changing) < len([e for e in enumerate_events(w) if e.kind == "update"])


def test_every_update_stays_inside_the_published_domain():
    for s in SKELETONS:
        w = world(1, "covenant", s, 0.8)
        for e in enumerate_events(w):
            for cell, value in e.changes:
                assert value in w.all_domains[cell], (e.kind, cell, value)
                assert (value == w.current[cell].value) == (e.kind == "noop")


def test_paired_updates_reach_decisions_with_redundant_support():
    found = 0
    for i in range(12):
        w = world(i, "refund", "S3")
        decide = w.rules[w.view.decision]
        for e in enumerate_events(w):
            if e.kind == "update_many":
                found += 1
                assert evaluate(decide, {**w.assignment, **dict(e.changes)}) != evaluate(decide, w.assignment)
                for change in e.changes:
                    assert evaluate(decide, {**w.assignment, **dict([change])}) == evaluate(decide, w.assignment)
    assert found


def test_templates_combine_layout_and_phrasing():
    ids = {generate(i, *CFG).template_id for i in range(400)}
    assert len(ids) == 36


def test_public_view_has_no_labels():
    text = repr(world().view)
    assert not any(word in text for word in ("Role", "SumAtMost", "Choose(", "AtLeast(", "probe"))


def test_each_batch_is_enough_for_its_own_claims():
    for i, s in product(range(4), SKELETONS):
        w = world(i, "refund", s)
        for c in w.view.claims[:-1]:
            shown = {a.id for a in w.view.shown(c.batch)}
            assert all(e <= shown for e in support_ids(w, c.name))


def test_superseded_versions_are_never_support():
    found = 0
    for i in range(20):
        w = world(i, rho=0.8)
        old = {a.id for a in w.view.atoms if a.version < w.current[a.cell].version}
        found += len(old)
        assert not any(e & old for n in w.rules for e in support_ids(w, n))
    assert found


def test_admission_rejects_a_composed_rule_that_repeats_a_cell():
    from dataclasses import replace
    from vfstudy.rules import All
    w = world()
    d = w.view.decision
    bad = replace(w, rules={**w.rules, d: All(w.rules[d], w.rules[w.probe])})
    assert any("more than once" in reason for reason in admit(bad))


def test_multi_item_sums_share_one_type():
    w = world(0, "covenant", "S2")
    types = [type_of(w.current[c]) for c in cells_of(w.rules[w.view.decision])]
    assert max(types.count(t) for t in types) >= 4


def test_rule_text_never_contains_evidence_values_for_thresholds():
    for i in range(10):
        w = world(i, "covenant", "S2", delivery="formula")
        for a in w.view.shown():
            assert a.line not in w.view.policy_text


def test_json_round_trip_is_plain():
    assert json.loads(to_json(world()))["world_id"] == world().view.world_id


def test_a_modified_world_does_not_inherit_remembered_facts():
    w = world(0, "refund", "S1")
    before = labels(w)[w.probe], support_ids(w, w.probe)
    flipped = replace(w, rules={**w.rules, w.probe: Not(w.rules[w.probe])})
    assert labels(flipped)[w.probe] is not before[0] and support_ids(flipped, w.probe) == before[1]
