# 11. Validation report, phases 1B and 1C

**Verdict: the measurement harness and the backend for real models are ready to be set up on DeltaAI. The pilot itself cannot start yet.** The environment there has not been built or checked, and running a model needs separate authorization (section 11.10).

No language model has been run. Everything below checks the instrument. **None of it is evidence for or against any hypothesis**, even where a table says "supported": those verdicts describe scripted agents whose faults we chose.

Date: 2026-12-26, branch `phase1b-harness`. The first full validation was done on commit `7743d33`. The code has changed since, after the checks in 11.7. We repeated the experiment of 11.4 with the changed code: **every number is the same**, and four diagnostic fields were added.

## 11.1 Implemented and validated, or only planned

| Capability | State |
|---|---|
| Rule language, ground-truth oracle, structural checks | Built, validated |
| World generator: 3 domains, 7 skeletons, 3 clutter levels, formula and prose rules, updates and withdrawals | Built, validated |
| Recorder and dependency closure, response store, resume, sharding | Built, validated with scripted agents |
| One call, structured, inline and automatic carriage, grouped links, control without records | Built, validated with scripted agents |
| Post-hoc attribution, replays after a change | Built, validated with scripted agents |
| Policies B0, B1s, B1r, B1c, B2v, B3, B3s, B4, B5f, B5g, B6, B9, B10, controls B11 and B12, prototype H0 | Built, validated |
| Metrics, statistics, verdicts, harm, pilot planning | Built, validated |
| Backend for a local engine, collection apart from analysis, accounting, budget check, SLURM scripts | Built, validated with a **fake engine** and stand-ins for SLURM. Never run with a real engine or on DeltaAI |
| External benchmarks: Fallout, FEVER, RECON | **Planned only** (`13`) |
| B2m, B7, B8a, B8b, causal probes, cost sub-study, naturalistic campaign | **Planned only** |
| Production hybrid system | **Not designed** |

## 11.2 Tests

696 tests in 22 files, all passing (Python 3.14.4, numpy 2.5.5, pytest 9.2.0). Run them with `scripts/test.sh`.

**Do the tests notice errors?** We planted 28 bugs one at a time, such as crediting links a restated claim did not carry, or skipping the condition in H3. A first round of 22 found 20 and missed two. We added tests for those two, and six more bugs for the last fixes. **All 28 are caught.**

For the backend, the job scripts and the latest fixes we planted 32 more, such as hiding an engine failure, skipping the check for a SLURM job, or not counting jobs that wait in the queue. 26 were caught at first. One of the other six had been run against the wrong test file. For the remaining five we added tests, and all 32 are now caught. So are the first 28, two of them after we adapted the planted bug to the changed code. After the review of the backend we planted 14 more in its fixes. 13 are caught. The last makes a rare case slower and changes no result.

## 11.3 Ground truth

| Check | Result |
|---|---|
| Two oracle methods on every admitted world | Must agree, or the world is refused |
| Third oracle by exhaustive enumeration, sharing no code or simplifying assumption | Agrees on 73 adversarial rules, which are answered correctly or refused, and on at least 550 random rules |
| Auditor's own oracle | 2,520 worlds, 8,641 propositions, no mismatch |
| Auditor's own closure computation | 1,500 random traces, 9,299 artifacts, no mismatch |
| Program that reads only the text of formula worlds | Rebuilds every answer and support set in the test sample |
| Blind reading, round 1 (10 cases) | 35 of 35 answers, 35 of 35 complete families of evidence sets |
| Blind reading, round 2 (10 cases, mostly prose, both wording sets) | 32 of 32 answers, 32 of 32 families |

The blind reader was a **language model (Fable) and not a person**. It saw only the text and was told to reason by reading. It checks our wording and is not part of ground truth. Wording it called ambiguous was changed afterwards: after round 1, and again after round 2, where "stays within" became "does not go above" and the instructions now say that only a record can show something is not on file.

**Round 3** covered the wording changed after round 2: 8 cases in all six prose styles. 26 of 26 answers and 26 of 26 families were right. The reader flagged two phrases in the confirmatory wording for missing records, which could be read as describing a search and not a fact. Both now say plainly that the item is not on file. Those two sentences have not been read blind again. The confirmatory wording is not used in the pilot.

The audits did find one real defect in the cases: 100 of 2,520 worlds had a formula in which two references looked the same. It is fixed, and admission now refuses such worlds.

## 11.4 Recovering known faults

126 worlds, three scripted agents, 16,076 requests. Intervals are 95%.

| | Careful | Forgets permissive evidence | Loses links in prose |
|---|---|---|---|
| **What we set** | No faults | Omits 40% of parameter, absence and join records | Omits 10% of all roles. Loses 5% of links per carry in the field, 25% in text. 3% dropped, 3% changed |
| **H1**, role gap | 0 [−0.09, 0.09] | **−0.37 [−0.43, −0.31]** | −0.03 [−0.08, 0.03] |
| **H2**, loss along the chain | 0 [−0.03, 0.03] | 0 [−0.03, 0.03] | **−0.28 [−0.38, −0.20]** |
| **H3**, structured minus inline | 0 [−0.03, 0.03] | 0 [−0.31, 0.31], 10 usable worlds | **0.45 [0.24, 0.63]**, 38 usable worlds |
| **H4**, declared against attributed | 0 [−0.03, 0.03] | 0.08 [−0.02, 0.18] | 0.10 [−0.02, 0.22] |

Each fault shows up in the contrast meant to detect it, and not in the others.

- **By role.** The second agent keeps 60% of permissive records by construction. We measured 131 of 216 for absence, 79 of 126 for parameter and 14 of 18 for join, against 126 of 126 for value.
- **Verdicts, pooled over agents.** H1 and H2 "supported". H3 "inconclusive", because one agent has fewer than 30 usable worlds, which is the rule working as intended.
- **H4 is a near miss worth stating.** No difference was set, yet the pooled estimate is 0.06 [0.01, 0.11]. After correction the verdict is "inconclusive". One interval in twenty is expected to miss zero by chance.
- **Rates match formulas.** Tests compare carriage loss, dropped and changed claims, fabrication, unsound groups, unusable output, attribution differences in both directions, and missed revocations with the values that follow from the settings.
- **A role-blind agent**, run with 20 seeds, gave no false H1 signal at the strictest level, and 19 of 20 intervals contained zero.
- **Harm.** Outdated claims believed 60% of the time should change 62.5% of decisions in these worlds. We measured 67.2%, with a 99% interval of 50.7% to 83.8% over 58 worlds.

## 11.5 Baselines

- **Definitions.** Tests check each policy where it should differ from its neighbours: scope, record and cell exposure; any-hit, any-survivor and grouped links; verification with fallback; attributed links; rule views.
- **Independent recomputation.** An auditor rewrote the policies and compared them on 287,145 pairs each, with no mismatch. The same auditor recomputed 1,296 policy rates and 468 descriptive figures, also with no mismatch. The rule views given to B9 and H0 were rewritten afterwards, because the same audit found that they revealed the outcome. The recomputation below uses the new ones.
- **Limits that must hold, do hold.** With a perfect grouped agent, B4, B9 with complete rules and the oracle make no error. B0 misses everything. B1c misses nothing and always over-invalidates on observed records. That last result is true by construction and is a reference point, not a finding.
- **Prototype.** It beats its parts when types go missing. It does not when an agent makes no omissions, so its test can fail.
- **Known property.** B5g rejects sound evidence about an entity that only the policy text names. This costs under 5% needless invalidations in the test.

### B9 and the prototype, recomputed with the corrected rule views

An auditor wrote both policies and the rule views again from the specification and compared 1,123,974 single decisions. **None differed**, and all 108 rates agree. Values are the share of needed invalidations missed, and the share of still-valid claims invalidated for nothing, when one record is withdrawn. They are for the end of the structured chain and average over the three agents.

| What the policy knows of the rule | Clutter 0.25 | Clutter 0.5 | Clutter 0.8 |
|---|---|---|---|
| **B9**, slots | 0 / 0.368 | 0 / 0.340 | 0 / 0.308 |
| B9, one slot missing | 0.261 / 0.257 | 0.257 / 0.257 | 0.271 / 0.228 |
| B9, one wrong slot | 0 / 0.538 | 0 / 0.442 | 0 / 0.361 |
| **H0**, nothing | 0.123 / 0.043 | 0.128 / 0.044 | 0.140 / 0.014 |
| H0, slots | 0.007 / 0.223 | 0.002 / 0.161 | 0.006 / 0.129 |
| H0, one slot missing | 0.033 / 0.177 | 0.029 / 0.139 | 0.034 / 0.105 |
| H0, one wrong slot | 0.007 / 0.407 | 0.002 / 0.281 | 0.006 / 0.188 |

Scripted faults produced these numbers. They show that the policies do what they should: an incomplete checklist costs misses, a wrong one costs needless work. They do not show that the prototype is useful.

Two readings of the specification are ours, and the auditor followed them without judging them independently: a negatively worded rule is listed like the positive one, and "one wrong" equals the clean view where no wrong type exists (8 of 431 claims).

## 11.6 Reproducibility and isolation

- Two runs of the experiment in 11.4 gave byte-identical results, harm records, worlds and manifests.
- Each manifest records hashes of configuration, code, worlds, prompts and traces.
- An interrupted run continues from stored answers and gives the same results and token counts. It is refused if the configuration or the program has changed.
- Tests on the source confirm that agent-side modules cannot reach ground truth, and that nothing imports networking, starts another process or reads credentials. Only `local.py` may import an engine, after it has checked that it runs inside a SLURM job with downloads and telemetry switched off.
- **The path for real models gives the same results as the scripted one.** With a fake engine that repeats the scripted answers, results, harm records and worlds are byte-identical, also after a job was killed and resumed.
- For every answer the store keeps the exact text and token ids sent, the raw output with its token ids, the reason it stopped, and the model, revision, template and engine settings. An answer the engine failed on is logged and stops the run. It is never stored as an answer, repaired or retried in silence.
- All work stayed in this repository and its `.venv`. The Lineage repositories, services and environment were not touched.

## 11.7 Independent reviews

All reviews were done by Fable, a language model, in fresh contexts. **No human expert has reviewed this work.**

| Review | Main findings | Outcome |
|---|---|---|
| Methodology, before implementation | Corrections to verdicts, carriage, harm and rule limits | Applied to the specification and code |
| Measurement audit | 1 blocker: policies got credit for removing claims that were wrong from the start. Also equivalence declared too easily, intervals of zero width, rule views that revealed the outcome, and a prototype test averaged over models | All fixed, each with a test |
| Ground-truth audit | 2 blockers: ambiguous formula references, and dropped claims asked again and scored as lost links. Also uneven reading of identifiers, thresholds without look-alikes, unbalanced answers | All fixed, each with a test |
| Recheck of those fixes | No blocker. 9 of 12 fully resolved. Four further problems, listed below | Fixed, each with a test that failed first |

The recheck found that:

1. identifiers without brackets counted in the separate field and not in running text, which would have favoured H3,
2. token counts were lost when a run resumed,
3. a model that always says yes would have qualified,
4. planned sample sizes were slightly below the formula in the specification.

These four corrections were then audited again, on commit `7743d33`:

| Correction | Result of the audit |
|---|---|
| 1. Identifiers in both carriage forms | Partly resolved. One blocker, below |
| 2. Token counts on resuming | Resolved. Checked at six points of interruption |
| 3. A model that always says yes | Partly resolved. A model could still pass on wording alone |
| 4. Planned sample sizes | Resolved. The formula was derived again |

**The blocker.** An agent writing identifiers in capitals lost them in running text only. A perfect agent would have shown an H3 effect of 1.0, the largest possible, in the direction we predict. It is fixed.

Also fixed after this audit:
- ordinary words without vowels, such as "mgmt", counted as made-up records in running text,
- a claim with too many alternatives changed how its neighbours were read, without a trace. It now affects that claim alone and is reported,
- qualification now needs a gain over answering from the wording,
- the stop rule did not scale with the number of worlds,
- limits meant for the first worlds could be applied to a part of the worlds,
- an interval could have no width when two models cancelled each other.

Each has a test that failed first.

**Review of the backend and of these last fixes**, on commit `5dbad94`. It read the engine's published source for version 0.35.0 and ran small reproductions. No blocker. It confirmed that the engine's arguments and output fields exist as we use them, that resuming never serves answers from other settings, and that a reference in capitals, without brackets or in a comma list is read alike in both carriage forms.

| Finding | Severity | Now |
|---|---|---|
| The engine looks for corrupted numbers only if told to, and we did not tell it. Our test passed because the fake engine set the flag itself | Major | Switched on, required before loading, counted in the smoke test |
| Analysis did not notice if it read stored answers differently than the collection had | Minor | Compared, reported and recorded in the manifest |
| Wrong directories were found only after loading a model | Minor | Checked first |
| Accounting counted stored answers the run did not use, and preemptions nowhere | Minor | Separated and added |
| Analysis could write into the collected record | Minor | Opened read-only |
| Two jobs could write to one directory | Minor | Jobs of one model wait for each other |
| An unreadable job list was reported as an exceeded budget, and a job submitted by hand skipped the budget check | Minor | Named correctly. Every job checks the budget itself |
| Weights were identified by folder name only. Library and driver versions were not recorded | Minor | A model loads only if its checked files are unchanged. Versions are recorded |
| Any text in the separate evidence field counted as a made-up record, and not in running text. H3 was not affected | Minor | Only text with the form of an identifier counts. The remaining difference is stated in `05`, section 5.2 |
| Combining many alternatives could take minutes | Minor | Cut short early |

Each fix has a test, and the experiment of 11.4 still gives identical numbers. **These last fixes have been tested by us and not reviewed again.** The review could not check anything that needs the cluster: the job system, the driver, the installation, and whether the engine reports its figures as documented.

## 11.8 Remaining methodological limits

1. **Scripted agents fail in simple, independent ways.** Real models may fail in ways nobody scripted, and the parser may meet formats nobody foresaw. The pilot exists to find out.
2. **H3 may need far more worlds than the others.** It uses only claims that were contained at the first write in both conditions. When links are often incomplete, few remain: 10 and 38 of 126 for the two faulty agents, for which planning asks for 5,388 and 3,953 worlds. If real models behave like that, H3 cannot be a primary hypothesis in its present form.
3. **Role is partly tied to wording.** Absence is phrased differently from values, and thresholds always sit in "general terms". H1 cannot fully separate role from phrasing.
4. **The probe claim is always true.** Accuracy on it alone says little, so qualification also uses the other claims.
5. **Wording hints at answers.** Among the other claims, positive wording alone predicts the answer 58% of the time. Qualification therefore asks for a gain over that, and the control without records measures what can be guessed.
6. **Few look-alikes for thresholds** in the least cluttered worlds (5% of them).
7. **An identifier mentioned in passing counts as a link** in running text. This works against H3.
8. **H1's planned size has no allowance for shared templates**, because 42 worlds cannot show one.
9. **The worlds are synthetic**, and rules never use one fact twice. Findings will hold for rule-governed tasks and the models tested. A naturalistic campaign is planned (`04`, section 4.11).

## 11.9 Deviations from the plan

| Decision | Why |
|---|---|
| Worked on a branch in the existing checkout, without a separate worktree or a ledger | One line of work. Git history and this report are the record |
| Evidence roles kept out of the records policies can see | Policies could otherwise read ground truth |
| B5 split into flat and grouped forms | Separates verification from link format |
| Evidence order fixed across conditions | Shared prompt prefixes and tighter pairing |
| Grouped links get 75 words, others 25 | Listing alternatives repeats identifiers. This arm is never compared across carriage |
| Prototype must win for more than half of the models individually | An average hid models where it lost |
| No verdict below 30 usable worlds in any model | False alarms rose with fewer |

## 11.10 Is it ready for the pilot?

| | |
|---|---|
| Measurement harness | **Ready** for a pilot used only for planning |
| Pilot design | Proposed in `12`. Its rules are fixed before any output is seen |
| Backend, job scripts, pinned models with checksums | **Built**, tested without a real engine |
| Environment on DeltaAI, downloads, token counts, driver | **Not started.** A separate session there does it, following `deltaai/HANDOFF.md` |
| Smoke test and pilot | **Not authorized** |
| External benchmarks | Planned in `13`. Three decisions are open |
| Confirmatory study | **Not ready.** It needs pilot results, a decision on H3, and evidence lists written by two people for 60 worlds |

The pilot as proposed: 42 worlds, two sizes of one open-weight family, at most 2,226 requests, and a cap of 5 DeltaAI service units.
