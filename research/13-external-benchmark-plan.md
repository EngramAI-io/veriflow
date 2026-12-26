# 13. External benchmark integration plan

**Status: a plan. Nothing here is implemented or run.** The strategy is fixed: the custom benchmark for controlled experiments, Fallout and FEVER as primary external benchmarks, RECON as secondary. External evaluation is mandatory for the paper.

Facts were read from primary sources on 2026-12-26. Licences, the FEVER scorer and the FEVER counts below were checked twice. **[U]** marks what we could not verify.

## 13.1 What each benchmark can show

| | Fallout | FEVER | RECON |
|---|---|---|---|
| Source | Wang et al., arXiv:2610.25123v2 (the Tether paper). Preprint | Thorne et al., NAACL 2018, doi:10.18653/v1/N18-1074 | Arya et al., arXiv:2607.16716v2. Preprint |
| Data | `github.com/xiaoqi-7/tether-fallout`, commit `5997c73` | `fever.ai/dataset/fever.html` | `anonymous.4open.science/r/RECON-Bench` only |
| Licence | **None stated** | Annotations: Wikipedia terms or CC BY-SA 3.0. Scorer: Apache-2.0 | MIT, in the same repository as the data |
| Size | 100 worlds, 1,120 requests, 4,493 candidates | 185,445 claims. Labelled dev set: 19,998 | 24 long cases, 1,604 questions, 1,414 after its filter |
| Evidence truth | Exact dependency graph, complete by construction | Human-annotated evidence sets, **known to be incomplete** | One generated proof trace per question |
| Sufficiency of declared links | Yes | Yes, as a lower bound | Adapted only |
| Alternative evidence sets | No, all support is conjunctive | Yes, 18.5% of verifiable dev claims | No |
| Joint evidence | Yes | 9.0% of verifiable dev claims need two or more sentences in every set | Yes |
| Revocation | **Yes, its core** | No | Only as question answering |
| Links across memory writes | Yes, the Split dataset | No | No |
| Handoffs between agents, evidence roles | No | No | No |
| Needs a proprietary model | No | No | Yes, two judges for free-form answers |

**Consequence.** Fallout tests revocation and memory, FEVER tests declared evidence on natural text with alternatives. **No external benchmark tests evidence roles (H1) or agent handoffs.** Those claims will rest on the custom benchmark, and the paper must say so.

## 13.2 Fallout

**Official evaluation, to be run unchanged.** Released datasets, prompts, tools and conditions; `scripts/evaluate.py` with their Qwen3.5-27B configuration pointed at a local engine; methods `none`, `flat` and `graph`; condition `reuse`; scored by `scripts/lineage_analysis.py`. Metrics: unsafe publications by distance from the failure, missed publications, checks per candidate, with their cluster bootstrap over worlds.

- The authors report Qwen3.5-27B, one of our pilot candidates: on Fallout-Mixed, 0.405 of candidates unsafe with flat memory and 0.069 with Tether. That gives a target to replicate.
- We call it an **independent replication**. How they served the model is not stated in what we read, so exact agreement is not expected.

**Veriflow on the official protocol.** Our policies enter as new memory methods. Dataset, prompts, tools and scoring stay untouched, so this counts as a new system on the official benchmark.

**Adapted, and labelled so.**
- Containment of declared links against the gold graph, beside the paper's own edge recall and precision.
- Miss and over-invalidation rates of our policies on the frozen links.
- Any subset of worlds, or any changed prompt, tool or step limit.

**Obstacles.**
1. *No licence.* Internal research use is one thing, redistribution another. Until the authors reply, no Fallout data or code enters our repository or releases: only a script that fetches the pinned commit, and our aggregate results. Whether internal use without a licence is acceptable is the project owner's decision.
2. *It needs a tool-calling, JSON-schema endpoint.* Our backend is offline and has none. The adapter would run the engine's server bound to the loopback address inside one job. That is a new component with its own isolation review.
3. *It needs a small embedding model* (`BAAI/bge-small-en-v1.5`), downloaded in advance.
4. Its README says raw response caches are not included and its paper says they are.

## 13.3 FEVER

**Official evaluation.** For every claim of a complete official split, retrieve from the June 2017 Wikipedia dump, output a label and up to five sentences, and score with the unmodified `fever-scorer`:

| Metric | Definition |
|---|---|
| Label accuracy | Share of claims with the right label |
| FEVER score | Right label and, unless the label is NOT ENOUGH INFO, at least one complete annotated evidence set among the first five sentences |
| Evidence precision, recall, F1 | Over verifiable claims, independent of the label, first five sentences only |

The labelled dev set gives a dev result. The blind test needs the CodaLab competition, whose scoring we could not confirm still works **[U]**.

**Adapted evaluation.** Gold pages with distractor pages in the prompt, and no retrieval. The model gives a label and lists its evidence through our elicitation wording.
- *Why:* it isolates declaration from retrieval, which is our question. Retrieval misses would otherwise dominate.
- *Measures:* containment (the same rule as FEVER evidence recall, without the five-sentence cut), alternative recall on claims with several sets, structured against inline declaration.
- *Name:* "FEVER, gold pages in context". Never "FEVER score".

**What must not be concluded.**
- Annotators found 72.36% of the evidence that expert annotators found, with 95.42% precision, by the paper's own check. A declared set that matches no annotated set is therefore *not shown to be insufficient*. Containment is a **lower bound**, and precision is biased downward.
- For the same reason we will not simulate withdrawals by deleting sentences: other evidence may still support the claim.

**Controls.** A claim-only run of each model. Claim-only classifiers reach 61.7% on this data against a 33.3% majority baseline (Schuster et al., doi:10.18653/v1/D19-1341), and the text has been public since 2018, so both shortcuts and memorisation are likely.

**Licence.** Redistribution of derived data is allowed with attribution under the same share-alike terms. Any released FEVER subset carries CC BY-SA 3.0, apart from our code.

## 13.4 RECON

**The official overall score cannot be produced under our rules.** Free-form answers are judged by `gpt-4o-2024-08-06` and `gemini-2.5-flash`.

**Adapted.** The 1,175 filtered questions with other answer formats, scored with RECON's own rules for those formats and described as "official scoring rules, non-free-form subset". Cascade questions, which ask what collapses after a retraction, are the relevant part: 198 after its filter.

**Why it stays secondary.**
- Contexts of 50,000–100,000 tokens. This dominates the compute of any external run.
- 24 independent cases, with a design effect of 5.1 by the paper's own estimate.
- Likely floor effects: the best ordinary system reaches 22.4% strict accuracy.
- Agents answer questions and declare no links.
- The only copy is on an anonymous mirror that may disappear.

It runs only if Fallout and FEVER are done and the measured throughput makes it affordable.

## 13.5 How it connects to the harness

External adapters get their own package, `external/`, outside `vfstudy/`:

```
external/<benchmark>/
  fetch     pinned URL, commit and checksums. Data goes to project storage, never into git
  official  runs the benchmark's own code and scorer, unmodified, in its own environment
  adapt     turns items into prompts through the same Backend interface, with the same response store
  report    two separate tables: "official protocol" and "adapted"
```

Rules:
- Official scorers run as released, and their version is recorded. A patch, if one is unavoidable, is published and disclosed.
- Ground truth is never edited. Suspected errors are listed, not corrected.
- Official and adapted figures never share a table or a name.
- Veriflow metrics on external data reuse our definitions (`02`, `05`) with the benchmark's truth as support sets. Role metrics are not computed, because no role labels exist.
- External code is untrusted. It is read before it is run, and gets its own environment without access to our results.

## 13.6 Order of work

Each step needs the previous one, and steps 3 to 5 need authorization.

| Step | Work | Needs |
|---|---|---|
| 1 | Ask the Fallout authors about licence and serving setup | Project owner, since it means contacting people |
| 2 | Pilot results: throughput, and whether the models follow the format | Pilot |
| 3 | FEVER adapted. Smallest adapter: same backend, small prompts, no server | Data on DeltaAI |
| 4 | Fallout replication, then Veriflow policies on it | Licence decision, loopback server, tool calling |
| 5 | FEVER official pipeline, if wanted | 1.7 GB corpus and a retrieval stack |
| 6 | RECON subset | Remaining allocation |

Sample sizes are not set here. They follow from pilot throughput and from the size of effects worth detecting on each benchmark.

## 13.7 Decisions for the project owner

1. **Fallout licence.** May we run it internally while waiting for an answer, without redistributing anything?
2. **FEVER.** Is the adapted study enough, or is an official score required? We recommend the adapted study first. An official score mostly measures retrieval, but reviewers may ask for one.
3. **RECON.** Is a clearly labelled subset acceptable?

## 13.8 Open facts

- Which FEVER file, if any, contains the 308 evidence sets added after the shared task **[U]**.
- Whether the CodaLab blind test still scores submissions **[U]**.
- Whether RECON entry identifiers can be recovered from its text. They were not visible in the part of one case that was read **[U]**.
- FEVEROUS (tables and text) is a possible extension and not part of the plan.
