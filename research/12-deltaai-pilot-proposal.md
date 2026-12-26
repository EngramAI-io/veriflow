# 12. Proposed preliminary pilot on DeltaAI

**Status: prepared, not run.** No model has been loaded and no job submitted. Running it needs its own authorization. The configuration is `configs/pilot.toml`.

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
| Smoke test, both models, `ghx4-interactive` at double cost | 1 | 1 h | 2 |
| Pilot, 27B | 1 | 2 h | 2 |
| Pilot, 9B | 1 | 2 h | 2 |
| **Total of the limits** | | | **6** |

**Is the limit realistic? Yes by calculation. It has not been measured.** At most 1,113 requests per model are sent.
- *Worst case.* If every answer ran to the 1,500-token limit, the 27B would generate 1.67 million tokens. The only published speed we found for a similar model (Qwen3.8-27B, H100 with 80 GB, 8 requests at once, a vendor blog) is 307 tokens per second, which gives about 1.5 hours before loading time. That still fits the 2 hours.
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

Requests beyond that wait inside the engine, so a batch of 256 is safe but not fully parallel for the 27B.

The limits add up to 6, but **no more than 5 may be used**. The second pilot job is accepted only if the earlier jobs ended early enough. A job counts with its full limit until it ends, and then with its real time. A repeated job therefore fits only if earlier jobs ended early enough. `submit.sh` and the job itself both check this. The smoke test measures speed before the larger jobs start. We do not ask for more now.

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
| Job scripts | Accepted by `sbatch --test-only`. **Never submitted** |
| Loading a model, speed, effect of batching on greedy answers | Unknown. Measured by the smoke test |

**Found on the machine and fixed**: the ready-made GPU kernels were missing from the setup, a compiler wrapper in the user's directory would have been used in the job, and the suggested Python module brought its own PyTorch and CUDA settings (`deltaai/README.md`, step 3a).

**Queue.** On 2026-12-26 about 3,900 jobs were waiting in `ghx4`, and the scheduler's estimate for our jobs was 6 January 2027. Such estimates are often too late, because short jobs fill gaps. The interactive partition starts sooner but costs double, which the limit of 5 would not cover for all three jobs.

The guide is `deltaai/README.md`, and `deltaai/HANDOFF.md` is the prompt for the session that runs there.

**Reasoning text.** An earlier version of this section planned to remove drafts inside a reasoning block by a stated rule. We now remove nothing. If tags appear, the setting has failed and the smoke test says so.

## 12.7 What it cannot show

- With 42 worlds, a rate near 0.8 has a 95% interval of about ±12 points per model. That is enough for planning and not for claims.
- Two models of one family say little about others.
- Its worlds and wordings may be used to improve the design. That is why confirmatory worlds are separate.
