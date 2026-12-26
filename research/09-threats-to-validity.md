# 09. Threats to validity

Ordered by how much damage each could do. "Residual" is what remains after mitigation.

## Construct validity

| Threat | Mitigation | Residual |
|---|---|---|
| **Our rule defines what is "required".** Other standards of support are possible | Rules are explicit, simple and released. Two people list required evidence for 60 worlds before the confirmatory run | Results are relative to rule-governed tasks. They do not cover open judgement |
| **Structured claims make declaration easier than real use** | Inline carriage and policy-prose conditions. External check on natural text | Rates may be optimistic |
| **Prompt wording determines what gets declared** | Fixed wording, two pilot paraphrases per arm, sensitivity reported | We measure models *under given instructions*, not a stable trait |
| **Role is confounded with wording, position or decision outcome** | One record format for every role, at least 12 templates crossed with role, comparison within one probe claim, thresholds stored in ordinary sources with look-alikes, templates resampled | Absence evidence is worded differently, thresholds always sit in "general terms", and the two cannot be separated from their role |
| **What is required depends on the possible values** | Domains are published to the agent and sufficiency uses all of them | Real data rarely comes with stated ranges |
| Rules never use the same input twice, so that ground truth stays exact | Enforced on composed rules, violations rejected | Real policies often reuse a fact in several clauses |
| Containment treats a set missing one of eight items like one missing all | Best-set and core recall reported alongside | None |
| Declared links mistaken for causal use | Separate definitions, separate experiment, wording rules | Readers may still conflate them |

## Internal validity

| Threat | Mitigation | Residual |
|---|---|---|
| **Results true by construction.** Inside our harness context tracking never misses and always over-invalidates on observed atoms, missing core links imply missed revocations, and a clean type list catches any empty type | Stated openly in `03` and `05`. Such quantities are reference points, and H5 and H6 were rebuilt to avoid them. Such results are never presented as findings | Reviewers may still see part of the comparison as mechanical |
| Partial rules are designed by us, so we choose how useful they are | The degradation scheme is fixed before the pilot. Several coverage levels. Wrong rules included as a condition | Real rule quality is unknown |
| Conditioning on correct artifacts selects easier cases | Unconditional metrics, and analysis on worlds correct in both arms | Some selection remains |
| Batched inference is not bit-reproducible | Checkpoint, tokenizer, engine and decoding settings recorded with every response. Responses cached and released. Order of requests fixed and logged. A repeated order gave the same tokens in 40 of 40 answers (`12`, section 12.9) | Another order changed the declared evidence of 3 of 51 and 6 of 52 claims, so small differences in a single run mean little |
| Harm of a policy inferred from averages | Measured on the cases each policy actually gets wrong | Few cases when misses are rare |
| The probe claim is always true, so guessing "yes" looks like knowledge | Dropped findings are never asked for again. A condition without records measures guessing. Decisions and other claims are balanced | Accuracy on the probe alone says little |
| Wording hints at answers. Non-probe claims worded positively are true somewhat more often: this cue alone is right for about 58% of them | Answers are balanced overall. A model qualifies only if it beats a reader who uses this cue alone. The condition without records measures what can be guessed, and a pilot rule stops the study if it is clearly above one half | A small advantage to guessing |
| Few look-alikes for thresholds in the least cluttered worlds | Look-alikes for every type in the more cluttered ones. Results reported by dilution | Binding errors on thresholds are hard to see at the lowest dilution |
| Losing a link confused with changing a claim | Same proposition, same chain, same correct value. Other outcomes counted separately | Conditioning drops some worlds |
| Training-data familiarity | Fictional entities and unusual thresholds, closed-book control | Models may know the *kind* of policy |
| Bugs in the oracle | Two implementations, mock agents with known omissions | Shared misunderstanding of a rule |

## Statistical validity

| Threat | Mitigation | Residual |
|---|---|---|
| Correlated observations | Worlds are the resampling unit | Templates are shared across worlds. A template-level sensitivity analysis is included, but there are few templates |
| Many comparisons | Four primary tests with Holm correction. The rest labelled secondary | Secondary results need replication |
| Low power for small effects | Detectable differences stated in advance, with an allowance for unusable worlds | Cannot detect 5-point differences within a model |
| Near-ceiling containment | Pilot check and stopping rule | The study may end early |

## External validity

| Threat | Mitigation | Residual |
|---|---|---|
| **Synthetic worlds** | Three domains. A small naturalistic campaign is planned (`04`, section 4.11) | Real frequencies of change events and clutter are unknown. We cannot say which policy is best in deployment |
| **Open-weight models only** | Several families, two sizes in one family | Nothing is claimed about proprietary models |
| Fixed pipeline of up to two transformations | Optional four-step extension | Long-running agents not covered |
| No retrieval, small contexts | Excluded to isolate declaration. A cost sub-study with longer records | Retrieval misses would add to the errors we report. Re-reading may look better here than at scale |
| Honest agents and correct change notices | Stated scope | Adversarial behaviour and error detection untested |

## Conclusion validity and conduct

- **We hope the hybrid works.** Safeguards: hypotheses fixed in advance, weak spots of the hybrid listed (`06`, section 6.5), equal tuning effort, offline policies on shared traces.
- **Being overtaken.** Several groups name this gap. Repeat the literature search before the confirmatory run and before submission.
- **AI assistance.** This specification was drafted with AI help, including the literature reading. A human author should read the closest papers directly: 2611.35443, 2609.34455, 2610.17719, 2612.28144 and 2612.12564.
