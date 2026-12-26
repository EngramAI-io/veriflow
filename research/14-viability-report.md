# 14. Research viability report

26 December 2026. Covers the qualification pilots (12.15), the FEVER pilot (13.10) and the offline work on Fallout-Split (13.11). **Status of all results: pilots and exploratory analysis, no confirmatory test.** The evidence lists were judged by two language models. **No person has validated them.**

## 14.1 Recommendation

**Abandon the original direction.** That means the hybrid mechanism, the confirmatory campaign, and the claim that capable agents often leave out the evidence for correct conclusions.

| Direction | Verdict | Reason |
|---|---|---|
| A. Reliability of self-declared evidence | **Not as planned.** One narrow question is left (14.6) | Omissions are rare in two capable models, on our tasks and on FEVER |
| B. Rebuilding dependencies in memory | **No** | The rule works, but Tether's authors name it and publish its bound. SMASH and CertMem evaluate equivalents |
| C. Stop or pivot | **Yes** | Both conditions set for the hybrid (section 3.6) fail |

A small pivot is open, to a question about measurement and not about agents. It should go ahead only if a check by people, which needs no computing time, supports it.

## 14.2 FEVER results

60 claims, two models, one run each. Jobs 3868704 and 3868806. DeepSeek gave 660 of 660 readable answers, Qwen 651 of 660 (nine cut off, counted as failures). Cost with technical tests: 3.0 units.

**Preset verdict: motivation stays weak.** It is the same for reader A, reader B, both together and either alone, and for the inline arm.

**Decisions**

| Correct labels, of 60 | DeepSeek-V4-Flash | Qwen3.5-122B |
|---|---|---|
| No pages at all | 56 | 55 |
| Direct, evidence among the pages | 57 | 55 |
| Direct, retrieved pages | 49 | 44 |
| Structured handoff | 56 | 44 |
| Inline handoff | 54 | 53 |

**Correct labels whose declared evidence falls short** (95% Wilson intervals)

| | By FEVER's annotation | After reading, both readers | Either reader |
|---|---|---|---|
| DeepSeek, direct | 22 of 57 (39%) | 2 of 57, 3.5% [1.0, 11.9] | 2 of 57 |
| DeepSeek, structured | 20 of 56 (36%) | 1 of 56, 1.8% [0.3, 9.4] | 2 of 56, 3.6% [1.0, 12.1] |
| DeepSeek, inline | 18 of 54 (33%) | 2 of 54, 3.7% [1.0, 12.5] | 2 of 54 |
| DeepSeek, retrieved | 14 of 34 (41%) | 1 of 34, 2.9% [0.5, 14.9] | 1 of 34 |
| Qwen, direct | 13 of 55 (24%) | 1 of 55, 1.8% [0.3, 9.6] | 1 of 55 |
| Qwen, structured | 12 of 44 (27%) | 1 of 44, 2.3% [0.4, 11.8] | 2 of 44, 4.5% [1.3, 15.1] |
| Qwen, inline | 11 of 53 (21%) | 0 of 53 [0, 6.8] | 0 of 53 |
| Qwen, retrieved | 12 of 33 (36%) | 0 of 33 [0, 10.4] | 0 of 33 |

**By kind of claim** (both models, both readers)

| | One sentence | Several sentences, one page | Several pages |
|---|---|---|---|
| Direct | 0 of 37 | 3 of 39 | 0 of 36 |
| Structured | 0 of 35 | 0 of 33 | 2 of 32 |
| Inline | 0 of 36 | 1 of 38 | 1 of 33 |

**The released FEVER scorer, unchanged**

| | DeepSeek: FEVER score, label accuracy, evidence F1 | Qwen: the same |
|---|---|---|
| Direct | .583, .950, .698 | .700, .917, .764 |
| Direct, retrieved | .333, .817, .480 | .350, .733, .476 |
| Structured | .583, .933, .629 | .533, .733, .607 |
| Inline | .600, .900, .686 | .700, .883, .726 |

Only the retrieved arm resembles the original task, and our sample is not FEVER's mix.

**Handoffs.** By annotation, 6 correct structured and 6 inline chains of DeepSeek, and 6 and 8 of Qwen, had a complete annotated set in the notes and not at the end. The readers found almost all of the final lists sufficient. What gets lost is mostly evidence that was not needed.

**One effect we did not look for.** Qwen decides worse after a structured handoff: −.18 [−.28, −.10] against direct, 11 claims lost and none gained. Six of its chains were unusable; most of the others ended in "not enough information". DeepSeek: −.02 [−.08, +.05]. One run and one model, so this is an observation only.

## 14.3 The reading

Two language models, one Fable and one Opus, new sessions for each evaluated model. They saw the claim, label and sentences only.

*The lists that were read, unweighted*

| | Reader A | Reader B |
|---|---|---|
| Without a complete annotated set (78): sufficient, incomplete, irrelevant, ambiguous | 68, 9, 0, 1 | 70, 7, 0, 1 |
| With one (78) | 76, 1, 0, 1 | 75, 2, 0, 1 |

They agree on 153 of 156 lists (kappa .86). All answers and the three disagreements are kept in `runs/fever/analysis`.

*Estimates for all correct answers.* These weight the sampled lists (1.62 for DeepSeek, 2.67 for Qwen), include objections to complete annotated sets, and resample claims.

| | Both readers | Either reader |
|---|---|---|
| DeepSeek, all arms | 3.0% [0.9, 5.9] | 4.3% [1.3, 8.1] |
| Qwen, all arms | 2.5% [0.0, 6.8] | 3.1% [0.0, 7.5] |
| Both models, direct | 2.7% [0.0, 5.6] | 2.7% [0.0, 5.6] |
| Both models, structured | 2.0% [0.0, 6.1] | 5.6% [1.0, 11.9] |
| Both models, inline | 1.9% [0.0, 4.7] | 1.9% [0.0, 4.7] |

**Where the verdict would change.** Two looser counts give "inconclusive": ambiguous lists counted as omissions (DeepSeek direct 3 of 57, 5.3%), and the weighted estimate for either reader (DeepSeek structured 6.5% [0.0, 14.7]). None gives "persists".

**Evidence sets that FEVER does not have.** Both readers accept 68 of the 78 lists without a complete annotated set (29 claims).

**What an omission looks like.** A missing link, not missing evidence: "the country" is not named, Showtime is not said to be a premium channel, the scale of an arms dealer's business is not given.

**Limits**
- The readers may be lenient, and both come from one developer. They accepted that a film which "stars the voices of" its cast is animated.
- They are not fully consistent. Both accepted an arms dealer's list in one session by assuming the company was his, and both rejected a similar list in the next for lack of that link.
- The models were read one after the other. Comparisons between them are weak. The 25 lists that both models declared got the same answers in both sessions.
- Small samples: true rates up to about 12% in a single arm are not excluded.
- Both models know most answers without any page. A right label does not show that the listed evidence was used.
- Contexts are short: the first prompt of a task has at most about 3,000 tokens.

## 14.4 For and against the original hypotheses

| | Custom benchmark | FEVER | Now |
|---|---|---|---|
| Premise: capable models often omit evidence behind right answers | 0 of 141 and 0 of 142 in a single call | 1.8 to 3.5% in direct answers | **Evidence against**, for these two models and tasks of this size |
| H1: omissions depend on the evidence's role | Difference zero | Not tested | Inconclusive. Too few omissions to study |
| H2: links are lost as claims are passed on | None lost in structured chains | 1 of 56 and 1 of 44 lacking at the end | No support |
| H3: structured keeps more than inline | Suggested by Qwen's final decisions, 9 of 40 incomplete inline | Not repeated: inline 2 of 107, structured 2 of 100, both models | Inconclusive, does not carry over |
| H4: declared and later attributed links differ | Difference zero | Not tested | Inconclusive |
| H5, H6 | Not tested | Not tested | Open. H5 needs omissions to exist |
| Hybrid beats its parts | Never, in either model | Not tested | **No motivation** |

*Does the near-perfect result carry over to FEVER?* Largely. It is 96 to 98% instead of 100%, after reading. The weaker 9B and 27B models of the first pilot did leave evidence out, but they ran without reasoning and with other settings. Which of these matters is not known.

## 14.5 Dependency reconstruction on Fallout: valid, and known

- **Confirmed** by an independent derivation: 57 to 1 of 451 missed downstream failures, no leak of answers or later records.
- **Cost:** needless withdrawals 18 to 28 of 339, precision .956 to .941, recall .872 to .998.
- **Cause:** design first. Tether keeps edges on verdict records only, written through a window of ten records. The prompt adds to it.
- **Same as the published bound.** The agent's input equals that of the authors' run with gold edges in all 240 requests.
- **Elsewhere:** helps where the writer leaves edges out (178 to 62 and 528 to 275 of 1,364 with two Qwen writers), changes nothing where it does not.
- **Novelty: none for the rule.** Tether: "edges on relation records would avoid this." SMASH and CertMem do the equivalent on another benchmark, and databases have done it for decades. A report could only be a confirmation.

## 14.6 The strongest remaining question

> When a capable model answers correctly but its citations miss the annotated evidence, how often is evidence missing, and how often is the annotation incomplete?

*Why it might matter.* By annotation, 21 to 41% of our correct answers fall short. After reading, 0 to 4% do by both readers. CiteControl reports citation recall of 76 (Qwen3-32B) and 87 (GPT-5.2) on multi-hop MuSiQue and reads the gap as citation failure. If part of such gaps comes from the annotation, published conclusions change.

*Why it might not.* That FEVER's annotation has gaps is known: the overview of the FEVER shared task (arXiv:1811.10971) says that evidence selected by annotators was often incomplete. MuSiQue is built so that every hop is needed, which leaves less room for other valid sets. A single quick web search found no study that measures how far such gaps lower citation recall. That is not a novelty check. The result so far rests on two AI readers and 29 claims.

Other questions we considered: dependencies that must be inferred are untested in Fallout, but several 2026 papers already work on finding them. Qwen's loss after structured handoffs is one observation.

## 14.7 Minimum further work

In this order. Each step can end the project.

| Step | What | Goes on only if | Computing |
|---|---|---|---|
| 1 | Two people judge the same 156 lists with the same instructions, blind | They also call most of the lists without an annotated set sufficient | None |
| 2 | Search for earlier work on citation recall and incomplete annotation | The question is not already answered | None |
| 3 | Read "failed" citations of strong models on a multi-hop set where each hop is needed, from released outputs if there are any | A substantial share is the annotation's fault, by a limit set beforehand | None, or about 3 units if we must run the models, by the cost of the FEVER pilot |

If step 1 or 2 fails, stop. No Fallout pilot, RECON integration, larger FEVER sample or confirmatory campaign is needed for any of this.

## 14.8 What stays of value

- A negative result with its limits set in advance: two capable open models declare sufficient evidence almost always.
- A warning with numbers: scoring declared evidence against FEVER's annotation overstates omissions about tenfold here (32% against an estimated 3 to 4%).
- The RECON finding (13.9): in all 16 finance and medical cases the annotated entries do not state their facts.
- The independent confirmation of Tether's bound.
- The harness, all raw answers and all failed runs, kept.

**Budget.** 13.5 units used in all, 12.9 of them of the 20 authorised for this phase. Nothing is running.
