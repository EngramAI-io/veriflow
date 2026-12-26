# 01. Related work and novelty

Literature read up to 26 December 2026. All bibliographic data for arXiv papers was checked against the arXiv API. Quotes and numbers below were matched against the full text unless marked.

## 1.1 Verdict

**The proposed novelty does not survive as originally framed.** Five things we might have claimed have already been done:

| Possible claim | Status | Main reason |
|---|---|---|
| First to measure how complete model-declared evidence is | **False** | Siddiqui et al. 2024, CiteControl, RGDT-Bench, Chae et al., Tether |
| First to treat joint and alternative support under revocation | **False** | de Kleer 1986; Stored Is Not Supported; Losing Track; PolyGraph |
| First to connect missing links to missed invalidation | **False** | MemoRepair, Tether, Chae et al., Salas |
| Rebuilding missing dependencies at read time from relations stored elsewhere in memory | **False** | Tether names it; SMASH and CertMem evaluate equivalents (1.3) |
| New mechanism: context bound + declared links + required-evidence rules | **Mostly false** | Each part exists, and most pairs exist. We found no work that combines and ablates all three for revocation |

**What remains is a specific measurement gap**, and several authors name parts of it as open:

- Otsuka et al. on per-claim support sets: obtaining them "at write time for paraphrased or inferred claims is untested".
- Wang et al. (PACMI): "The decisive missing experiment is a degradation study over graph quality: oracle edges, LLM-induced edges, and edges corrupted at controlled rates."
- Xu et al. (2612.12564) on claim-level support: "extracting such support from model text is the step they motivate."
- Chae et al.: extension "to free-form narrative summaries and multi-agent shared memories is a direction for future work."

These statements also mean others may be working on it. Most of the close papers appeared between August and December 2026.

## 1.2 The twelve named systems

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

### Notes on each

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

## 1.3 Closer work that was not on the list

These matter more to our novelty than most of the twelve.

| Work | What it already does | What it leaves open |
|---|---|---|
| **Chae et al.**, When Does a Memory Descendant Need Repair? (2611.35443v2) | Link recall 0.69 against exact AND/OR rules. Shows a sufficient subset ("certificate") is kept in 99.8–99.95% of correct formations. Random-edge controls. Link-drop experiments. Holds on non-monotone rules too | Links come from a **separate attributor** shown the conclusion and explicit rule. Self-declared ids are requested but we found no analysis of them in the paper or released scripts. No handoffs or summaries |
| **RGDT-Bench**, Zhao et al. (2609.34455v2) | 40.2% of correct decisions have incomplete stated grounds, over six models. References allow joint and alternative passages | Its reference is "stricter than a minimal sufficient decision proof", so it does not measure revocation risk. Grounds are extracted from reasoning text. Single step |
| **PolyGraph**, Choudhary (2610.17719; NeurIPS 2026 workshop) | The generating model declares alternative sufficient bundles as it writes. Summary-level declarations are wrong about two thirds of the time, per-sentence ones 88–100% faithful | Truth is re-derivation by a language model (the same one, with a second model as a check), not an independent rule. Knowledge graphs only. No decisions or handoffs |
| **Siddiqui et al.**, Permissive Information-Flow Analysis (2410.03055) | Tests model introspection about influential documents against constructed alternative minimal sets. Exact match 1.6% (7B) and 12.7% (70B) | Llama-2, key-value lookups. No derivation, memory or change events |
| **Tether**, Wang et al. (2610.25123v2) | Memory writer records dependencies. Recall 1.000 when stated beside the verdict, 0.840 and 0.658 when split across sessions (0.998 on its mixed workload). Unsafe publications follow. **Names the remedy**: "edges on relation records would avoid this". With gold edges, wrong downstream publications fall from .091 to .002 | Conjunctive only, relations stated explicitly. No arm without gold edges that follows stored relations |
| **CiteControl**, Buchmann and Gurevych (2510.20303v2) | The answering model cites its own evidence. Recall against known complete evidence, **scored on correctly answered items only**. 18 models. Above 95 on one-document sets for models of 3B and more. On multi-hop MuSiQue 76.1 (Qwen3-32B) and 87.0 (GPT-5.2). Main fault: too few citations. **The closest work to our FEVER pilot** | We found no comparison with and without reasoning. No handoffs, no revocation |
| **MEME**, Jung et al. (2605.12477v3) | "Most systems store both the dependency rule and the change event, yet fail to surface the change". Cascade accuracy 0.03 on average | Offers no mechanism |
| **SMASH**, Lin et al. (2612.38062) | Joins separately stored claims into dependency edges and takes the closure when memory is read. On MEME's cascade questions 1.83 → 92.07. Cites Tether | Not run on Fallout |
| **CertMem**, Huang et al. (2612.24625) | Rules stored as their own records and applied at query time. The answer depends "not on the order in which the facts were written" | Not run on Fallout |
| **StateGraph**, Wang et al. (2611.02912), and **Justification Ledger**, Raghavendra et al. (2612.18963) | Edges found among stored states; labels passed along recorded justifications. Read for us by an assistant model, numbers not rechecked | |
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

## 1.4 Older ancestors

- **Evidence sets in fact checking.** FEVER annotates several alternative minimal evidence sets per claim, and its score requires "at least one complete set of evidence" (Thorne et al. 2018a, 2018b). **That is our containment metric**, from 2018. What differs is who supplies the evidence: a retrieval system there, the author of the conclusion here.
- **Supporting-fact prediction.** HotpotQA (Yang et al., EMNLP 2018) and MuSiQue (Trivedi et al., TACL 2022) have scored recovery of jointly required evidence for years, without alternatives.
- **Self-citation against required documents.** van Dort and Heuss (ECIR 2026, arXiv:2606.28358) report that Llama-3.1-8B cited all and only the required documents in 0.1% of 6,808 HotpotQA examples. Exact match also punishes extra citations, so this does not give a containment rate.
- **Truth maintenance and provenance.** Doyle 1979, de Kleer 1986, Gupta et al. 1993, Buneman et al. 2001 and Green et al. 2007 supply the formalism.
- **Build systems.** Checking declared dependencies against traced file accesses is established: Licker and Rice (ICSE 2019), Fan et al. (ISSTA 2020), Sotiropoulos et al. (OOPSLA 2020), Spall et al. (OOPSLA 2020). Comparing declared links with observed context is the same idea. The difference is that a compiler's reads bound what it can depend on *and* the build has a checkable result, whereas an agent's required evidence has to be defined by an external rule.
- **Assurance cases.** Kelly and McDermid (2001) treat the effect of changed evidence on a safety argument.

## 1.5 The gap we can defend

> On one set of traces with exact, independently constructed support sets, measure whether links **declared by the agent that made the claim** contain a sufficient support set; which **evidence roles** are omitted; how this changes through **memory writes and handoffs**; and what follows for the trade-off between missed and unnecessary revocation, compared with context tracking, screening, attribution, rules and re-reading on the **same traces**.

What is distinct is the combination of (a) self-declaration by the acting agent, (b) an independent standard aimed at revocation safety, not at full coverage, (c) role-level analysis, and (d) matched comparison of all policies.

We looked for work with all four and did not find it. We did not search exhaustively: we did not trace all papers citing the ones above, and about 80 arXiv identifiers in their reference lists were not opened.

**How strong is this?** It is a solid empirical question, not a conceptual breakthrough. The metric is old, and RGDT-Bench already finds that rule use is the most common gap in stated grounds (36.4%). The study becomes interesting if omissions are *systematic* in a way that breaks revocation. If agents reliably leave out exception checks and policy parameters, then the random-drop experiments in prior work misstate the risk, and the reassuring certificate result does not carry over to self-declaring agents. If omissions are rare or random, the paper is a replication with a wider scope and will be harder to place.

## 1.6 What we will not claim

- Source revocation, cascading invalidation, claim-level provenance, citation verification, or conservative information-flow tracking.
- The observed / declared / required distinction as a new idea.
- Support sets, alternatives, or the containment condition as new theory, or containment as a new metric.
- That missing links cause missed revocations, as an empirical discovery.
- That declared and actual use of evidence differ, as a new observation.
- "First" anything, unless a renewed search immediately before submission supports it.

## 1.7 Verification notes

- **Read in full or main text**, by the author of this document or by research agents whose key quotes were then re-checked: the twelve named works (CaMeL: selected sections) and the first eight rows of 1.3 (RGDT-Bench, PolyGraph and Siddiqui: main sections. Salas: key passages).
- **Key passages only**: Hirsch, DerivAudit, MemShift, SafeActBench, Zhang. **Abstract only**: Facts Without Rules, Chen et al.
- **Record confirmed, contents not re-read**: section 1.4. Method details for Licker and Rice and for Fan et al. come from abstracts and secondary descriptions. Read them before citing in a paper.
- **Added after the audit**: FEVER's scoring rule, the van Dort and Heuss figure, the CaMeL table and the ATLAS-Scope probe were each checked in the source text.
- RECON's released data were counted on 2026-12-26: the task sizes add up to 1,604 questions and to 1,414 after its filter, as stated. We earlier suspected an inconsistency in its per-task accuracy table. That table has not been rechecked, so we do not quote it.
- Dependency-Guided Rollback Repair is cited with different first authors in different papers. The arXiv listing gives Yiqi Wang.
- Most 2026 items are preprints. Results may change.

## 1.8 References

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
52. J. Buchmann, I. Gurevych. Citation Failure in LLMs: Definition, Analysis and Efficient Mitigation. arXiv:2510.20303v2, 2026.
53. S. Jung, A. Rubinstein, A. Uselis, S. Yun, S. J. Oh. MEME: Multi-entity & Evolving Memory Evaluation. arXiv:2605.12477v3, 2026.
54. Y. Lin, G. Li, H. Zhu, K. Fang. SMASH: Structured Memory from Agent Session Hypergraphs. arXiv:2612.38062v1, 2026.
55. E. Huang et al. CertMem: Towards Reliable Long-Term Memory for LLM Agents via Certain Answers. arXiv:2612.24625v1, 2026.
56. Y. Wang et al. A State Change Is Local, Its Consequences Are Not: Dependency-Aware State Revision for Long-Term Agent Memory. arXiv:2611.02912v1, 2026.
57. S. Raghavendra et al. Keep the Receipts: A Justification Ledger Helps Open LLMs Approach Frontier Performance on Dialogue Revision. arXiv:2612.18963v1, 2026.
