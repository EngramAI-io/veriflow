# 08. Phase 1B: what was built

This replaces the step-by-step plan that guided the work, which remains in the git history. Results are in `11-harness-validation.md`.

## 8.1 Constraints that hold throughout

- No live inference, no paid or remote model providers, no credentials or environment variables read. A test enforces this on the source.
- Everything stays in this repository. The only dependencies are `numpy` and `pytest`, in its own `.venv`.
- Ground truth is never produced by a language model.
- Modules on the agents' side cannot import, directly or indirectly, anything that knows ground truth. A test enforces this.
- Observed, declared and attributed links are never merged.
- Worlds and analysis are byte-identical for a given seed and configuration.

## 8.2 Modules

| Module | Responsibility | Sees ground truth |
|---|---|---|
| `model` | Cells, atoms, domains, tasks, change events, rule views as data | No |
| `rules` | Rule language, evaluation, structural checks | — |
| `oracle` | Support sets by two methods, witness check | Yes |
| `lexicon`, `worlds` | Vocabulary, wording, world generation, admission, change events | Yes |
| `backend` | Backend interface, response store, cache, usage, sharding | No |
| `schema` | What agents are asked to write, and strict parsing | No |
| `recorder` | Prompt building, traces, closure of links, storage | No |
| `pipeline` | One call, or memory writes, handoff and decision. Lockstep batching | No |
| `attribution`, `replay` | Post-hoc links. Deciding again from memory after a change | No |
| `policies` | B0 to B6, B9, B10 and the prototype H0 | No |
| `stats` | Intervals, tests, equivalence, verdicts | No |
| `rule_views` | Restricted knowledge of rules handed to B9 and H0 | Yes |
| `metrics` | Scores, failure labels, transitions, revocation counts, controls B11 and B12 | Yes |
| `harm` | Which replays are needed, and what they imply | Yes |
| `analysis`, `run` | Hypotheses, tables, configuration, manifest, command line | Yes |
| `scripted` | Agents with known faults | Yes, by design |

`scripts/test.sh` runs the test files in parallel. `configs/` holds the scripted experiment and the proposed pilot.

## 8.3 Differences from the original plan

| Planned | Built | Reason |
|---|---|---|
| Roles stored on evidence atoms | Kept only in the world, on the scorer's side | Atoms are visible to policies |
| Separate calls for each world | Generators advanced in lockstep | Fits batched inference |
| Policy B5 | Split into B5f and B5g | Verification is isolated from flat or grouped links |
| Two carriage conditions | Automatic carriage added | Separates bookkeeping from model behaviour |
| Two oracles | A third, written separately | They must not share simplifying assumptions |
| Matched random links by drawing | Exact expected value | Removes sampling noise |

## 8.4 Not built

- A live backend, and anything that starts an engine or submits a job.
- B2m (model screening), B7 (leave-one-out), B8 (re-reading), and the causal probes. All need live calls.
- The cost sub-study with long records and the naturalistic campaign.
- Any enforcement or general agent framework.
