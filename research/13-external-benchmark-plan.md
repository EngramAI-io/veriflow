# 13. External benchmark integration plan

**Status, 2026-12-26: the FEVER pilot (13.10) is done; its results are in section 14. Fallout-Split is assessed as a second benchmark (13.11). RECON is deferred (13.9).** Sections 13.1 to 13.8 are the earlier plan and stand where the later ones do not differ. It said:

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

## 13.7 Fallout: deferred (replaced by 13.11)

Wang et al., arXiv:2610.25123v2, `github.com/xiaoqi-7/tether-fallout`, commit `5997c73`. **No licence is stated.** The project owner decided to leave out all integration and experiments until licence and permission are settled. None of its data or code is in our repository or storage. It would add what the other two lack: revocation with an exact dependency graph. The earlier analysis is in the git history of this file.

## 13.8 Open facts

- Which FEVER file, if any, contains the 308 evidence sets added after the shared task **[U]**.
- Whether RECON's `required_entries` are sufficient in practice, and not only necessary **[U]**. The hand reading in step 2 answers it.
- FEVEROUS (tables and text) is a possible extension and not part of the plan.

## 13.9 RECON: feasibility findings, 2026-12-26. Deferred

No model was run. `external/recon/narrated.py` reproduces the counts. It compares the words of each fact in the released graph with the text of the entry that the graph names for it. Five case files fetched again that day are identical to our copy.

**In the finance and medical cases the annotated entries do not state their facts.** Share of entries that contain at least half of the words of their fact:

| Annotated entry | Crime (8 cases) | Finance (8) | Medical (8) |
|---|---|---|---|
| Step of an evidence chain | 94% of 320 | 0% of 280 | 0% of 248 |
| Notice of an invalidation | 100% of 32 | 0% of 32 | 0% of 32 |
| Statement in a conflict | 92% of 64 | 0% of 64 | 5% of 64 |

- Many of these entries hold filler text such as "investigative sequence step 3 status update". The graph holds the finding, but the text shown to a model does not. Other entries of the case cover some of the facts in part.
- **Completeness against `required_entries` means nothing in those 16 cases.** Citing every annotated entry would not support the answer. Two medical and two financial cases, as first planned, would have measured the defect and not the models.
- **In the crime cases the cascade questions are a lookup.** The notice itself lists the conclusions that fall, so one entry is enough, and `required_entries` has one entry (two for ordering questions).
- Usable for declared evidence: 151 questions in the crime cases (50 chain, 47 cascade, 54 conflict) whose every annotated entry states its fact. Six of the eight cases have at least two of each kind.
- The word count is a rough measure. A share near zero across all entries of a kind is still clear.
- **Length**: a crime case has 56,632 to 99,200 tokens for DeepSeek-V4-Flash and 61,178 to 104,818 for Qwen3.5-122B. The qualified settings allow 20,480, so both would need new settings. By an upper estimate, DeepSeek-V4-Flash would need four GPUs.
- The released code gives all three domains the same system prompt about "a criminal investigation".

## 13.10 FEVER pilot, 2026-12-26: fixed before any model saw it

Exploratory. Code and sample in `external/fever`. FEVER now comes first and RECON is deferred, by decision of the project owner. This pilot replaces 13.2 where they differ: `paper_dev` only, 60 claims, handoffs added. `paper_test` stays unopened.

**Question.** Does a correct label come with incomplete declared evidence on a benchmark that we did not build?

**Sample.** `manifest.json`, drawn with seed 20261226 before any inference. 60 claims, 10 supported and 10 refuted of each kind. Kinds go by the *minimal* annotated sets of a claim, and claims whose sets are of different kinds are left out.

| Kind | Eligible in `paper_dev` | In the pilot |
|---|---|---|
| One sentence is enough in every set | 5,775 | 20 |
| Several sentences of one page in every set | 70, of which 28 refuted | 20 |
| Several pages in every set | 553 | 20 |

Twelve more claims, two of each kind and label, serve the technical test only. The equal shares do not reflect FEVER, so pooled figures describe this sample.

**Material.** Original claims, labels, annotated sets and the Wikipedia snapshot of June 2017. Pages are shown whole, line by line, with bracket codes such as `-LRB-` written as characters. Each sentence has a random four-letter identifier.

**Conditions**, identical for both models. Settings are the qualified ones (`configs/qualification.toml`), unchanged.

| Arm | What the model sees |
|---|---|
| Claim only | No page, and a request to guess from what the model knows. Shows how far labels can be guessed or remembered |
| Direct | Controlled context: all annotated pages, filled up to six pages with the best ranked other pages, in random order. Nothing marks the annotated sentences |
| Direct, retrieved | The five best pages by BM25 over all 5,416,536 pages. The ranking sees the claim only. A complete annotated set is among them for 15, 16 and 4 of the 20 claims of each kind |
| Structured handoff | Controlled context. Two readers with three pages each write findings, a colleague passes them on, a third decides without seeing the pages. Evidence in its own field |
| Inline handoff | The same, with the identifiers inside the note |

Wording, reading rules and enforcement of the form follow the custom benchmark. Evidence lists may be empty and may hold any text. Notes have 40 words, the longer of the two limits used there.

**Checked before freezing.** An independent audit (Fable) recomputed the sample from the raw annotations and found no mark that gives the annotated sentences away. It led to five repairs, among them a guessing prompt that contradicted itself and a count of identifiers that a model names in its note but leaves out of its list. Two properties remain: annotated pages are longer than the others (median 958 against 421 characters), and in 9 of the 20 claims across pages one reader happened to get a complete set.

**Outcomes.** Each answer gets the first that applies:

1. *Unusable*: an answer of the arm cannot be read.
2. *Retrieval failure*: no complete annotated set was shown.
3. *Wrong decision*: the label differs from the annotation.
4. *Incomplete declaration*: the label is right, and the list holds no complete annotated set.
5. *Complete*.

**Main measure**: incomplete declarations among right labels with the evidence shown, for each model and arm, with 95% Wilson intervals. Reported in two versions:

- **By annotation.** An upper limit for true gaps, because the annotated sets are not exhaustive and some ask for more than the claim needs.
- **After blind reading.** Two independent readers see the claim, the label and the declared sentences with their page titles. They say whether these are enough to reach the label without outside knowledge. Lists with a complete annotated set are mixed in and nothing says which is which, or which model or arm wrote them. An empty list counts as incomplete without reading. If the readers disagree, both results are given. The readers are AI models, not humans, and the report says so.

Also reported: outcomes by kind of claim, missing and not annotated sentences, the stage at which evidence is lost, paired differences between arms (bootstrap over claims), and **the released FEVER scorer, unchanged, in its own table**. Its score needs the right label and a complete set among the first five sentences. With the controlled context it is not comparable to published scores.

**How the result will be read**, set now:

| Verdict | Condition |
|---|---|
| Incompleteness persists | After reading, at least 10% of right labels in the direct or the structured arm of at least one model lack enough evidence, and the lower end of the interval is at least 5% |
| Motivation stays weak | After reading, at most 5% in the direct and the structured arm of both models |
| Inconclusive | Anything else, or fewer than 30 right labels in an arm |

The inline arm is judged by the same limits but separately, since it is known to lose evidence.

**Stopping rules**
- The technical test must show at least 95% readable answers and no prompt over the limit. Otherwise the pilot does not start.
- One run for each model. No retries, no more claims, no harder material, whatever the result.
- A run cut off by the time limit continues from its saved answers. The total stays within the authorised 20 service units.
- The technical test may lead to a repair of the program, never to a change of sample, measures or limits.

## 13.11 Fallout-Split: assessment, 2026-12-26. No inference

Wang et al., arXiv:2610.25123v2, `github.com/xiaoqi-7/tether-fallout`, commit `5997c73`. Read by decision of the project owner, who takes it up as a further external benchmark. This replaces 13.7. Checks in `external/fallout`; they need the repository, which is not part of ours.

**Availability.** One anonymous commit of 2026-10-18 with generator, three datasets, prompts, scorers and full run outputs. **There is still no licence**, neither in the files nor on GitHub. Reading and local analysis are possible. Releasing its data, changed versions or excerpts needs the authors' permission. Clone in project storage outside git.

**Structure**

| | Fallout-Split |
|---|---|
| Worlds | 20: 8 software, 7 research, 5 manufacturing |
| Sessions per world | 33 to 51: relations 633 in all, failures 120, routine 60 |
| Requests and candidates | 240 and 959, of which 451 downstream of a failure and 169 failed themselves |
| Dependencies | 874: 291 stated in the session of the verdict, 326 earlier, 257 later |
| History | Recorded once with `gpt-6-luna`. Every memory reads the same one |

**Ground truth is sound.** Recomputing all 959 verdicts and distances from the graph gave no disagreement. Support is conjunctive only: everything an object rests on must hold.

**What it can measure**

| Question | Answer |
|---|---|
| Dependency preservation across sessions | **Yes.** Its core strength |
| Downstream invalidation and wrong publications | **Yes**, by distance from the failure |
| Completeness of *self-declared evidence for a conclusion* | **No.** The verdict comes from a checking service and not from the model. Dependencies are given in plain sentences ("analysis thrush v1 is computed from dataset grouse v4"). The model copies relations and does not say what its own judgement rests on. The authors state the limit themselves: dependencies that must be inferred are not tested |

**The lost edges are mostly not lost.** We re-read the released Tether stores, all written by `gpt-6-luna`:

| Dependencies on Fallout-Split | Total | On the verdict record | As a separate fact in the same store | In neither |
|---|---|---|---|---|
| Stated with the verdict | 291 | 291 | 289 | 0 |
| Stated earlier | 326 | 274 | 325 | 1 |
| Stated later | 257 | 169 | 254 | 3 |

136 of the 140 missing edges are in the store as facts. Tether follows only the edges on verdict records. If the facts are followed too, with the store unchanged:

| Served at the request | Verdict edges only | Facts too |
|---|---|---|
| Failing downstream and not withdrawn | 57 of 451 | **1 of 451** |
| Passing and withdrawn without need | 18 of 339 | 28 of 339 |

All 40 unsafe publications that the authors trace to a missing edge would have been withdrawn. This is a fixed rule without any model, tested after the fact on one model's stores. **The idea is not ours.** Tether's authors name it ("edges on relation records would avoid this") and publish the bound with gold edges; SMASH and CertMem evaluate equivalents on another benchmark (section 1.3). It sets a bar: **a hybrid must beat it, and on this dataset there is little left to win.** A gain over Tether alone would not be evidence for the hybrid.

**Independent check, 2026-12-26.** An assistant model (Fable) derived all of this again with its own code, without seeing ours (`external/fallout/verify`). No model was run on the data.

*The counts hold.* Its copy of Tether's withdrawal rule reproduces all 17,013 candidate states and 42,400 records in the released live runs. 57 → 1 of 451 is confirmed.

| Fallout-Split, candidates with a stored passing verdict | Verdict edges only | Facts too | Difference (95%, over worlds) |
|---|---|---|---|
| Failing downstream, still served as passing | 57 of 451 | 1 of 451 | −.124 [−.186, −.073] |
| Passing, withdrawn without need | 18 of 339 | 28 of 339 | +.030 [+.009, +.056] |
| Precision of withdrawal | .956 | .941 | −.015 [−.033, .000] |
| Recall of withdrawal | .872 | .998 | +.126 [+.074, +.189] |

*What the agent would have done is known.* With the facts followed, the agent gets the same input, letter for letter, as in the authors' own run with gold edges, for all 240 requests. That run published 1 of 451 failing downstream candidates against 41, with .651 checks per candidate against .602. **Our rule reaches the bound that the authors published and does not go beyond it.**

*Why Tether misses the edges.* Edges live only on verdict records.

| Case | Edges written |
|---|---|
| Relation stated earlier, its fact among the ten records the writer sees | 274 of 274 |
| Relation stated earlier, its fact not among them | 0 of 52 |
| Relation stated later, the verdict among them | 168 of 236 |
| Relation stated later, the verdict not among them | 1 of 21 |

So it is mainly the design (edges on verdicts, written through a small window), partly the prompt (it asks for an update only if a record's standing changes), and hardly the writer's ability. The evaluation is sound, but its "edge recall" understates what the store knows.

*How the rule recovers them.* A fact such as "analysis thrush v1 is computed from dataset grouse v4" is read as an edge from its subject to the other object. Edges from all facts and verdicts are then followed together when the memory is read.

*No leak.* The rule reads only the store as it was at the request. No store holds a later record. The check's reading of facts needs no list of names from the answers; our first version took names from there, and the numbers are the same without it. It does use the form "name vN" and the convention that the subject is the dependent object.

*The needless withdrawals.* All ten extra ones follow true edges. They arise because Tether also withdraws when a newer version of an ancestor exists although the older one still passes. The authors' run with gold edges withdraws the same ten.

*Does it hold elsewhere?*

| Run | Failing downstream, served as passing | With facts | Gold edges |
|---|---|---|---|
| Split, `gpt-6-luna` | 57 of 451 | 1 | 1 |
| Core, `gpt-6-luna` | 0 of 257 | 0 | 0 |
| Mixed, `gpt-6-luna` | 7 of 1,364 | 7 | 7 |
| Mixed, Qwen3.5-27B | 178 of 1,364 | 62 | 62 |
| Mixed, Qwen3.5-35B | 528 of 1,364 | 275 | 268 |
| Mixed, DeepSeek-V4.1-Flash | 17 of 1,364 | 0 | 0 |

It helps where the writer leaves edges out and never does worse on this measure. The weakest writer keeps a large rest, mostly failures that were never recorded. With a stricter reading of facts, eight cases remain on Split instead of one: 68 relations use words outside the generator's list. All of this is template text. Relations that must be inferred are untested, by the authors and by us.

*A plain memory does as well.* Following facts in the store **without** any edges leaves 1 of 451 on Split.

*Known already.* See the note above and section 1.3. A fair description is "a constructive confirmation of a published bound".

**Shortcuts and weaknesses**
- Relations follow fixed sentence patterns. Reading any two objects named on one line already finds 813 of the 874 dependencies.
- Checking everything is always right. The rate of wrong publications says nothing without the number of checks.
- Strong models may simply check. In the paper, DeepSeek-V4.1-Flash with the plain memory published nothing wrong downstream on Fallout-Mixed, with 0.98 checks per candidate. The rule *forced* (no check if memory says passed) is needed to see what the memory does.
- 40 of 160 families never fail, and worlds are the unit of analysis: 20 at most.
- An open issue in the repository asks whether publishing and then holding counts as unsafe. Both counts should be reported.
- Object names are invented words, so memorised answers are unlikely.

**Realistic and hard enough?** Realistic in shape: many sessions, small memory windows, failures reported far from what they affect. Not in content: short template-like records. We expect copying the relations to be easy for both models. The hard part is deciding what to keep and link when a relation arrives without its verdict.

**What we would do differently from the paper**

| Paper | Ours |
|---|---|
| Is a memory with edges safer than one without? | Where does a dependency get lost: not written, written but not linked, or linked but not followed? |
| Edges asked for by the writer's prompt | The same, and the agent's own statement of what its publishing decision rests on |
| Reasoning off, hosted main model | Two open-weight models with reasoning, on our nodes |
| Verdict edges only | Facts followed as well, as the baseline any hybrid must beat |

**Integration.** Its evaluation code expects an OpenAI-compatible server, Python 3.10 and a small embedding model for retrieval. We would write an adapter to our offline engine that keeps its prompts, retrieval, protocol and scorer. Tool calls would be answered from the released `oracle.json`. Two to three days of work for a person would be a guess; none of it exists yet.

**Mini-pilot of eight worlds, proposed and not authorised.** Drawn with seed 20261226, by domain: `w03 w14 w15` software, `w00 w11 w16` research, `w10 w17` manufacturing. 333 sessions, 96 requests, 389 candidates (187 downstream, 66 failed themselves), 362 dependencies (119 with the verdict, 155 earlier, 88 later).

| Arm | Model calls for each model |
|---|---|
| Check everything (no memory) | 400 |
| Plain memory | 333 to write, 400 to serve |
| Tether | 333 to write, 400 to serve |
| Tether, facts followed | 0 to write, 400 to serve |
| **Total under the rule *forced*** | **about 2,300** |

| | DeepSeek-V4-Flash | Qwen3.5-122B |
|---|---|---|
| Tokens per call in our pilot, mean | 1,489 | 7,385 |
| Estimated time | about 1 h | about 3 h |
| Estimated cost on `ghx4` | about 2 units | about 6 units |

Writing is slow because the sessions of a world come one after another: up to 51 steps with 16 worlds side by side. The figures are rough and assume as much reasoning per call as in our pilot. The interactive partition costs twice as much, and its 2-hour limit is too short for Qwen in one job.
