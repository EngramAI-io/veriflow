# 05. Evaluation methodology

## 5.1 Units

- **World**: the independent unit. All intervals and tests resample worlds.
- **Artifact**: one claim or decision by one model, in one arm, at one level.
- **Pair**: one artifact and one change event.

Artifacts and pairs from one world are correlated. Treating them as independent would overstate certainty. RECON reports a design effect of 5.1 for this reason.

## 5.2 Dependency metrics

Computed per artifact, for artifacts whose stored value is correct. Support-set notation is from `02-formal-problem-definition.md`.

| Metric | Definition | Denominator |
|---|---|---|
| **Containment** (primary) | Some support set is fully declared | Correct artifacts |
| **Group soundness** | At least one group, and every declared group contains a support set | Correct D2 artifacts |
| Unconditional containment | Correct *and* contained | All artifacts, including wrong and unparseable |
| Core recall | Declared share of the core | Correct artifacts with a non-empty core |
| Role recall | Core recall within one evidence role. Primary on the probe claim | Core atoms of that role |
| Typed-gap share | A required type has no declared atom | Incomplete artifacts that mix single-record and multi-record types. The number left out is reported |
| Best-set recall | Largest declared share of any one support set | Correct artifacts |
| Alternative recall | Share of support sets fully declared | Correct artifacts with two or more support sets |
| Link precision | Declared atoms that lie in some support set | Declared atoms |
| Fabrication rate | Declared identifiers never shown to the agent. Text that has not the form of an identifier, such as "the policy", is counted as malformed instead | Declared identifiers |
| Edge recall | Declared share of all rule inputs | Rule inputs. Reported only to compare with prior work |

- **Completely supported decision**: correct, contained, and with no fabricated identifier.
- **Fabrication across carriage.** An invented identifier counts in the separate field and in square brackets. Without brackets, in running text, it cannot be told from a word such as "mgmt" and does not count. Fabrication, *completely supported* and the label *fabricated link* are therefore slightly lenient towards running text and are not compared between the two forms. Containment, and so H3, is not affected.
- **Missing required evidence**: `1 − containment`, broken down by role and skeleton.
- **Carriage loss**: for the same proposition in the same chain, containment at the last step minus containment at the memory write, among claims correct at both. Each claim is also labelled dropped, changed, identifier loss or kept (`02`, section 2.9). A claim missing from an answer that also contained an unrecognised claim name is marked, since it may have been renamed and not dropped. A claim that changed is never counted as a lost link.
- **Matched comparisons**: every primary contrast compares the same proposition in the same world and model. Averages over different sets of claims are descriptive only.
- Per-step containment (`02`, section 2.7) is not computed. It would need a support set for each step relative to its own inputs, and no hypothesis uses it.

We avoid the bare term "citation recall". In ALCE it means that the cited passages entail the statement according to an entailment model. That is a different quantity, and it cannot name a missing source or notice an undeclared alternative.

## 5.3 Revocation metrics

For policy `π`, over (artifact, event) pairs:

| Metric | Definition | Denominator |
|---|---|---|
| **Miss rate** (primary) | Affected but kept | Affected pairs |
| **Over-invalidation rate** (primary) | Unaffected but invalidated | Unaffected pairs |
| Recall | `1 − miss rate` | Affected pairs |
| Precision | Affected share of what was invalidated | Invalidated pairs |

- Precision depends on how many events are irrelevant, which we control. The two rates do not, so they are primary and precision is secondary.
- "Affected" is support-affected for withdrawals and value-affected for updates. Updates can also be scored by loss of support. A withdrawal changes no value, so it has only one label.
- Pairs are averaged within a world, then across worlds. Pooled figures are also given.
- Artifacts wrong at birth are scored separately, since they have no support set.

**Context tracking is a reference point, not a finding.** When a change hits an atom the artifact observed, B1c always invalidates it. Its miss rate there is 0 and its over-invalidation rate is 1 *by construction*. When a change hits something the artifact never saw, B1c does nothing. Pairs are therefore reported in four strata:

| Stratum | What it separates |
|---|---|
| Atom observed by the artifact | Declared, screened and rule-based policies against B1c. Here `1 − over-invalidation rate` is the share of context tracking's unnecessary work that a policy avoids |
| Atom in the world but not observed | B1c against the global flush B10 |
| Undisplayed field of a displayed record | B1c against record-level B1r |
| Record retrieved but never displayed | B1r against scope-level B1s |

Any average over strata depends on our event mix, so strata are never pooled into a headline number. For a change to a uniformly chosen observed atom, the expected cost of a policy is `P(affected) · miss + λ · P(unaffected) · over`, and `ρ` sets those two probabilities.

**What is mathematical and what is empirical.** Given a trace, the link between missing core atoms and missed revocations follows from Proposition 2. We will not present it as a finding. The empirical results are how often links are incomplete, which ones, how that changes with transformation, and what happens downstream.

## 5.4 Choosing between policies without a convenient threshold

Misses and over-invalidations trade off, and their relative cost depends on the application. We therefore report:

1. every policy as a point with intervals on the (miss, over-invalidation) plane,
2. expected loss per uniformly chosen withdrawal of an observed atom, as defined in 5.3, for each model and `ρ`, for `λ` from 0.01 to 10, with the values of `λ` where the best policy changes. These switch points are descriptive,
3. cost alongside both.

No single `λ` is privileged, and no pass mark is set. A policy is said to dominate another only if it is no worse on both rates and better on at least one, with intervals that support this.

## 5.5 Downstream and cost metrics

| Metric | Definition | Denominator |
|---|---|---|
| Decision correctness | Decision after the change matches the rule on the new world | All post-change decisions |
| Harmful action rate | Simulated action not permitted by the new world | All post-change decisions |
| Harm of a kept stale claim | Wrong-decision rate with the claim kept minus with it removed | Randomly chosen decision-changing updates |
| Harm under a policy | Wrong-decision rate after the policy's selection minus after the oracle's | All decision-changing updates, weighted |
| Task completion | Valid, parseable final decision | All worlds started |
| Declaration burden | Task accuracy, D1 or D2 minus D0 | Paired worlds |
| Tokens | Input and output, split into task, declaration, attribution, verification, repair | Per decision |
| Latency | Summed call time and critical-path time | Per decision |
| Storage | Bytes of graph and trace, reported separately | Per decision |

Latency on shared hardware with batching is descriptive only. GPU-hours and tokens are the cost measures.

**Downstream replay.** After a decision-changing update, the deciding agent runs again from the D1 memory. It can read current records and is not told that anything changed. Two quantities are measured, and they are not interchangeable.

1. **Harm of a kept stale claim (H6).** For a randomly chosen decision-changing update, compare the decision with the affected claims kept against the decision with them removed.
2. **Harm under a policy.** The estimand is harm to a *later* decision that reuses the memory. For policy `π` and update `e`, let the memory be what remains after `π` invalidates its selection. The harm is wrong-decision under `π` minus wrong-decision under the oracle's selection.
   - When both selections leave the same memory, the requests are identical and the difference is exactly zero without a model call.
   - Only updates where they *differ* need replaying, each with one request for `π` and one for the oracle. Identical requests are sent once.
   - If there are too many, a random sample is drawn within each world before any outcome is seen, and weighted by the inverse of its selection probability. Intervals resample worlds, which carries the sampling noise along.
   - Three strata are reported separately. In *decision-changing* updates the danger is a missed claim. In *harmless* updates, where the oracle removes nothing, the danger is that useful memory was thrown away. Omitting these would make over-invalidation look free. The rest change a stored claim but not the decision.
   - The oracle removes the claims that were right when stored and no longer are. A claim that was wrong from the start is not a tracking error and stays in both arms.
3. **Stale decisions left standing.** The replay always decides afresh. In use, a decision that was not revoked simply stays. This is the miss rate of the final decision on updates, needs no replay, and is reported on its own.

H6 is conditional on updates that change the decision and touch a stored claim that was right. Worlds without one are counted. Updates that change nothing (same value, undisplayed or unretrieved fields) are not replayed. Their cost appears only as over-invalidation.

Withdrawals are left out of the replays: a withdrawn record makes a conclusion unsupported, not false, so there is no right answer to score.

We do not multiply an average miss rate by an average harm. That is valid only if the claims a policy misses are typical, and the point of H1 is that they may not be. The gap between the product and the direct measurement is reported, because it shows how misleading the shortcut would be.

## 5.6 Failure classification

Each failure gets the first matching label:

1. **Pipeline**: engine error, truncation, unparseable output
2. **Not stated**: usable output that leaves the claim out. For attributed links, *not attributed*: the attributor failed or gave a different answer
3. **Wrong value**
4. **Support never observed**: right value, no support set in context
5. **Fabricated link**
6. **Identifier loss**: links insufficient now, sufficient at an earlier step for the same value
7. **Binding error**: links insufficient, and a declared record has the type of a missing one but the wrong entity or version
8. **Missing conjunct**: links insufficient for any other reason, with roles
9. **Unsound group**: a declared alternative that is not sufficient
10. **Missing alternative**

Labels 6 and 7 come before 8 because each is a special case of it and would otherwise never be used. Two further failures belong to a policy or a replay and not to an artifact, and are counted there: the links were adequate and the policy still chose wrongly, or the choice was right and the later decision was wrong. All labels are assigned by code. Two people check a random sample of 100.

## 5.7 Models and compute

**Every model call in the study runs on DeltaAI with a locally hosted open-weight model.** That covers agents, attribution, verification, screening and downstream decisions. There are no paid interfaces, no proprietary hosted models and no external inference services. Findings are stated for the open-weight models evaluated and not for language models in general.

- Candidate families are Qwen, Llama, DeepSeek, Mistral and Gemma. Checkpoints are not chosen yet. `12-deltaai-pilot-proposal.md` lists candidates with their licences and hardware needs.
- One family should appear at two sizes, because Siddiqui et al. (2410.03055) found that self-reported influence improved sharply with scale. The two sizes should share a generation and training recipe, otherwise size is confounded with version.
- A model qualifies if its licence allows this use, it can run on the available hardware, reasoning traces can be switched off or recorded, and it returns parseable output with correct answers in a preset share of pilot worlds. Because the probe claim is always true, the model must also answer the *other* claims better than chance, and better than a reader who sees only whether each claim is worded positively or negatively. The thresholds are in `12`, section 12.3, are fixed before the pilot and do not depend on containment.
- Checkpoint revision, tokenizer revision, engine version, precision and decoding settings are recorded with every response.
- Decoding is greedy in the main run. Three sampled repeats on 50 worlds measure run-to-run variation. Greedy decoding with batching is not guaranteed to be bit-identical, so reproducibility rests on the released response cache.
- Constrained decoding, if used, can hide a model's failure to follow the format. The pilot therefore runs unconstrained. Any later use is a recorded setting applied to all arms alike.

## 5.8 Sample size and staging

Statistical requirements, from standard formulas (paired McNemar normal approximation, Wilson and exact binomial intervals):

| Purpose | Usable worlds needed |
|---|---|
| Detect a 10-point paired difference, 30% discordance, 90% power, α = 0.05 | 312 |
| Same, at the strictest Holm step for four primary tests | 424 |
| Show a pooled effect within ±10 points at α = 0.05/4, true effect zero | 424 give 87% power |
| Detect a 5-point difference, 20% discordance, α = 0.05 | 837 |
| Bound a rate below about 1.2% when no event is seen (two-sided 95%) | 300 |

A world is usable for a paired test only if the claim is correct in both conditions. We assume 80% are **[A]**, so 424 usable worlds need 530 generated ones. H1 compares recall averages, and the same figure applies if the per-world difference has a standard deviation of about 0.55 and templates add no variance of their own. H3 also needs the claim to be contained at the first write in both conditions, so its usable share will be smaller. The pilot measures it. These are planning figures. The pilot replaces both assumptions. Its sizes for H1 do not include a design effect for shared templates, since 42 worlds cannot show one.

**Stages.** Each needs its own authorization.

1. Offline harness (Phase 1B). No model calls.
2. Preliminary pilot on DeltaAI: small, two models. Measures tokens per call, throughput, correctness, containment and variance.
3. Confirmatory campaign, sized from the pilot.

**How the confirmatory size is chosen.** For each primary hypothesis, compute the worlds needed for 90% power to detect 10 points at the strictest Holm step. Use the upper 80% confidence limit (Wilson) of the discordance or mean squared difference seen in the pilot and the lower 80% limit of the usable share, in the same formula as the table above. Take the largest over the four hypotheses and all qualifying models. Power is not cut to fit an allocation. If the result is too expensive, we reduce conditions or models first, and otherwise say the study is not feasible as designed.

**Which calls are needed.** Per world and model:

| Part | Calls | Serves | Status |
|---|---|---|---|
| D1, one call (T0) | 1 | H1, H4 | Core |
| Attribution on that call | 1 | H4 | Core |
| D1 structured chain | 4 | H2, H3 | Core |
| D1 inline chain | 4 | H3 | Core |
| **Core total** | **10** | H1–H4 | |
| Automatic carriage | 2 | How much loss bookkeeping removes | Add: cheap and changes the conclusion of H3 |
| Replays | 2 per update for H6, and 2 per sampled differing selection for policy harm, less any repeats | H6, policy harm | Add on a subset |
| D2, one call | 1 | S1, B4, B5g | Add on a subset |
| D0, T1, D2 chains, repeats, causal probes, further attribution | — | S2–S7 | Only if the pilot shows they would change a conclusion |

**Reducing compute without weakening the study.**

- *Trace reuse.* Every offline policy and every change event is evaluated on the same frozen traces at no inference cost.
- *Shared steps.* Structured and automatic carriage share memory writes. Identical replay requests are answered once.
- *Shared prefixes.* Prompts put instructions, field ranges, policy and evidence first and the arm-specific request last. Arms of one world then share most of their input, which an engine with prefix caching computes once. Evidence order is fixed within a world and model for this reason, and it also makes the pairing tighter. Order effects are measured in the repeats.
- *Batching.* Chains run in lockstep, so each step of all worlds forms one batch.
- *Stopping early on a model.* A model that fails the qualification check in the pilot is not carried forward.

**Resources.** Cost is counted in GPU-hours:

`GPU-hours = GPUs × (uncached input tokens / prefill rate + generated tokens / decode rate + load time) / 3600`

The rates are unknown until the pilot measures them, so no total is given here. `12-deltaai-pilot-proposal.md` shows how the pilot measures them.

## 5.9 Randomization

- Worlds are generated from seeds, stratified by domain, skeleton and `ρ`.
- Every world passes through every arm, level and model, so comparisons are within-world.
- Evidence order is random per world and model and the same across arms, so arms differ only in the condition. Repeats use new orders.
- Identifiers are random but stay fixed within a world.
- Requests are shuffled across conditions within each batch, so position in the queue is not confounded with condition.
- Each arm runs in a fresh context.
- An engine failure stops the batch and is never stored as an answer. Unusable text from a model is stored and counted.

## 5.10 Analysis

- **Intervals**: 95% paired bootstrap over worlds, 10,000 resamples. For H1 whole templates are resampled. Exact binomial bounds when a count is zero. If a contrast or rate shows no variation at all, the interval is the exact binomial limit on the share of worlds that could differ. Tests and p-values use the Wald statistics in `03`, section 3.3, so an interval and a Holm verdict can differ at the margin.
- **Primary tests**: paired differences in world-level means, with Holm correction across the primary family in `03-research-questions-and-hypotheses.md`. Each gets a verdict: supported, contradicted, bounded or inconclusive (`03`, section 3.3).
- **Null results**: an interval that includes zero is inconclusive unless the equivalence test succeeds.
- **Sensitivity**: all primary tests repeated with templates resampled as well as worlds, and split by rule delivery, `ρ`, domain, skeleton and the outcome of the decision. The probe claim is always worded positively, so polarity cannot affect it. A mixed-effects regression may be added at analysis time. It needs a statistics package that the harness does not include.
- **Per-model results are always shown.** An average over a handful of chosen models is not a population estimate.
- **Missing data**: pipeline failures count as failures in unconditional metrics. Conditional metrics state how many artifacts were excluded and why. For the primary contrasts every world that does not count is given its reason. Because arms can differ in which artifacts are correct, conditional comparisons are repeated on worlds that are correct in both arms.
- **Exploratory analyses** are labelled as such.
- Hypotheses, exclusions, code and world seeds are frozen and time-stamped before the confirmatory run.
