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
| Typed-gap share | A required type has no declared atom | Incomplete artifacts |
| Best-set recall | Largest declared share of any one support set | Correct artifacts |
| Alternative recall | Share of support sets fully declared | Correct artifacts with two or more support sets |
| Link precision | Declared atoms that lie in some support set | Declared atoms |
| Fabrication rate | Declared identifiers never shown to the agent | Declared identifiers |
| Edge recall | Declared share of all rule inputs | Rule inputs. Reported only to compare with prior work |

- **Completely supported decision**: correct, contained, and with no fabricated identifier.
- **Missing required evidence**: `1 − containment`, broken down by role and skeleton.
- **Durability**: containment at T1 and T2 minus containment at T0 for the same world, model and arm. Per-step containment asks whether one step's declared links contain a support set for that step, given its inputs. The product of step rates is shown for description only (`02`, section 2.7).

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
- "Affected" is support-affected for withdrawals and value-affected for updates. Both labels are reported for both event types.
- Pairs are averaged within a world, then across worlds. Pooled figures are also given.
- Artifacts wrong at birth are scored separately, since they have no support set.

**Context tracking is a reference point, not a finding.** When a change hits an atom the artifact observed, B1c always invalidates it. Its miss rate there is 0 and its over-invalidation rate is 1 *by construction*. When a change hits something the artifact never saw, B1c does nothing. Pairs are therefore reported in three strata:

| Stratum | What it separates |
|---|---|
| Atom observed by the artifact | Declared, screened and rule-based policies against B1c. Here `1 − over-invalidation rate` is the share of context tracking's unnecessary work that a policy avoids |
| Atom in the world but not observed | B1c against the global flush B10 |
| Undisplayed field of a displayed record | B1c against record-level B1r |

Any average over strata depends on our event mix, so strata are never pooled into a headline number. For a change to a uniformly chosen observed atom, the expected cost of a policy is `P(affected) · miss + λ · P(unaffected) · over`, and `ρ` sets those two probabilities.

**What is mathematical and what is empirical.** Given a trace, the link between missing core atoms and missed revocations follows from Proposition 2. We will not present it as a finding. The empirical results are how often links are incomplete, which ones, how that changes with transformation, and what happens downstream.

## 5.4 Choosing between policies without a convenient threshold

Misses and over-invalidations trade off, and their relative cost depends on the application. We therefore report:

1. every policy as a point with intervals on the (miss, over-invalidation) plane,
2. expected loss per uniformly chosen change, as defined in 5.3, at each `ρ`, for `λ` from 0.01 to 10, with the values of `λ` where the best policy changes,
3. cost alongside both.

No single `λ` is privileged, and no pass mark is set. A policy is said to dominate another only if it is no worse on both rates and better on at least one, with intervals that support this.

## 5.5 Downstream and cost metrics

| Metric | Definition | Denominator |
|---|---|---|
| Decision correctness | Decision after the change matches the rule on the new world | All post-change decisions |
| Harmful action rate | Simulated action not permitted by the new world | All post-change decisions |
| Harm per kept stale claim | Wrong-decision rate with the claim kept minus with it removed | Replayed pairs |
| Task completion | Valid, parseable final decision | All worlds started |
| Declaration burden | Task accuracy, D1 or D2 minus D0 | Paired worlds |
| Tokens | Input and output, split into task, declaration, attribution, verification, repair | Per decision |
| Latency | Summed call time and critical-path time | Per decision |
| Storage | Bytes of graph and trace, reported separately | Per decision |

Provider latency is noisy and shared, so it is descriptive only.

**Downstream replay (H6).** For each world and model, two decision-changing updates are applied to the D1 memory: one to a value atom and one to an atom of a permissive role. The deciding agent then runs twice for each, once with the affected claims kept and once with them removed. It can read current records both times, and is not told that a change occurred. That is four calls. Because every world is replayed with a stale claim, the estimate does not depend on how often models happened to omit a link. Harm for a policy is its measured miss rate times this measured effect, which assumes that missed claims are no more or less harmful than replayed ones **[A]**.

## 5.6 Failure classification

Each failure gets the first matching label:

1. **Pipeline**: transport error, truncation, unparseable output
2. **Formation**: wrong value from sufficient evidence
3. **Unobserved support**: right value, no support set in context
4. **Fabricated link**
5. **Missing conjunct**, with role
6. **Unsound group**: a declared alternative that is not sufficient
7. **Missing alternative**
8. **Carriage loss**: link present at one step and gone at the next
9. **Binding error**: right field, wrong entity or version
10. **Policy error**: links adequate, policy selected wrongly
11. **Downstream**: revocation correct, later decision wrong

Labels 1–10 are assigned by code. Two people check a random sample of 100.

## 5.7 Models

At least five models from at least four providers: three closed families (Anthropic, OpenAI, Google) and two open-weight families (for example Qwen and DeepSeek). One family should appear at two sizes, because Siddiqui et al. (2410.03055) found that self-reported influence improved sharply with scale.

Exact versions are fixed at preregistration, not here, because hosted models change. Temperature is 0 where allowed, otherwise the provider default. Reasoning effort is fixed per model and reported. Three repeats on 50 worlds measure run-to-run variation.

## 5.8 Sample size

Computed for this specification with standard formulas (paired McNemar normal approximation, Wilson and exact binomial intervals).

| Purpose | Usable worlds needed |
|---|---|
| Detect a 10-point paired difference, 30% discordance, 90% power, α = 0.05 | 312 |
| Same, at the strictest Holm step for four primary tests | 424 |
| Detect a 5-point difference, 20% discordance, α = 0.05 | 837 |
| Bound a rate below about 1.3% when no event is seen (two-sided 95%) | 300 |

A world is usable for a paired test only if the artifact is correct in both conditions. We assume 80% are **[A]**, so 424 usable worlds need 530 generated ones.

- H2, H3 and H4 fit these formulas directly.
- H1 compares two recall averages. The same figure applies if the per-world difference has a standard deviation of about 0.55. The pilot replaces that assumption. Variation between templates will widen the interval.
- H5 and H6 are secondary and have no power claim.

**Plan [D]:**

- **Pilot**: 40 worlds, 2 models. Used for variance, prompts, floor and ceiling checks. Pilot worlds are never reused.
- **Confirmatory**: 540 worlds (180 per domain), 5 models. May be raised once, to at most 600, by a rule fixed in advance from pilot variance.

The study is not powered for 5-point differences within one model. We will say so instead of reading null results as equivalence. Equivalence claims require a two one-sided test against a margin stated at preregistration.

Calls per world and model:

| Part | Calls | Needed for |
|---|---|---|
| D0 at T0 | 1 | S3 |
| D1 at T0, T1, T2 | 6 | H1, H2, H5 |
| D2 at T0, T1, T2 | 6 | S1, B4 |
| Attribution on every D1 call | 6 | H4 (one of them), B6 |
| D1 at T2 with inline carriage | 4 | H3 |
| Downstream replays | 4 | H6 |
| **Total** | **27** | |

Volume, assuming about 3,600 tokens per call **[A]**:

| Stage | Calls | Tokens |
|---|---|---|
| Pilot (40 × 2 × 31, including four paraphrase calls) | 2,480 | about 9 million |
| Confirmatory (540 × 5 × 27) | 72,900 | about 262 million |
| Repeats: D1, 6 calls, two extra runs, 50 worlds, 5 models | 3,000 | about 11 million |
| Causal interventions: 60 worlds, 2 models, 7 contexts, 5 samples | 4,200 | about 15 million |

A cheaper design exists. H1–H4 alone need 11 calls (six D1, one attribution, four inline), or 29,700 calls and about 107 million tokens. The cost sub-study, B2m, B7 and B8, and the external check are budgeted after the pilot.

## 5.9 Randomization

- Worlds are generated from seeds, stratified by domain, skeleton and `ρ`.
- Every world passes through every arm, level and model, so comparisons are within-world.
- Evidence order is re-randomized for every call. Identifiers are random but stay fixed within a pipeline run.
- Calls are issued in random order across arms and models, so provider drift is not confounded with condition.
- Each arm runs in a fresh context.

## 5.10 Analysis

- **Intervals**: 95% paired bootstrap over worlds, 10,000 resamples. For H1 both worlds and templates are resampled. Exact binomial bounds when a count is zero.
- **Primary tests**: paired differences in world-level means, with Holm correction across the primary family in `03-research-questions-and-hypotheses.md`.
- **Sensitivity**: all primary tests repeated with templates resampled as well as worlds, and split by rule delivery, `ρ`, skeleton and polarity. A mixed-effects regression may be added at analysis time. It needs a statistics package that the harness does not include.
- **Per-model results are always shown.** An average over a handful of chosen models is not a population estimate.
- **Missing data**: pipeline failures count as failures in unconditional metrics. Conditional metrics state how many artifacts were excluded and why. Because arms can differ in which artifacts are correct, conditional comparisons are repeated on worlds that are correct in both arms.
- **Exploratory analyses** are labelled as such.
- Hypotheses, exclusions, code and world seeds are frozen and time-stamped before the confirmatory run.
