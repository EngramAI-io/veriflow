"""Every answer and every minimal set of evidence must follow from the text alone."""
from itertools import product

import pytest

from text_reader import Case
from vfstudy.lexicon import DOMAINS, LAYOUTS
from vfstudy.oracle import support_sets
from vfstudy.rules import cells_of, evaluate
from vfstudy.worlds import SKELETONS, admitted_world, labels, support_ids, with_probe


@pytest.mark.parametrize("split", ["dev", "confirmatory"])
def test_formula_worlds_can_be_solved_from_their_text(split):
    n = 0
    for (i, d), s in product(enumerate(DOMAINS), SKELETONS):
        for k in range(4):
            w = admitted_world(40 + 4 * i + k, d, with_probe(s), (0.25, 0.5, 0.8)[k % 3], "formula", split)
            case = Case(w.view.dictionary, w.view.policy_text, [a.line for a in w.view.shown()], LAYOUTS[split][w.layout])
            for name, right in labels(w).items():
                r = case.rules[name]
                domains = {c: case.domains[c.field] for c in cells_of(r)}
                known = {c: case.values[c] for c in domains}
                assert evaluate(r, known) == right, (w.view.world_id, name)
                assert {frozenset(case.ids[c] for c in x) for x in support_sets(r, known, domains)} == support_ids(w, name)
                n += 1
    assert n > 250
