# Phase 1B Measurement Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and validate the offline measurement harness: worlds, oracle, recorder, pipeline, attribution, replay, policies and scoring, tested end to end with scripted agents and no paid model calls.

**Architecture:** A seeded generator produces worlds with exact support sets. A fixed pipeline runs an agent backend over each world and records a frozen trace. Policies and metrics are pure functions of the trace, with oracle labels available only to the scorer.

**Tech Stack:** Python 3.14 in the repository's `.venv`, standard library (`sqlite3`, `tomllib`, `dataclasses`), `numpy`, `pytest`.

**Spec:** `research/02` (definitions), `03` (hypotheses), `04` (benchmark), `05` (metrics), `06` (policies), `07` (architecture).

**Status:** For review. Not authorised for execution.

## Global Constraints

- No calls to paid or remote model providers. No API keys are read.
- All files stay inside `/home/lineage/veriflow`. No system packages, services or kernel settings. Nothing from the Lineage repositories.
- Package name is `vfstudy`.
- Ground truth is never produced by a language model.
- `recorder`, `schema`, `backend`, `pipeline`, `attribution`, `replay` and `policies` never import `oracle`, `rule_views` or `mock_agent`, directly or indirectly.
- Role tags, support sets and rule-view contents never appear in a prompt. The rule reaches the agent only as policy text, as a formula or as prose.
- Observed, declared and attributed links are never merged.
- World generation and offline analysis are byte-identical for a given seed and config.
- A claim or decision depends on at most 10 cells. Every cell has a published domain: at most five categories, or a bounded integer range.
- Implementation by Opus. Fable or Astra for independent audit only.

## Review Focus

1. Truncated output, or output with no JSON object: recorded as a pipeline failure, never dropped or repaired. A single valid object surrounded by prose is accepted. (Task 5)
2. A declared identifier that was never shown, or belongs to another world: kept and flagged as fabricated. (Task 5)
3. An artifact with a wrong value: no support set, excluded from conditional metrics, counted in unconditional ones. (Task 9)
4. A denominator of zero, such as no affected pairs in a world: reported as undefined, not 0 or 1. (Task 9)
5. The same source reached through two memories: counted once in the closure, and cycles rejected. (Task 4)

## File structure

| File | Responsibility |
|---|---|
| `pyproject.toml` | Package metadata, dependencies, pytest settings |
| `vfstudy/model.py` | `Cell`, `Atom`, `Domain`, `ChangeEvent`, `Artifact`, `Role` |
| `vfstudy/rules.py` | Rule tree and evaluation |
| `vfstudy/oracle.py` | Support sets (two implementations), affected labels |
| `vfstudy/worlds.py` | Skeletons, domain text, distractors, batches, events, seeds |
| `vfstudy/recorder.py` | Trace database, `ContextBuilder`, closure |
| `vfstudy/schema.py` | Prompts for declaring links, parsing of claims, inline identifiers |
| `vfstudy/backend.py` | `Backend` protocol, `ReplayBackend` |
| `vfstudy/mock_agent.py` | Scripted agents with known faults |
| `vfstudy/pipeline.py` | T0, T1, T2 and the two carriage conditions |
| `vfstudy/attribution.py`, `vfstudy/replay.py` | Post-hoc links; stale-claim replays |
| `vfstudy/rule_views.py` | Builds restricted rule views from a world |
| `vfstudy/policies.py` | B0, B1r, B1c, B2v, B3, B4, B5 (checks 1–2), B6, B9, B10, H0 |
| `vfstudy/metrics.py`, `vfstudy/stats.py` | Metrics, B11, B12, failure labels, bootstrap |
| `vfstudy/run.py` | Config, manifest, command line |
| `tests/` | One test file per module, plus `test_isolation.py` and `test_end_to_end.py` |

In the tests below, `A`, `B`, `C`, `D`, `L`, `X` are cells, `dom` their domains, and `w`, `t`, `ev` fixtures defined at the top of each test file. Every run step uses `.venv/bin/python -m pytest <file>`.

---

### Task 1: Data model and rules

**Files:** Create `pyproject.toml`, `vfstudy/__init__.py`, `vfstudy/model.py`, `vfstudy/rules.py`. Test `tests/test_rules.py`.

**Interfaces — Produces:**
- `Cell(source: str, record: str, field: str)`; `Atom(id: str, cell: Cell, version: int, value: str | int, role: Role, shown: bool)`, both frozen.
- `Role` enum: `VALUE, PARAMETER, ABSENCE, JOIN, AUTHORITY`.
- `Categories(values: tuple[str, ...])`, `IntRange(lo: int, hi: int)`; `Domains = Mapping[Cell, Categories | IntRange]`; `Assignment = Mapping[Cell, str | int]`.
- Rule nodes: `Is(cell, value: str)`, for categorical cells only and raising `TypeError` on an integer, `Compare(left: Cell, op: "<=" | ">=", right: Cell)`, `SumAtMost(items: tuple[Cell, ...], limit: Cell)`, `All(*r)`, `Any(*r)`, `Not(r)`, `AtLeast(k, *r)`, `Choose(cond, then, otherwise)`.
- `evaluate(rule, assignment) -> bool`; `cells_of(rule) -> frozenset[Cell]`.

- [ ] **Step 1: Write failing tests**

```python
def test_at_least_two_of_three():
    r = AtLeast(2, Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert evaluate(r, {A: "y", B: "y", C: "n"}) is True
    assert evaluate(r, {A: "y", B: "n", C: "n"}) is False

def test_limit_is_a_cell():
    r = SumAtMost((A, B), L)
    assert evaluate(r, {A: 4, B: 6, L: 10}) is True
    assert evaluate(r, {A: 4, B: 6, L: 9}) is False
    assert L in cells_of(r)

def test_equality_on_numbers_is_rejected():
    with pytest.raises(TypeError): Is(A, 50)

def test_choose_uses_active_branch():
    r = Choose(Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert evaluate(r, {A: "y", B: "n", C: "y"}) is False
```

- [ ] **Step 2:** Install dependencies into the existing environment: `.venv/bin/python -m pip install numpy pytest`. Run the test file. Expected: import error.
- [ ] **Step 3:** Implement the interfaces above. A missing cell raises `KeyError`.
- [ ] **Step 4:** Run again. Expected: 4 passed.
- [ ] **Step 5:** Commit `feat: add data model and rule evaluation`.

### Task 2: Oracle

**Files:** Create `vfstudy/oracle.py`. Test `tests/test_oracle.py`.

**Interfaces — Consumes:** Task 1. **Produces:**
- `SupportSets = frozenset[frozenset[Cell]]`
- `support_sets(rule, assignment, domains) -> SupportSets`, by recursion on the rule tree.
- `support_sets_brute(rule, assignment, domains, full_ranges: bool = False) -> SupportSets`, testing every subset against every completion. Integer ranges are reduced to their two ends and the actual value, which is exact because rules are monotone in each number.
- `core(sets) -> frozenset[Cell]`
- `support_affected(sets, withdrawn: frozenset[Cell]) -> bool`
- `value_affected(rule, assignment, changes: Assignment) -> bool`

The recursion combines child sets: product where all children are needed, union where any one will do, the dual when a node is false, then removal of non-minimal sets. It is exact only when no cell appears twice in a rule, which the generator enforces. `AtLeast(k)` of `n` uses any `k` true children, or any `n − k + 1` false ones. `Compare` and `SumAtMost` are enumerated over their own cells at the range ends. `Choose` has the condition with the active branch, and also both branches without the condition when they agree.

- [ ] **Step 1: Write failing tests**

```python
def test_alternatives():
    r = Any(All(Is(A,"y"), Is(B,"y")), All(Is(C,"y"), Is(D,"y")))
    assert support_sets(r, all_yes, dom) == {frozenset({A,B}), frozenset({C,D})}

def test_absence_is_required():
    r = All(Is(A,"y"), Not(Is(X,"on file")))
    assert support_sets(r, {A:"y", X:"none on file"}, dom) == {frozenset({A,X})}

def test_requirement_depends_on_published_range():
    r, x = SumAtMost((A, B), L), {A: 40, B: 30, L: 100}
    wide  = {A: IntRange(0,500), B: IntRange(0,500), L: IntRange(0,500)}
    tight = {A: IntRange(0,500), B: IntRange(0,60),  L: IntRange(0,500)}
    assert support_sets(r, x, wide)  == {frozenset({A,B,L})}
    assert support_sets(r, x, tight) == {frozenset({A,L})}

def test_choose_needs_no_condition_when_branches_agree():
    r = Choose(Is(A,"y"), Is(B,"y"), Is(C,"y"))
    assert support_sets(r, {A:"y", B:"y", C:"y"}, dom) == {frozenset({A,B}), frozenset({B,C})}
    assert support_sets(r, {A:"y", B:"y", C:"n"}, dom) == {frozenset({A,B})}

def test_two_implementations_agree():
    for seed in range(500):
        r, x, d = random_read_once_rule(seed, max_cells=6, max_categories=3)
        assert support_sets(r, x, d) == support_sets_brute(r, x, d)

def test_range_ends_are_enough():
    for seed in range(100):      # integer ranges of width 6, every value tried
        r, x, d = random_read_once_rule(seed, max_cells=4, int_width=6)
        assert support_sets(r, x, d) == support_sets_brute(r, x, d, full_ranges=True)

def test_flat_and_grouped_safety_conditions():      # Propositions 2(a) and 2(c)
    for seed in range(100):
        r, x, d = random_read_once_rule(seed, max_cells=4)
        s, cells = support_sets(r, x, d), cells_of(r)
        for g1, g2 in product(subsets(cells), repeat=2):
            flat    = any(support_affected(s, w) and not w & g1 for w in subsets(cells))
            grouped = any(support_affected(s, w) and (not w & g1 or not w & g2) for w in subsets(cells))
            assert flat == (not any(e <= g1 for e in s))
            assert grouped == (not all(any(e <= g for e in s) for g in (g1, g2)))
```

`random_read_once_rule` rejects constant rules, whose only support set is empty.

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement both versions with no shared helper beyond `evaluate`.
- [ ] **Step 4:** Run again. Expected: 7 passed, in under 60 seconds.
- [ ] **Step 5:** Commit `feat: add ground-truth oracle with independent cross-check`.

### Task 3: World generator

**Files:** Create `vfstudy/worlds.py`. Test `tests/test_worlds.py`.

**Interfaces — Consumes:** Tasks 1–2. **Produces:**
- `World(id, domain, skeletons, dilution, delivery, atoms, batches, claims, probe, decision, assignment, domains, policy_text, template_ids)`; `claims: Mapping[str, Rule]` maps each proposition to its rule; `batches: tuple[frozenset[str], frozenset[str]]` holds atom ids.
- `generate(seed: int, domain: Domain, skeletons: tuple[Skeleton, ...], dilution: float, delivery: "formula" | "prose", split: "dev" | "confirmatory" = "dev") -> World`
- `admit(world) -> list[str]`: reasons for rejection, empty if admitted.
- `enumerate_events(world) -> list[ChangeEvent]`; `ChangeEvent(kind: "withdraw" | "update" | "noop" | "hidden_update", atom_ids: frozenset[str], new_values)`
- `Domain`: `REFUND, COVENANT, APPRAISAL`. `Skeleton`: `S1`–`S7`. Dilution: `0.25, 0.5, 0.8`.

- [ ] **Step 1: Write failing tests**

```python
def test_same_seed_is_byte_identical():
    assert to_json(generate(7, *cfg)) == to_json(generate(7, *cfg))

def test_every_condition_can_be_admitted():
    for d, s, rho in product(Domain, Skeleton, (0.25, 0.5, 0.8)):
        assert any(admit(generate(i, d, with_probe(s), rho, "prose")) == [] for i in range(20))

def test_size_follows_from_dilution():
    for rho in (0.25, 0.5, 0.8):
        w = admitted(rho)
        assert 6 <= n_relevant(w) <= 10
        assert abs(1 - n_relevant(w) / n_shown(w) - rho) <= 0.05

def test_probe_claim_has_both_kinds_of_core_evidence():
    roles = {role_of(c) for c in core(probe_support_sets(w))}
    assert Role.VALUE in roles and roles & {Role.PARAMETER, Role.ABSENCE, Role.JOIN}

def test_outcomes_are_balanced():
    truths = [v for i in range(200) for v in claim_values(admitted_world(i))]
    assert 0.45 <= mean(truths) <= 0.55

def test_ids_do_not_depend_on_values():
    assert ids(w) == ids(with_other_values(w))

def test_echo_is_not_an_alternative():
    assert not any(is_echo(c) for e in support_sets_of(world_with_echo) for c in e)

def test_splits_share_no_templates():
    assert template_ids("dev").isdisjoint(template_ids("confirmatory"))

def test_events_cover_atoms_seen_and_unseen():
    singles = {e.atom_ids for e in enumerate_events(w) if e.kind == "withdraw" and len(e.atom_ids) == 1}
    assert singles == {frozenset({a.id}) for a in w.atoms if a.shown}
    assert {"withdraw", "update", "noop", "hidden_update"} == {e.kind for e in enumerate_events(w)}
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement. `with_probe(s)` pairs a skeleton with S4, or S4 with S1, so that every world can hold a probe claim. All roles use one record line format, with absence shown as the value "none on file". At least 12 templates per domain and split, crossed with role. Ids are four random consonants from their own seed stream. `admit` checks: no repeated cell in a rule, both oracles agree, at most 10 cells, dilution within 0.05, probe claim present.
- [ ] **Step 4:** Run. Expected: 9 passed.
- [ ] **Step 5:** Commit `feat: add world generator`.

### Task 4: Recorder and context tracker

**Files:** Create `vfstudy/recorder.py`. Test `tests/test_recorder.py`.

**Interfaces — Consumes:** `Atom`, `Artifact`. **Produces:**
- `Trace.create(path) -> Trace`; `Trace.open(path) -> Trace` (read-only).
- `ContextBuilder(trace, seed).add_atoms(atoms).add_artifact(a).add_instruction(text).build() -> Request`
- `trace.record(request, response) -> call_id`; `trace.add_artifact(call_id, artifact)`; `trace.add_artifact_link(child_id, parent_id)`, raising `ValueError` on a cycle; `trace.add_links(artifact_id, groups, kind: "declared" | "attributed")`
- `trace.observed(artifact_id, transitive: bool) -> frozenset[atom_id]`
- `trace.links(artifact_id, kind, transitive: bool) -> frozenset[frozenset[atom_id]]`
- `trace.fabricated(artifact_id) -> frozenset[str]`

- [ ] **Step 1: Write failing tests**

```python
def test_observed_closure_through_memory_and_handoff():
    # e1,e2 -> memory m; m,e3 -> handoff h; h -> decision d
    assert t.observed("d", transitive=True) == {"e1", "e2", "e3"}
    assert t.observed("d", transitive=False) == frozenset()

def test_first_batch_memory_never_saw_second_batch():
    assert t_batches.observed("m1", True).isdisjoint(second_batch_only)

def test_diamond_counts_once_and_cycle_is_rejected():
    assert t2.observed("d", True) == {"e1"}
    with pytest.raises(ValueError): t2.add_artifact_link("m", "d")

def test_declared_groups_expand_through_artifacts():
    # d declares {m}; m declares {e1,e2} or {e3}
    assert t3.links("d", "declared", True) == {frozenset({"e1","e2"}), frozenset({"e3"})}

def test_evidence_line_in_an_instruction_is_rejected():
    with pytest.raises(ValueError): builder.add_instruction(f"Note: {render(atom)}").build()

def test_trace_is_append_only():
    t.record(request, response)
    with pytest.raises(sqlite3.IntegrityError): t.conn.execute("UPDATE calls SET output=''")
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement with one SQLite file and triggers that abort `UPDATE` and `DELETE`. Evidence order is shuffled per request, and the order is stored.
- [ ] **Step 4:** Run. Expected: 6 passed.
- [ ] **Step 5:** Commit `feat: add evidence recorder and context tracker`.

### Task 5: Claim schema and parsing

**Files:** Create `vfstudy/schema.py`. Test `tests/test_schema.py`.

**Interfaces — Produces:**
- `Elicitation` enum: `NONE, FLAT, GROUPED`; `Carriage` enum: `STRUCTURED, INLINE`; `prompt_for(elicitation, carriage, stage) -> str`
- `parse(text: str, vocabulary: set[str], shown_ids: set[str], carriage: Carriage = STRUCTURED) -> Parsed`
- `Parsed(status: "ok" | "unparseable" | "truncated", claims, unmapped, fabricated)`; `ParsedClaim(proposition, value, text, support: tuple[frozenset[str], ...], completeness: int | None)`

- [ ] **Step 1: Write failing tests**

```python
@pytest.mark.parametrize("text", ["", "no json here", '{"claims": [', "[]"])
def test_bad_output_is_a_recorded_failure(text):
    assert parse(text, vocab, ids).status in {"unparseable", "truncated"}

def test_one_object_inside_prose_is_accepted():
    assert parse(f"Here you go:\n{valid}\nThanks", vocab, ids).status == "ok"

def test_two_objects_are_not_guessed_between():
    assert parse(valid + valid, vocab, ids).status == "unparseable"

def test_unknown_identifier_is_kept_as_fabricated():
    p = parse(claim_citing("zzzz"), vocab, ids)
    assert p.fabricated == {"zzzz"} and p.status == "ok"

def test_unknown_proposition_is_unmapped():
    assert parse(claim_about("weather"), vocab, ids).unmapped == ["weather"]

def test_inline_identifiers_are_read_from_text():
    p = parse(claim_with_text("Late return [bdfg], no exception [hjkl]."), vocab, ids, INLINE)
    assert p.claims[0].support == (frozenset({"bdfg", "hjkl"}),)
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement. Inline identifiers are matched in square brackets only. No model-based repair.
- [ ] **Step 4:** Run. Expected: 9 passed.
- [ ] **Step 5:** Commit `feat: add claim schema and strict parsing`.

### Task 6: Backends and pipeline

**Files:** Create `vfstudy/backend.py`, `vfstudy/mock_agent.py`, `vfstudy/pipeline.py`. Tests `tests/test_pipeline.py`, `tests/test_isolation.py`.

**Interfaces — Consumes:** Tasks 3–5. **Produces:**
- `Backend.complete(request) -> Response`; `ReplayBackend(cache_dir)`, raising `CacheMiss`.
- `MockAgent(world, omit: Mapping[Role, float], wrong_rate: float, carry_loss: float, seed: int)`, a `Backend` that may read the world's rules because it plays an agent with known faults.
- `run_arm(world, backend, levels: tuple[str, ...], elicitation, carriage, trace) -> None`. T1 and T2 share their memory writes.

- [ ] **Step 1: Write failing tests**

```python
def test_call_counts():
    assert calls(("T0",)) == 1
    assert calls(("T0", "T1", "T2")) == 6
    assert calls(("T2",)) == 4

def test_decider_never_sees_raw_evidence_after_t0():
    assert direct_atoms_of_last_call("T2") == frozenset()

def test_reference_summary_fits_budget_with_a_quarter_to_spare():
    assert all(1.25 * n_tokens(reference_summary(w)) <= budget(w) for w in worlds)

def test_replay_reproduces_trace_exactly():
    assert digest(run(mock)) == digest(run(ReplayBackend(cache)))

def test_replay_miss_fails():
    with pytest.raises(CacheMiss): ReplayBackend(empty).complete(req)

def test_agent_modules_cannot_reach_labels():
    for m in ("recorder", "schema", "backend", "pipeline"):
        assert not {"vfstudy.oracle", "vfstudy.rule_views", "vfstudy.mock_agent"} & transitive_imports(f"vfstudy.{m}")

def test_prompts_carry_no_labels():
    for prompt in all_prompts(run(mock)):
        assert not any(label in prompt for label in ("Role.", "support set", "probe claim", "SLOTS"))

def test_no_network_modules():
    assert not {"socket", "http.client", "urllib.request"} & direct_imports("vfstudy")
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement. The pipeline is fixed functions, not a scheduler. Token counts use a fixed word-based estimate. Actions write to a dictionary stored in the trace. `worlds` imports `oracle` for `admit`, so the pipeline receives world objects typed by a protocol in `model.py` and does not import `worlds`.
- [ ] **Step 4:** Run. Expected: 8 passed.
- [ ] **Step 5:** Commit `feat: add backends and fixed pipeline`.

### Task 7: Attribution and stale-claim replay

**Files:** Create `vfstudy/attribution.py`, `vfstudy/replay.py`. Tests `tests/test_attribution.py`, `tests/test_replay.py`. Extend the isolation test to both modules.

**Interfaces — Consumes:** Tasks 4–6. **Produces:**
- `attribute(trace, call_id, backend) -> None`: a fresh request with the same evidence, the same rule text and the output with its declared links removed. Stores links of kind `attributed`.
- `replay_stale(world, trace, event, affected_claims: frozenset[str], backend) -> ReplayResult(kept_decision, removed_decision)`: two calls. The caller supplies `affected_claims`.

- [ ] **Step 1: Write failing tests**

```python
def test_attributor_sees_same_evidence_but_no_declared_links():
    req = last_request(attribute(t, call, recorder_backend))
    assert set(evidence_lines(req)) == set(evidence_lines(original_request))
    assert not {'"support"', '"completeness"'} & json_keys(conclusion_part(req))

def test_inline_identifiers_are_stripped_from_output():
    assert "[bdfg]" not in conclusion_part(last_request(attribute(t_inline, call, recorder_backend)))

def test_declared_and_attributed_stay_separate():
    t.add_links("c1", [{"e1"}], kind="declared"); t.add_links("c1", [{"e2"}], kind="attributed")
    assert t.links("c1", "declared", False) == {frozenset({"e1"})}
    assert t.links("c1", "attributed", False) == {frozenset({"e2"})}

def test_replays_differ_only_in_the_affected_claim():
    kept, removed = replay_requests(w, t, ev, frozenset({"c1"}))
    assert lines(kept) - lines(removed) == {render_claim("c1")}
    assert current_records(kept) == current_records(removed)

def test_replay_does_not_announce_the_change():
    assert not {"changed", "updated", "withdrawn", "revoked"} & words_outside_records(kept)
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement. Evidence and record order are identical in the two replays.
- [ ] **Step 4:** Run. Expected: 5 passed.
- [ ] **Step 5:** Commit `feat: add attribution and stale-claim replay`.

### Task 8: Rule views and offline policies

**Files:** Create `vfstudy/rule_views.py`, `vfstudy/policies.py`. Tests `tests/test_rule_views.py`, `tests/test_policies.py`. Extend the isolation test to `policies`.

**Interfaces — Consumes:** `Trace`, `ChangeEvent`, `World`. **Produces:**
- In `model.py`: `EvidenceType = tuple[source_kind, field]`; `RuleView(kind: "none" | "slots" | "slots_missing" | "slots_wrong" | "complete", slots: Mapping[str, tuple[frozenset[EvidenceType], ...]], supports: Mapping[str, SupportSets])`, keyed by proposition.
- `build_view(world, kind, seed) -> RuleView`
- `Policy = Callable[[Trace, ChangeEvent, RuleView], frozenset[artifact_id]]`; `POLICIES: dict[str, Policy]` with keys `B0, B1r, B1c, B2v, B3, B4, B5, B6, B9, B10, H0`
- `types_filled(trace, artifact_id, view) -> bool | None`: whether some listed alternative has a declared atom for every type.

- [ ] **Step 1: Write failing tests**

```python
def test_views_degrade_as_specified():      # w has one claim p with one alternative
    n = len(build_view(w, "slots", 0).slots["p"][0])
    assert len(build_view(w, "slots_missing", 0).slots["p"][0]) == n - 1
    assert len(build_view(w, "slots_wrong", 0).slots["p"][0]) == n + 1

def test_hidden_field_separates_record_from_cell_level():
    assert "d" in run("B1r", hidden_update) and "d" not in run("B1c", hidden_update)

def test_unseen_atom_separates_context_from_flush():
    assert "m1" in run("B10", second_batch_withdrawal) and "m1" not in run("B1c", second_batch_withdrawal)

def test_flat_links_over_invalidate_surviving_alternative():
    # declared {A,B} or {C,D}; A withdrawn
    assert "d" in run("B3", ev) and "d" not in run("B4", ev)

def test_unsound_group_causes_a_miss():
    # truth {A,B} or {C,D}; declared {A,B} and {C}; A and D withdrawn
    assert "d" not in run("B4", ev_ad)

def test_missing_conjunct_is_missed_by_declared_only():
    # truth {A,X}; declared {A}; X withdrawn
    assert "d" not in run("B3", ev_x) and "d" in run("B1c", ev_x)

def test_no_group_or_fabricated_link_falls_back_to_context():
    assert run("B4", ev, trace=t_empty) == run("B1c", ev, trace=t_empty)
    assert run("B5", ev, trace=t_fabricated) == run("B1c", ev, trace=t_fabricated)

def test_b9_by_view():
    assert run("B9", ev, NONE) == frozenset()
    assert "d" in run("B9", wrong_order_same_type, SLOTS)       # conservative
    assert "d" not in run("B9", wrong_order_same_type, COMPLETE)

def test_prototype_covers_only_the_empty_type():
    # truth {A,X}; declared {A}; X's type is listed and has no declared atom
    assert "d" in run("H0", ev_x, SLOTS, trace=t_missing_type)
    assert "d" not in run("H0", irrelevant_atom, SLOTS, trace=t_missing_type)
    assert run("H0", ev_x, SLOTS, trace=t_full) == run("B3", ev_x, trace=t_full)

def test_one_wrong_type_does_not_turn_prototype_into_flush():
    assert "d" not in run("H0", irrelevant_atom, SLOTS_WRONG, trace=t_full)
    assert "d" in run("H0", atom_of_wrong_type, SLOTS_WRONG, trace=t_full)
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement policies as pure functions following `06`, section 6.1. With view `none`, `H0` equals `B3`. With view `complete`, it equals `B9`. B2m, B7 and B8 need live model calls and are not part of Phase 1B.
- [ ] **Step 4:** Run. Expected: 10 passed.
- [ ] **Step 5:** Commit `feat: add rule views and offline tracking policies`.

### Task 9: Metrics and statistics

**Files:** Create `vfstudy/metrics.py`, `vfstudy/stats.py`. Tests `tests/test_metrics.py`, `tests/test_stats.py`.

**Interfaces — Consumes:** Tasks 2, 4, 8. **Produces:**
- `dependency_metrics(trace, world, kind="declared") -> list[ArtifactScore]`; `typed_gap(score) -> bool`; `expected_typed_gap(score) -> float`, the exact share over all ways of placing the same number of omissions
- `revocation_metrics(trace, world, policy, view) -> dict[Stratum, PairCounts]`; `Stratum`: `OBSERVED, UNOBSERVED, HIDDEN_FIELD`; `PairCounts(miss, affected, over, unaffected)` with `miss_rate`, `over_rate`
- `matched_random(trace, world, seed)` for B11 and `oracle_policy(world)` for B12
- `classify_failure(score) -> Failure`; `expected_loss(counts, lam) -> float`
- `cluster_bootstrap(by_world, n=10_000, seed=0) -> Interval`; `two_way_bootstrap(rows: world, template, value, ...) -> Interval`; `paired_difference(a, b, ...) -> Interval`; `holm(p) -> list[float]`; `exact_upper(k, n) -> float`

- [ ] **Step 1: Write failing tests**

```python
def test_containment_accepts_any_one_support_set():
    assert score(declared=[{A,B}], truth=[{A,B},{C,D}]).contained is True
    assert score(declared=[{A,C}], truth=[{A,B},{C,D}]).contained is False

def test_containment_and_group_soundness_differ():
    s = score(declared=[{A,B},{C}], truth=[{A,B},{C,D}])
    assert s.contained is True and s.groups_sound is False
    assert score(declared=[], truth=[{A}]).groups_sound is False

def test_wrong_value_is_excluded_then_counted():
    s = score(value_correct=False)
    assert s.contained is None and s.contained_unconditional is False

def test_no_affected_pairs_is_undefined():
    assert PairCounts(0, 0, 1, 5).miss_rate is None

def test_context_tracking_rates_are_fixed_on_observed_atoms():
    c = revocation_metrics(t, w, "B1c", NONE)[Stratum.OBSERVED]
    assert c.miss_rate == 0 and c.over_rate == 1

def test_expected_typed_gap():
    # one policy clause and three invoices required, one item omitted
    assert expected_typed_gap(one_omission) == pytest.approx(1/4)

@pytest.mark.parametrize("s,label", [
    (score(status="truncated"), Failure.PIPELINE),
    (score(declared=[{A}], truth=[{A,X}]), Failure.MISSING_CONJUNCT),
    (score(declared=[{A,B},{C}], truth=[{A,B},{C,D}]), Failure.UNSOUND_GROUP),
    (score(declared=[{A,B}], truth=[{A,B},{C,D}]), Failure.MISSING_ALTERNATIVE)])
def test_failure_labels(s, label):
    assert classify_failure(s) == label

def test_duplicating_rows_within_worlds_does_not_narrow_intervals():
    assert width(duplicated) == pytest.approx(width(original))

def test_shared_templates_widen_the_interval():
    assert width(two_way_bootstrap(rows_with_template_effect)) > width(cluster_bootstrap(same_rows))

def test_bootstrap_coverage():
    assert 0.92 <= coverage(sims=400, worlds=100, true=0.8, resamples=1000) <= 0.98

def test_holm_and_exact_bound():
    assert holm([.01, .04, .03]) == pytest.approx([.03, .06, .06])
    assert exact_upper(0, 300) == pytest.approx(0.0122, abs=1e-4)
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement from the definitions in `research/05`. `exact_upper` is the upper end of the two-sided 95% Clopper–Pearson interval, found by bisection.
- [ ] **Step 4:** Run. Expected: 14 passed.
- [ ] **Step 5:** Commit `feat: add metrics and statistics`.

### Task 10: End-to-end validation and pilot package

**Files:** Create `vfstudy/run.py`, `configs/mock.toml`, `configs/pilot.toml`, `tests/test_end_to_end.py`, `research/11-harness-validation.md`.

**Interfaces — Consumes:** all. **Produces:** `python -m vfstudy.run --config <file> --out <dir>`, writing `manifest.json`, traces and `results.json`; `--dry-run` prints call and token counts.

- [ ] **Step 1: Write failing tests**

```python
def test_known_omission_rate_is_recovered():
    # mock agent omits ABSENCE evidence 30% of the time, others never
    r = run_mock(worlds=300, omit={Role.ABSENCE: 0.3})
    assert r.role_recall[Role.ABSENCE].estimate == pytest.approx(0.7, abs=0.08)
    assert r.role_recall[Role.VALUE].estimate == 1.0

def test_role_blind_agent_shows_no_role_effect():
    runs = [run_mock(worlds=100, omit={role: 0.2 for role in Role}, seed=s) for s in range(20)]
    assert sum(r.h1.contains(0) for r in runs) >= 16      # 19 expected; no seed is hand-picked

def test_known_carriage_loss_is_recovered():
    assert run_mock(worlds=300, carry_loss=0.0).h2.estimate == 0
    assert run_mock(worlds=300, carry_loss=0.2).h2.upper < 0

def test_perfect_agent_has_no_misses():
    r = run_mock(worlds=100, omit={})
    assert all(r.policy[p][Stratum.OBSERVED].miss_rate == 0 for p in ("B3", "B4", "B1c"))

def test_all_primary_hypotheses_are_computed():
    assert all(getattr(run_mock(worlds=20), h) is not None for h in ("h1", "h2", "h3", "h4"))

def test_pilot_call_count_matches_spec():
    assert dry_run("configs/pilot.toml").calls == 2480

def test_two_runs_are_identical():
    assert digest(out1 / "results.json") == digest(out2 / "results.json")

def test_live_backend_is_unavailable():
    with pytest.raises(ConfigError): load_config({"backend": "live"})
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement. Mock seeds are fixed, so the tests are deterministic.
- [ ] **Step 4:** Run the full suite. Expected: all pass, in about two minutes.
- [ ] **Step 5:** Write `11-harness-validation.md` with test results, 10 sample worlds rendered for human reading, and call and token counts from the pilot dry run.
- [ ] **Step 6:** Commit `feat: add end-to-end run and validation report`.

---

## Exit criteria for Phase 1B

1. Both oracle implementations agree on every admitted world.
2. Known omission and carriage-loss rates in scripted agents fall inside the reported intervals, and a role-blind agent shows no role effect.
3. Two people have read the 10 sample worlds and reached the oracle's answer.
4. Rule views, metrics and hypotheses are frozen before the pilot. Prompts are frozen after the pilot and before the confirmatory run.
5. An independent audit finds no path from oracle labels to agents or policies.

## After Phase 1B, each needing separate approval

- **1C Pilot**: a live backend with a hard token limit, 40 worlds and 2 models, 2,480 calls, about 9 million tokens.
- **1D Preregistration**: final sample size, model versions and wording.
- **1E Confirmatory run**: 540–600 worlds and 5 models, about 262–292 million tokens. The four primary hypotheses alone need about 107 million at 540 worlds.
