# 06. Baselines

**Study 1** is the measurement study. **Study 2** is the later evaluation of a hybrid system. "Offline" means the policy is computed from frozen traces with no model calls.

## 6.1 Policies

| ID | Policy | Invalidate `d` when | Extra model calls | Study |
|---|---|---|---|---|
| B0 | No tracking | Never | None | 1, 2 |
| B1r | Context, record level | A changed record was in `Obs*(d)` | None | 1, 2 |
| B1c | Context, cell level | A changed cell was in `Obs*(d)` | None | 1, 2 |
| B2v | Context + verbatim screening | As B1c, and the atom's value appears in the artifact | None | 1, 2 |
| B2m | Context + model screening | As B1c, and a model judges that the artifact carries the changed content | One per flagged artifact | 1 (subset), 2 |
| B3 | Raw declared, flat | A changed atom is in `Dec*(d)` | None | 1, 2 |
| B4 | Raw declared, grouped | No declared group survives. Falls back to B1c if no group was declared | None | 1, 2 |
| B5 | Verified declared | As B4, after checks (6.2). Falls back to B1c if checks fail | Depends on check | 1 (deterministic checks), 2 (all) |
| B6 | Post-hoc attribution | As B3, with links from a separate model call | One per artifact | 1, 2 |
| B7 | Leave-out regeneration | The output is not reproduced from a context without the atom | Many | 1 (subset) |
| B8a | Re-read declared sources before acting | Declared atoms no longer current | None, or one re-decision | 1 (downstream subset), 2 |
| B8b | Re-read all relevant current sources and re-decide | Always re-derives | One per action | 1 (downstream subset), 2 |
| B9 | Required-evidence rules only | Complete view: no support set survives. Slots view: a changed atom was observed and its type is listed. No view: never | None | 1, 2 |
| B10 | Global flush | Any change has occurred | None | 1, 2 |
| B11 | Matched random | As B3, with links randomised but equal in number and correctness | None | 1 |
| B12 | Oracle | Truly affected | None | 1, 2 |
| H0 | Hybrid prototype | As B3. In addition, if no listed alternative has a declared atom for every type: a changed atom was observed and its type is listed but has no declared atom | None | 1, exploratory (S8) |
| H | Hybrid | Defined after Study 1 | To be decided | 2 |

## 6.2 What "verified" means

Checks are separated because they catch different faults:

1. **Existence**: the identifier was shown to the agent. Catches fabrication.
2. **Binding**: entity, field and version match the claim. Catches near-miss links.
3. **Entailment**: the declared atoms together support the claim, judged by a model.
4. **Replay**: executing the rule on the declared atoms gives the stated value.

Checks 1 and 2 cannot detect a missing link. Check 4 can, but needs the complete rule. In that case B9 needs no declared links either (Proposition 4). Check 3 is the only general test of completeness, and its error rate must be measured rather than assumed.

## 6.3 Fairness rules

- All policies read the same frozen traces. No policy gets private information, except the oracle.
- B1 is given at cell level as well as record level. Comparing a cell-level method with record-level context tracking would credit us with a difference in granularity.
- B2 is tuned on development worlds with the same effort as our own variants. In `dod-lineage`'s own scenario, a prompt-presence filter removed all over-invalidation, so this is a strong baseline.
- B9 and H0 always receive the same rule view at each coverage level.
- B2v can only match values that appear in the text, so it is expected to miss absence and parameter evidence. That is a property of the method, and B2m is reported beside it.
- B11 and B12 read ground-truth labels. They are computed by the scorer and are controls, not competitors.
- B8 is charged its full token and latency cost and credited with its full accuracy. Chu (2610.03902) found re-reading cheaper than repair on short records. If that holds here we will report that tracking is not worthwhile in that regime.
- Repair is identical for every policy, so differences reflect selection.
- Published numbers from other papers are never placed in our result tables.

## 6.4 Existing systems

| System | Study 1 | Study 2 | Reason |
|---|---|---|---|
| dod-lineage 0.1.0 | Represented by B1r and B2v | Run directly | Open source (Apache-2.0). Exposure tracking with a prompt-presence filter |
| Chae et al. | B6 and B11 follow its design | Run or adapt | Open source. Closest measurement of link recall |
| Tether | No | Run or adapt | Open source. Writer-declared links, conjunctive only |
| Xu et al., Source Revocation | B2m follows its design | Adapt | Closest prior comparison of cascade against screening |
| DGRR | Its one-surviving-parent rule is tested as a variant of B3 | Adapt | Shows the effect of ignoring conjunctions |
| MemoRepair | No | Reimplement the selection rule only | No code found. On a given graph its affected set is plain reachability |
| PACMI | No | No | Needs an annotated graph, no code released |
| PolyGraph | B4 follows its elicitation, B7 resembles its audit | Run or adapt | Open source. Closest system using self-declared alternatives |
| Salas, Correct Is Not Governed | No | Discuss, adapt its contract check | Closest prior combination of declared links, a contract and a fallback |
| Siddiqui et al. | B7 follows its idea | Subset | Closest prior test of model introspection about influence |
| MemLineage | No | Discuss | Security goal, untrusted sources |
| CaMeL, NeuroTaint | No | Discuss | Security goal. CaMeL constrains the agent's architecture, NeuroTaint audits offline |
| Mem0, Graphiti, Cognee | No | Optional | Already measured by Losing Track and Revoked but Still Authoritative. They mix extraction, retrieval and update errors with tracking errors |

Any reimplementation will be labelled as ours, with its differences listed.

## 6.5 Expected weak spots of a hybrid

Stated in advance so that they can be checked:

- Complete executable rules: B9 should match it.
- Low clutter (`ρ` = 0.25): B1c should be close.
- Short records and few actions: B8b should be cheaper and at least as accurate.
- Models whose declared links already contain a support set: B3 or B4 should match it.
- No rules at all: it has no way to detect a missing link. H0 then equals B3 and accepts the misses.
- A required type that has been declared, but with the wrong or too few records: H0 trusts it and misses.
