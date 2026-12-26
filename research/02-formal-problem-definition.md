# 02. Formal problem definition

Status tags used throughout the specification: **[V]** verified (from a primary source we read, or checked by us), **[A]** assumption, **[H]** hypothesis, **[D]** design decision, **[Q]** open question.

The concepts below are mostly inherited: support sets are ATMS environments (de Kleer 1986) and witness bases (Buneman et al. 2001), and the containment condition generalises the "certificate" condition of Chae et al. (arXiv:2611.35443). Otsuka et al. (arXiv:2612.28144) already model claims as holding under alternative or joint source sets, separate authorization from support, and name the two opposite errors (over-retention and over-redaction). He and Yu (arXiv:2609.02127) and Choudhary (arXiv:2610.17719) use the same survival condition: an artifact stands while one alternative support set is untouched. We claim no novelty for this formalism. Its job is to make the measurements unambiguous.

## 2.1 Evidence

- **Source** `s`: an identified origin with an owner and an authorization state (a CRM, a policy handbook, a trial registry).
- **Cell** `c = (s, r, f)`: field `f` of record `r` in source `s`. Cells are the unit of change.
- **Evidence atom** `a = (c, v, x)`: cell `c` at version `v` with value `x`. Atoms are immutable and `(c, v)` is unique.
- **Absence atom**: the recorded result of a query that returned nothing ("no prior refund for order 17, as of version v"). Absence is evidence only when it is reified this way. A rule with an exception clause otherwise depends on something no system can point to.
- **Normative atom**: a versioned policy clause, threshold or definition. Policies are evidence, not background, because they can also change.

A record is a group of cells. Record-level tracking is the coarsening of cell-level tracking obtained by mapping `c` to `(s, r)`.

## 2.2 Derived artifacts

A **derived artifact** `d` is anything an agent writes. Each has a value `y_d`, a generation event `g_d` (one or more model calls) and a type:

| Type | Definition |
|---|---|
| Claim | One proposition with a value, drawn from a typed vocabulary |
| Memory | A persisted set of claims, readable by later executions |
| Handoff | A set of claims sent from one agent to another |
| Decision | A claim whose proposition is an output of a decision rule |
| Action | A simulated state change that cites a decision |

Memories and handoffs are containers. Dependencies attach to the claims inside them. Container-level dependencies are the union over their claims.

## 2.3 Decision rules and support sets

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

## 2.4 Four dependency relations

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
- New claims in one answer that cite each other in a circle are each credited with everything the circle cites. This is generous and expected to be rare.

No containment holds between these in general:

- Required but not observed: the agent guessed correctly, or used parametric knowledge.
- Declared but not observed: a fabricated or misremembered identifier.
- Declared but not causal: a post-hoc citation.
- Causal but not required: an irrelevant record that swayed the model.
- Required but not causal: the model reached the right answer by a shortcut.

The survey by Wang et al. (arXiv:2606.04990) already separates declared from inferred and instrumented links, and calls evidence that supports but is not cited the *attribution gap*. Our addition to that vocabulary is only the rule-defined *required* relation with alternatives.

**Attribution terms.** A *self-declared* link is emitted by the generating agent as part of the same generation. A *post-hoc attributed* link is produced later by another call, possibly another model. Prior work often measures the second. We keep them apart.

## 2.5 Correctness and completeness of declared links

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

## 2.6 Change events and what "affected" means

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

## 2.7 What can be guaranteed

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

## 2.8 Assumptions

| # | Assumption | If it fails |
|---|---|---|
| A1 | The recorder sees every channel into the model | Proposition 1 fails silently |
| A2 | Atom identities and versions are stable and trustworthy | All policies fail |
| A3 | The change event correctly names the changed cells | Out of scope: we do not study error detection |
| A4 | The generator's rule is the correct standard of support | Ground truth is wrong |
| A5 | Agents are fallible but not adversarial | Declared links could be manipulated; out of scope for the first study |
| A6 | Parametric knowledge does not answer the task | Observed links under-cover; mitigated with fictional entities and measured with a no-evidence control |

## 2.9 The same proposition at different stages

A proposition such as "order O17 was returned in time" can be written to memory, passed on in a handoff and restated at the decision. Under a fixed rule and fixed evidence, its support sets are the same at every stage. Its *declared links* can still change, and so can the claim. For one proposition at stages `a` and `b` of the same chain:

| State | Meaning | Is it a lost link? |
|---|---|---|
| Dropped | Not stated at `b` | No. The claim is gone |
| Changed | Stated with a different value | No. What it requires has changed too |
| Identifier loss | Same value, and a link declared at `a` is missing at `b` | Yes |
| Kept | Same value, no link missing | No |

A *new* proposition derived at `b`, such as the final decision, has its own support sets and is never compared with its inputs. Containment before and after is compared only for the same proposition with the same correct value.

## 2.10 Evidential support is not causal influence

Evidential support is a relation between evidence and a proposition under a rule. Causal influence is a property of a particular model in a particular context. We estimate influence by intervening on one atom, holding the rest of the context fixed, and comparing output distributions over repeated samples:

`Δ_a(d) = TV( P(y | context), P(y | do(a := a′)) )`

Three limits apply:

- Single-atom interventions miss influence under redundant support. This is the same failure as but-for causation.
- Changing an atom also changes what the correct answer is. Only comparison with the rule separates "used the evidence" from "was swayed by it".
- A zero estimate means undetected at the sampled resolution, not absent.

Causal results are secondary and never used as ground truth for dependency completeness. We will not write that a model "used" evidence because it cited it.
