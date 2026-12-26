# 04. Benchmark design

Working name: **the benchmark**. It is a generator of small synthetic worlds with exact support sets, plus a fixed pipeline that agents run through. Nothing is built yet.

## 4.1 What already exists, and why it is not enough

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

## 4.2 Domains

| Candidate | Verdict | Reason |
|---|---|---|
| Customer support and refunds | **Keep** | Natural conjunctions, exceptions, versioned policy. Risk: models know typical refund policies, so policies are fictional with unusual thresholds |
| Financial analysis and business decisions | **Keep, narrowed** to covenant and payment-approval compliance | Open-ended business judgement has no defensible required-evidence set. Compliance checks do, and they add aggregation over many line items |
| Research synthesis | **Keep, narrowed** to evidence appraisal under a stated protocol | Free synthesis has no unique ground truth. "Supported if two independent eligible trials agree and none is retracted" does, and retraction is a natural event |

Alternatives considered and not added: software supply chain (already covered by Fallout, and purely conjunctive), clinical guidelines (needs expert validation), legal reasoning (contestable ground truth).

All three domains render the **same abstract rule skeletons**, so structure and surface can be separated statistically.

## 4.3 Rule skeletons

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
- Position, identifiers, dates and the presence of an outdated version are balanced across roles.
- Thresholds and clauses ("general terms") come from the same sources as other records, and have look-alikes too. No source is named after its role.
- H1 compares roles *within one claim*, so differences between skeletons cannot produce it.

Some differences remain and limit what H1 can say. An absence is worded "none on file", which is longer than a number or "yes". Every threshold sits in a record called "general terms", and no field serves as a value in one world and as a threshold in another. H1 therefore compares *kinds of evidence as they are normally written*, not a role stripped of its form.

## 4.4 Worlds

Each world contains:

- 6–10 relevant atoms for the final decision, in several sources (usually 3 to 5), each with version, time and authority,
- irrelevant atoms in three classes: unrelated, same-entity but irrelevant, and near-miss (right field, wrong entity or superseded version),
- some records with fields that are not displayed, so record-level and cell-level tracking can differ,
- one consequential decision and two or three intermediate claims,
- a few records that were retrieved but not shown to the agent, so scope-level and prompt-level exposure can differ,
- skeletons in pairs, so that every world has a probe skeleton (S4 or S5). S1 and S4 give the same pair, which leaves 6 pairs × 3 domains × 3 dilutions × 2 rule deliveries = 108 distinct conditions, and that pair appears twice as often,
- one **probe claim** among them: a claim that holds, with at least one core atom of the value role and one of a permissive role,
- fictional entities and fictional policies.

**Polarity.** Each decision, and each claim other than the probe, is "yes" with probability one half. A proposition may be worded negatively, which flips its answer without changing its support. The probe claim is always worded positively and always holds, because absence evidence is only core when a claim holds, and without that H1 would depend on the mix of outcomes. An agent that always says "yes" therefore gets every probe right. For that reason accuracy is reported for the decision and other claims separately from the probe, beside the score of always giving the commoner answer.

**Dilution** `ρ` is the irrelevant share of the shown atoms, set at 0.25, 0.5 or 0.8. World size follows from it: about 8–14, 12–20 or 30–50 atoms. `ρ` largely determines how often a change hits context that did not matter, and so what context tracking costs. Results are always reported per level. A single average would let us choose the answer.

**Record length** is short in the main study. A separate cost sub-study of 60 worlds adds records of about 300 tokens, because re-reading is cheap only when records are short.

## 4.5 Pipeline

Evidence arrives in two batches. Each supports its own claims, and the decision needs both. Claims from the first batch have therefore never seen the second, so artifacts differ in what they observed.

| Level | Calls | Transformations between evidence and decision |
|---|---|---|
| T0 | One call sees both batches and writes claims and decision | 0 |
| T1 | One memory write per batch. A later call reads memory and decides | 1 |
| T2 | The *same* memory. Agent A writes a handoff. Agent B decides and takes a simulated action | 2 |

T1 and T2 share their memory writes, so one arm takes 1 + 2 + 1 + 2 = 6 calls.

- **Length budget.** Each claim may use 25 words, counting every identifier as one word, in whichever field it appears. The same limit applies to all carriage conditions, so a separate field gives no extra room. A reference entry has a 10-word reason and every relevant identifier (at most 10), which leaves a quarter to spare. The limit is an instruction. Entries over it are kept and counted. Grouped links are the exception: listing every alternative repeats identifiers and can need more than 25 of them, so that arm, which is never compared across carriage conditions, gets 75 words. A hard output cap sits far above it, and hitting that cap is recorded as truncation. The pilot also tries 40 words.
- At T1 and T2 the deciding agent sees only the artifact, not the original evidence.
- Every level uses the same worlds, so comparisons across levels are paired.
- Extending to four transformations is an exploratory add-on.

**How links travel** is a second factor:

| Carriage | Who carries the identifiers | Calls |
|---|---|---|
| Structured | The model, in a separate field for each claim, at every step | 4 per chain |
| Inline | The model, only within its text, at every step | 4 per chain |
| Automatic | The harness. A claim passed on with the same value keeps its stored links. For a new or changed claim, the model cites the claims it used and the harness expands them | 2 more. Shares its memory writes with structured |

Every handoff and deciding call restates the findings *it was given*, and the decision call also decides. A finding that was dropped is not asked for again. Otherwise an agent could guess it back, usually correctly, and the guess would look like a claim that survived and lost its links.

Identifiers are read the same way in every condition. Brackets, quotes, capitals and separators around them do not matter, whether they stand in the separate field or in the text, and each case where this helped is counted. Only the spelling is normalised: an unknown identifier is never matched to a similar one. In running text a record identifier of the same world counts wherever it stands, even in passing. Counting too generously favours the inline condition. That works against "supported" for H3, but it could also help "contradicted" or "bounded", so tidied references are counted for each condition. A word that only looks like an identifier counts as an invented one if it stands in square brackets, and as a word otherwise. Names of findings, such as C1, are ordinary words in a sentence and count only in square brackets, so the links of *decisions* are not compared between structured and inline carriage.

Identifiers are random strings that differ from one another in at least two letters, and are stable through one pipeline run. Otherwise the inline condition would lose links through renumbering.

## 4.6 Eliciting declared links

| Arm | Instruction | Purpose |
|---|---|---|
| D0 none | No links requested | T0 only. Measures the effect of declaring on task accuracy |
| D1 flat | "List all evidence your conclusion depends on" | The common design |
| D2 grouped | "List each set of evidence that would be enough by itself" | Can express alternatives, and can also declare sets that are not enough |

Wording matters. ALCE's prompt asks for a minimum sufficient subset, which suppresses alternatives by instruction. We therefore fix one main wording per arm before the confirmatory run, and test two paraphrases per arm in the pilot to report prompt sensitivity.

Instructions state that each rule says exactly when its answer is yes, so prose rules are not read as one-directional. They also state that only a record can show that something is not on file. Otherwise a missing record could be taken for evidence of absence, and leaving out absence evidence would be a fault of our wording and not of the agent. The rule reaches the agent as an explicit formula in half of the worlds and as policy prose among other documents in the other half. Assignment is random and stratified. Primary results average over both, and the split is reported. Prior attributor results used the explicit form, which is probably the easier case **[A]**.

Post-hoc attribution runs on the D1 outputs with the declared links removed. The attributor is the same model in a fresh context and sees the same evidence and rule text.

## 4.7 Ground truth

- Generated from the rule and the world, never by a language model.
- Support sets are enumerated by two implementations that must agree on every admitted world. A third, written separately and sharing no code or simplifying assumption, checks them by exhaustive enumeration on small domains. Every admitted world also passes a direct check at its real ranges: removing any cell from a support set must allow a completion that flips the answer, and random completions of a support set must not.
- Sufficiency is judged over each cell's full published domain, which the agent is shown (`02`, section 2.3). Domains have at most five categories or are bounded number ranges. Numbers appear only in comparisons and sums, never in equality tests. Rules are therefore monotone in every number, and checking the extremes is exact.
- Agents' claims are matched to propositions from a closed vocabulary. Unmatched claims are counted and a sample is reviewed by hand.
- Text is produced from templates. If a model is used to paraphrase templates, every atom value must be recoverable by exact match, and the paraphrasing model may not be among those evaluated.

**Checks before a world is admitted**: every record the policy names is matched by exactly one field of one displayed record; no value leaks into identifiers or instructions. In the test suite, a reader that sees only the text of formula-style worlds rebuilds every answer and every support set. Prose worlds use the same references, and their phrasing is checked by reading. A closed-book control is run in the pilot.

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

## 4.8 Change events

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

## 4.9 Causal interventions

On a subset (60 worlds, two models): intervene on up to six atoms per decision (two core, two alternative, two irrelevant), replace the value, re-run five times and compare output distributions. The result is a two-way table of *required* against *detected influence*. It tells us how often agents declare evidence that had no detectable influence, and the reverse. It is not used to score completeness.

## 4.10 Guarding against a benchmark that favours Veriflow

| Risk | Safeguard |
|---|---|
| Context tracking looks bad only because we add clutter | `ρ` varied and reported per level, including a low-clutter level where context tracking should be hard to beat. Its rate on observed atoms is fixed by construction and never presented as a finding (`05`, section 5.3) |
| Rules handed to the hybrid solve the task | Rule coverage is a factor: none, partial, complete. At complete coverage the hybrid is predicted to add nothing |
| Re-reading sources is cheap here | Included as a baseline with its measured cost. It is predicted to win on short records |
| Skeletons chosen where agents fail | Skeletons and weights fixed before the pilot. Results reported per skeleton |
| Only synthetic text | External benchmarks (`13`), which are mandatory for the paper, and a naturalistic campaign (4.11) |

### Rule views

Policies that use required-evidence rules receive one of these views. The scheme is fixed before the pilot. A *type* is a (source kind, field) pair.

| View | What the policy knows |
|---|---|
| None | Nothing about requirements |
| Slots | Which evidence types each way of *meeting* the rule needs. Not which record, and not how many. Derived from the rule alone |
| Slots, one missing | As above, with one randomly chosen type removed |
| Slots, one wrong | As above, with one type that is not needed |
| Complete | The support sets themselves |

The slot views do not depend on the facts of the case. If they were built from the actual support sets, they would name the one failing requirement behind a "no" and so reveal the outcome. A real checklist cannot do that. The price is that a well-supported "no", which needs one failing item only, looks incomplete against the full checklist. When removing a type leaves nothing listed, B9 never acts on that claim and H0 equals B3.

- A negatively worded rule is listed like the same rule without the negation: the checklist names what the underlying requirement needs.
- In a few of the least cluttered worlds, every evidence type shown is already needed. No wrong type can be added there, so "one wrong" equals the clean view (8 of 431 claims in the scripted experiment).

"Imperfect partial rules" means the last two *Slots* views. How useful partial rules look depends on this scheme, which is ours. That limits what S8 can show.

## 4.11 External validity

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

**External benchmarks.** Mandatory for the paper, and planned in `13-external-benchmark-plan.md`: FEVER and a subset of RECON, both adapted. Fallout is deferred. They replace the earlier idea of an optional multi-hop dataset such as MuSiQue or HotpotQA.

## 4.12 Requirement coverage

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
