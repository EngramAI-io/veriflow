# 12. Proposed preliminary pilot on DeltaAI

**Status: pilot run on 2026-12-26. Neither model qualifies (12.10).** No confirmatory run follows from it.

## 12.1 Purpose

The pilot tests feasibility and supplies planning figures. It does not test hypotheses, and its results will not be reported as findings about them.

| It measures | It decides |
|---|---|
| Tokens per call, throughput, load time, failures of the engine | GPU-hours of the confirmatory run |
| Share of answers that parse, and share of correct probe claims | Whether a model qualifies |
| Containment at the end of the structured chain | Whether there is anything to study (stop rule in `03`, section 3.6) |
| Discordance and variance of each primary contrast, usable share of worlds | Sample size (`05`, section 5.8), and whether H3 can stay a primary hypothesis |
| 25 against 40 words, and two paraphrases of the request | The final length budget and wording |
| How often answers change without any evidence shown | Whether the cases can be guessed |

## 12.2 Design

- **Worlds**: 42 development worlds, balanced over domain, dilution and rule delivery. Confirmatory worlds use other seeds and other templates, and stay unopened.
- **Models**: two sizes of one family from one generation, so that differences are not due to the version. See 12.4.
- **Decoding**: greedy, at most 1,500 output tokens, reasoning switched off, no constrained output.

| Condition | Worlds | Calls per world |
|---|---|---|
| One call with declared links, then attribution | 42 | 2 |
| Structured chain | 42 | 4 |
| Inline chain | 42 | 4 |
| Automatic carriage (shares its memory writes) | 42 | 2 |
| One call without asking for links | 42 | 1 |
| One call without any records | 42 | 1 |
| Structured and inline chains with 40 words | 21 | 8 |
| Two paraphrases of the request | 21 | 2 |
| Grouped links | 21 | 1 |
| Replays for H6 and for the harm of B1c and B3 | 21 | at most 14 |

Counted offline with `--dry-run`:

| Per model | |
|---|---|
| Requests without replays | 819 |
| Replays | 164 in the example, at most 294 |
| Total prompt text, example | 3.2 million characters |
| Longest prompt | 7,141 characters |

Both models together need about 1,970 requests, and at most 2,226. Replays depend on what the agents declare, so the example uses a scripted agent with moderate omissions.

**Tokens, counted with the real tokenizer** (the same for both models): 1,010,983 for the 983 requests of the example, median 867, longest 2,515. With 1,500 to generate, the longest request needs 4,015 of the 8,192 allowed. The number of generated tokens stays unknown until a model runs.

## 12.3 Rules fixed in advance

- **A model qualifies** if at least 95% of its calls give usable output, at least 80% of its probe claims are correct in the one-call condition, and its *other* claims there are answered clearly better than one half and clearly better than by wording alone (both 95% intervals). The 80% is the usable share assumed in the sample-size plan. The third condition is needed because the probe is always true, so a model that says yes to everything would pass the second. None depends on containment.
- **Stop and redesign** if, for both models, at least 38 of 42 probe claims at the end of the structured chain are correct and at most one correct claim is not contained. (For another number of worlds: 90%, and one in 42.)
- **Cases are guessable** if, without any records, the 95% interval for correct answers to claims other than the probe lies wholly above one half. Then the cases need changing first.
- **Length budget**: keep 25 words unless more than 5% of entries exceed it or answers are cut off. Containment is reported at both budgets and does not decide the choice.
- **Wording**: keep the main wording unless it fails to parse. If paraphrases move containment by more than 10 points, the design needs rethinking before any confirmatory run.
- Everything above is settled before any output is read. Changes after that are listed as changes.

**Changes after the smoke answers were read** (2026-12-26, approved by the project owner before the pilot). No threshold, prompt or hypothesis changed.
1. *Names of claims.* The short name ("C1") or an exact copy of its question line ("C1: requirement C1 is met for borrower B64") is accepted. Anything else is rejected: other capitals or spacing, part of a line, a line under another claim's name, a text that fits two claims. A claim given twice is rejected in any mix of spellings. The rule is the same for all models, conditions, attributions and replays. Outputs are stored as written, and every such reading is recorded with its call.
2. *"Usable output" is stricter.* It used to mean valid JSON. It now also needs every claim asked for to be readable. Both shares must reach 95%, and both are reported.
3. *Same engine settings for both models*: 64 requests at once, and no choice of kernels by timing at startup.

## 12.4 Models

**Selected: Qwen/Qwen3.5-27B and Qwen/Qwen3.5-9B**, pinned in `configs/pilot.toml`. Facts were read from the repositories on 2026-12-26.

| | 27B | 9B |
|---|---|---|
| Revision | `81a287ca484a5e71148f5beb7f367bb5286d70f9` | `c202236235762e1c871ad0ccb60c8ee5ba337b9a` |
| Licence | Apache-2.0, open access | Apache-2.0, open access |
| Architecture | `Qwen3_5ForConditionalGeneration` | Same |
| Weights, bfloat16 | 55.6 GB | 19.3 GB |
| Own generation defaults | Sampling at 0.6, two stop tokens | None |

- **Why this pair.** Same generation, architecture and chat template, and each fits one GPU with room to spare. Newer 27B versions exist (3.6, 3.8), but without a public 9B counterpart, so size would be confounded with version. The authors of Fallout also report the 27B.
- **Not a plain transformer.** Three of four layers are recurrent (Gated DeltaNet). An open report describes such a model giving a different next token when a prefix is recomputed instead of continued (vLLM issue 62851, another version). Prefix caching for these models is called experimental in vLLM's own recipe. We switch it off.
- **Multimodal.** Used as text only.
- **Reasoning is on by default.** The template writes an empty reasoning block when it is off. The backend refuses any prompt that does not end that way. The tags are ordinary text to the tokenizer, so any that appear in an answer stay visible and are counted.
- **Greedy decoding departs from the model cards**, which recommend sampling. The study needs it for paired comparisons. The paper must say so, and the pilot watches for repetition.
- **Fallback pair**: Qwen/Qwen3-32B and Qwen/Qwen3-8B, a plain transformer design, 65.5 GB and 16.4 GB. The Gemma 4 pair considered earlier turns out to have two different architectures and is dropped. Mistral, Llama and DeepSeek models remain candidates for the confirmatory study.

## 12.5 Resources

A DeltaAI node has four GH200 modules, each an H100 GPU with 96 GB and a 72-core ARM processor. One service unit is one module for one hour in partition `ghx4`. The interactive partition costs double.

| Job | Modules | Limit | Service units at most |
|---|---|---|---|
| Smoke test, both models, `ghx4-interactive` at double cost | 1 | 0.5 h | 1 |
| Pilot, 27B, same partition | 1 | 1 h | 2 |
| Pilot, 9B, same partition | 1 | 1 h | 2 |
| **Total** | | | **5** |

**Is the limit realistic? Yes by calculation. It has not been measured.** At most 1,113 requests per model are sent.
- *Worst case.* If every answer ran to the 1,500-token limit, the 27B would generate 1.67 million tokens. The only published speed we found for a similar model (Qwen3.8-27B, H100 with 80 GB, 8 requests at once, a vendor blog) is 307 tokens per second, which gives about 1.5 hours before loading time. The smoke test measured 454 with 20 at once, which gives about 1.0 hour. A job that reaches its limit continues when submitted again.
- *More likely.* At an assumed 400 tokens per answer, the same slow speed gives 25 minutes. Many more than 8 requests run at once here, so it should be faster.
- *Expected use*, from these assumptions: 0.2 to 0.5 units for the smoke test, 0.3 to 1 for the 27B, 0.2 to 0.6 for the 9B. Together about 1 to 2, of 5.
- Against us: chains wait for their slowest step, and speed on this machine is unknown.

**Billing, read from the scheduler's settings.** A job pays for the largest of its shares of GPU, processors and memory. One GPU, 16 cores and 90 GB count as exactly one unit per hour in `ghx4`. Finished jobs of the account show the same way of counting. `ghx4-interactive` costs double.

**GPU memory, calculated from the checkpoints** (96 GB, of which the engine may use 90%):

| | 27B | 9B |
|---|---|---|
| Weights in bfloat16, image part included | 52 GiB | 18 GiB |
| Left for running requests, roughly | 30 GiB | 65 GiB |
| Attention cache for 4,015 tokens (one layer in four) | 0.25 GiB | 0.12 GiB |
| Recurrent state for each request, in 32 bits | 0.14 GiB | 0.05 GiB |
| Longest requests that fit at once | about 80 | several hundred |

The engine does not simply let further requests wait, as we first assumed: with its default of 1,024 at once it refused to start for the 27B. The configuration now sets 64 (12.8).

There is **no reserve**. A job counts with its full limit until it ends, and then with its real time. A repeated job therefore fits only if earlier jobs ended early enough. `submit.sh` and the job itself both check this. The smoke test measures speed before the larger jobs start. We do not ask for more now.

`GPU-hours = GPUs × (input tokens / prefill rate + generated tokens / decode rate + load time) / 3600`

## 12.6 State of the preparation

| Item | State |
|---|---|
| Local backend, offline, no server and no open port | Built. Tested with a fake engine: it gives byte-identical results to the scripted path |
| Exact inputs, raw outputs, token ids, engine and settings stored with every answer | Built, tested |
| Resuming after a kill, budget check, accounting | Built, tested |
| Environment on DeltaAI | **Built**: vLLM 0.35.0, PyTorch 2.14.0 for CUDA 13.2, Transformers 5.25.1, FlashInfer 0.7.6.post1 with ready-made kernels, Python 3.12.16. Imports without a model |
| Checkpoints | **Downloaded.** Every file of both models matches its SHA-256 |
| Token counts of the real prompts | Known, see 12.2 |
| NVIDIA driver, 580 or newer needed | **595.112.13**, seen in the packages of the login node. The compute node is checked by the smoke test |
| Engine knows the architecture, all our arguments, the check for corrupted numbers | Confirmed in the installed package |
| Offline tests on DeltaAI, temporary files on the shared file system | All pass, SQLite included |
| Loading a model, speed, effect of batching on greedy answers | Measured by the smoke test (12.8) |

**Found on the machine and fixed**: the ready-made GPU kernels were missing from the setup, a compiler wrapper in the user's directory would have been used in the job, and the suggested Python module brought its own PyTorch and CUDA settings (`deltaai/README.md`, step 3a).

**Queue.** On 2026-12-26 about 3,900 jobs were waiting in `ghx4`, and the scheduler's estimate for our jobs was 6 January 2027. Such estimates are often too late, because short jobs fill gaps. The pilot therefore also uses `ghx4-interactive`. The site describes it as meant for short tests of a new script or workflow, sends longer or larger runs to `ghx4`, and allows one job per user, queued or running. Our jobs take minutes on one GPU and are submitted one after another. The confirmatory run belongs in `ghx4`.

The guide is `deltaai/README.md`, and `deltaai/HANDOFF.md` is the prompt for the session that runs there.

**Reasoning text.** An earlier version of this section planned to remove drafts inside a reasoning block by a stated rule. We now remove nothing. If tags appear, the setting has failed and the smoke test says so.

## 12.7 What it cannot show

- With 42 worlds, a rate near 0.8 has a 95% interval of about ±12 points per model. That is enough for planning and not for claims.
- Two models of one family say little about others.
- Its worlds and wordings may be used to improve the design. That is why confirmatory worlds are separate.

## 12.8 Smoke test, 2026-12-26

Two jobs in `ghx4-interactive`, together 5 min 7 s and **0.17 service units**. In the first, the 9B ran and the 27B did not start, because 1,024 parallel requests need more recurrent state than fits (607 blocks). With `max_num_seqs = 64` it ran in the second.

| | 27B | 9B |
|---|---|---|
| Weights on the GPU, and peak in use including the reserved cache | 50.1 GiB, 86.0 GiB | 16.7 GiB, 87.5 GiB |
| Load time | 70 s | 117 s, first use |
| Tokens for 20 requests, in and out | 23,697 and 4,379 | 23,697 and 3,554 |
| Longest answer | 423 | 458 |
| Speed, 20 requests at once | 454 tokens/s | 1,036 tokens/s |
| Cut off, reasoning tags, engine failures, corrupted answers, evictions | 0 | 0 |
| Same text in both orders | 12 of 20 | 15 of 20 |
| Projected pilot run at this speed | 0.17 h | 0.09 h |
| If every answer had 1,500 tokens | about 1.0 h | about 0.5 h |

**Problem found: claim names.** Every answer is valid JSON and has status "ok". But in 7 of 20 answers of the 27B and 6 of 20 of the 9B, the name field holds the whole question line, such as "C1: requirement C1 is met for borrower B64" instead of "C1". The parser does not accept these names and counts the claims as not stated. All 29 such names are exact copies of the question line.

| Claims the models had to answer themselves, 46 each | 27B | 9B |
|---|---|---|
| Readable, as the parser is now | 31 (67%) | 31 (67%) |
| Readable, if an exact copy of the question line counted as the name | 45 (98%) | 46 (100%) |
| Correct, now and with that change | 25, 35 | 23, 32 |

- Under the rules of 12.3, **both models would fail to qualify** (95% usable output), for a reason of format. The project owner then approved the change of the parser in 12.3.
- **Read again under the new rule**, without a GPU: 19 of 20 answers of the 27B and all 20 of the 9B are usable, so both meet the 95%, the 27B exactly. Its one failure is real: it answered C2 both "no" and "yes". The other conditions of 12.3 need the one-call condition, which these 20 requests do not contain. The pilot decides them.
- The check in `smoke.json` did not show this, because it looked at whole answers and not at claims. It now counts both.
- These answers are few, partly based on scripted earlier steps, and not evidence about any hypothesis.

## 12.9 Do answers depend on the batch? Measured 2026-12-26

A third job (3 min 10 s, 0.11 units) ran the final settings. The 20 requests were sent as one batch, again as the same batch, and reversed in batches of five.

| | 27B | 9B |
|---|---|---|
| Same order, repeated in one session: same tokens | 20 of 20 | 20 of 20 |
| Same order, in an earlier job on another node: same tokens | 20 of 20 | 20 of 20 |
| Other order and batch size: same tokens | 12 of 20 | 15 of 20 |
| ... of the claims, a different yes or no | 0 of 51 | 0 of 52 |
| ... of the claims, **different declared evidence** | 3 of 51 | 6 of 52 |

- **What is known.** The composition of the batch changes answers, and a repeated schedule did not. The usual explanation is that numbers are rounded differently when a batch has another size, and that a near tie between two tokens then falls the other way. We did not trace it to one operation.
- **It touches what we measure.** Declared evidence moved in 3 of 51 and 6 of 52 claims. Differences between conditions of that size in a single run are not findings.
- **What we do.** One process schedules everything, requests are shuffled with a fixed seed, batches hold 256 with 64 at once, both models share all settings, and kernels are not chosen by timing. Every batch is logged with the keys of its requests in order, and every session with the settings the engine chose for itself.
- **What we do not claim.** The engine's documentation promises repeatable results only with the same hardware and version. Its mode for answers independent of the batch is a beta feature, Qwen3.5 is not on its list of tested models, and we found no provision for it in the source of the recurrent layers, which are three of four. We therefore left it off. Twenty requests are also a small sample, and a job that is interrupted inside a batch continues with other batches.
- **So** exact reproduction of model answers is not claimed. The stored answers are the record, and everything computed from them is exactly repeatable.

## 12.10 Pilot, 2026-12-26: neither model qualifies

Jobs of 5 min 50 s (27B) and 1 min 58 s (9B). All five jobs of the day used **0.54 of 5 service units**. No engine failure, no eviction. The answers read the same offline as on the node.

| Condition of 12.3 | Needed | 27B | 9B |
|---|---|---|---|
| Valid JSON | 95% of calls | 95.8% (864 of 902) | 100% (903) |
| Every claim readable | 95% of calls | 95.8% | 100% |
| **Probe claims correct, one call** | **80%** | **40%** (17 of 42) | **43%** (18 of 42) |
| Other claims, better than one half | Interval above 0.5 | 0.63 [0.53, 0.74] | 0.51 [0.39, 0.62], **fails** |
| Other claims, better than wording alone | Interval above 0 | 0.19 [0.00, 0.38], **fails** | 0.06 [−0.11, 0.23], **fails** |

All four primary contrasts are inconclusive, as they must be with at most 18 usable worlds per model. **Nothing here supports or contradicts a hypothesis.** Cases are not guessable without records, and the rule for stopping at a ceiling does not apply.

**Why the probe fails (examined after the fact).** The prompt says that the latest date applies. Both models let an older "on file" record count although a later one says "none on file". Probe claims correct in the one-call condition:

| | 27B | 9B |
|---|---|---|
| No older "on file" record for the excluded item | 15 of 17 | 15 of 18 |
| At least one | **2 of 24** | **3 of 24** |

The dates were checked again from the printed records: the cases are right. The split was not randomized, but it accounts for nearly all failures.

**Other observations**
- *The 27B passes the format condition narrowly.* Its 38 failures are mostly answers in which it corrects itself and gives a second JSON object. Ten more were cut off at 1,500 tokens after one complete object and count as usable under the rule set beforehand. Without them it would have 94.7%.
- *Length budget.* 57 of 1,924 entries of the 27B exceed their limit (3%), 2 of 2,061 of the 9B. But answers were cut off, so by 12.3 the budget has to be looked at. The cause is self-correction and not the limit on entries.
- *Copied question lines* stood for the name in 303 and 292 calls. No name had to be rejected.
- *Correct claims mostly had complete evidence* in the one-call condition: 17 of 17 and 16 of 18 for the probe, 39 of 43 and 26 of 34 for the others. This describes the easier cases only, because the hard ones were answered wrongly.
- *Inline condition, 9B*: 76 of its 103 findings at the memory writes cite no record at all, although the prompt asks for identifiers in brackets. No world is usable for H3.

By the rules fixed in advance, **no confirmatory run with these models and settings**. Thresholds, prompts and hypotheses are unchanged.

## 12.11 Two main models: feasibility, 2026-12-26

The project owner replaced the pair of 12.4 as main models. The results of the 9B and 27B stay as preliminary experiments. The two new models come from different families and differ in architecture and size, so nothing here says what size does.

| | DeepSeek-V4-Flash-0731 | Qwen3.5-122B-A10B-FP8 |
|---|---|---|
| Revision | `7872f01b1d1fe23eabc4c98b48bffcef5a386062` | `a099dee70ccfcd8d5dda56aaa0b60cb8ecadabc9` |
| Licence | MIT, open access | Apache-2.0, open access |
| Official precision | Experts in FP4 (MXFP4), most other weights in FP8 | FP8. Embeddings, output layer and gates in BF16 |
| Files | 74, 166.9 GB | 53, 127.2 GB |
| Loaded weights, computed from the file headers | about 145 GiB, without the draft model | about 117 GiB, without vision and draft model |
| GPUs planned | 2, or 4 if memory is short | 2 |
| Reasoning | On, effort "low": the checkpoint's default, which adds no text to the prompt | On. There are no levels |

- **Files.** All 127 match the pinned SHA-256 sums.
- **Engine.** The installed vLLM 0.35.0 has both architectures, so both use the existing environment, unchanged.
- **FP4 on this GPU.** The DeepSeek card shows commands for Blackwell GPUs. On Hopper, vLLM has other kernels for the same stored weights, so no other precision format is needed. A public report describes this checkpoint on two GH200 modules with vLLM 0.26.0, with little memory to spare. No public report was found for the 122B on a GH200.
- **Known failures of other versions.** vLLM 0.27 does not start this DeepSeek model on Hopper. An open report concerns newer Triton kernels than the ones installed here. Another open report describes repeated and garbled text with vLLM 0.31.0, without a cause.
- **Compiler.** The FP8 kernels are compiled when the engine starts. The first start of the 122B failed there (job 3866869, 0.14 service units): the NVIDIA compiler took the system's GCC 7 instead of the GCC 14 named in the site settings. The job scripts now name it explicitly. The weights had loaded by then, 57.7 GiB on each GPU.
- **Prompt of DeepSeek.** The checkpoint has an encoder script in place of a template. The engine's version wrote the same text as the official script for all 972 prompts of the smoke worlds. Without an explicit level, the engine would choose "high" and add an instruction to every prompt. We set "low".
- **Reasoning is not an answer.** The output is split at the token that ends the reasoning. Only what follows is parsed. Evidence named only in the reasoning is not declared evidence, and reasoning that never ends counts as no answer. The raw output keeps both.
- **Partition.** The site describes `ghx4-interactive` as meant for debugging and short tests of up to two hours, and sends larger or longer runs to `ghx4`. It costs two service units per GPU-hour there, and one in `ghx4`.

## 12.12 Smoke tests of the two main models, 2026-12-26

40 requests on worlds 84 to 125, which the pilot does not use, sent three times: as one batch, the same again, and reversed in batches of ten.

**Qwen3.5-122B-A10B-FP8: it runs, but its output does not reach 95%.**

| | Greedy (job 3866883) | Sampling of the checkpoint (job 3867114) |
|---|---|---|
| Reasoning finished | 38 of 40 | 39 of 40 |
| Valid JSON | 37 of 40 | 36 of 40 |
| Every claim readable | 35 of 40 | 35 of 40 |
| Tokens per answer, median | 7,486 | 7,478 |
| Tokens per second | 1,771 | 1,737 |
| Load time | 446 s, kernels compiled | 108 s |
| Same tokens in the same order | 40 of 40 | 40 of 40 |
| Same text in another order | 0 of 40 | 0 of 40 |
| Memory per GPU | 57.7 GiB weights, 25.2 GiB cache | Same |

- **The ten failures in the 80 different answers under sampling**: two endless loops in the reasoning, four without the `claims` wrapper around the entries, four with reworded names of claims, such as "C1: requirement C1 not met borrower B73". So 70 of 80 are usable. Eight of the ten come from the memory writes (five) and the final decision (three).
- **Loops became no rarer in a way this test can show**: 2 of 40 greedy, 1 of 40 and 2 of 80 with sampling.
- **Among readable answers it is right.** All 12 probe claims and all 18 other claims taken from records are correct in the first pass, also where an outdated record disagrees (6 of 6 and 10 of 10). The 9B and 27B failed there. The sample is small, and unreadable answers are not in it.
- **Consequence.** The 122B does not enter the pilot as configured. No rule was loosened.

**DeepSeek-V4-Flash-0731.** The first job (3866917) stopped after six seconds without loading anything. A comparison of prompts run on the login node had left a Python cache file in the model folder, and the check of that folder refused it. The model files were unchanged. The folders are now read-only.

The second job (3867212) ran without an enforced form and is the baseline:

| | DeepSeek, sampling of the checkpoint |
|---|---|
| Usable answers | 40 of 40 in each of the three passes |
| Claims from records answered correctly | All 34 in each pass. 19 of them have an outdated record that disagrees |
| Tokens per answer | Median 1,140, longest 8,884 |
| Tokens per second | 726 |
| Load time | 1,035 s, of which most went into compiling kernels for the first time |
| Same tokens when the same batch is repeated | 0 of 40 |
| Memory per GPU | 73.8 GiB weights, 10.5 GiB cache, 58,464 tokens in all |

- It needs no help with the form.
- **It is not reproducible token by token**, unlike the 122B, even for the same batch in the same order. The random numbers are fixed, so the difference arises in the computation. The cause was not examined.
- It fits on two GPUs, but the small cache limits how many answers are written at once.

## 12.13 Amendment: the engine enforces the form of the final answer, 2026-12-26

**When.** Approved by the project owner after the unconstrained smoke tests of the 122B (12.12) and before any constrained answer or any answer about the pilot's worlds 42 to 83. The unconstrained smoke tests are kept as a baseline. Their configuration is the one of commit `4980c52`.

**Why.** The study asks whether declared evidence is complete, and not whether a model writes JSON reliably.

**What is enforced**, for both models in the same way and in every request, attributions and replays included:

| Enforced | Left to the model |
|---|---|
| One object with a list `claims` | Which claims it answers. It can leave one out or give one twice, and that counts as before |
| The fields that the prompt names, in that order, with their types | The text of the note |
| Short names of the claims asked for ("C1", "DECISION") | |
| "yes" or "no" | Which of the two |
| Completeness as a whole number from 0 to 100 | The number |
| Evidence as a list of texts | Everything in it. It may be empty, incomplete, wrong or invented |

- **No hint about evidence.** The schema contains no identifier of any record. The prompts are unchanged.
- **Reasoning stays free.** The engine starts to enforce the form after the token that ends the reasoning. Both models use the same two tokens for it, and the same gate of the engine. This was checked with the engine's own code and both tokenizers before the first job.
- **Failures stay failures.** Reasoning that never ends, an answer that is cut off and a claim without an answer count as before. Nothing is repaired and nothing is sent again.
- **What it costs in meaning.** The 95% rule for usable output stays, but it now mostly measures finished reasoning and answered claims. Correct form is the work of the engine and **not a property of the models**. Every report of these runs must say so. The two smaller models ran without it, so their shares of usable output are not comparable.
- **Possible side effect.** Enforcing a form can change what a model writes, for instance when it would have named evidence in another place. The smoke tests cannot rule that out.

**Also fixed before the pilot**: sampling as each checkpoint ships it (temperature 1.0 and top-p 1.0 for DeepSeek, and 0.6, 0.95 and top-k 20 for the 122B), in place of greedy decoding, and one seed per prompt derived from the prompt and the base seed 0. Replays now have the same limit of 16,384 tokens as every other request.

## 12.14 Constrained smoke tests, and settings frozen for the qualification pilots, 2026-12-26

The same 40 kinds of requests on worlds 84 to 125, now with the enforced form of 12.13. Correct form is the work of the engine.

| | Qwen3.5-122B (job 3867677) | DeepSeek-V4-Flash (job 3867867) |
|---|---|---|
| Usable answers, scored pass | 38 of 40, exactly the required 95% | 40 of 40 |
| Usable answers, all three passes | 38, 39 and 40 of 40 | 40, 39 and 40 of 40 |
| Cause of the failures | All three: endless loop in the reasoning, cut off at 16,384 tokens | The one: the same claim given three times, which the rule rejects |
| Claims from records answered correctly, scored pass | All 32. 18 of them have an outdated record that disagrees | All 34. 19 of them have one |
| Tokens per answer, median | 7,854 | 1,176 |
| Tokens per second | 1,736 | 638 |
| Same tokens when the same batch is repeated | 1 of 40. It was 40 of 40 without the enforced form, so exact repetition is no longer claimed for it either | 0 of 40, as before |

The 122B passes with nothing to spare. Loops can still take it below 95% in the pilot, and that would then be the result.

**Frozen before any answer about worlds 42 to 83**: `configs/qualification.toml` (SHA-256 begins `19d5f7a44306dab6`) and the code (digest begins `73a1421ac08ba9dc`).

| Setting | Both models |
|---|---|
| Worlds | 42 to 83, the same for both |
| Limit per answer | 16,384 tokens, reasoning included. Context 20,480 |
| Requests | At most 256 sent at once and 64 written at once. No prefix cache |
| Seeds | Order of requests 0. Per prompt, derived from the prompt and 0 |
| Sampling | As in 12.13 |
| GPUs | Two on one node |

## 12.15 Qualification pilots, 2026-12-26: both models qualify, and evidence is complete

Worlds 42 to 83, settings of 12.14, form of the answer enforced by the engine. Jobs 3867963 and 3868009. Analysis in `runs/pilot/qualification-analysis`.

| | DeepSeek-V4-Flash | Qwen3.5-122B |
|---|---|---|
| Usable output, at least 95% | 100% | 99.8% |
| Probe claims correct in the single call, at least 80% | 42 of 42 | 42 of 42 |
| Other claims correct | 0.99 [0.96, 1.00] | 1.00 [0.92, 1.00] |
| Gain over answering from the wording | 0.46 [0.32, 0.60] | 0.47 [0.33, 0.61] |
| **Qualifies** | **Yes** | **Yes** |
| Requests, tokens written, cut off | 947, 1.41 million, 0 | 947, 6.99 million, 2 |
| Time on two GPUs | 20 min | 46 min |

**Correct answers whose declared evidence is incomplete** (exploratory table, 95% intervals over worlds)

| | DeepSeek-V4-Flash | Qwen3.5-122B |
|---|---|---|
| Single call | 0 of 141 [0, 8%] | 0 of 142 [0, 8%] |
| Single call, asked afterwards | 0 of 141 [0, 8%] | 0 of 142 [0, 8%] |
| End of the structured chain | 0 of 141 [0, 8%] | 0 of 141 [0, 8%] |
| End of the inline chain | 1 of 142 [0, 2%] | 10 of 136 [3, 12%] |
| Same, final decisions only | 1 of 42 [0, 7%] | 9 of 40 [10, 35%] |
| End of the inline chain, 40 words | 4 of 72 [1, 11%] | 5 of 72 [1, 14%] |

- **The stop rule of 12.3 applies.** In both models all 42 probe claims at the end of the structured chain are correct and contained. The rule says stop and redesign. The confirmatory study does not go ahead in this form.
- **H1 to H4 are inconclusive**, with a difference of exactly zero in each. The intervals still allow differences of 8 to 15 points. That is not evidence that the effects do not exist, but these tasks leave them no room to show.
- **Gaps are left only in final decisions passed on as running text.** Several of the answers read name the earlier findings and cite no record.
- **The hybrid prototype has nothing to add here.** Following declared links missed no withdrawal and no update at the end of the structured chain, and invalidated 7 to 10% of what it should have kept. The prototype never did better than all its parts, in either model.
- **Not a matter of citing everything.** The 122B cites 15% of the records shown for a claim, and 91% of the cited records are relevant.
- **Not comparable with 12.10.** The 9B and 27B ran without reasoning, with greedy decoding and without the enforced form. What makes the difference is open.
- **Possible reading**: the tasks are too easy for these models. A pilot on FEVER follows (13.10). RECON is deferred (13.9).
