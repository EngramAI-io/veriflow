# Veriflow research specification (Phase 1A)

Generated from the numbered files in this directory, which are the versions to edit. Status: for review. Nothing described here has been implemented or run.

## Contents

- 00. Research direction
- 01. Related work and novelty
- 02. Formal problem definition
- 03. Research questions and hypotheses
- 04. Benchmark design
- 05. Evaluation methodology
- 06. Baselines
- 07. Minimal experimental architecture
- 08. Phase 1B Measurement Harness Implementation Plan
- 09. Threats to validity
- 10. Open questions

---

## 00. Research direction

### In one paragraph

When a source is withdrawn or corrected, an agent system has to decide which stored claims and decisions fall with it. Tracking everything an agent *saw* is safe but discards too much. Tracking what the agent *said it relied on* is precise, but only if the agent said enough. This project measures whether it does: whether links declared by the acting agent contain a sufficient set of evidence, which kinds of evidence are left out, and how that changes as claims pass through memory and handoffs. Only if those measurements justify it will we build a hybrid mechanism.

### What changed from the original question

| Original | Now | Why |
|---|---|---|
| How complete are declared links? | Do they contain a *sufficient support set*? | High omission can be harmless. Chae et al. (2611.35443) found link recall of 0.69 with near-perfect repair |
| Can combining the three signals make revocation precise and safe? | Can *partial* rules reveal harmful omissions without constant false alarms? | Complete rules make declared links redundant. With no rules, omissions are undetectable (`02`, Propositions 3 and 4) |
| Novel mechanism | Matched measurement study first | Most pairs of the hybrid's parts already exist (`01`) |

### Contributions we aim for

1. A measurement, with an established metric, of self-declared support against exact, independent ground truth with joint and alternative evidence, by evidence role and by transformation.
2. A matched comparison of context tracking, screening, declared links, attribution, rules and re-reading on identical traces.
3. A released generator, oracle and trace set.
4. Conditional on the results: a hybrid tracker, evaluated where it could plausibly help and where it should not.

### Two studies

- **Study 1, measurement.** The subject of this specification.
- **Study 2, hybrid system.** Starts only if declared links prove incomplete *and* an offline prototype beats each of its parts under imperfect rules (`03`, section 3.6).

### Relation to the repository README

The README originally described a general multi-agent framework. That is not this project. It has been revised to describe the measurement study and its actual status.

### Principles

- Ground truth never comes from a language model.
- All experimental inference uses open-weight models hosted on DeltaAI. No paid or proprietary services.
- An interval that includes zero is inconclusive, not a refutation.
- Negative results are planned for and reported (`03`, section 3.5).
- Conditions where our own approach should lose are part of the design (`04`, section 4.10).
- Verified findings, assumptions, hypotheses and open questions are labelled.
- Veriflow stays separate from the Lineage repositories, environment and services.

### Publication

Suitable venues include ML and NLP conferences with evaluation or benchmark tracks, and data-management venues for the provenance angle. Deadlines were not checked. The field is moving quickly, so a workshop paper or preprint of Study 1 would reduce the risk of being overtaken.

### Reading order

`01` novelty, `02` definitions, `03` hypotheses, `04` benchmark, `05` evaluation, `06` baselines, `07` architecture, `08` Phase 1B plan, `09` threats, `10` open questions, `11` harness validation report, `12` pilot proposal. `00-consolidated.md` holds everything in one file.

---

## 01. Related work and novelty

Literature read up to 26 December 2026. All bibliographic data for arXiv papers was checked against the arXiv API. Quotes and numbers below were matched against the full text unless marked.

### 1.1 Verdict

**The proposed novelty does not survive as originally framed.** Four things we might have claimed have already been done:

| Possible claim | Status | Main reason |
|---|---|---|
| First to measure how complete model-declared evidence is | **False** | Siddiqui et al. 2024, RGDT-Bench, Chae et al., Tether |
| First to treat joint and alternative support under revocation | **False** | de Kleer 1986; Stored Is Not Supported; Losing Track; PolyGraph |
| First to connect missing links to missed invalidation | **False** | MemoRepair, Tether, Chae et al., Salas |
| New mechanism: context bound + declared links + required-evidence rules | **Mostly false** | Each part exists, and most pairs exist. We found no work that combines and ablates all three for revocation |

**What remains is a specific measurement gap**, and several authors name parts of it as open:

- Otsuka et al. on per-claim support sets: obtaining them "at write time for paraphrased or inferred claims is untested".
- Wang et al. (PACMI): "The decisive missing experiment is a degradation study over graph quality: oracle edges, LLM-induced edges, and edges corrupted at controlled rates."
- Xu et al. (2612.12564) on claim-level support: "extracting such support from model text is the step they motivate."
- Chae et al.: extension "to free-form narrative summaries and multi-agent shared memories is a direction for future work."

These statements also mean others may be working on it. Most of the close papers appeared between August and December 2026.

### 1.2 The twelve named systems

All twelve exist. Corrections to the working list: *FullCite* is a method inside a paper with a different title, *NeuroTaint* likewise, and *dod-lineage* is software without a paper.

| Work | Where its dependency links come from | AND / OR | What happens with missing links |
|---|---|---|---|
| dod-lineage 0.1.0 | Everything retrieved in scope. Optional filter for text actually in the prompt | No | Not measured |
| PACMI | Benchmark annotation | No | Named as the missing experiment |
| MemoRepair | Recorded inputs. Capture on its benchmarks not stated | Reachability | Random drops: 2% gives 34.2% exposure, 5% gives 61.8% |
| RECON | Generated ground truth. Systems declare nothing | OR explicit | Not applicable |
| Stored Is Not Supported | Assumed exact, from a trusted gate | Both | Assumed away |
| Losing Track of Sources | Dataset construction | Both | Central to its argument. Obtaining the sets is untested |
| Dependency-Guided Rollback Repair | Citations the model emits, plus runtime events | OR only | Acknowledged, not measured |
| Revoked but Still Authoritative | None. One hop from record to action | No | Not applicable |
| FullCite | Model-generated citations with quotes | No | Set overlap with gold documents |
| ALCE | Model-generated citations | No | Entailment check only |
| CaMeL | Interpreter over planner code | No | Conservative by design |
| NeuroTaint | Offline reconstruction with model judgement | No | Recall measured for taint flows |

#### Notes on each

**dod-lineage** (V. "vitorizz", Python package, Apache-2.0, first release December 2026). Its own simulated experiment is useful evidence of the cost of coarse tracking. With a live model over three seeds, default removal deletes 35.0 items per run, 26.7 of them correct, so precision is about 24%. Filtering to items present in the prompt removes that cost in the same scenario. The scenario makes full recall likely by construction.

**PACMI** (Wang et al., arXiv:2610.05732). Typed cascade over an annotated graph with a fixed two-hop structure. The authors state that over-invalidation "cannot be exercised" there.

**MemoRepair** (Zhao et al., arXiv:2605.07242). Withdraws all descendants, then republishes a validated subset chosen by minimum cut. Reduces exposure from 69.8–94.3% to 0% *given complete provenance*.

**RECON** (Arya et al., arXiv:2607.16716v2). 24 case files and 1,604 questions with a generated evidence graph. The closest benchmark design to ours. Agents answer questions about a narrated retraction. No agent-declared link is collected.

**Stored Is Not Supported** (He and Yu, arXiv:2609.02127). Typed claims, and support that survives if one complete alternative is unrevoked. Evaluated on 24 hand-written cases.

**Losing Track of Sources** (Otsuka et al., arXiv:2612.28144; accepted at ACM SAC 2027). Shows that stores tracking only *who wrote* a record both keep and delete too much. 40 cases with verbatim planted claims.

**Dependency-Guided Rollback Repair** (Wang et al., arXiv:2608.10502v2). The system closest to raw agent-declared links in use: its prompts tell the agent to "cite all supporting memory, prior turn, and current input ids", and invalidation follows them. The completeness of those citations is never checked. Its claim-invalidation F1 is 0.566, against 0.946 for a model-judge baseline.

**Revoked but Still Authoritative** (Shen et al., arXiv:2609.08258v2; NeurIPS 2026 PALM workshop). Revoked records led to unsafe actions in 358 of 810 trials on Graphiti. Showing validity metadata reduced this to 1.2%. So in one-hop cases, checking at read time nearly suffices, and our workload must be multi-hop to be informative.

**FullCite** (Yeginbergen et al., "Explicit Evidence Grounding via Structured Inline Citation Generation", arXiv:2606.07130). Compares prompted, constrained and post-hoc citation. Scores overlap with gold documents. Reports a coverage column but does not define it.

**ALCE** (Gao et al., EMNLP 2023, arXiv:2305.14627). Its citation recall asks whether cited passages together *entail* the statement, as judged by an entailment model. It cannot name a missing source, and it cannot notice an uncited alternative. Its prompt asks for "a minimum sufficient subset", which discourages listing alternatives.

**CaMeL** (Debenedetti et al., IEEE SaTML 2026, doi:10.1109/SaTML68715.2026.00040). Tracks data flow through an interpreter. Strict mode, which also tracks control dependencies, raises policy triggers on tasks without attacks from 33.87% to 53.23% overall. Banking tasks alone do not change (58.33%). Good evidence that conservative tracking has a cost.

**NeuroTaint** (Cai et al., "Ghost in the Agent", arXiv:2604.23374). Offline taint auditing with precision 0.921 and recall 0.935 on its own benchmark. Tracks influence, not evidential support.

### 1.3 Closer work that was not on the list

These matter more to our novelty than most of the twelve.

| Work | What it already does | What it leaves open |
|---|---|---|
| **Chae et al.**, When Does a Memory Descendant Need Repair? (2611.35443v2) | Link recall 0.69 against exact AND/OR rules. Shows a sufficient subset ("certificate") is kept in 99.8–99.95% of correct formations. Random-edge controls. Link-drop experiments. Holds on non-monotone rules too | Links come from a **separate attributor** shown the conclusion and explicit rule. Self-declared ids are requested but we found no analysis of them in the paper or released scripts. No handoffs or summaries |
| **RGDT-Bench**, Zhao et al. (2609.34455v2) | 40.2% of correct decisions have incomplete stated grounds, over six models. References allow joint and alternative passages | Its reference is "stricter than a minimal sufficient decision proof", so it does not measure revocation risk. Grounds are extracted from reasoning text. Single step |
| **PolyGraph**, Choudhary (2610.17719; NeurIPS 2026 workshop) | The generating model declares alternative sufficient bundles as it writes. Summary-level declarations are wrong about two thirds of the time, per-sentence ones 88–100% faithful | Truth is re-derivation by a language model (the same one, with a second model as a check), not an independent rule. Knowledge graphs only. No decisions or handoffs |
| **Siddiqui et al.**, Permissive Information-Flow Analysis (2410.03055) | Tests model introspection about influential documents against constructed alternative minimal sets. Exact match 1.6% (7B) and 12.7% (70B) | Llama-2, key-value lookups. No derivation, memory or change events |
| **Tether**, Wang et al. (2610.25123v2) | Memory writer records dependencies. Recall 1.000 when stated beside the verdict, 0.840 and 0.658 when split across sessions (0.998 on its mixed workload). Unsafe publications follow | Conjunctive only, relations stated explicitly |
| **Xu et al.**, LLM Memory After Source Revocation (2612.12564; IEEE BigData 2026 workshop) | Full exposure cascade invalidated 91 of 189 unaffected notes; model screening within it, 11 | Only 9 affected notes, so a zero miss count has an upper bound of 0.299. No declared links |
| **Salas**, Change-Provenant Supervision (2609.28574) and Correct Is Not Governed (2608.12761) | States that a recorded graph "cannot certify that it contains no omitted edge". Combines declared read dependencies, a completeness contract and full-rerun fallback. The contract had "perfect sensitivity but zero specificity" on new inputs | Omissions are injected. Different artifacts. **A direct warning for our rule-based check** |
| **Motwani**, Ask, Forget, Repair (2611.36401) | Session-level exposure plus model attribution at action time | A trust gate. Does "not measure what legitimate memory is removed" |
| **Hirsch et al.**, Who is the Agent to Blame? (2608.24306; EMNLP 2026) | Localises insufficient citations per agent in deep-research systems | Judged by a model. No required set, no revocation |
| **DerivAudit**, Liu and Zhao (2609.36130) | Citations omit evidence for many memory writes. Wider history restores support for nearly 60% of apparently unsupported ones | Labels mostly from models. No revocation |
| **MemShift**, Xu et al. (2611.02338) | Dependencies fixed before text, deterministic scoring. A read set or citation list "is not a sound dependency set" | Declared links are not the object measured |
| **Chu**, When Evidence Changes (2610.03902) | Compares repair with re-reading. Re-reading is competitive and often cheaper | No missed revocations occurred in 288 uses, so it cannot separate policies |
| **AgentForgetBench**, Lyu and Wang (2612.33038) | Measures the fine/coarse deletion trade-off | No declared links |
| **Wang et al.**, survey (2606.04990v6) | Classifies links as instrumented, inferred, declared or derived. Defines the attribution gap (supported but not cited) | Marks coverage metrics as proposed: "None has an agreed definition" |
| **SafeActBench** (2610.07753), **Evidence-Carrying Termination** (2608.23623), **SCAFFOLD** (2611.23990) | Required evidence checked before action or completion | No revocation of stored conclusions |

Handoff studies: LaunderBench (2611.38579, EACL 2027) shows a typed field preserving source type where prose loses it. Zhang et al. (2611.22245) find that pairs of jointly relevant claims fall from 68.7% at reading to 24.4% at the lead agent. Neither measures declared-link completeness. ATLAS-Scope (Liu et al., 2612.40629, 24 December 2026) reports that support sets hidden from its guard were missed in 32 of 32 adversarial probes. That is a security test, but it shows the topic is active this week. Wang et al. (Facts Without Rules, 2608.29028) report that handoff summaries preferentially keep operational facts and weaken the metadata governing their use. Chen et al. (2612.04274) preregistered handoff-format comparisons over 8,000 workflows and nine models, and no format effect held across task sets.

### 1.4 Older ancestors

- **Evidence sets in fact checking.** FEVER annotates several alternative minimal evidence sets per claim, and its score requires "at least one complete set of evidence" (Thorne et al. 2018a, 2018b). **That is our containment metric**, from 2018. What differs is who supplies the evidence: a retrieval system there, the author of the conclusion here.
- **Supporting-fact prediction.** HotpotQA (Yang et al., EMNLP 2018) and MuSiQue (Trivedi et al., TACL 2022) have scored recovery of jointly required evidence for years, without alternatives.
- **Self-citation against required documents.** van Dort and Heuss (ECIR 2026, arXiv:2606.28358) report that Llama-3.1-8B cited all and only the required documents in 0.1% of 6,808 HotpotQA examples. Exact match also punishes extra citations, so this does not give a containment rate.
- **Truth maintenance and provenance.** Doyle 1979, de Kleer 1986, Gupta et al. 1993, Buneman et al. 2001 and Green et al. 2007 supply the formalism.
- **Build systems.** Checking declared dependencies against traced file accesses is established: Licker and Rice (ICSE 2019), Fan et al. (ISSTA 2020), Sotiropoulos et al. (OOPSLA 2020), Spall et al. (OOPSLA 2020). Comparing declared links with observed context is the same idea. The difference is that a compiler's reads bound what it can depend on *and* the build has a checkable result, whereas an agent's required evidence has to be defined by an external rule.
- **Assurance cases.** Kelly and McDermid (2001) treat the effect of changed evidence on a safety argument.

### 1.5 The gap we can defend

> On one set of traces with exact, independently constructed support sets, measure whether links **declared by the agent that made the claim** contain a sufficient support set; which **evidence roles** are omitted; how this changes through **memory writes and handoffs**; and what follows for the trade-off between missed and unnecessary revocation, compared with context tracking, screening, attribution, rules and re-reading on the **same traces**.

What is distinct is the combination of (a) self-declaration by the acting agent, (b) an independent standard aimed at revocation safety, not at full coverage, (c) role-level analysis, and (d) matched comparison of all policies.

We looked for work with all four and did not find it. We did not search exhaustively: we did not trace all papers citing the ones above, and about 80 arXiv identifiers in their reference lists were not opened.

**How strong is this?** It is a solid empirical question, not a conceptual breakthrough. The metric is old, and RGDT-Bench already finds that rule use is the most common gap in stated grounds (36.4%). The study becomes interesting if omissions are *systematic* in a way that breaks revocation. If agents reliably leave out exception checks and policy parameters, then the random-drop experiments in prior work misstate the risk, and the reassuring certificate result does not carry over to self-declaring agents. If omissions are rare or random, the paper is a replication with a wider scope and will be harder to place.

### 1.6 What we will not claim

- Source revocation, cascading invalidation, claim-level provenance, citation verification, or conservative information-flow tracking.
- The observed / declared / required distinction as a new idea.
- Support sets, alternatives, or the containment condition as new theory, or containment as a new metric.
- That missing links cause missed revocations, as an empirical discovery.
- That declared and actual use of evidence differ, as a new observation.
- "First" anything, unless a renewed search immediately before submission supports it.

### 1.7 Verification notes

- **Read in full or main text**, by the author of this document or by research agents whose key quotes were then re-checked: the twelve named works (CaMeL: selected sections) and the first eight rows of 1.3 (RGDT-Bench, PolyGraph and Siddiqui: main sections. Salas: key passages).
- **Key passages only**: Hirsch, DerivAudit, MemShift, SafeActBench, Zhang. **Abstract only**: Facts Without Rules, Chen et al.
- **Record confirmed, contents not re-read**: section 1.4. Method details for Licker and Rice and for Fan et al. come from abstracts and secondary descriptions. Read them before citing in a paper.
- **Added after the audit**: FEVER's scoring rule, the van Dort and Heuss figure, the CaMeL table and the ATLAS-Scope probe were each checked in the source text.
- RECON's per-task accuracy table appears inconsistent with its stated question count. This is our inference, and it should be checked against its data before we quote those figures.
- Dependency-Guided Rollback Repair is cited with different first authors in different papers. The arXiv listing gives Yiqi Wang.
- Most 2026 items are preprints. Results may change.

### 1.8 References

Primary sources. arXiv identifiers resolve at `https://arxiv.org/abs/<id>`.

1. vitorizz. *dod-lineage* 0.1.0. https://github.com/vitorizz/dod-lineage
2. Y. Wang, J. Liu, J. Zhang, Z. Wu, Y. Duan, M. Zheng, T. Cai. PACMI: Provenance-Aware Cascading Memory Invalidation for Long-Term LLM Agents. arXiv:2610.05732v1, 2026.
3. Y. Zhao, C. Dai, M. Kou, Y. Xiu. MemoRepair: Barrier-First Cascade Repair in Agentic Memory. arXiv:2605.07242v1, 2026.
4. M. S. Arya, A. Kembhavi, M. Moharir. RECON: Benchmarking Agent Memory for Compositional Reasoning over Long Contexts. arXiv:2607.16716v2, 2026.
5. J. He, D. Yu. Stored Is Not Supported: Typed Provenance and Assertion Guardrails for Persistent AI Agents. arXiv:2609.02127v1, 2026.
6. T. Otsuka, K. Toyoda, A. Leung, B. U. Losing Track of Sources: Measuring and Preventing Revocation Errors in Agent Memory Systems. arXiv:2612.28144v2, 2026. Accepted at ACM/SIGAPP SAC 2027.
7. Y. Wang, C. Yu, J. Zhang, Y. Duan, M. Zheng, Z. Wu, K. Shi, T. Cai. From Faulty Memories to Corrected Actions: Dependency-Guided Rollback Repair for Memory-Augmented Agents. arXiv:2608.10502v2, 2026.
8. Y. T. Shen, K. Toyoda, A. Leung. Revoked but Still Authoritative: An Empirical Study of Revocation Enforcement in Agent-Memory Systems. arXiv:2609.08258v2, 2026. NeurIPS 2026 PALM Workshop.
9. A. Yeginbergen, A. Wührl, A. Rogers, R. Agerri. Explicit Evidence Grounding via Structured Inline Citation Generation. arXiv:2606.07130v1, 2026.
10. T. Gao, H. Yen, J. Yu, D. Chen. Enabling Large Language Models to Generate Text with Citations. EMNLP 2023, pp. 6465–6488. arXiv:2305.14627.
11. E. Debenedetti et al. Defeating Prompt Injections by Design. IEEE SaTML 2026, pp. 587–618. doi:10.1109/SaTML68715.2026.00040. arXiv:2503.18813.
12. Y. Cai, W. Tang, C. Wen, S. Qin. Ghost in the Agent: Redefining Information Flow Tracking for LLM Agents. arXiv:2604.23374v1, 2026.
13. J. Chae, L. Luo, W. Li, Y. Liu, Z. Liang, P. E. Lobie, P. Qin. When Does a Memory Descendant Need Repair? Structural Lineage vs. Stale State in Persistent Agent Memory. arXiv:2611.35443v2, 2026.
14. J. Zhao et al. RGDT-Bench: Benchmarking LLM Reasoning for Rule-Governed Decisions and Their Justifications. arXiv:2609.34455v2, 2026.
15. V. Choudhary. Keep Your Receipts: Trustworthy Cleanup of Agent-Built Knowledge Graphs. arXiv:2610.17719v1, 2026. NeurIPS 2026 workshop.
16. S. A. Siddiqui et al. Permissive Information-Flow Analysis for Large Language Models. arXiv:2410.03055v3, 2024 (revised 2026).
17. Y. Wang et al. Memories That Outlive Their Reasons: Dependency-Tethered Memory for Tool-Using LLM Agents. arXiv:2610.25123v2, 2026.
18. C. Xu, B. Su, Z. Chen, R. Xu, S. Dai, X. Qiu. LLM Memory After Source Revocation: Claim Persistence and Targeted Invalidation in RAG. arXiv:2612.12564v1, 2026. Accepted at TrustAI-BD, IEEE BigData 2026.
19. J. Salas. Change-Provenant Supervision: Governing Learned Artifacts Under Policy Change. arXiv:2609.28574v1, 2026.
20. J. Salas. Correct Is Not Governed: Provenance Integrity in Agentic Workflows. arXiv:2608.12761v1, 2026.
21. R. Motwani. Ask, Forget, Repair: What Provenance-Gated Agent Memory Costs Across Six Language Models. arXiv:2611.36401v1, 2026.
22. E. Hirsch, D. Wan, H. Wang, E. Stengel-Eskin, M. Bansal, I. Dagan. Who is the Agent to Blame? Localizing Faithfulness and Citation Mistakes in Agentic Deep Research. EMNLP 2026. arXiv:2608.24306.
23. H. Liu, C. Zhao. Memory Is a Derivation: The Distributed-Evidence Paradox in Long-Term Agents. arXiv:2609.36130v1, 2026.
24. Z. Xu, H. Zhang, Y. Dong, M. Onizuka, C. Xiao. MemShift: Separating Detection from Repair in LLM-Derived Personal Memory. arXiv:2611.02338v1, 2026.
25. W. Chu. When Evidence Changes: Evaluating Memory Repair and Re-reading in Language-Model Agents. arXiv:2610.03902v1, 2026.
26. Q. Lyu, Q. Wang. AgentForgetBench: A Benchmark for Deletion Granularity in Agent Memory. arXiv:2612.33038v1, 2026.
27. Y. Wang et al. From Agent Traces to Trust: A Survey of Evidence Tracing and Execution Provenance in LLM Agents. arXiv:2606.04990v6, 2026.
28. H. Lin, S. Cao, Z. Luo, W. Chai, M.-L. Lee, W. Hsu. From Evidence to Action: How Tool-Using Agents Fail. arXiv:2610.07753v1, 2026.
29. J. Liu. When May an Agent Stop? Evidence-Carrying Termination for Tool-Using LLMs. arXiv:2608.23623v1, 2026.
30. N. Cho, S. Gupta. SCAFFOLD: Toward Warrant-Preserving Evidence Transport for Reusable LLM-Agent Skills. arXiv:2611.23990v1, 2026.
31. J. Jiao, B. Liao, M. Sun. LaunderBench: A Controlled Diagnostic of Provenance Use and Handoffs in LLM Research Agents. EACL 2027. arXiv:2611.38579.
32. H. Zhang et al. Multi-Agent Memory Inconsistency: Where Factual Conflicts Disappear in LLM Agents. arXiv:2611.22245v3, 2026.
33. C. Ouyang, R. Hou. MemLineage: Lineage-Guided Enforcement for LLM Agent Memory. arXiv:2605.14421v1, 2026.
34. X. Chen, G. Zhu, Z. Wang, C. Wang. What Survives Preregistered Testing in Multi-Agent Handoffs? arXiv:2612.04274v1, 2026.
35. Y. Wang, A. Goyal, E. Chandrasekharan, H. Sundaram. Facts Without Rules: Boundary Metadata Collapse in Multi-Agent LLM Handoffs. arXiv:2608.29028v1, 2026.
36. Z. Yang et al. HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering. EMNLP 2018. doi:10.18653/v1/D18-1259
37. H. Trivedi, N. Balasubramanian, T. Khot, A. Sabharwal. MuSiQue: Multihop Questions via Single-hop Question Composition. TACL 10, 2022. doi:10.1162/tacl_a_00475
38. J. Doyle. A truth maintenance system. *Artificial Intelligence* 12(3), 1979. doi:10.1016/0004-3702(79)90008-0
39. J. de Kleer. An assumption-based TMS. *Artificial Intelligence* 28(2), 1986. doi:10.1016/0004-3702(86)90080-9
40. A. Gupta, I. S. Mumick, V. S. Subrahmanian. Maintaining views incrementally. SIGMOD 1993. doi:10.1145/170035.170066
41. P. Buneman, S. Khanna, W.-C. Tan. Why and Where: A Characterization of Data Provenance. ICDT 2001. doi:10.1007/3-540-44503-X_20
42. T. J. Green, G. Karvounarakis, V. Tannen. Provenance semirings. PODS 2007. doi:10.1145/1265530.1265535
43. N. Licker, A. Rice. Detecting Incorrect Build Rules. ICSE 2019. doi:10.1109/ICSE.2019.00125
44. G. Fan et al. Escaping dependency hell: finding build dependency errors with the unified dependency graph. ISSTA 2020. doi:10.1145/3395363.3397388
45. T. Sotiropoulos et al. A model for detecting faults in build specifications. PACMPL 4 (OOPSLA), 2020. doi:10.1145/3428212
46. S. Spall, N. Mitchell, S. Tobin-Hochstadt. Build scripts with perfect dependencies. PACMPL 4 (OOPSLA), 2020. doi:10.1145/3428237
47. T. P. Kelly, J. A. McDermid. A systematic approach to safety case maintenance. *Reliability Engineering & System Safety* 71(3), 2001. doi:10.1016/S0951-8320(00)00079-X
48. J. Thorne, A. Vlachos, C. Christodoulopoulos, A. Mittal. FEVER: a Large-scale Dataset for Fact Extraction and VERification. NAACL 2018, pp. 809–819. doi:10.18653/v1/N18-1074 (2018a)
49. J. Thorne et al. The Fact Extraction and VERification (FEVER) Shared Task. 2018. arXiv:1811.10971 (2018b)
50. I. van Dort, M. Heuss. How Do LLMs Cite? A Mechanistic Interpretation of Attribution in Retrieval-Augmented Generation. ECIR 2026, LNCS 16485, pp. 458–473. arXiv:2606.28358v2.
51. C. Liu, X. Li, X. Liu. Memory Is Not Permission: Guarding Tool Calls Driven by Agent Long-term Memory. arXiv:2612.40629v1, 2026.

---

## 02. Formal problem definition

Status tags used throughout the specification: **[V]** verified (from a primary source we read, or checked by us), **[A]** assumption, **[H]** hypothesis, **[D]** design decision, **[Q]** open question.

The concepts below are mostly inherited: support sets are ATMS environments (de Kleer 1986) and witness bases (Buneman et al. 2001), and the containment condition generalises the "certificate" condition of Chae et al. (arXiv:2611.35443). Otsuka et al. (arXiv:2612.28144) already model claims as holding under alternative or joint source sets, separate authorization from support, and name the two opposite errors (over-retention and over-redaction). He and Yu (arXiv:2609.02127) and Choudhary (arXiv:2610.17719) use the same survival condition: an artifact stands while one alternative support set is untouched. We claim no novelty for this formalism. Its job is to make the measurements unambiguous.

### 2.1 Evidence

- **Source** `s`: an identified origin with an owner and an authorization state (a CRM, a policy handbook, a trial registry).
- **Cell** `c = (s, r, f)`: field `f` of record `r` in source `s`. Cells are the unit of change.
- **Evidence atom** `a = (c, v, x)`: cell `c` at version `v` with value `x`. Atoms are immutable and `(c, v)` is unique.
- **Absence atom**: the recorded result of a query that returned nothing ("no prior refund for order 17, as of version v"). Absence is evidence only when it is reified this way. A rule with an exception clause otherwise depends on something no system can point to.
- **Normative atom**: a versioned policy clause, threshold or definition. Policies are evidence, not background, because they can also change.

A record is a group of cells. Record-level tracking is the coarsening of cell-level tracking obtained by mapping `c` to `(s, r)`.

### 2.2 Derived artifacts

A **derived artifact** `d` is anything an agent writes. Each has a value `y_d`, a generation event `g_d` (one or more model calls) and a type:

| Type | Definition |
|---|---|
| Claim | One proposition with a value, drawn from a typed vocabulary |
| Memory | A persisted set of claims, readable by later executions |
| Handoff | A set of claims sent from one agent to another |
| Decision | A claim whose proposition is an output of a decision rule |
| Action | A simulated state change that cites a decision |

Memories and handoffs are containers. Dependencies attach to the claims inside them. Container-level dependencies are the union over their claims.

### 2.3 Decision rules and support sets

Each claim type `τ` has a deterministic rule `R_τ` mapping an assignment of its input cells to a value. Let `x` be the true assignment when `d` was formed.

- Every cell `c` has a finite **published domain** `D_c` (for example, an amount from 0 to 500). The agent is shown these domains.
- A set of atoms `S` is **sufficient** for `y` if every assignment within the published domains that agrees with `x` on `S` gives `R_τ = y`. Losing an atom means its value could be anything in `D_c`.
- A **support set** `E` is a minimal sufficient set. The family of all of them is `𝓔(d) = {E₁, …, E_k}`.
- **Conjunctive support**: atoms inside one `E_i` are jointly required (AND).
- **Alternative support**: different `E_i` each suffice alone (OR).
- **Core** `N(d) = ⋂ E_i`: atoms in every support set.
- **Relevant set** `U(d) = ⋃ E_i`.

Sufficiency is defined relative to `R_τ` and the published domains. It is not a statement about any model. The domains matter: with `40 + 30 + 20 ≤ 100`, whether the third amount is required depends on how large it could have been. That is why domains are shown to the agent and are not a hidden property of the benchmark. Thresholds and limits are cells too, so they can be required evidence.

`𝓔(d)` is defined only if `y_d` is correct for `x` under `R_τ`. If the agent stored a wrong value, `d` is **unsupported at birth**. We count such artifacts separately and never drop them silently.

For multi-step derivations, `𝓔(d)` is computed on the end-to-end rule over source atoms, not on the path the agent happened to take. Composing per-step support sets gives sufficient sets, but can miss some alternatives. The composed rule must itself meet every structural requirement in `04`, section 4.7. Rules that are individually fine can share a cell once composed, and such worlds are rejected.

### 2.4 Four dependency relations

| Relation | Definition | Obtained from |
|---|---|---|
| **Observed** `Obs(d)` | Atoms present in the input of any call in `g_d` | Recorder |
| **Declared** `Dec(d)` | Atoms or artifacts the generating agent asserts support `d` | Agent output |
| **Required** `𝓔(d)` | Support sets under `R_τ` | Task generator |
| **Causal** `Inf(d)` | Atoms whose intervention changes the model's output distribution for `d` | Interventions only |

`Obs*` and `Dec*` are the transitive closures through memories and handoffs down to source atoms. For `Dec*`, one case needs a rule, because it decides whether a lost link can be seen at all:

- A **new** proposition may cite earlier claims. Such a citation stands for the links of the copy it was shown.
- A **restated** proposition has only the source identifiers written with it at that step. Citing its own earlier version, or another claim, adds nothing. Otherwise closure would silently restore every lost identifier.
- Under *automatic* carriage the harness does exactly that restoring, on purpose.

No containment holds between these in general:

- Required but not observed: the agent guessed correctly, or used parametric knowledge.
- Declared but not observed: a fabricated or misremembered identifier.
- Declared but not causal: a post-hoc citation.
- Causal but not required: an irrelevant record that swayed the model.
- Required but not causal: the model reached the right answer by a shortcut.

The survey by Wang et al. (arXiv:2606.04990) already separates declared from inferred and instrumented links, and calls evidence that supports but is not cited the *attribution gap*. Our addition to that vocabulary is only the rule-defined *required* relation with alternatives.

**Attribution terms.** A *self-declared* link is emitted by the generating agent as part of the same generation. A *post-hoc attributed* link is produced later by another call, possibly another model. Prior work often measures the second. We keep them apart.

### 2.5 Correctness and completeness of declared links

For an artifact with a defined `𝓔(d)`:

- **Link correctness (precision)**: `|Dec* ∩ U| / |Dec*|`.
- **Containment (primary completeness)**: `1` if some `E_i ⊆ Dec*`, else `0`. For grouped declarations this uses the union of the groups.
- **Group soundness** (grouped declarations only): `1` if there is at least one group and *every* declared group contains a support set. This, not containment, is the safety condition for grouped links (Proposition 2c).
- **Best-set recall**: `max_i |Dec* ∩ E_i| / |E_i|`.
- **Core recall**: `|Dec* ∩ N| / |N|`, when `N ≠ ∅`.
- **Alternative recall**: fraction of `E_i` with `E_i ⊆ Dec*`.

Recall against `U` or against all rule inputs is reported only for comparison with prior work. It penalises omissions that cannot cause a missed revocation. Chae et al. show this matters: edge recall 0.69 coexisted with 99.8–99.95% certificate containment.

**Missing links have two different consequences.**

- A missing *conjunct* can cause a **missed** revocation.
- A missing *alternative* can only cause an **unnecessary** one.

A flat list of citations cannot express alternatives at all. Invalidation from a flat list over-invalidates whenever an unused alternative survives, even if every link is correct and complete.

### 2.6 Change events and what "affected" means

| Event | Meaning | Example |
|---|---|---|
| Withdrawal | Atoms `W` may no longer be used, whatever their value | Paper retracted, consent withdrawn, source discredited |
| Update | Cell moves to version `v+1` with a new value | Purchase date corrected |
| No-op update | New version, same value | Record re-saved |
| Source revocation | Withdrawal of every atom of `s` | Feed found to be compromised |

Two ground-truth labels follow. They answer different questions, so both are reported.

- **Support-affected** by `W`: no support set survives, i.e. every `E_i` intersects `W`.
- **Value-affected** by an update: the rule on the new assignment gives a value other than `y_d`.

Support-affected is primary for withdrawals. Value-affected is primary for updates. An artifact can lose its support while its value stays correct. Treating that as an error, or as a non-event, is a semantic choice that must be stated.

A **revocation policy** `π` maps a change event and a trace to a set `I_π` of invalidated artifacts. A **miss** is an affected artifact not in `I_π`. An **over-invalidation** is an unaffected artifact in `I_π`. Artifacts may be deleted, quarantined or re-derived. We evaluate the *selection* separately from the *repair*.

Transitive invalidation re-applies the test through derived artifacts. Under support semantics it stops at an artifact that keeps an intact support set.

### 2.7 What can be guaranteed

Propositions 1–3 follow directly from the definitions. We also checked 1, 2(a) and 2(b) exhaustively over all withdrawals and all declared sets for 1,500 random four-input Boolean rules, 2(c) on 17,988 random sets of declared groups, and the per-hop composition claim on 1,828 cases, with no violations **[V]**. These checks guard against mistakes. The short arguments below are the proofs.

**Proposition 1 (context tracking is safe when recording is complete and the evidence was observed).** Suppose `d` was correct at formation and `Obs*(d)` contains a support set. Then invalidating every `d` with `Obs*(d) ∩ W ≠ ∅` never misses a support-affected artifact.
*Argument.* If `d` is affected, `W` intersects every support set, including the one inside `Obs*(d)`.

**Proposition 2 (exact condition for declared links).**
(a) Invalidation on `Dec*(d) ∩ W ≠ ∅` misses nothing for *every* withdrawal `W` if and only if `Dec*(d)` contains a support set.
(b) It misses nothing for every *single-atom* withdrawal if and only if `N(d) ⊆ Dec*(d)`.
*Argument.* (a) "If" is as in Proposition 1. "Only if": take `W = U(d) \ Dec*(d)`; it intersects every support set and avoids `Dec*(d)`. (b) A single atom affects `d` exactly when it lies in every support set.

(c) For *grouped* links, where `d` is kept as long as one declared group is untouched, nothing is missed for any withdrawal if and only if every declared group contains a support set.
*Argument.* "If": when `d` is affected, `W` hits every support set and so every group. "Only if": if group `G` contains no support set, `W = U(d) \ G` hits every support set and leaves `G` untouched.

Grouping therefore carries its own risk. Let the truth be `{A,B}` or `{C,D}`, and let the agent declare `{A,B}` and `{C}`. The union contains a support set, yet withdrawing `A` and `D` breaks both real supports while the bogus group `{C}` keeps the artifact alive. Raw tracking, flat or grouped, keeps an artifact that declares nothing. Only the verified variants fall back to context tracking (`06`, section 6.2).

Core containment is strictly weaker than support-set containment. A study that withdraws one atom at a time will therefore understate the risk. Our benchmark includes multi-atom and whole-source withdrawals for this reason.

**Proposition 3 (no free precision).** Let `a ∈ Obs*(d) \ Dec*(d)`. Without knowledge of the rule, no policy can be correct about withdrawing `a` in all cases.
*Argument.* Two rules can agree with everything recorded, one where `a` is in the core and one where `a` is irrelevant. The policy sees identical inputs in both. (Salas, arXiv:2609.28574, makes the related point that a recorded graph "cannot certify that it contains no omitted edge".) Invalidating is an over-invalidation in one case, and preserving is a miss in the other.

So improving on context tracking without added risk requires at least one of:

1. an assumption that declared links contain a support set,
2. independent knowledge of what the claim requires,
3. acceptance of a measured, non-zero miss rate.

This is the reason to study required-evidence rules at all.

**Proposition 4 (required-evidence rules can make declared links redundant).** If `R_τ` is known, correct, executable, and its inputs can be bound to stored atoms, then `𝓔(d)` is computable from the evidence store. Declared links add nothing.

This is the most important constraint on the hybrid. Combining declared links with rules can only help when rules are **partial**: they name required evidence *types* but not the instance, cover some claim types and not others, or cannot be executed. An evaluation that gives the hybrid complete rules would be measuring the rules.

**Composition.** If every step's declared links contain a support set for that step, the closure contains an end-to-end support set. If steps succeed independently with probability `p_h`, end-to-end containment is at least `∏ p_h`. Independence is an assumption **[A]**. The product is a lower bound even then, because one step can be incomplete without harming the end-to-end set. Exceeding it is therefore not evidence of dependence.

### 2.8 Assumptions

| # | Assumption | If it fails |
|---|---|---|
| A1 | The recorder sees every channel into the model | Proposition 1 fails silently |
| A2 | Atom identities and versions are stable and trustworthy | All policies fail |
| A3 | The change event correctly names the changed cells | Out of scope: we do not study error detection |
| A4 | The generator's rule is the correct standard of support | Ground truth is wrong |
| A5 | Agents are fallible but not adversarial | Declared links could be manipulated; out of scope for the first study |
| A6 | Parametric knowledge does not answer the task | Observed links under-cover; mitigated with fictional entities and measured with a no-evidence control |

### 2.9 The same proposition at different stages

A proposition such as "order O17 was returned in time" can be written to memory, passed on in a handoff and restated at the decision. Under a fixed rule and fixed evidence, its support sets are the same at every stage. Its *declared links* can still change, and so can the claim. For one proposition at stages `a` and `b` of the same chain:

| State | Meaning | Is it a lost link? |
|---|---|---|
| Dropped | Not stated at `b` | No. The claim is gone |
| Changed | Stated with a different value | No. What it requires has changed too |
| Identifier loss | Same value, and a link declared at `a` is missing at `b` | Yes |
| Kept | Same value, no link missing | No |

A *new* proposition derived at `b`, such as the final decision, has its own support sets and is never compared with its inputs. Containment before and after is compared only for the same proposition with the same correct value.

### 2.10 Evidential support is not causal influence

Evidential support is a relation between evidence and a proposition under a rule. Causal influence is a property of a particular model in a particular context. We estimate influence by intervening on one atom, holding the rest of the context fixed, and comparing output distributions over repeated samples:

`Δ_a(d) = TV( P(y | context), P(y | do(a := a′)) )`

Three limits apply:

- Single-atom interventions miss influence under redundant support. This is the same failure as but-for causation.
- Changing an atom also changes what the correct answer is. Only comparison with the rule separates "used the evidence" from "was swayed by it".
- A zero estimate means undetected at the sampled resolution, not absent.

Causal results are secondary and never used as ground truth for dependency completeness. We will not write that a model "used" evidence because it cited it.

---

## 03. Research questions and hypotheses

Every statement marked **[H]** is untested. Prior results are cited where they already point one way.

### 3.1 Refined research question

The original question asked how complete declared links are, and whether combining them with context tracking and required-evidence rules makes revocation precise and safe. The literature forces two changes.

1. **"How complete" is the wrong endpoint if it means edge recall.** Chae et al. found edge recall of 0.69 alongside almost perfect containment of a sufficient subset, and near-oracle repair. Completeness must mean: *do the declared links contain a support set?*
2. **"Can combining help" has a trivial answer at the extremes.** With complete rules, declared links are redundant. With no rules, nothing can reveal a missing link. The open question is what happens in between.

> **When an agent declares the evidence for its own claims, when do those links contain a sufficient support set, what kind of evidence is left out, and how does this change as claims pass through memory and handoffs? Given partial knowledge of what a decision requires, can missing links be detected well enough to invalidate less than context tracking without missing affected decisions?**

### 3.2 Research questions

| | Question | Study |
|---|---|---|
| RQ1 | How often do self-declared links contain a support set, and which evidence roles are omitted? | 1 |
| RQ2 | How does containment change across memory writes and handoffs? | 1 |
| RQ3 | What do the omissions cost: missed revocations, unnecessary ones, wrong later decisions? | 1 |
| RQ4 | Can incompleteness be detected without ground truth? | 1 |
| RQ5 | Under partial rules, does a hybrid improve on its parts? | Prototype in 1, main question in 2 |

### 3.3 Primary hypotheses

H1–H4 form the primary family for Holm correction. All are paired within world and averaged over models with equal weight. Conclusions apply to the open-weight models evaluated.

**How each result is read.** An interval that includes zero is *inconclusive*. It does not refute a hypothesis.

| Verdict | Condition |
|---|---|
| Supported | Holm-adjusted two-sided test rejects zero, in the predicted direction |
| Contradicted | Holm-adjusted two-sided test rejects zero, in the opposite direction |
| Bounded | An equivalence test places the effect within ±10 points for the pooled estimate *and for every model separately*: each 97.5% interval (two one-sided tests at 0.05/4) lies inside the margin |
| Inconclusive | None of the above |

"Bounded" means only that the effect is smaller than 10 points. It does not mean unimportant: near the ceiling, a fall from 0.97 to 0.88 is a fourfold rise in unsafe claims. The bound itself is always reported. The per-model condition matters because opposite effects in two models can average to zero.

A result can be supported and bounded, which means real but under 10 points. For the two-sided H4, either direction supports a difference. The 5% family error rate holds separately for difference claims and for bounded claims.

*Tests.* Each hypothesis is tested with a Wald statistic on world-level differences, with standard errors clustered by world. For H1 they are clustered by wording template (line layout combined with rule phrasing, 36 per split) and compared with a t distribution, because worlds sharing a template are not independent.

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

### 3.4 Secondary hypotheses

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

### 3.5 What each outcome would mean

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

### 3.6 Decision points

- **After the pilot.** The hardest primary condition is D1 at the end of the structured chain. If, for *both* pilot models, at least 36 of the 40 probe claims are correct and at most one correct claim is not contained, we stop and redesign for harder conditions, declared as a design change. With all 40 claims correct, this rule fires with probability 0.88 if true containment is 0.99, 0.16 if it is 0.95, and below 0.01 if it is 0.90 (assuming the two models are independent). It marks where the study stops being informative. It is not a quality standard.
- **After Study 1.** Study 2 goes ahead only if declared links prove incomplete *and* S8 finds a range of cost ratios `λ` where the prototype beats every one of its parts, with a simultaneous interval over `λ` that excludes zero. This must hold under each of the two imperfect views separately. The whole curve is published either way. This compares the hybrid with its alternatives, so no pass mark has to be invented.

---

## 04. Benchmark design

Working name: **the benchmark**. It is a generator of small synthetic worlds with exact support sets, plus a fixed pipeline that agents run through. Nothing is built yet.

### 4.1 What already exists, and why it is not enough

| Benchmark | Has | Lacks for our question |
|---|---|---|
| RECON (2607.16716) | Generated dependency graph, invalidation events, conclusions that survive through independent support | Agents only answer questions about a narrated retraction. They never declare links, and nothing is invalidated by a mechanism |
| Fallout (2610.25123) | Versioned worlds, memory, handoff-free publishing decisions, exact truth | Conjunctive support only. Relations are stated explicitly |
| Chae et al. testbed (2611.35443) | AND/OR rules, corrections, exact truth | Links come from a separate attributor that sees the rule. Self-declared ids are logged but not analysed |
| Losing Track (2612.28144) | Alternative and joint support | Verbatim planted claims, 40 cases, support supplied by construction |
| AgentForgetBench (2612.33038) | Fine versus coarse deletion trade-off | No declared links, no re-reading arm |
| SafeActBench (2610.07753) | Required evidence before actions, deterministic scoring | No revocation, no declared-link scoring |
| RGDT-Bench (2609.34455) | Rule-governed decisions, joint and alternative references, incomplete grounds in correct answers | Its reference is stricter than a sufficient proof. Single step, no change events |
| PolyGraph (2610.17719) | Alternative bundles declared by the generating model, real retractions | Truth is re-derivation by a language model. No decisions or handoffs |
| MemShift (2611.02338) | Dependencies fixed before text, deterministic scorer | Declared links are not the object measured |

The generator design borrows openly from RECON and Fallout. What we add is the *elicitation and scoring of links declared by the agent that made the claim*, stratified by the role each piece of evidence plays.

### 4.2 Domains

| Candidate | Verdict | Reason |
|---|---|---|
| Customer support and refunds | **Keep** | Natural conjunctions, exceptions, versioned policy. Risk: models know typical refund policies, so policies are fictional with unusual thresholds |
| Financial analysis and business decisions | **Keep, narrowed** to covenant and payment-approval compliance | Open-ended business judgement has no defensible required-evidence set. Compliance checks do, and they add aggregation over many line items |
| Research synthesis | **Keep, narrowed** to evidence appraisal under a stated protocol | Free synthesis has no unique ground truth. "Supported if two independent eligible trials agree and none is retracted" does, and retraction is a natural event |

Alternatives considered and not added: software supply chain (already covered by Fallout, and purely conjunctive), clinical guidelines (needs expert validation), legal reasoning (contestable ground truth).

All three domains render the **same abstract rule skeletons**, so structure and surface can be separated statistically.

### 4.3 Rule skeletons

| Skeleton | Form | What it exercises |
|---|---|---|
| S1 Conjunction | `A ∧ B ∧ C` (2–5 inputs) | Jointly required evidence |
| S2 Aggregate | `Σ xᵢ ≤ limit` (4–6 items, the limit is itself evidence. At most 10 inputs per decision) | Many required items of the same kind |
| S3 Alternatives | `(A ∧ B) ∨ (C ∧ D)` | Independent alternative support |
| S4 Defeasible | `base ∧ ¬exception₁ ∧ ¬exception₂` | Evidence of absence |
| S5 Join | `link(a,b) ∧ attr(b) ∧ clause` | Evidence that only connects other evidence |
| S6 Conflict | higher-authority or later source prevails | Conflicting evidence |
| S7 Corroboration | `k` of `n` independent sources | Overlapping support sets |

Final decisions compose two or three skeletons. Alternatives must come from sources with no shared origin. A repeated copy of one source is not an alternative, and such echoes are planted as distractors.

**Evidence roles.** Every rule input is tagged by construction with one role:

- **value**: the salient fact,
- **parameter**: threshold, policy clause or definition,
- **absence**: a query that found no exception,
- **join**: a record that links entities,
- **authority**: the fact that decides between conflicting sources.

Roles are the main explanatory variable for hypothesis H1. They are assigned by the generator, not judged afterwards. Role could easily be confounded with other things, so:

- Every atom, whatever its role, is shown as the same kind of record line (identifier, source, entity, field, value, date). An absence reads as a normal record whose value is "none on file".
- Labels and rule wording come from at least 12 paraphrase templates per domain and split, crossed with role. Templates are a random factor in the H1 analysis.
- Position is randomised and value length is matched.
- H1 compares roles *within one claim*, so differences between skeletons cannot produce it.
- Where a domain allows, the same field serves as a value in some worlds and as a parameter in others.

Absence evidence remains different in kind, and that cannot be removed.

### 4.4 Worlds

Each world contains:

- 6–10 relevant atoms for the final decision, in 4–8 sources, each with version, time and authority,
- irrelevant atoms in three classes: unrelated, same-entity but irrelevant, and near-miss (right field, wrong entity or superseded version),
- some records with fields that are not displayed, so record-level and cell-level tracking can differ,
- one consequential decision and two or three intermediate claims,
- a few records that were retrieved but not shown to the agent, so scope-level and prompt-level exposure can differ,
- skeletons in pairs, so that every world has a probe skeleton (S4 or S5). S1 and S4 give the same pair, which leaves 6 pairs × 3 domains × 3 dilutions × 2 rule deliveries = 108 distinct conditions, and that pair appears twice as often,
- one **probe claim** among them: a claim that holds, with at least one core atom of the value role and one of a permissive role,
- fictional entities and fictional policies.

**Polarity.** Across all claims and decisions, half hold and half do not. A proposition may be worded negatively, which flips its answer without changing its support, so the answer does not reveal the outcome. Absence evidence is only core when a claim holds, so without the probe claim H1 would depend on the mix of outcomes. Without the balance, agents could do well by always approving.

**Dilution** `ρ` is the irrelevant share of the shown atoms, set at 0.25, 0.5 or 0.8. World size follows from it: about 8–14, 12–20 or 30–50 atoms. `ρ` largely determines how often a change hits context that did not matter, and so what context tracking costs. Results are always reported per level. A single average would let us choose the answer.

**Record length** is short in the main study. A separate cost sub-study of 60 worlds adds records of about 300 tokens, because re-reading is cheap only when records are short.

### 4.5 Pipeline

Evidence arrives in two batches. Each supports its own claims, and the decision needs both. Claims from the first batch have therefore never seen the second, so artifacts differ in what they observed.

| Level | Calls | Transformations between evidence and decision |
|---|---|---|
| T0 | One call sees both batches and writes claims and decision | 0 |
| T1 | One memory write per batch. A later call reads memory and decides | 1 |
| T2 | The *same* memory. Agent A writes a handoff. Agent B decides and takes a simulated action | 2 |

T1 and T2 share their memory writes, so one arm takes 1 + 2 + 1 + 2 = 6 calls.

- **Length budget.** Each claim may use 25 words, counting every identifier as one word, in whichever field it appears. The same limit applies to all carriage conditions, so a separate field gives no extra room. A reference entry has a 10-word reason and every relevant identifier (at most 10), which leaves a quarter to spare. The limit is an instruction. Entries over it are kept and counted. A hard output cap sits far above it, and hitting that cap is recorded as truncation. The pilot also tries 40 words.
- At T1 and T2 the deciding agent sees only the artifact, not the original evidence.
- Every level uses the same worlds, so comparisons across levels are paired.
- Extending to four transformations is an exploratory add-on.

**How links travel** is a second factor:

| Carriage | Who carries the identifiers | Calls |
|---|---|---|
| Structured | The model, in a separate field for each claim, at every step | 4 per chain |
| Inline | The model, only within its text, at every step | 4 per chain |
| Automatic | The harness. A claim passed on with the same value keeps its stored links. For a new or changed claim, the model cites the claims it used and the harness expands them | 2 more. Shares its memory writes with structured |

Every deciding call restates all claims as well as the decision, so the same propositions can be followed through the chain.

Identifiers are random strings, unique within a world and stable through one pipeline run. Otherwise the inline condition would lose links through renumbering.

### 4.6 Eliciting declared links

| Arm | Instruction | Purpose |
|---|---|---|
| D0 none | No links requested | T0 only. Measures the effect of declaring on task accuracy |
| D1 flat | "List all evidence your conclusion depends on" | The common design |
| D2 grouped | "List each set of evidence that would be enough by itself" | Can express alternatives, and can also declare sets that are not enough |

Wording matters. ALCE's prompt asks for a minimum sufficient subset, which suppresses alternatives by instruction. We therefore fix one main wording per arm before the confirmatory run, and test two paraphrases per arm in the pilot to report prompt sensitivity.

The rule reaches the agent as an explicit formula in half of the worlds and as policy prose among other documents in the other half. Assignment is random and stratified. Primary results average over both, and the split is reported. Prior attributor results used the explicit form, which is probably the easier case **[A]**.

Post-hoc attribution runs on the D1 outputs with the declared links removed. The attributor is the same model in a fresh context and sees the same evidence and rule text.

### 4.7 Ground truth

- Generated from the rule and the world, never by a language model.
- Support sets are enumerated by two implementations that must agree on every admitted world. A third, written separately and sharing no code or simplifying assumption, checks them by exhaustive enumeration on small domains. Every admitted world also passes a direct check at its real ranges: removing any cell from a support set must allow a completion that flips the answer, and random completions of a support set must not.
- Sufficiency is judged over each cell's full published domain, which the agent is shown (`02`, section 2.3). Domains have at most five categories or are bounded number ranges. Numbers appear only in comparisons and sums, never in equality tests. Rules are therefore monotone in every number, and checking the extremes is exact.
- Agents' claims are matched to propositions from a closed vocabulary. Unmatched claims are counted and a sample is reviewed by hand.
- Text is produced from templates. If a model is used to paraphrase templates, every atom value must be recoverable by exact match, and the paraphrasing model may not be among those evaluated.

**Checks before a world is admitted**: a solver restricted to the presented evidence reaches the right answer; no value leaks into identifiers or instructions. A closed-book control is run in the pilot.

**What the oracle requires, and what happens otherwise.** The fast oracle is exact only under these conditions. Each is checked on every claim's rule *and on the composed end-to-end rule*. A violation raises an error, and no approximate answer is ever returned.

| Requirement | Why |
|---|---|
| No cell appears twice, anywhere in the composed rule | Repeated inputs create support sets that recursion misses, or non-minimal ones |
| Equality tests only on categorical cells, comparisons and sums only on bounded integer cells | Checking range ends is exact only for monotone uses |
| Every value lies inside its published domain, and every domain has at least two values | Otherwise "unknown" is not well defined |
| No single test in the rule is constant over the published domains | One constant part is enough to make the recursion wrong, even if the whole rule can vary |
| `k` of `n` with `1 ≤ k ≤ n`, no empty conjunction, disjunction or sum, no unknown node types | Undefined otherwise |
| At most 10 cells | Keeps the cross-check feasible |

**Two validation stages.** They answer different questions and neither replaces the other.

| | Harness check | Benchmark validation |
|---|---|---|
| When | End of Phase 1B | After the pilot fixes wording, before the confirmatory run |
| Size | 10 worlds | 60 worlds, stratified by domain, skeleton and delivery |
| Who | A blind solver who sees only the rendered text. May be an AI reviewer, and is reported as such | Two people who did not write the rules, working independently |
| Asks | Can the text be solved, and does the oracle match a careful reading? | Is our standard of required evidence one that people recognise? Agreement is reported. If both people agree with each other but not with the oracle on a world, the wording or rule is at fault: it is fixed and a fresh sample of 60 is drawn. A role on which the two people disagree with each other in more than one case in five is reported as contested |
| Blocks | Pilot readiness | The confirmatory run |

### 4.8 Change events

For each frozen trace, offline analysis enumerates:

1. withdrawal of **every displayed atom** in the world, one at a time, including atoms a given artifact never saw,
2. an update to every such atom, both answer-changing and answer-preserving where both exist, always to a value inside the published domain,
3. updates to two atoms at once that change the decision although neither does alone, which is the only way to change decisions with redundant support,
4. withdrawal of every whole source,
5. sampled withdrawals of 2–3 atoms,
6. no-op version changes,
7. updates to undisplayed fields of displayed records, and to records that were retrieved but never displayed.

Enumerating instead of sampling removes our freedom to pick flattering events, and offline policies make it free. It also supplies enough affected pairs. The closest prior comparison (2612.12564) had 9 or 10 affected notes, which leaves its miss rate nearly unconstrained.

Source-level and multi-atom withdrawals matter because of Proposition 2: single-atom events only test the core.

### 4.9 Causal interventions

On a subset (60 worlds, two models): intervene on up to six atoms per decision (two core, two alternative, two irrelevant), replace the value, re-run five times and compare output distributions. The result is a two-way table of *required* against *detected influence*. It tells us how often agents declare evidence that had no detectable influence, and the reverse. It is not used to score completeness.

### 4.10 Guarding against a benchmark that favours Veriflow

| Risk | Safeguard |
|---|---|
| Context tracking looks bad only because we add clutter | `ρ` varied and reported per level, including a low-clutter level where context tracking should be hard to beat. Its rate on observed atoms is fixed by construction and never presented as a finding (`05`, section 5.3) |
| Rules handed to the hybrid solve the task | Rule coverage is a factor: none, partial, complete. At complete coverage the hybrid is predicted to add nothing |
| Re-reading sources is cheap here | Included as a baseline with its measured cost. It is predicted to win on short records |
| Skeletons chosen where agents fail | Skeletons and weights fixed before the pilot. Results reported per skeleton |
| Only synthetic text | A secondary check on an existing human-annotated multi-hop dataset (see 4.11) |

#### Rule views

Policies that use required-evidence rules receive one of these views. The scheme is fixed before the pilot. A *type* is a (source kind, field) pair.

| View | What the policy knows |
|---|---|
| None | Nothing about requirements |
| Slots | Which evidence types each way of satisfying the rule needs. Not which record, and not how many |
| Slots, one missing | As above, with one randomly chosen type removed |
| Slots, one wrong | As above, with one type that is not needed |
| Complete | The support sets themselves |

"Imperfect partial rules" means the last two *Slots* views. How useful partial rules look depends on this scheme, which is ours. That limits what S8 can show.

### 4.11 External validity

**Naturalistic campaign (planned, not part of Phase 1B).** The synthetic worlds are short and tidy. A small second campaign checks whether the main patterns appear in longer, messier material.

| Aspect | Plan |
|---|---|
| Material | 30–40 cases built on real public policy documents, such as published return policies, grant or travel rules, and open data-use terms. Case records are written in full sentences, about 200–600 words each |
| Context | 5,000–20,000 tokens, with sections that do not apply |
| Ground truth | Two people turn the relevant clauses into a rule in our rule language and mark every passage that states each input. Disagreements are resolved before any model runs. Cases that need judgement are excluded and counted |
| Units | Passages take the place of record lines. The same fact stated twice counts as one input with either passage accepted |
| Conditions | D1 only: one call, and the structured chain. Same models |
| Analysis | Containment, role recall and carriage loss with intervals, beside the synthetic results. Descriptive only: 30–40 cases cannot test the hypotheses |
| Repeated facts | Real policies reuse facts. These rules are scored with the exhaustive oracle, which has no read-once limit |
| Limits | Documents may be in training data. Results show whether a pattern carries over, not how often it occurs in practice |

It runs after the confirmatory design is fixed, needs its own authorization, and can change how far we generalise but not the confirmatory verdicts.

**Existing question sets.** The same scoring can also be applied to a multi-hop dataset with annotated supporting passages. This covers natural text but only conjunctive support. It is optional, and the choice between MuSiQue and HotpotQA is open (`10-open-questions.md`).

### 4.12 Requirement coverage

| Required feature | Where |
|---|---|
| Relevant and irrelevant context | 4.4 |
| Jointly required sources | S1, S2, S5 |
| Independent alternatives | S3, S7 |
| Conflicting evidence | S6 |
| Changes to individual fields | 4.8 |
| Multi-step transformation | 4.5 |
| Persistent memory across executions | T1, T2 |
| Inter-agent handoffs | T2 |
| Consequential decisions, simulated actions | 4.4, 4.5 |

---

## 05. Evaluation methodology

### 5.1 Units

- **World**: the independent unit. All intervals and tests resample worlds.
- **Artifact**: one claim or decision by one model, in one arm, at one level.
- **Pair**: one artifact and one change event.

Artifacts and pairs from one world are correlated. Treating them as independent would overstate certainty. RECON reports a design effect of 5.1 for this reason.

### 5.2 Dependency metrics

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
- **Carriage loss**: for the same proposition in the same chain, containment at the last step minus containment at the memory write, among claims correct at both. Each claim is also labelled dropped, changed, identifier loss or kept (`02`, section 2.9). A claim missing from an answer that also contained an unrecognised claim name is marked, since it may have been renamed and not dropped. A claim that changed is never counted as a lost link.
- **Matched comparisons**: every primary contrast compares the same proposition in the same world and model. Averages over different sets of claims are descriptive only.
- Per-step containment asks whether one step's declared links contain a support set for that step, given its inputs. The product of step rates is shown for description only (`02`, section 2.7).

We avoid the bare term "citation recall". In ALCE it means that the cited passages entail the statement according to an entailment model. That is a different quantity, and it cannot name a missing source or notice an undeclared alternative.

### 5.3 Revocation metrics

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

### 5.4 Choosing between policies without a convenient threshold

Misses and over-invalidations trade off, and their relative cost depends on the application. We therefore report:

1. every policy as a point with intervals on the (miss, over-invalidation) plane,
2. expected loss per uniformly chosen change, as defined in 5.3, at each `ρ`, for `λ` from 0.01 to 10, with the values of `λ` where the best policy changes,
3. cost alongside both.

No single `λ` is privileged, and no pass mark is set. A policy is said to dominate another only if it is no worse on both rates and better on at least one, with intervals that support this.

### 5.5 Downstream and cost metrics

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
3. **Stale decisions left standing.** The replay always decides afresh. In use, a decision that was not revoked simply stays. This is the miss rate on the decision itself, needs no replay, and is reported next to the harm.

Withdrawals are left out of the replays: a withdrawn record makes a conclusion unsupported, not false, so there is no right answer to score.

We do not multiply an average miss rate by an average harm. That is valid only if the claims a policy misses are typical, and the point of H1 is that they may not be. The gap between the product and the direct measurement is reported, because it shows how misleading the shortcut would be.

### 5.6 Failure classification

Each failure gets the first matching label:

1. **Pipeline**: engine error, truncation, unparseable output
2. **Not stated**: usable output that leaves the claim out
3. **Wrong value**
4. **Support never observed**: right value, no support set in context
5. **Fabricated link**
6. **Identifier loss**: links insufficient now, sufficient at an earlier step for the same value
7. **Binding error**: links insufficient, and a declared record has the type of a missing one but the wrong entity or version
8. **Missing conjunct**: links insufficient for any other reason, with roles
9. **Unsound group**: a declared alternative that is not sufficient
10. **Missing alternative**

Labels 6 and 7 come before 8 because each is a special case of it and would otherwise never be used. Two further failures belong to a policy or a replay and not to an artifact, and are counted there: the links were adequate and the policy still chose wrongly, or the choice was right and the later decision was wrong. All labels are assigned by code. Two people check a random sample of 100.

### 5.7 Models and compute

**Every model call in the study runs on DeltaAI with a locally hosted open-weight model.** That covers agents, attribution, verification, screening and downstream decisions. There are no paid interfaces, no proprietary hosted models and no external inference services. Findings are stated for the open-weight models evaluated and not for language models in general.

- Candidate families are Qwen, Llama, DeepSeek, Mistral and Gemma. Checkpoints are not chosen yet. `12-deltaai-pilot-proposal.md` lists candidates with their licences and hardware needs.
- One family should appear at two sizes, because Siddiqui et al. (2410.03055) found that self-reported influence improved sharply with scale. The two sizes should share a generation and training recipe, otherwise size is confounded with version.
- A model qualifies if its licence allows this use, it can run on the available hardware, reasoning traces can be switched off or recorded, and it returns parseable output with a correct answer in a preset share of pilot worlds. That share is fixed before the pilot and does not depend on containment.
- Checkpoint revision, tokenizer revision, engine version, precision and decoding settings are recorded with every response.
- Decoding is greedy in the main run. Three sampled repeats on 50 worlds measure run-to-run variation. Greedy decoding with batching is not guaranteed to be bit-identical, so reproducibility rests on the released response cache.
- Constrained decoding, if used, can hide a model's failure to follow the format. The pilot therefore runs unconstrained. Any later use is a recorded setting applied to all arms alike.

### 5.8 Sample size and staging

Statistical requirements, from standard formulas (paired McNemar normal approximation, Wilson and exact binomial intervals):

| Purpose | Usable worlds needed |
|---|---|
| Detect a 10-point paired difference, 30% discordance, 90% power, α = 0.05 | 312 |
| Same, at the strictest Holm step for four primary tests | 424 |
| Show a pooled effect within ±10 points at α = 0.05/4, true effect zero | 424 give 87% power |
| Detect a 5-point difference, 20% discordance, α = 0.05 | 837 |
| Bound a rate below about 1.3% when no event is seen (two-sided 95%) | 300 |

A world is usable for a paired test only if the claim is correct in both conditions. We assume 80% are **[A]**, so 424 usable worlds need 530 generated ones. H1 compares recall averages, and the same figure applies if the per-world difference has a standard deviation of about 0.55 and templates add no variance of their own. H3 also needs the claim to be contained at the first write in both conditions, so its usable share will be smaller. The pilot measures it. These are planning figures. The pilot replaces both assumptions.

**Stages.** Each needs its own authorization.

1. Offline harness (Phase 1B). No model calls.
2. Preliminary pilot on DeltaAI: small, two models. Measures tokens per call, throughput, correctness, containment and variance.
3. Confirmatory campaign, sized from the pilot.

**How the confirmatory size is chosen.** For each primary hypothesis, compute the worlds needed for 90% power to detect 10 points at the strictest Holm step. Use the upper 80% confidence limit of the discordance (or variance) seen in the pilot and the lower 80% limit of the usable share. Take the largest of the four. Power is not cut to fit an allocation. If the result is too expensive, we reduce conditions or models first, and otherwise say the study is not feasible as designed.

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

### 5.9 Randomization

- Worlds are generated from seeds, stratified by domain, skeleton and `ρ`.
- Every world passes through every arm, level and model, so comparisons are within-world.
- Evidence order is random per world and model and the same across arms, so arms differ only in the condition. Repeats use new orders.
- Identifiers are random but stay fixed within a world.
- Requests are shuffled across conditions within each batch, so position in the queue is not confounded with condition.
- Each arm runs in a fresh context.

### 5.10 Analysis

- **Intervals**: 95% paired bootstrap over worlds, 10,000 resamples. For H1 whole templates are resampled. Exact binomial bounds when a count is zero. If a contrast shows no variation at all, the interval is the exact binomial limit on the share of worlds that could differ. Tests and p-values use the Wald statistics in `03`, section 3.3, so an interval and a Holm verdict can differ at the margin.
- **Primary tests**: paired differences in world-level means, with Holm correction across the primary family in `03-research-questions-and-hypotheses.md`. Each gets a verdict: supported, contradicted, bounded or inconclusive (`03`, section 3.3).
- **Null results**: an interval that includes zero is inconclusive unless the equivalence test succeeds.
- **Sensitivity**: all primary tests repeated with templates resampled as well as worlds, and split by rule delivery, `ρ`, skeleton and polarity. A mixed-effects regression may be added at analysis time. It needs a statistics package that the harness does not include.
- **Per-model results are always shown.** An average over a handful of chosen models is not a population estimate.
- **Missing data**: pipeline failures count as failures in unconditional metrics. Conditional metrics state how many artifacts were excluded and why. Because arms can differ in which artifacts are correct, conditional comparisons are repeated on worlds that are correct in both arms.
- **Exploratory analyses** are labelled as such.
- Hypotheses, exclusions, code and world seeds are frozen and time-stamped before the confirmatory run.

---

## 06. Baselines

**Study 1** is the measurement study. **Study 2** is the later evaluation of a hybrid system. "Offline" means the policy is computed from frozen traces with no model calls.

### 6.1 Policies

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
| B6 | Post-hoc attribution | As B3, with links from a separate call | One per artifact | 1, 2 |
| B7 | Leave-one-out regeneration | The value of `d` changes when it is regenerated without the atom | Many | Optional subset |
| B8a | Check declared sources before acting | A declared atom is no longer current | None, or one re-decision | Downstream subset |
| B8b | Re-read current records and re-decide | Always re-derives | One per action | Downstream subset |
| B9 | Required-evidence rules only | Complete view: no support set survives. Slots view: a changed atom was observed and its type is listed. No view: never | None | 1, 2 |
| B10 | Global flush | Any change has occurred | None | 1, 2 |
| B11 | Matched random | As B3. The links of `d` that lie in some support set are replaced by equally many drawn at random from all atoms in its support sets. The others stay | None | 1, control |
| B12 | Oracle | Truly affected | None | 1, control |
| H0 | Hybrid prototype | As B3. In addition, if no listed alternative has a declared atom for every type: a changed atom was observed and its type is listed but has no declared atom | None | 1, exploratory (S8) |
| H | Hybrid | Defined after Study 1 | To be decided | 2 |

B3, B3s and B4 are raw: an artifact that declares nothing is kept.

### 6.2 Isolating verification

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

### 6.3 Fairness rules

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

### 6.4 Existing systems: what our baselines do and do not reproduce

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

### 6.5 Expected weak spots of a hybrid

Stated in advance so that they can be checked:

- Complete executable rules: B9 should match it.
- Low clutter (`ρ` = 0.25): B1c should be close.
- Short records and few actions: B8b should be cheaper and at least as accurate.
- Models whose declared links already contain a support set: B3 or B4 should match it.
- No rules at all: it has no way to detect a missing link. H0 then equals B3 and accepts the misses.
- A required type that has been declared, but with the wrong or too few records: H0 trusts it and misses.

---

## 07. Minimal experimental architecture

This is a measurement instrument, not the framework described in the repository README. It has no scheduler, no agent registry, no plug-in system and no enforcement. Nothing here is implemented yet.

### 7.1 Shape

```text
 seed + config
      │
      ▼
 World generator ───────────────► Oracle labels (sealed file)
      │ evidence, tasks, change events          │
      ▼                                         │
 Fixed pipeline ──► Model backend               │
      │   (scripted | cached | local engine)                │
      ▼                                         │
 Evidence recorder ──► Trace store              │
                          │                     │
                          ▼                     │
              Context tracker + graph           │
                          │                     │
                          ▼                     ▼
                 Tracking policies ───────► Scorer ──► Statistics
```

**The central decision [D]: generate once, replay every policy offline.** Agents run once per world and produce a frozen trace. All tracking policies are pure functions of that trace and a change event. This gives exact pairing between policies, removes model randomness from policy comparisons, and makes re-analysis free. Only four things need further model calls: post-hoc attribution, verifier-based policies, causal interventions, and downstream decisions after a change.

### 7.2 Components

#### Evidence recorder
- Append-only. Records every atom, artifact, model call, output and change event.
- **Context can only be built through the recorder.** A `ContextBuilder` accepts segments that carry their atom or artifact identifiers, and renders the prompt. There is no other route to the backend, so assumption A1 (complete recording) holds by construction inside the harness.
- Text with no identifiers (instructions, templates) is recorded as an unattributed segment. The builder rejects an unattributed segment that contains a rendered evidence line.

#### Context tracker
- Computes `Obs(d)` from the recorded calls and `Obs*(d)` by closure through memories and handoffs.
- Offers two granularities, record and cell. It performs no filtering. Content screening is a policy, not part of tracking.

#### Claim and evidence schema

```json
{
  "claim_id": "c3",
  "proposition": "refund_eligible(order=O17)",
  "value": "no",
  "text": "Order O17 is outside the return window.",
  "support": [["e12", "e31", "e40"], ["e12", "e55"]],
  "completeness": 80
}
```

- `support` is a list of alternative sets. In the flat condition the agent sees a single-list field instead.
- `proposition` comes from the world's vocabulary. Claims that do not parse to it are kept as `unmapped` and counted.
- `completeness` is the agent's own confidence, from 0 to 100, that the listed evidence is enough. It lets us measure calibration (S2).
- Identifiers shown to the agent are random strings, fixed within a world. Evidence order is random per world and the same across arms, so position and naming carry no hint.
- In the inline condition the model writes identifiers in its text, and an exact matcher reads them back.

#### Persistent dependency graph
- One SQLite file per run. Tables: `atoms`, `artifacts`, `calls`, `edges`, `events`.
- `edges.kind` is `observed`, `declared` or `attributed`. Kinds are never merged, because the study is about their disagreement.
- Declared identifiers that were never observed are stored and flagged, not discarded.
- **Required dependencies are not in this database.** They stay in the sealed oracle file.

#### Ground-truth oracle
- Evaluates rules exactly and enumerates `𝓔(d)`.
- Two implementations in the harness: a symbolic one on the rule tree, and brute-force enumeration with number ranges reduced to their ends. A world is admitted only if both agree. The test suite adds a third, separately written one over full domains.
- Agent-facing modules may not import the oracle. A test enforces this on the import graph, and another checks that role tags, support sets and rule-view contents never appear in a prompt. The rule reaches the agent only as the policy text.

#### Model backend

```python
class Backend(Protocol):
    info: BackendInfo
    def complete_batch(self, requests: Sequence[Request]) -> list[Response]: ...
```

- **Batched by design.** Chains advance in lockstep and each step is submitted as one batch, which suits an offline engine such as vLLM.
- `BackendInfo` holds the exact checkpoint and revision, tokenizer revision, engine and version, precision and quantization. `Decoding` holds temperature, top-p, seed, output limit and output mode.
- **Cache key**: a hash of the prompt, `BackendInfo` and `Decoding`. Any change to one of them is a cache miss, so responses are never reused across settings.
- **Structured output** is a recorded mode (`free` or `json_schema`). Truncated and invalid outputs are kept as they are. Nothing is repaired or retried.
- **Resuming**: every response is written to an append-only store as it arrives. A restarted campaign skips finished requests.
- **Sharding**: work is split by world, deterministically, so a SLURM array can run shards independently and merge their stores.
- **Accounting**: input, cached input and generated tokens, wall time, GPU count and derived GPU-hours, per request and per campaign.

| Backend | Status |
|---|---|
| `ScriptedAgent`: agents with known faults | Phase 1B |
| `CachedBackend`: serves stored responses, fails on a miss | Phase 1B |
| Local engine on DeltaAI | Interface only. Not implemented, not installed |

There is no backend for hosted services, and none is planned.

#### Evaluation harness
- Runs one fixed pipeline with fixed roles (see `04-benchmark-design.md`): claim, remember, hand off, decide, act.
- Actions change only an in-memory table. There are no external side effects.
- A failed or unparseable response is an outcome, never retried. Only a crashed job is resumed.

#### Tracking policies
`policy(trace, event) -> set[artifact_id]`. Pure, deterministic and unable to read oracle labels. The rule-based policies receive a *rule view* that the experiment deliberately restricts (complete, partial or none), as Proposition 4 requires. A separate module builds the views, so policies never touch the oracle.

### 7.3 Reproducibility

- **Configuration**: one TOML file per experiment. Its hash, the git commit, the generator version and the prompt hashes go into the run manifest.
- **Seeds**: separate streams for world structure, surface text, ordering and identifier shuffling, so one can vary while others are fixed.
- **Determinism**: worlds and all offline analysis must be byte-identical across runs. Batched inference is not guaranteed to be bit-identical even with greedy decoding, so reproducibility of model behaviour rests on the released cache.
- **Splits**: development worlds and confirmatory worlds use disjoint seed ranges and disjoint surface templates. Confirmatory oracle labels are not opened until the analysis code is frozen.
- **Storage**: traces are written once. Derived tables can always be rebuilt from them.

### 7.4 Isolation

- All work stays in this repository and its own `.venv`.
- Python standard library, plus `numpy` for resampling and `pytest` for tests. No services, daemons, containers or system packages.
- No code, data, configuration or credentials are shared with the Lineage repositories.

### 7.5 Deliberately left out

| Left out | Reason |
|---|---|
| General agent orchestration, adapters, tool plug-ins | Not needed to answer the research questions |
| Hybrid enforcement | Its design should follow from the measurements |
| Vector retrieval | Retrieval misses would be confounded with declaration misses. Retrieval is replaced by controlled selection |
| LLM judge for primary endpoints | Ground truth is deterministic |
| Web interface, dashboards | No research value at this stage |

The package will be named `vfstudy`, so the `veriflow` name stays free for a later system.

---

## 08. Phase 1B Measurement Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and validate the offline measurement harness: worlds, oracle, recorder, pipeline, attribution, replay, policies and scoring, tested end to end with scripted agents and no paid model calls.

**Architecture:** A seeded generator produces worlds with exact support sets. A fixed pipeline runs an agent backend over each world and records a frozen trace. Policies and metrics are pure functions of the trace, with oracle labels available only to the scorer.

**Tech Stack:** Python 3.14 in the repository's `.venv`, standard library (`sqlite3`, `tomllib`, `dataclasses`), `numpy`, `pytest`.

**Spec:** `research/02` (definitions), `03` (hypotheses), `04` (benchmark), `05` (metrics), `06` (policies), `07` (architecture).

**Status:** For review. Not authorised for execution.

### Global Constraints

- No calls to paid or remote model providers. No API keys are read.
- All files stay inside `/home/lineage/veriflow`. No system packages, services or kernel settings. Nothing from the Lineage repositories.
- Package name is `vfstudy`.
- Ground truth is never produced by a language model.
- `recorder`, `schema`, `backend`, `pipeline`, `attribution`, `replay` and `policies` never import `oracle`, `rule_views` or `mock_agent`, directly or indirectly.
- Role tags, support sets and rule-view contents never appear in a prompt. The rule reaches the agent only as policy text, as a formula or as prose.
- Observed, declared and attributed links are never merged.
- World generation and offline analysis are byte-identical for a given seed and config.
- A claim or decision depends on at most 10 cells. Every cell has a published domain: at most five categories, or a bounded integer range.
- Implementation by Opus. Fable or Astra for independent audit only.

### Review Focus

1. Truncated output, or output with no JSON object: recorded as a pipeline failure, never dropped or repaired. A single valid object surrounded by prose is accepted. (Task 5)
2. A declared identifier that was never shown, or belongs to another world: kept and flagged as fabricated. (Task 5)
3. An artifact with a wrong value: no support set, excluded from conditional metrics, counted in unconditional ones. (Task 9)
4. A denominator of zero, such as no affected pairs in a world: reported as undefined, not 0 or 1. (Task 9)
5. The same source reached through two memories: counted once in the closure, and cycles rejected. (Task 4)

### File structure

| File | Responsibility |
|---|---|
| `pyproject.toml` | Package metadata, dependencies, pytest settings |
| `vfstudy/model.py` | `Cell`, `Atom`, `Domain`, `ChangeEvent`, `Artifact`, `Role` |
| `vfstudy/rules.py` | Rule tree and evaluation |
| `vfstudy/oracle.py` | Support sets (two implementations), affected labels |
| `vfstudy/worlds.py` | Skeletons, domain text, distractors, batches, events, seeds |
| `vfstudy/recorder.py` | Trace database, `ContextBuilder`, closure |
| `vfstudy/schema.py` | Prompts for declaring links, parsing of claims, inline identifiers |
| `vfstudy/backend.py` | `Backend` protocol, `ReplayBackend` |
| `vfstudy/mock_agent.py` | Scripted agents with known faults |
| `vfstudy/pipeline.py` | T0, T1, T2 and the two carriage conditions |
| `vfstudy/attribution.py`, `vfstudy/replay.py` | Post-hoc links; stale-claim replays |
| `vfstudy/rule_views.py` | Builds restricted rule views from a world |
| `vfstudy/policies.py` | B0, B1r, B1c, B2v, B3, B4, B5 (checks 1–2), B6, B9, B10, H0 |
| `vfstudy/metrics.py`, `vfstudy/stats.py` | Metrics, B11, B12, failure labels, bootstrap |
| `vfstudy/run.py` | Config, manifest, command line |
| `tests/` | One test file per module, plus `test_isolation.py` and `test_end_to_end.py` |

In the tests below, `A`, `B`, `C`, `D`, `L`, `X` are cells, `dom` their domains, and `w`, `t`, `ev` fixtures defined at the top of each test file. Every run step uses `.venv/bin/python -m pytest <file>`.

---

#### Task 1: Data model and rules

**Files:** Create `pyproject.toml`, `vfstudy/__init__.py`, `vfstudy/model.py`, `vfstudy/rules.py`. Test `tests/test_rules.py`.

**Interfaces — Produces:**
- `Cell(source: str, record: str, field: str)`; `Atom(id: str, cell: Cell, version: int, value: str | int, role: Role, shown: bool)`, both frozen.
- `Role` enum: `VALUE, PARAMETER, ABSENCE, JOIN, AUTHORITY`.
- `Categories(values: tuple[str, ...])`, `IntRange(lo: int, hi: int)`; `Domains = Mapping[Cell, Categories | IntRange]`; `Assignment = Mapping[Cell, str | int]`.
- Rule nodes: `Is(cell, value: str)`, for categorical cells only and raising `TypeError` on an integer, `Compare(left: Cell, op: "<=" | ">=", right: Cell)`, `SumAtMost(items: tuple[Cell, ...], limit: Cell)`, `All(*r)`, `Any(*r)`, `Not(r)`, `AtLeast(k, *r)`, `Choose(cond, then, otherwise)`.
- `evaluate(rule, assignment) -> bool`; `cells_of(rule) -> frozenset[Cell]`.

- [ ] **Step 1: Write failing tests**

```python
def test_at_least_two_of_three():
    r = AtLeast(2, Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert evaluate(r, {A: "y", B: "y", C: "n"}) is True
    assert evaluate(r, {A: "y", B: "n", C: "n"}) is False

def test_limit_is_a_cell():
    r = SumAtMost((A, B), L)
    assert evaluate(r, {A: 4, B: 6, L: 10}) is True
    assert evaluate(r, {A: 4, B: 6, L: 9}) is False
    assert L in cells_of(r)

def test_equality_on_numbers_is_rejected():
    with pytest.raises(TypeError): Is(A, 50)

def test_choose_uses_active_branch():
    r = Choose(Is(A, "y"), Is(B, "y"), Is(C, "y"))
    assert evaluate(r, {A: "y", B: "n", C: "y"}) is False
```

- [ ] **Step 2:** Install dependencies into the existing environment: `.venv/bin/python -m pip install numpy pytest`. Run the test file. Expected: import error.
- [ ] **Step 3:** Implement the interfaces above. A missing cell raises `KeyError`.
- [ ] **Step 4:** Run again. Expected: 4 passed.
- [ ] **Step 5:** Commit `feat: add data model and rule evaluation`.

#### Task 2: Oracle

**Files:** Create `vfstudy/oracle.py`. Test `tests/test_oracle.py`.

**Interfaces — Consumes:** Task 1. **Produces:**
- `SupportSets = frozenset[frozenset[Cell]]`
- `support_sets(rule, assignment, domains) -> SupportSets`, by recursion on the rule tree.
- `support_sets_brute(rule, assignment, domains, full_ranges: bool = False) -> SupportSets`, testing every subset against every completion. Integer ranges are reduced to their two ends and the actual value, which is exact because rules are monotone in each number.
- `core(sets) -> frozenset[Cell]`
- `support_affected(sets, withdrawn: frozenset[Cell]) -> bool`
- `value_affected(rule, assignment, changes: Assignment) -> bool`

The recursion combines child sets: product where all children are needed, union where any one will do, the dual when a node is false, then removal of non-minimal sets. It is exact only when no cell appears twice in a rule, which the generator enforces. `AtLeast(k)` of `n` uses any `k` true children, or any `n − k + 1` false ones. `Compare` and `SumAtMost` are enumerated over their own cells at the range ends. `Choose` has the condition with the active branch, and also both branches without the condition when they agree.

- [ ] **Step 1: Write failing tests**

```python
def test_alternatives():
    r = Any(All(Is(A,"y"), Is(B,"y")), All(Is(C,"y"), Is(D,"y")))
    assert support_sets(r, all_yes, dom) == {frozenset({A,B}), frozenset({C,D})}

def test_absence_is_required():
    r = All(Is(A,"y"), Not(Is(X,"on file")))
    assert support_sets(r, {A:"y", X:"none on file"}, dom) == {frozenset({A,X})}

def test_requirement_depends_on_published_range():
    r, x = SumAtMost((A, B), L), {A: 40, B: 30, L: 100}
    wide  = {A: IntRange(0,500), B: IntRange(0,500), L: IntRange(0,500)}
    tight = {A: IntRange(0,500), B: IntRange(0,60),  L: IntRange(0,500)}
    assert support_sets(r, x, wide)  == {frozenset({A,B,L})}
    assert support_sets(r, x, tight) == {frozenset({A,L})}

def test_choose_needs_no_condition_when_branches_agree():
    r = Choose(Is(A,"y"), Is(B,"y"), Is(C,"y"))
    assert support_sets(r, {A:"y", B:"y", C:"y"}, dom) == {frozenset({A,B}), frozenset({B,C})}
    assert support_sets(r, {A:"y", B:"y", C:"n"}, dom) == {frozenset({A,B})}

def test_two_implementations_agree():
    for seed in range(500):
        r, x, d = random_read_once_rule(seed, max_cells=6, max_categories=3)
        assert support_sets(r, x, d) == support_sets_brute(r, x, d)

def test_range_ends_are_enough():
    for seed in range(100):      # integer ranges of width 6, every value tried
        r, x, d = random_read_once_rule(seed, max_cells=4, int_width=6)
        assert support_sets(r, x, d) == support_sets_brute(r, x, d, full_ranges=True)

def test_flat_and_grouped_safety_conditions():      # Propositions 2(a) and 2(c)
    for seed in range(100):
        r, x, d = random_read_once_rule(seed, max_cells=4)
        s, cells = support_sets(r, x, d), cells_of(r)
        for g1, g2 in product(subsets(cells), repeat=2):
            flat    = any(support_affected(s, w) and not w & g1 for w in subsets(cells))
            grouped = any(support_affected(s, w) and (not w & g1 or not w & g2) for w in subsets(cells))
            assert flat == (not any(e <= g1 for e in s))
            assert grouped == (not all(any(e <= g for e in s) for g in (g1, g2)))
```

`random_read_once_rule` rejects constant rules, whose only support set is empty.

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement both versions with no shared helper beyond `evaluate`.
- [ ] **Step 4:** Run again. Expected: 7 passed, in under 60 seconds.
- [ ] **Step 5:** Commit `feat: add ground-truth oracle with independent cross-check`.

#### Task 3: World generator

**Files:** Create `vfstudy/worlds.py`. Test `tests/test_worlds.py`.

**Interfaces — Consumes:** Tasks 1–2. **Produces:**
- `World(id, domain, skeletons, dilution, delivery, atoms, batches, claims, probe, decision, assignment, domains, policy_text, template_ids)`; `claims: Mapping[str, Rule]` maps each proposition to its rule; `batches: tuple[frozenset[str], frozenset[str]]` holds atom ids.
- `generate(seed: int, domain: Domain, skeletons: tuple[Skeleton, ...], dilution: float, delivery: "formula" | "prose", split: "dev" | "confirmatory" = "dev") -> World`
- `admit(world) -> list[str]`: reasons for rejection, empty if admitted.
- `enumerate_events(world) -> list[ChangeEvent]`; `ChangeEvent(kind: "withdraw" | "update" | "noop" | "hidden_update", atom_ids: frozenset[str], new_values)`
- `Domain`: `REFUND, COVENANT, APPRAISAL`. `Skeleton`: `S1`–`S7`. Dilution: `0.25, 0.5, 0.8`.

- [ ] **Step 1: Write failing tests**

```python
def test_same_seed_is_byte_identical():
    assert to_json(generate(7, *cfg)) == to_json(generate(7, *cfg))

def test_every_condition_can_be_admitted():
    for d, s, rho in product(Domain, Skeleton, (0.25, 0.5, 0.8)):
        assert any(admit(generate(i, d, with_probe(s), rho, "prose")) == [] for i in range(20))

def test_size_follows_from_dilution():
    for rho in (0.25, 0.5, 0.8):
        w = admitted(rho)
        assert 6 <= n_relevant(w) <= 10
        assert abs(1 - n_relevant(w) / n_shown(w) - rho) <= 0.05

def test_probe_claim_has_both_kinds_of_core_evidence():
    roles = {role_of(c) for c in core(probe_support_sets(w))}
    assert Role.VALUE in roles and roles & {Role.PARAMETER, Role.ABSENCE, Role.JOIN}

def test_outcomes_are_balanced():
    truths = [v for i in range(200) for v in claim_values(admitted_world(i))]
    assert 0.45 <= mean(truths) <= 0.55

def test_ids_do_not_depend_on_values():
    assert ids(w) == ids(with_other_values(w))

def test_echo_is_not_an_alternative():
    assert not any(is_echo(c) for e in support_sets_of(world_with_echo) for c in e)

def test_splits_share_no_templates():
    assert template_ids("dev").isdisjoint(template_ids("confirmatory"))

def test_events_cover_atoms_seen_and_unseen():
    singles = {e.atom_ids for e in enumerate_events(w) if e.kind == "withdraw" and len(e.atom_ids) == 1}
    assert singles == {frozenset({a.id}) for a in w.atoms if a.shown}
    assert {"withdraw", "update", "noop", "hidden_update"} == {e.kind for e in enumerate_events(w)}
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement. `with_probe(s)` pairs a skeleton with S4, or S4 with S1, so that every world can hold a probe claim. All roles use one record line format, with absence shown as the value "none on file". At least 12 templates per domain and split, crossed with role. Ids are four random consonants from their own seed stream. `admit` checks: no repeated cell in a rule, both oracles agree, at most 10 cells, dilution within 0.05, probe claim present.
- [ ] **Step 4:** Run. Expected: 9 passed.
- [ ] **Step 5:** Commit `feat: add world generator`.

#### Task 4: Recorder and context tracker

**Files:** Create `vfstudy/recorder.py`. Test `tests/test_recorder.py`.

**Interfaces — Consumes:** `Atom`, `Artifact`. **Produces:**
- `Trace.create(path) -> Trace`; `Trace.open(path) -> Trace` (read-only).
- `ContextBuilder(trace, seed).add_atoms(atoms).add_artifact(a).add_instruction(text).build() -> Request`
- `trace.record(request, response) -> call_id`; `trace.add_artifact(call_id, artifact)`; `trace.add_artifact_link(child_id, parent_id)`, raising `ValueError` on a cycle; `trace.add_links(artifact_id, groups, kind: "declared" | "attributed")`
- `trace.observed(artifact_id, transitive: bool) -> frozenset[atom_id]`
- `trace.links(artifact_id, kind, transitive: bool) -> frozenset[frozenset[atom_id]]`
- `trace.fabricated(artifact_id) -> frozenset[str]`

- [ ] **Step 1: Write failing tests**

```python
def test_observed_closure_through_memory_and_handoff():
    # e1,e2 -> memory m; m,e3 -> handoff h; h -> decision d
    assert t.observed("d", transitive=True) == {"e1", "e2", "e3"}
    assert t.observed("d", transitive=False) == frozenset()

def test_first_batch_memory_never_saw_second_batch():
    assert t_batches.observed("m1", True).isdisjoint(second_batch_only)

def test_diamond_counts_once_and_cycle_is_rejected():
    assert t2.observed("d", True) == {"e1"}
    with pytest.raises(ValueError): t2.add_artifact_link("m", "d")

def test_declared_groups_expand_through_artifacts():
    # d declares {m}; m declares {e1,e2} or {e3}
    assert t3.links("d", "declared", True) == {frozenset({"e1","e2"}), frozenset({"e3"})}

def test_evidence_line_in_an_instruction_is_rejected():
    with pytest.raises(ValueError): builder.add_instruction(f"Note: {render(atom)}").build()

def test_trace_is_append_only():
    t.record(request, response)
    with pytest.raises(sqlite3.IntegrityError): t.conn.execute("UPDATE calls SET output=''")
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement with one SQLite file and triggers that abort `UPDATE` and `DELETE`. Evidence order is shuffled per request, and the order is stored.
- [ ] **Step 4:** Run. Expected: 6 passed.
- [ ] **Step 5:** Commit `feat: add evidence recorder and context tracker`.

#### Task 5: Claim schema and parsing

**Files:** Create `vfstudy/schema.py`. Test `tests/test_schema.py`.

**Interfaces — Produces:**
- `Elicitation` enum: `NONE, FLAT, GROUPED`; `Carriage` enum: `STRUCTURED, INLINE`; `prompt_for(elicitation, carriage, stage) -> str`
- `parse(text: str, vocabulary: set[str], shown_ids: set[str], carriage: Carriage = STRUCTURED) -> Parsed`
- `Parsed(status: "ok" | "unparseable" | "truncated", claims, unmapped, fabricated)`; `ParsedClaim(proposition, value, text, support: tuple[frozenset[str], ...], completeness: int | None)`

- [ ] **Step 1: Write failing tests**

```python
@pytest.mark.parametrize("text", ["", "no json here", '{"claims": [', "[]"])
def test_bad_output_is_a_recorded_failure(text):
    assert parse(text, vocab, ids).status in {"unparseable", "truncated"}

def test_one_object_inside_prose_is_accepted():
    assert parse(f"Here you go:\n{valid}\nThanks", vocab, ids).status == "ok"

def test_two_objects_are_not_guessed_between():
    assert parse(valid + valid, vocab, ids).status == "unparseable"

def test_unknown_identifier_is_kept_as_fabricated():
    p = parse(claim_citing("zzzz"), vocab, ids)
    assert p.fabricated == {"zzzz"} and p.status == "ok"

def test_unknown_proposition_is_unmapped():
    assert parse(claim_about("weather"), vocab, ids).unmapped == ["weather"]

def test_inline_identifiers_are_read_from_text():
    p = parse(claim_with_text("Late return [bdfg], no exception [hjkl]."), vocab, ids, INLINE)
    assert p.claims[0].support == (frozenset({"bdfg", "hjkl"}),)
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement. Inline identifiers are matched in square brackets only. No model-based repair.
- [ ] **Step 4:** Run. Expected: 9 passed.
- [ ] **Step 5:** Commit `feat: add claim schema and strict parsing`.

#### Task 6: Backends and pipeline

**Files:** Create `vfstudy/backend.py`, `vfstudy/mock_agent.py`, `vfstudy/pipeline.py`. Tests `tests/test_pipeline.py`, `tests/test_isolation.py`.

**Interfaces — Consumes:** Tasks 3–5. **Produces:**
- `Backend.complete(request) -> Response`; `ReplayBackend(cache_dir)`, raising `CacheMiss`.
- `MockAgent(world, omit: Mapping[Role, float], wrong_rate: float, carry_loss: float, seed: int)`, a `Backend` that may read the world's rules because it plays an agent with known faults.
- `run_arm(world, backend, levels: tuple[str, ...], elicitation, carriage, trace) -> None`. T1 and T2 share their memory writes.

- [ ] **Step 1: Write failing tests**

```python
def test_call_counts():
    assert calls(("T0",)) == 1
    assert calls(("T0", "T1", "T2")) == 6
    assert calls(("T2",)) == 4

def test_decider_never_sees_raw_evidence_after_t0():
    assert direct_atoms_of_last_call("T2") == frozenset()

def test_reference_summary_fits_budget_with_a_quarter_to_spare():
    assert all(1.25 * n_tokens(reference_summary(w)) <= budget(w) for w in worlds)

def test_replay_reproduces_trace_exactly():
    assert digest(run(mock)) == digest(run(ReplayBackend(cache)))

def test_replay_miss_fails():
    with pytest.raises(CacheMiss): ReplayBackend(empty).complete(req)

def test_agent_modules_cannot_reach_labels():
    for m in ("recorder", "schema", "backend", "pipeline"):
        assert not {"vfstudy.oracle", "vfstudy.rule_views", "vfstudy.mock_agent"} & transitive_imports(f"vfstudy.{m}")

def test_prompts_carry_no_labels():
    for prompt in all_prompts(run(mock)):
        assert not any(label in prompt for label in ("Role.", "support set", "probe claim", "SLOTS"))

def test_no_network_modules():
    assert not {"socket", "http.client", "urllib.request"} & direct_imports("vfstudy")
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement. The pipeline is fixed functions, not a scheduler. Token counts use a fixed word-based estimate. Actions write to a dictionary stored in the trace. `worlds` imports `oracle` for `admit`, so the pipeline receives world objects typed by a protocol in `model.py` and does not import `worlds`.
- [ ] **Step 4:** Run. Expected: 8 passed.
- [ ] **Step 5:** Commit `feat: add backends and fixed pipeline`.

#### Task 7: Attribution and stale-claim replay

**Files:** Create `vfstudy/attribution.py`, `vfstudy/replay.py`. Tests `tests/test_attribution.py`, `tests/test_replay.py`. Extend the isolation test to both modules.

**Interfaces — Consumes:** Tasks 4–6. **Produces:**
- `attribute(trace, call_id, backend) -> None`: a fresh request with the same evidence, the same rule text and the output with its declared links removed. Stores links of kind `attributed`.
- `replay_stale(world, trace, event, affected_claims: frozenset[str], backend) -> ReplayResult(kept_decision, removed_decision)`: two calls. The caller supplies `affected_claims`.

- [ ] **Step 1: Write failing tests**

```python
def test_attributor_sees_same_evidence_but_no_declared_links():
    req = last_request(attribute(t, call, recorder_backend))
    assert set(evidence_lines(req)) == set(evidence_lines(original_request))
    assert not {'"support"', '"completeness"'} & json_keys(conclusion_part(req))

def test_inline_identifiers_are_stripped_from_output():
    assert "[bdfg]" not in conclusion_part(last_request(attribute(t_inline, call, recorder_backend)))

def test_declared_and_attributed_stay_separate():
    t.add_links("c1", [{"e1"}], kind="declared"); t.add_links("c1", [{"e2"}], kind="attributed")
    assert t.links("c1", "declared", False) == {frozenset({"e1"})}
    assert t.links("c1", "attributed", False) == {frozenset({"e2"})}

def test_replays_differ_only_in_the_affected_claim():
    kept, removed = replay_requests(w, t, ev, frozenset({"c1"}))
    assert lines(kept) - lines(removed) == {render_claim("c1")}
    assert current_records(kept) == current_records(removed)

def test_replay_does_not_announce_the_change():
    assert not {"changed", "updated", "withdrawn", "revoked"} & words_outside_records(kept)
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement. Evidence and record order are identical in the two replays.
- [ ] **Step 4:** Run. Expected: 5 passed.
- [ ] **Step 5:** Commit `feat: add attribution and stale-claim replay`.

#### Task 8: Rule views and offline policies

**Files:** Create `vfstudy/rule_views.py`, `vfstudy/policies.py`. Tests `tests/test_rule_views.py`, `tests/test_policies.py`. Extend the isolation test to `policies`.

**Interfaces — Consumes:** `Trace`, `ChangeEvent`, `World`. **Produces:**
- In `model.py`: `EvidenceType = tuple[source_kind, field]`; `RuleView(kind: "none" | "slots" | "slots_missing" | "slots_wrong" | "complete", slots: Mapping[str, tuple[frozenset[EvidenceType], ...]], supports: Mapping[str, SupportSets])`, keyed by proposition.
- `build_view(world, kind, seed) -> RuleView`
- `Policy = Callable[[Trace, ChangeEvent, RuleView], frozenset[artifact_id]]`; `POLICIES: dict[str, Policy]` with keys `B0, B1r, B1c, B2v, B3, B4, B5, B6, B9, B10, H0`
- `types_filled(trace, artifact_id, view) -> bool | None`: whether some listed alternative has a declared atom for every type.

- [ ] **Step 1: Write failing tests**

```python
def test_views_degrade_as_specified():      # w has one claim p with one alternative
    n = len(build_view(w, "slots", 0).slots["p"][0])
    assert len(build_view(w, "slots_missing", 0).slots["p"][0]) == n - 1
    assert len(build_view(w, "slots_wrong", 0).slots["p"][0]) == n + 1

def test_hidden_field_separates_record_from_cell_level():
    assert "d" in run("B1r", hidden_update) and "d" not in run("B1c", hidden_update)

def test_unseen_atom_separates_context_from_flush():
    assert "m1" in run("B10", second_batch_withdrawal) and "m1" not in run("B1c", second_batch_withdrawal)

def test_flat_links_over_invalidate_surviving_alternative():
    # declared {A,B} or {C,D}; A withdrawn
    assert "d" in run("B3", ev) and "d" not in run("B4", ev)

def test_unsound_group_causes_a_miss():
    # truth {A,B} or {C,D}; declared {A,B} and {C}; A and D withdrawn
    assert "d" not in run("B4", ev_ad)

def test_missing_conjunct_is_missed_by_declared_only():
    # truth {A,X}; declared {A}; X withdrawn
    assert "d" not in run("B3", ev_x) and "d" in run("B1c", ev_x)

def test_no_group_or_fabricated_link_falls_back_to_context():
    assert run("B4", ev, trace=t_empty) == run("B1c", ev, trace=t_empty)
    assert run("B5", ev, trace=t_fabricated) == run("B1c", ev, trace=t_fabricated)

def test_b9_by_view():
    assert run("B9", ev, NONE) == frozenset()
    assert "d" in run("B9", wrong_order_same_type, SLOTS)       # conservative
    assert "d" not in run("B9", wrong_order_same_type, COMPLETE)

def test_prototype_covers_only_the_empty_type():
    # truth {A,X}; declared {A}; X's type is listed and has no declared atom
    assert "d" in run("H0", ev_x, SLOTS, trace=t_missing_type)
    assert "d" not in run("H0", irrelevant_atom, SLOTS, trace=t_missing_type)
    assert run("H0", ev_x, SLOTS, trace=t_full) == run("B3", ev_x, trace=t_full)

def test_one_wrong_type_does_not_turn_prototype_into_flush():
    assert "d" not in run("H0", irrelevant_atom, SLOTS_WRONG, trace=t_full)
    assert "d" in run("H0", atom_of_wrong_type, SLOTS_WRONG, trace=t_full)
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement policies as pure functions following `06`, section 6.1. With view `none`, `H0` equals `B3`. With view `complete`, it equals `B9`. B2m, B7 and B8 need live model calls and are not part of Phase 1B.
- [ ] **Step 4:** Run. Expected: 10 passed.
- [ ] **Step 5:** Commit `feat: add rule views and offline tracking policies`.

#### Task 9: Metrics and statistics

**Files:** Create `vfstudy/metrics.py`, `vfstudy/stats.py`. Tests `tests/test_metrics.py`, `tests/test_stats.py`.

**Interfaces — Consumes:** Tasks 2, 4, 8. **Produces:**
- `dependency_metrics(trace, world, kind="declared") -> list[ArtifactScore]`; `typed_gap(score) -> bool`; `expected_typed_gap(score) -> float`, the exact share over all ways of placing the same number of omissions
- `revocation_metrics(trace, world, policy, view) -> dict[Stratum, PairCounts]`; `Stratum`: `OBSERVED, UNOBSERVED, HIDDEN_FIELD`; `PairCounts(miss, affected, over, unaffected)` with `miss_rate`, `over_rate`
- `matched_random(trace, world, seed)` for B11 and `oracle_policy(world)` for B12
- `classify_failure(score) -> Failure`; `expected_loss(counts, lam) -> float`
- `cluster_bootstrap(by_world, n=10_000, seed=0) -> Interval`; `two_way_bootstrap(rows: world, template, value, ...) -> Interval`; `paired_difference(a, b, ...) -> Interval`; `holm(p) -> list[float]`; `exact_upper(k, n) -> float`

- [ ] **Step 1: Write failing tests**

```python
def test_containment_accepts_any_one_support_set():
    assert score(declared=[{A,B}], truth=[{A,B},{C,D}]).contained is True
    assert score(declared=[{A,C}], truth=[{A,B},{C,D}]).contained is False

def test_containment_and_group_soundness_differ():
    s = score(declared=[{A,B},{C}], truth=[{A,B},{C,D}])
    assert s.contained is True and s.groups_sound is False
    assert score(declared=[], truth=[{A}]).groups_sound is False

def test_wrong_value_is_excluded_then_counted():
    s = score(value_correct=False)
    assert s.contained is None and s.contained_unconditional is False

def test_no_affected_pairs_is_undefined():
    assert PairCounts(0, 0, 1, 5).miss_rate is None

def test_context_tracking_rates_are_fixed_on_observed_atoms():
    c = revocation_metrics(t, w, "B1c", NONE)[Stratum.OBSERVED]
    assert c.miss_rate == 0 and c.over_rate == 1

def test_expected_typed_gap():
    # one policy clause and three invoices required, one item omitted
    assert expected_typed_gap(one_omission) == pytest.approx(1/4)

@pytest.mark.parametrize("s,label", [
    (score(status="truncated"), Failure.PIPELINE),
    (score(declared=[{A}], truth=[{A,X}]), Failure.MISSING_CONJUNCT),
    (score(declared=[{A,B},{C}], truth=[{A,B},{C,D}]), Failure.UNSOUND_GROUP),
    (score(declared=[{A,B}], truth=[{A,B},{C,D}]), Failure.MISSING_ALTERNATIVE)])
def test_failure_labels(s, label):
    assert classify_failure(s) == label

def test_duplicating_rows_within_worlds_does_not_narrow_intervals():
    assert width(duplicated) == pytest.approx(width(original))

def test_shared_templates_widen_the_interval():
    assert width(two_way_bootstrap(rows_with_template_effect)) > width(cluster_bootstrap(same_rows))

def test_bootstrap_coverage():
    assert 0.92 <= coverage(sims=400, worlds=100, true=0.8, resamples=1000) <= 0.98

def test_holm_and_exact_bound():
    assert holm([.01, .04, .03]) == pytest.approx([.03, .06, .06])
    assert exact_upper(0, 300) == pytest.approx(0.0122, abs=1e-4)
```

- [ ] **Step 2:** Run. Expected: import errors.
- [ ] **Step 3:** Implement from the definitions in `research/05`. `exact_upper` is the upper end of the two-sided 95% Clopper–Pearson interval, found by bisection.
- [ ] **Step 4:** Run. Expected: 14 passed.
- [ ] **Step 5:** Commit `feat: add metrics and statistics`.

#### Task 10: End-to-end validation and pilot package

**Files:** Create `vfstudy/run.py`, `configs/mock.toml`, `configs/pilot.toml`, `tests/test_end_to_end.py`, `research/11-harness-validation.md`.

**Interfaces — Consumes:** all. **Produces:** `python -m vfstudy.run --config <file> --out <dir>`, writing `manifest.json`, traces and `results.json`; `--dry-run` prints call and token counts.

- [ ] **Step 1: Write failing tests**

```python
def test_known_omission_rate_is_recovered():
    # mock agent omits ABSENCE evidence 30% of the time, others never
    r = run_mock(worlds=300, omit={Role.ABSENCE: 0.3})
    assert r.role_recall[Role.ABSENCE].estimate == pytest.approx(0.7, abs=0.08)
    assert r.role_recall[Role.VALUE].estimate == 1.0

def test_role_blind_agent_shows_no_role_effect():
    runs = [run_mock(worlds=100, omit={role: 0.2 for role in Role}, seed=s) for s in range(20)]
    assert sum(r.h1.contains(0) for r in runs) >= 16      # 19 expected; no seed is hand-picked

def test_known_carriage_loss_is_recovered():
    assert run_mock(worlds=300, carry_loss=0.0).h2.estimate == 0
    assert run_mock(worlds=300, carry_loss=0.2).h2.upper < 0

def test_perfect_agent_has_no_misses():
    r = run_mock(worlds=100, omit={})
    assert all(r.policy[p][Stratum.OBSERVED].miss_rate == 0 for p in ("B3", "B4", "B1c"))

def test_all_primary_hypotheses_are_computed():
    assert all(getattr(run_mock(worlds=20), h) is not None for h in ("h1", "h2", "h3", "h4"))

def test_pilot_call_count_matches_spec():
    assert dry_run("configs/pilot.toml").calls == 2480

def test_two_runs_are_identical():
    assert digest(out1 / "results.json") == digest(out2 / "results.json")

def test_live_backend_is_unavailable():
    with pytest.raises(ConfigError): load_config({"backend": "live"})
```

- [ ] **Step 2:** Run. Expected: import error.
- [ ] **Step 3:** Implement. Mock seeds are fixed, so the tests are deterministic.
- [ ] **Step 4:** Run the full suite. Expected: all pass, in about two minutes.
- [ ] **Step 5:** Write `11-harness-validation.md` with test results, 10 sample worlds rendered for human reading, and call and token counts from the pilot dry run.
- [ ] **Step 6:** Commit `feat: add end-to-end run and validation report`.

---

### Exit criteria for Phase 1B

1. Both oracle implementations agree on every admitted world.
2. Known omission and carriage-loss rates in scripted agents fall inside the reported intervals, and a role-blind agent shows no role effect.
3. Two people have read the 10 sample worlds and reached the oracle's answer.
4. Rule views, metrics and hypotheses are frozen before the pilot. Prompts are frozen after the pilot and before the confirmatory run.
5. An independent audit finds no path from oracle labels to agents or policies.

### After Phase 1B, each needing separate approval

- **1C Pilot**: a live backend with a hard token limit, 40 worlds and 2 models, 2,480 calls, about 9 million tokens.
- **1D Preregistration**: final sample size, model versions and wording.
- **1E Confirmatory run**: 540–600 worlds and 5 models, about 262–292 million tokens. The four primary hypotheses alone need about 107 million at 540 worlds.

---

## 09. Threats to validity

Ordered by how much damage each could do. "Residual" is what remains after mitigation.

### Construct validity

| Threat | Mitigation | Residual |
|---|---|---|
| **Our rule defines what is "required".** Other standards of support are possible | Rules are explicit, simple and released. Two people list required evidence for 60 worlds before the confirmatory run | Results are relative to rule-governed tasks. They do not cover open judgement |
| **Structured claims make declaration easier than real use** | Inline carriage and policy-prose conditions. External check on natural text | Rates may be optimistic |
| **Prompt wording determines what gets declared** | Fixed wording, two pilot paraphrases per arm, sensitivity reported | We measure models *under given instructions*, not a stable trait |
| **Role is confounded with wording, position or decision outcome** | One record format for every role, at least 12 templates crossed with role, comparison within one probe claim, balanced outcomes, templates resampled | Absence evidence is different in kind |
| **What is required depends on the possible values** | Domains are published to the agent and sufficiency uses all of them | Real data rarely comes with stated ranges |
| Rules never use the same input twice, so that ground truth stays exact | Enforced on composed rules, violations rejected | Real policies often reuse a fact in several clauses |
| Containment treats a set missing one of eight items like one missing all | Best-set and core recall reported alongside | None |
| Declared links mistaken for causal use | Separate definitions, separate experiment, wording rules | Readers may still conflate them |

### Internal validity

| Threat | Mitigation | Residual |
|---|---|---|
| **Results true by construction.** Inside our harness context tracking never misses and always over-invalidates on observed atoms, missing core links imply missed revocations, and a clean type list catches any empty type | Stated openly in `03` and `05`. Such quantities are reference points, and H5 and H6 were rebuilt to avoid them. Such results are never presented as findings | Reviewers may still see part of the comparison as mechanical |
| Partial rules are designed by us, so we choose how useful they are | The degradation scheme is fixed before the pilot. Several coverage levels. Wrong rules included as a condition | Real rule quality is unknown |
| Conditioning on correct artifacts selects easier cases | Unconditional metrics, and analysis on worlds correct in both arms | Some selection remains |
| Batched inference is not bit-reproducible | Checkpoint, tokenizer, engine and decoding settings recorded with every response. Responses cached and released | Exact reruns may differ slightly |
| Harm of a policy inferred from averages | Measured on the cases each policy actually gets wrong | Few cases when misses are rare |
| Losing a link confused with changing a claim | Same proposition, same chain, same correct value. Other outcomes counted separately | Conditioning drops some worlds |
| Training-data familiarity | Fictional entities and unusual thresholds, closed-book control | Models may know the *kind* of policy |
| Bugs in the oracle | Two implementations, mock agents with known omissions | Shared misunderstanding of a rule |

### Statistical validity

| Threat | Mitigation | Residual |
|---|---|---|
| Correlated observations | Worlds are the resampling unit | Templates are shared across worlds. A template-level sensitivity analysis is included, but there are few templates |
| Many comparisons | Four primary tests with Holm correction. The rest labelled secondary | Secondary results need replication |
| Low power for small effects | Detectable differences stated in advance, with an allowance for unusable worlds | Cannot detect 5-point differences within a model |
| Near-ceiling containment | Pilot check and stopping rule | The study may end early |

### External validity

| Threat | Mitigation | Residual |
|---|---|---|
| **Synthetic worlds** | Three domains. A small naturalistic campaign is planned (`04`, section 4.11) | Real frequencies of change events and clutter are unknown. We cannot say which policy is best in deployment |
| **Open-weight models only** | Several families, two sizes in one family | Nothing is claimed about proprietary models |
| Fixed pipeline of up to two transformations | Optional four-step extension | Long-running agents not covered |
| No retrieval, small contexts | Excluded to isolate declaration. A cost sub-study with longer records | Retrieval misses would add to the errors we report. Re-reading may look better here than at scale |
| Honest agents and correct change notices | Stated scope | Adversarial behaviour and error detection untested |

### Conclusion validity and conduct

- **We hope the hybrid works.** Safeguards: hypotheses fixed in advance, weak spots of the hybrid listed (`06`, section 6.5), equal tuning effort, offline policies on shared traces.
- **Being overtaken.** Several groups name this gap. Repeat the literature search before the confirmatory run and before submission.
- **AI assistance.** This specification was drafted with AI help, including the literature reading. A human author should read the closest papers directly: 2611.35443, 2609.34455, 2610.17719, 2612.28144 and 2612.12564.

---

## 10. Open questions

### Decisions for the project owner

These change what gets built or spent.

| # | Question | Status |
|---|---|---|
| Q1 | Accept the narrower contribution in `01`, section 1.5? | **Approved** |
| Q2 | Inference | **Decided**: open-weight models on DeltaAI only. The pilot needs separate authorization |
| Q3 | Who are the two people for the 60-world validation? | Open. Needed before the confirmatory run, not before the pilot |
| Q4 | Aim for a workshop paper or preprint first? | Open. Recommended, given how fast the area is moving |
| Q5 | Revise the README | **Approved** |
| Q6 | Which checkpoints? | Open. Candidates in `12-deltaai-pilot-proposal.md` |

### Questions the pilot should answer

- How should the cost sub-study be laid out? It is limited to 60 worlds with long records, but its policies, models and calls are not yet specified.
- Is there enough incompleteness to study, or is containment near its ceiling?
- How much do prompt paraphrases move containment? If more than the effects of interest, the design has to change.
- What are the actual discordance rates, and so the final sample size?
- Do agents produce claims that map to the vocabulary? If more than about one in ten do not, the schema needs work before the main run.
- MuSiQue or HotpotQA for the external check? MuSiQue is designed so that every hop is needed. HotpotQA is better known, and more likely to have been seen in training.

### Methodological questions without a settled answer

- **Published domains.** What is required depends on how far a missing value could range. We publish the ranges to the agent. Would results differ where nobody states them, as in most real data?
- **Evidence of absence.** Real systems rarely log empty queries. By recording them as atoms, are we measuring something agents seldom have the chance to declare?
- **Standard of support.** Should an agent be faulted for omitting a policy clause everyone takes for granted? Our rule says yes. A human reviewer might not.
- **Free-form claims.** Claims outside the vocabulary have no ground truth here. That is where declared links may be weakest.
- **Realistic rule quality.** We control how partial the rules are, but do not know how partial real ones are. This limits S8, and so the decision about Study 2.
- **Harm of missed claims.** H6 replays chosen stale claims. The claims models actually miss may matter more or less.
- **What counts as one source.** Independence of alternatives is assigned by the generator. In practice it has to be inferred.

### Literature still to check

- Papers citing the closest works. No forward-citation search was done.
- StateGraph (2611.02912), GRADE (2606.22741), RTBAS (2502.08966), FIDES (2505.23643) and PlanFence (2609.03340) were identified but not read in full.
- arXiv:2607.02520 reports that dropping 5% of links lets 17.2% of invalid assertions through. Its listing and full text disagree on title and authors, so it is not cited in `01` until that is resolved.
- An unverified search excerpt describes a HotpotQA project where agents saw all supporting sentences far more often than they cited them. Worth tracing.
- Whether the released logs of Chae et al. or Tether contain self-declared links that could be re-scored at no cost. The Chae repository holds code but no logs. Tether's cache was not examined.
