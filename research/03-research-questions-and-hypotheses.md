# 03. Research questions and hypotheses

Every statement marked **[H]** is untested. Prior results are cited where they already point one way.

## 3.1 Refined research question

The original question asked how complete declared links are, and whether combining them with context tracking and required-evidence rules makes revocation precise and safe. The literature forces two changes.

1. **"How complete" is the wrong endpoint if it means edge recall.** Chae et al. found edge recall of 0.69 alongside almost perfect containment of a sufficient subset, and near-oracle repair. Completeness must mean: *do the declared links contain a support set?*
2. **"Can combining help" has a trivial answer at the extremes.** With complete rules, declared links are redundant. With no rules, nothing can reveal a missing link. The open question is what happens in between.

> **When an agent declares the evidence for its own claims, when do those links contain a sufficient support set, what kind of evidence is left out, and how does this change as claims pass through memory and handoffs? Given partial knowledge of what a decision requires, can missing links be detected well enough to invalidate less than context tracking without missing affected decisions?**

## 3.2 Research questions

| | Question | Study |
|---|---|---|
| RQ1 | How often do self-declared links contain a support set, and which evidence roles are omitted? | 1 |
| RQ2 | How does containment change across memory writes and handoffs? | 1 |
| RQ3 | What do the omissions cost: missed revocations, unnecessary ones, wrong later decisions? | 1 |
| RQ4 | Can incompleteness be detected without ground truth? | 1 |
| RQ5 | Under partial rules, does a hybrid improve on its parts? | Prototype in 1, main question in 2 |

## 3.3 Primary hypotheses

H1–H4 form the primary family for Holm correction. All are paired within world and averaged over models with equal weight. Conclusions apply to the open-weight models evaluated.

**How each result is read.** An interval that includes zero is *inconclusive*. It does not refute a hypothesis.

| Verdict | Condition |
|---|---|
| Supported | Holm-adjusted two-sided test rejects zero, in the predicted direction |
| Contradicted | Holm-adjusted two-sided test rejects zero, in the opposite direction |
| Bounded | An equivalence test places the effect within ±10 points for the pooled estimate *and for every model separately*: two one-sided tests at 0.05/4 each. The standard error used is never smaller than it would be if the effect sat exactly on the margin, `√(0.1 × 0.9 / worlds)` |
| Inconclusive | None of the above, or any model has fewer than 30 usable worlds |

The floor on the standard error matters near the ceiling. A few lost claims among many worlds give a tiny estimated error, and without the floor equivalence would be declared up to five times too often when the true effect is exactly 10 points. The bound on usable worlds stops a model that hardly qualifies from being decided by a handful of cases, or from dropping out of the verdict unnoticed.

"Bounded" means only that the effect is smaller than 10 points. It does not mean unimportant: near the ceiling, a fall from 0.97 to 0.88 is a fourfold rise in unsafe claims. The bound itself is always reported, and so are the two levels being compared: an agent that never declares anything also shows no difference between stages. The per-model condition matters because opposite effects in two models can average to zero.

A result can be supported and bounded, which means real but under 10 points. For the two-sided H4, either direction supports a difference. The 5% family error rate holds separately for difference claims and for bounded claims.

*Tests.* Each hypothesis is tested with a Wald statistic on world-level differences, with standard errors clustered by world. For H1 they are clustered by wording template, because worlds sharing a template are not independent. A template is a line layout combined with a rule phrasing or with the formula style, 48 per split. Statistics are compared with a t distribution whose degrees of freedom follow the number of clusters or the usable worlds of the smallest model, whichever is smaller.

The margin of 10 points is the same effect the study is sized to detect. It means that at most one more claim in ten has links that some withdrawal can defeat. With 424 usable worlds and 30% discordance, the chance that the pooled estimate passes when the true effect is zero is 0.87. Requiring every model to pass lowers it. A margin of 5 points would need about 1,300 usable worlds even without a multiplicity correction, so we will not claim effects under 5 points are absent.

**H1. Omissions depend on evidence role. [H]**
Core recall is lower for *absence*, *parameter* and *join* evidence (the "permissive" roles) than for *value* evidence.
- Test: mean core recall over the permissive roles minus core recall for value evidence, on the *probe claim* in every world (`04`, section 4.4), D1 at T0, models weighted equally. Intervals resample worlds *and* wording templates. Each role is also reported separately.
- Predicted direction: negative.
- Rationale: agents may cite what a conclusion is about and leave out what merely permits it. If so, policy changes and newly found exceptions are the revocations most likely to be missed.
- Prior evidence: RGDT-Bench attributes 36.4% of incomplete grounds to rule use, its largest layer, so part of this pattern is already known. Wang et al. (2608.29028) find handoff summaries keep facts and lose the metadata governing them. Neither asks whether the omission breaks a support set, and neither scores declared links by role. H1 extends these findings and would not be the first sign of them.

**H2. A claim's links lose containment as it is passed on. [H]**
- Test: containment of the probe claim as restated at the end of the chain, minus containment of the *same claim in the same chain* when it was first written to memory. D1, structured carriage, two carries (handoff, then decision).
- Predicted direction: negative.
- Only chains where the claim keeps its correct value at both ends enter the test. Dropped and changed claims are reported beside it (`02`, section 2.9), and an unconditional version counts them as not contained.
- The comparison of T0 with the memory write is reported separately. It reflects writing under a length budget from one batch, not carriage.
- The size of any drop depends on the length budget, so H2 is stated *for the budget used*. The budget is the same in every carriage condition and never forces a loss (`04`, section 4.5). The pilot tries two budgets.
- The verdict is always reported with the unconditional version. If many claims are dropped, H2 may be bounded while little survives, and the text must say so.
- Prior evidence: Tether's edge recall drops from 1.000 to 0.840 and 0.658 when relations and verdicts arrive in different sessions.

**H3. Structured carriage preserves more than inline carriage. [H]**
- Test: containment of the probe claim at the end of the chain, structured minus inline, on worlds where in *both* conditions the claim was correct and contained at the memory write and is still correct at the end. Both start from full containment, so any difference arose in carriage.
- Without that condition the test would mix carriage with formation. If structured output merely led to better links at the first write and nothing was lost later, H3 would look supported.
- In both conditions the model writes the identifiers at every step, in a separate field or in its prose.
- Predicted direction: positive.
- The difference at the memory write is reported on its own, as a formation effect.
- **Automatic carriage** is a third condition and not part of the test. The harness copies the links of an unchanged claim itself, so identifier loss is zero by construction. What it measures is how often claims are dropped or changed, and how well the decision cites its findings. It shows how much of the loss plain engineering would remove. If structured carriage is no better than inline but automatic carriage is, the remedy is bookkeeping, not prompting.
- Prior evidence: LaunderBench finds that a typed field preserves source type where prose loses it, for one claim over one hop. Against it, Chen et al. (2612.04274) found that no handoff-format effect held up across task sets, so we require the effect in each domain separately before generalising.

**H4. Self-declared and post-hoc links differ in containment. [H]**
- Test: two-sided, on the probe claim in the *same* D1 output at T0. The declared links are removed and the same model is asked, in a fresh context with the same evidence, rule text and wording of the request, for the evidence behind each answer.
- Either direction is informative. If self-declaration is worse, results from attributors do not transfer to agents that cite themselves. If better, a separate attribution call is wasted cost.

## 3.4 Secondary hypotheses

These are testable but outside the primary family. They are reported as estimates with intervals and read with the same four verdicts.

**H5. Omissions empty a whole evidence type more often than chance. [H]**
Partial rules can only reveal a gap when a whole required type is missing. A policy clause that is left out is visible to such a check. One missing invoice out of six is not.
- An evidence *type* is a (source kind, field) pair. All line items in one sum share a type.
- Test: among incomplete D1 claims with both single-item and multi-item types, the share where a required type is entirely missing, minus the share expected if the same number of omissions fell at random.
- Predicted direction: positive. If the effect is bounded near zero, partial rules catch no more than chance would give them. The absolute share is reported too, since that is what a check could catch.
- H5 overlaps with H1, because types that appear once are mostly clauses and exceptions. It is not independent support for H1.
- Precision depends on how many incomplete claims appear. At 90% containment, 424 usable worlds give about 42 per model. We will not test within a model below 100.
- *Why not compare detection scores?* With a clean type list, detection of an empty type is guaranteed, and under a degraded list the score mostly reflects how we degraded it.

**H6. Kept stale claims change decisions even when current records are available. [H]**
- Test: rate of wrong post-change decisions with the affected claim kept in memory, minus the rate with it removed. The deciding agent can read current records in both cases and is not told that anything changed.
- Predicted direction: positive.
- Without access to current records the effect would be guaranteed, so that version is not a hypothesis.
- H6 is about stale claims in general. It says nothing about any policy's harm, because the claims a model fails to link may matter more, or less, than others. Harm under a policy is measured on the cases that policy actually misses (`05`, section 5.5).
- Prior evidence: stale conclusions reduced accuracy from 0.996 to 0.907 in Chae et al. In Shen et al., showing validity metadata nearly removed unsafe actions, which points the other way.

**Further secondary and exploratory hypotheses**

| | Hypothesis | Notes |
|---|---|---|
| S1 | Grouped elicitation (D2) raises alternative recall over D1 but often adds unsound groups | Scored by group soundness. PolyGraph found per-sentence declarations far more faithful than per-summary ones, so we elicit per claim |
| S2 | Agents' stated confidence that their links are complete is informative | Graded 0–100. Prior evidence is discouraging: the best of 18 evaluators in RGDT-Bench reached an area under the curve of 57% |
| S3 | Asking for links changes task accuracy | Two-sided, D1 minus D0 |
| S4 | Policy prose gives lower containment than an explicit rule | Between worlds, half each |
| S5 | Containment falls as the number of jointly required items grows | S1 and S2 skeletons |
| S6 | Larger models in a family omit less | Siddiqui et al. saw exact match rise from 1.6% to 12.7% between Llama-2 7B and 70B |
| S7 | Agents declare evidence with no detectable influence, and the reverse | Causal subset only |
| S8 | With imperfect partial rules, a simple hybrid has lower expected loss than each of its parts (B1c, B3, B9) | Offline prototype H0. Decides whether Study 2 goes ahead, so its analysis is preregistered. Predicted to vanish with no rules and with complete rules |

## 3.5 What each outcome would mean

| Result | Interpretation | Consequence |
|---|---|---|
| Containment near 1 everywhere | Declared links are already sufficient in these conditions | The hybrid is unnecessary. We report the conditions, and Study 2 is dropped or refocused |
| Containment high at the memory write, low at the end of the chain | The problem is carriage, not declaration | The remedy is automatic bookkeeping, not verification |
| Interval includes zero and equivalence is not shown | Inconclusive | Reported as such. No claim either way |
| Low containment with no role pattern | Omission is close to random | Random-edge-drop models in prior work are adequate |
| Low containment with a role pattern | Omission is systematic | Random-drop studies misstate the risk. Role-aware checks are justified |
| The absolute share of omissions that empty a type is small | Partial rules cannot see most gaps, so the hybrid has little to act on | Negative result for the proposed mechanism. Context tracking or re-reading remains the safe choice |
| Kept stale claims rarely change decisions (H6 fails) | Agents recover from current records | Revocation metrics overstate harm |
| Re-reading wins at every size tested | Dependency tracking is not worth its cost here | Reported as such |

## 3.6 Decision points

- **After the pilot.** The hardest primary condition is D1 at the end of the structured chain. If, for *both* pilot models, at least 38 of the 42 probe claims are correct and at most one correct claim is not contained, we stop and redesign for harder conditions, declared as a design change. With all 42 claims correct, this rule fires with probability 0.87 if true containment is 0.99, 0.14 if it is 0.95, and below 0.01 if it is 0.90 (assuming the two models are independent). It marks where the study stops being informative. It is not a quality standard.
- **After Study 1.** Study 2 goes ahead only if declared links prove incomplete *and* S8 finds cost ratios `λ` where the prototype beats every one of its parts, with a simultaneous 97.5% lower limit over `λ` above zero. This must hold under each of the two imperfect views separately, *for more than half of the models taken one at a time*. An average over models can show a gain that most of them do not have. Results at each `ρ` are shown beside it. The whole curve is published either way. This compares the hybrid with its alternatives, so no pass mark has to be invented.
