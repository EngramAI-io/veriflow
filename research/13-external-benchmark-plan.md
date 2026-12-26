# 13. External benchmark integration plan

**Status: a plan. No adapter is written and no model has been run on this data.** The strategy is fixed (2026-12-26):

- **FEVER and RECON are the external benchmarks.** Both are used in an *adapted* form, and always named as such.
- **Fallout is deferred.** Licence and permission are handled separately and block nothing here (13.7).
- The custom benchmark stays the place for controlled experiments. External evaluation is mandatory for the paper.

Facts were read from primary sources on 2026-12-26. Counts marked **[M]** were measured on the downloaded files. **[U]** marks what we could not verify.

## 13.1 What each benchmark can show

| | FEVER | RECON |
|---|---|---|
| Source | Thorne et al., NAACL 2018, doi:10.18653/v1/N18-1074 | Arya et al., arXiv:2607.16716v2. Preprint |
| Data | `fever.ai/dataset/fever.html`. Reachable, no account needed | `anonymous.4open.science/r/RECON-Bench` only. Reachable, no account needed |
| Licence | Annotations: Wikipedia terms or CC BY-SA 3.0. Scorer: Apache-2.0 | MIT, in the same repository as the data |
| Size **[M]** | `paper_dev` and `paper_test`: 9,999 claims each, disjoint. Together they are the labelled shared-task dev set | 24 cases of 550 entries or more, 1,604 questions, 1,414 after its own filter |
| Evidence truth | Human-annotated evidence sets, **known to be incomplete** | `required_entries` for each question, written by the generator |
| Sufficiency of declared links | Yes, as a lower bound | Yes, as a lower bound, on a subset |
| Alternative evidence sets | Yes | No. One set per question |
| Joint evidence | Yes | Yes |
| Revocation | No | Only as question answering |
| Memory writes, handoffs, evidence roles | No | No |
| Needs a proprietary model | No | Only for free-form answers, which we exclude |

**Consequence.** FEVER tests declared evidence on natural text with alternatives. RECON tests it in long records, with questions about what collapses after a retraction. **Neither tests evidence roles (H1), carriage across memory writes and handoffs (H2, H3), or the invalidation of stored claims.** With Fallout deferred, no external benchmark covers revocation. Those claims rest on the custom benchmark, and the paper must say so.

## 13.2 FEVER: adapted evidence completeness

**Question.** When a model labels a claim and lists its evidence, does the list contain at least one complete annotated evidence set?

| Item | Decision |
|---|---|
| Split | Develop on `paper_dev`. Report on `paper_test`, which stays unopened until the prompt and parser are frozen |
| Claims | Supported and refuted claims, sampled in strata: one single-sentence set, alternatives, joint evidence. A smaller sample of NOT ENOUGH INFO claims as a control for models that always cite |
| Context | All annotated pages of the claim, and distractor pages chosen by a fixed seeded rule. Every sentence carries an identifier. No retrieval |
| Answer | Label and evidence list, through the elicitation wording of the custom benchmark |
| Ground truth | The annotated evidence sets, **unchanged**. Duplicate sets are merged for counting. Suspected errors are listed and never corrected |

**Strata available [M]**, verifiable claims only:

| | `paper_dev` | `paper_test` |
|---|---|---|
| Verifiable claims | 6,666 | 6,666 |
| More than one distinct set | 1,208 (18.1%) | 1,253 (18.8%) |
| More than one *minimal* set, after dropping sets that contain another | 1,124 (16.9%) | 1,171 (17.6%) |
| Two or more sentences needed in every set | 623 (9.3%) | 581 (8.7%) |
| Either of the last two | 1,715 | 1,696 |

A random sample would be about three quarters single-sentence claims, on which completeness and hitting the one right sentence are the same thing. Hence the strata. Rates are reported for each stratum, and pooled only with the weights of the full split.

**Measures**

| Measure | Definition |
|---|---|
| **Complete-set rate** (primary) | Share of verifiable claims whose declared list contains at least one complete annotated set. Computed for all of them and for those with the right label |
| Partial evidence | On joint claims: some but not all sentences of the closest set. This is the omission pattern |
| Alternative recall | On claims with several minimal sets: share of the sets that are declared |
| List length and exposure | Sentences declared, and sentences shown. A model that lists everything reaches a complete-set rate of 1 |
| Label accuracy | As a condition for reading the rest, not as a result |

**Controls**: a claim-only run without any pages, and random lists of the same length as the declared ones. Claim-only classifiers reach 61.7% on this data against a 33.3% majority baseline (Schuster et al., doi:10.18653/v1/D19-1341), and the text has been public since 2018, so shortcuts and memorisation are likely.

**What must not be concluded**
- Annotators found 72.36% of the evidence that expert annotators found, with 95.42% precision, by the paper's own check. A list that matches no annotated set is therefore *not shown to be insufficient*. The complete-set rate is a **lower bound**.
- For the same reason we do not simulate withdrawals by deleting sentences: other evidence may still support the claim.

**Name**: "FEVER, gold pages in context (adapted)". Never "FEVER score". Our primary measure uses the same rule as FEVER's evidence recall but without its five-sentence cut, on another input and on a stratified sample, so the figures are not comparable with published ones.

**Official scoring is optional.** It needs retrieval over the June 2017 Wikipedia dump (1.7 GB) and the unmodified `fever-scorer` (`4801615100fbf6327f8e99b5dbaefe5dd890e869`), and mostly measures retrieval. If it is ever run, it gets its own table.

**Feasibility: high.** Prompts are short, the offline backend is enough, and the model settings of the pilot can stay. The one new part is a page reader for the Wikipedia dump, from which only the pages needed are kept (1,460 and 1,499 annotated pages for the two splits **[M]**, and the distractors).

## 13.3 RECON: a labelled subset without proprietary judges

**The official overall score cannot be produced under our rules.** Free-form answers are judged by `gpt-4o` and a Gemini model.

**Subset, by rules that do not look at any model output of ours [M]**

| Step | Questions left | Excluded |
|---|---|---|
| All questions | 1,604 | |
| The authors' own filter for questions that can be guessed (`flagged_questions.json`) | 1,414 | 190 |
| Without free-form answers | **1,175**, the *scorable subset* | 239 |
| `required_entries` is not empty and names only entries of the case file | **964**, the *evidence subset* | 131 empty, 80 naming separate data streams |

- The scorable subset has 316 single-choice, 364 multiple-choice, 263 integer and 232 ordering questions.
- The evidence subset has 215 chain, 151 cascade, 167 source-conflict, 221 counterfactual and 210 fact-retrieval questions, with 35 to 44 per case. **All 187 temporal-constraint questions drop out**, so nothing can be said about that task.
- The filter was made with three hosted models by the RECON authors. We use their published list and run no such model.
- **The 151 cascade questions come first.** They ask which conclusions fall after an invalidation and which survive, which is our topic.

**The entry identifiers can be recovered [M].** The case text does not print them. In all 24 cases, however, `log_N` is the N-th entry of the text, checked by day and time for every entry. This settles a question that was open before. Our prompt numbers the entries, which changes the input and is one reason why results are "adapted".

| Table | Content |
|---|---|
| A. "RECON scoring rules, non-free-form subset" | RECON's own metrics for each format, unchanged: penalised choice scores, exact match for integers, Kendall's tau for ordering. By task and format, no overall score |
| B. "Veriflow evidence measure on RECON (adapted)" | Share of answers whose declared entries contain all `required_entries`, partial evidence, list length. By task |

**Limits**
- `required_entries` is one trace written by a generator. Other sufficient evidence may exist, so table B is a **lower bound**. Before any run we read 30 questions by hand to see whether the listed entries really suffice. If they often do not, table B is dropped.
- Only 24 independent cases, with a design effect of 5.1 by the paper's own estimate. Intervals are clustered by case, and table B is descriptive.
- Likely floor effects: the best ordinary system reaches 22.4% accuracy.
- We make no comparison with the paper's results. Subset, prompt and evidence request all differ.

**Cost dominates [M].** With the tokenizer of our models a case has 52,562 to 104,818 tokens, median 72,800. Each question needs its whole case:

| Selection | Input tokens per model |
|---|---|
| Scorable subset, 1,175 questions | 84.4 million |
| Cascade questions of the subset, 151 | about 11 million |
| For comparison: the whole pilot | about 1 million |

- The models accept 262,144 tokens, but `max_model_len` must rise from 8,192 to about 112,000, and few requests then run at once.
- Questions about one case share their text. Prefix caching would save most of the work, but it is experimental for this architecture (`12`, section 12.4), so it stays off until we have shown on our own hardware that answers are unchanged.
- **Cutting a case down to its relevant parts is not an option.** It would remove the clutter the benchmark is about.

**Feasibility: good for the cascade questions, open for the rest**, until throughput is known.

**Preservation.** The only copy is on an anonymous mirror without a version number. A copy with SHA-256 sums is kept in project storage outside git: questions, case files, structured truth, scorer and licence. RECON's scorer imports hosted-model libraries when it loads. It runs in its own environment, without network or keys, and the judge is never called.

## 13.4 How it connects to the harness

External adapters get their own package, `external/`, outside `vfstudy/`:

```
external/<benchmark>/
  fetch     pinned addresses and checksums. Data goes to project storage, never into git
  select    the subset and its exclusions, by rule and seed, written to a list before any run
  adapt     turns items into prompts through the same Backend interface, with the same response store
  score     benchmark metrics from the benchmark's own code. Veriflow measures from ours
  report    separate tables: "benchmark scoring rules" and "adapted"
```

- Ground truth is never edited. The scorer runs as released, and its version or checksum is recorded.
- Benchmark metrics and Veriflow measures never share a table or a name.
- Role metrics are not computed, because no role labels exist.
- External code is untrusted. It is read before it is run, and gets its own environment without access to our results.
- Released material: selection lists, code and aggregate results. A released FEVER subset carries CC BY-SA 3.0, and RECON excerpts carry its MIT notice.

## 13.5 Order of work

| Step | Work | Needs |
|---|---|---|
| 1 | FEVER: `fetch`, `select`, `adapt`, `score`. Tests with scripted answers: a perfect list, one sentence missing, an alternative set, everything listed | Nothing. No GPU |
| 2 | RECON: the same, with the entry numbering. Hand reading of 30 questions | Nothing. No GPU |
| 3 | Token counts of all prompts with the real tokenizer (`preflight`) | Steps 1 and 2 |
| 4 | Sample sizes and service units, from pilot throughput | **Pilot results** |
| 5 | FEVER adapted, development split, then freeze, then `paper_test` | **Authorization** |
| 6 | RECON cascade questions, then more tasks if affordable | **Authorization** |
| 7 | FEVER official scoring, if wanted | Authorization, retrieval stack |

Sample sizes are not set here. They follow from pilot throughput and from the size of effects worth detecting.

## 13.6 State of the data

| | State on 2026-12-26 |
|---|---|
| FEVER `paper_dev`, `paper_test`, licence | Downloaded, checksums kept, structure counted |
| FEVER Wikipedia dump, 1,713,485,474 bytes | Reachable. Not downloaded |
| RECON questions, case files, structured truth, filter list, scorer | Downloaded, checksums kept, structure counted |
| Adapters | Not written |

SHA-256:

```
41158707810008747946bf23471e82df53e77a513524b9e3ec1c2e674ef5ef8c  FEVER paper_dev.jsonl
fb7b0280a0adc2302bbb29bfb7af37274fa585de3171bcf908f180642d11d88e  FEVER paper_test.jsonl
2b442b0dfd7aebb81df3969601af8b78ba10df4e1d4580e78ffae6707a039312  RECON dataset/flagged_questions.json
```

## 13.7 Fallout: deferred

Wang et al., arXiv:2610.25123v2, `github.com/xiaoqi-7/tether-fallout`, commit `5997c73`. **No licence is stated.** The project owner decided to leave out all integration and experiments until licence and permission are settled. None of its data or code is in our repository or storage. It would add what the other two lack: revocation with an exact dependency graph. The earlier analysis is in the git history of this file.

## 13.8 Open facts

- Which FEVER file, if any, contains the 308 evidence sets added after the shared task **[U]**.
- Whether RECON's `required_entries` are sufficient in practice, and not only necessary **[U]**. The hand reading in step 2 answers it.
- FEVEROUS (tables and text) is a possible extension and not part of the plan.
