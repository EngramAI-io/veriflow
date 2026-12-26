# 06. Baselines

**Study 1** is the measurement study. **Study 2** is the later evaluation of a hybrid system. "Offline" means the policy is computed from frozen traces with no model calls.

## 6.1 Policies

| ID | Policy | Invalidate `d` when | Extra model calls | Study |
|---|---|---|---|---|
| B0 | No tracking | Never | None | 1, 2 |
| B1s | Exposure, scope level | A changed record was *retrieved* in a scope that led to `d`, shown or not | None | 1, 2 |
| B1r | Exposure, prompt level, records | A changed record was *in a prompt* that led to `d` | None | 1, 2 |
| B1c | Exposure, prompt level, cells | A changed cell was in `Obs*(d)` | None | 1, 2 |
| B2v | B1c + verbatim screening | As B1c, and the changed value appears in the text of `d` | None | 1, 2 |
| B2m | B1c + model screening | As B1c, and a model told of the change judges that `d` relies on it | One per flagged artifact | Pilot decides |
| B3 | Declared, any hit | Any declared atom changed | None | 1, 2 |
| B3s | Declared, any survivor | Every declared atom changed | None | 1, 2 |
| B4 | Declared, groups | At least one group is declared and every group was hit | None | 1, 2 |
| B5f | B3 + verification | As B3. If verification fails, as B1c | None | 1, 2 |
| B5g | B4 + verification | As B4. If verification fails for any group, the whole artifact is treated as in B1c | None | 1, 2 |
| B6 | Post-hoc attribution | As B3, with links from a separate call. Scored only where the attributor repeated the answer | One per artifact | 1, 2 |
| B7 | Leave-one-out regeneration | The value of `d` changes when it is regenerated without the atom | Many | Optional subset |
| B8a | Check declared sources before acting | A declared atom is no longer current | None, or one re-decision | Downstream subset |
| B8b | Re-read current records and re-decide | Always re-derives | One per action | Downstream subset |
| B9 | Required-evidence rules only | Complete view: no support set survives. Slots view: a changed atom was observed and its type is listed. No view: never | None | 1, 2 |
| B10 | Global flush | Any change has occurred | None | 1, 2 |
| B11 | Matched random | As B3. The links of `d` that lie in some support set are replaced by equally many drawn at random from all atoms in its support sets. The others stay | None | 1, control |
| B12 | Oracle | Truly affected | None | 1, control |
| H0 | Hybrid prototype | As B3. In addition, if no listed alternative has a declared atom for every type: a changed atom was observed and its type is listed but has no declared atom. With complete rules it would simply be B9, so that case is not reported | None | 1, exploratory (S8) |
| H | Hybrid | Defined after Study 1 | To be decided | 2 |

B3, B3s and B4 are raw: an artifact that declares nothing is kept.

## 6.2 Isolating verification

Checks are separated because they catch different faults:

1. **Existence**: at least one identifier is declared, and every one was shown to the agent.
2. **Binding**: the record is about the claim's subject, about something a shown record links to it, or a policy. A newer version of the same cell was not shown.
3. **Entailment**: the declared atoms together support the claim, judged by a model.
4. **Replay**: executing the rule on the declared atoms gives the stated value.

B5f and B5g use checks 1 and 2, which are deterministic and need no rule. They cannot detect a missing link. The binding check also rejects some sound evidence: when only the policy text names an entity, and the records link the subject to a different one, evidence about the named entity looks foreign. This happens in the join skeleton S5. Check 4 can, but needs the complete rule, and then B9 needs no declared links either (Proposition 4). Check 3 is the only general test of completeness. It needs a model call and its error rate would have to be measured.

An earlier version compared grouped, verified links with flat, unverified ones. That mixed three changes. They are now crossed:

| Question | Comparison | Held fixed |
|---|---|---|
| What does verification add? | B5f − B3 on D1, and B5g − B4 on D2 | Prompt and invalidation rule |
| What does using groups add? | B4 − B3 on the *same* D2 declarations | Prompt and links |
| What does asking for groups change? | B3 on D2 − B3 on D1 | Invalidation rule |

On D1 each artifact declares one group, so B4 is the "any hit" rule and equals B3.

## 6.3 Fairness rules

- All policies read the same frozen traces. No policy gets private information, except the oracle.
- B1 is given at cell level as well as record level. Comparing a cell-level method with record-level context tracking would credit us with a difference in granularity.
- Prompt-level exposure (B1r, B1c) is the main reference, not scope-level exposure. In `dod-lineage`'s own scenario, restricting to items present in the prompt removed all wrongly deleted items with a live model (three seeds) and most of them with its scripted agent. Comparing only with B1s would flatter every other method.
- Any prompt for B2m is tuned on development worlds with the same effort as our own variants.
- B9 and H0 always receive the same rule view at each coverage level.
- B2v is our own simple heuristic. It can only match values that appear in the text, so it is expected to miss absence and parameter evidence. That is a property of the method, and B2m is reported beside it.
- B11 and B12 read ground-truth labels. They are computed by the scorer and are controls, not competitors.
- B8 is charged its full token and latency cost and credited with its full accuracy. Chu (2610.03902) found re-reading cheaper than repair on short records. If that holds here we will report that tracking is not worthwhile in that regime.
- Repair is identical for every policy, so differences reflect selection.
- Published numbers from other papers are never placed in our result tables.

## 6.4 Existing systems: what our baselines do and do not reproduce

Each row was checked against the cited source: code for dod-lineage, paper text for the others.

| System | What it actually does | Our counterpart | Difference |
|---|---|---|---|
| dod-lineage 0.1.0, default | Every item *retrieved* in a scope since its last reset becomes a parent of the writes that follow. Items not confirmed in a prompt are "still parents, never dropped" | **B1s** | Ours works on records in a simulated scope |
| dod-lineage, `in_prompt_only` | Follows only items confirmed *in the prompt*, by finding the start of a retrieved string (64 characters, at least 12) in the prompt | **B1r** | It is **not** content screening: it never looks at the output. Theirs can miss short or reformatted items and can confirm wrongly on a shared beginning. Ours knows prompt contents exactly, so B1r is an *upper bound* on it |
| Xu et al., full cascade | Invalidates every recorded descendant of a revoked source | B1c, B1r | Passage level in theirs |
| Xu et al., lineage-scoped screening | A detector judges each recorded descendant from the artifact and question, using its own knowledge and not told what was revoked. Majority of five calls | B2m, adapted | Ours names the changed record. That is easier, and we will say so |
| Chae et al., material support | A separate model selects supporting memories from the conclusion, the rule and all candidates | B6 | We use the acting model itself as attributor |
| Chae et al., matched random | Resamples the *true* incoming edges, equal in number, and keeps the false ones | B11 | Theirs draws from all parents the rule names, ours from atoms in some support set |
| Dependency-Guided Rollback Repair | Keeps a step if a *single* cited predecessor is unaffected. Described as "deliberately lenient" | **B3s** | Selection rule only. No replay planner |
| PolyGraph | Set arithmetic over bundles, each declared sufficient. An artifact with no bundle is removed | B4 | Same rule for artifacts that declare something. B4 keeps the rest. Its audit deletes the *cited* evidence and re-derives, unlike B7, which deletes the changed atom |
| Tether | The memory writer records exact versions a verdict derives from. Any replaced version blocks reuse | B3 | Theirs checks when a record is read |
| Siddiqui et al. | Searches for smaller contexts that keep the output's likelihood within a tolerance | B7, loosely | Ours compares answers, not likelihoods, and removes one atom at a time |
| MemoRepair | Withdraws all descendants over recorded influence edges, then republishes validated successors | B1c, selection only | No repair stage here |
| Chu | Full re-reading, and re-reading after filtering revoked sources | B8b | Single condition |
| Salas | Declared reads, a completeness contract and a full rerun as fallback | None | Discussed only |
| MemLineage, CaMeL, NeuroTaint | Security goal | None | Discussed only |
| Mem0, Graphiti, Cognee | Mix extraction, retrieval and update errors with tracking errors | None | Discussed only |

Running dod-lineage itself on our traces is planned for Study 2. Until then, no result here may be reported as a result *of* any of these systems.

## 6.5 Expected weak spots of a hybrid

Stated in advance so that they can be checked:

- Complete executable rules: B9 should match it.
- Low clutter (`ρ` = 0.25): B1c should be close.
- Short records and few actions: B8b should be cheaper and at least as accurate.
- Models whose declared links already contain a support set: B3 or B4 should match it.
- No rules at all: it has no way to detect a missing link. H0 then equals B3 and accepts the misses.
- A required type that has been declared, but with the wrong or too few records: H0 trusts it and misses.
