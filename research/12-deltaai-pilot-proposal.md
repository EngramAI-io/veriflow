# 12. Proposed preliminary pilot on DeltaAI

**Status: a proposal. Nothing has been installed, submitted or run.** It needs its own authorization. The configuration is `configs/pilot.toml`. It can be counted offline and cannot be run, because there is no live backend yet.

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

Both models together need about 1,970 requests, and at most 2,226. Replays depend on what the agents declare, so the example uses a scripted agent with moderate omissions. Token counts are unknown, because no tokenizer is installed. Measuring them is one purpose of the pilot.

## 12.3 Rules fixed in advance

- **A model qualifies** if at least 95% of its calls give usable output, at least 80% of its probe claims are correct in the one-call condition, and the 95% interval for its *other* claims there lies wholly above one half. The 80% is the usable share assumed in the sample-size plan. The third condition is needed because the probe is always true, so a model that says yes to everything would pass the second. None depends on containment.
- **Stop and redesign** if, for both models, at least 38 of 42 probe claims at the end of the structured chain are correct and at most one correct claim is not contained.
- **Cases are guessable** if, without any records, the 95% interval for correct answers to claims other than the probe lies wholly above one half. Then the cases need changing first.
- **Length budget**: keep 25 words unless more than 5% of entries exceed it or answers are cut off. Containment is reported at both budgets and does not decide the choice.
- **Wording**: keep the main wording unless it fails to parse. If paraphrases move containment by more than 10 points, the design needs rethinking before any confirmatory run.
- Everything above is settled before any output is read. Changes after that are listed as changes.

## 12.4 Candidate models

Not decided. Facts were read from model cards on 2026-12-26 and need checking again before use, along with each exact revision.

| Candidate | Weights | Licence | GPUs | Why |
|---|---|---|---|---|
| Qwen/Qwen3.5-27B and Qwen/Qwen3.5-9B | 55.6 GB, 19.3 GB | Apache-2.0 | 1 each | **Proposed pair.** Same generation, both fit one GPU, reasoning can be switched off |
| google/gemma-4-31B-it and google/gemma-4-12B-it | 62.5 GB (31B) | Apache-2.0 (31B) | 1 each | Alternative pair. May emit an empty reasoning block, which must be recorded and stripped by a stated rule |
| mistralai/Ministral-3-14B-Instruct-2512 | 15.7 GB | Apache-2.0 | 1 | Third family for the confirmatory run |
| meta-llama/Llama-3.3-70B-Instruct | 141 GB | Gated | 2 | Larger model. Needs licence acceptance by a person |
| deepseek-ai/DeepSeek-V4-Flash | 159.6 GB | MIT | 2 | Only current DeepSeek model that fits a node |

Weights near 60 GB leave roughly 30 GB of a 96 GB GPU for cached context, which should be ample for prompts of this length. The pilot confirms it.

## 12.5 Resources

DeltaAI nodes have four GH200 modules, each an H100 GPU with 96 GB and a 72-core ARM processor. One service unit is one module for one hour. (User guide, read 2026-12-26.)

- **Request**: one module per model, one job each, on partition `ghx4`.
- **Ceiling**: 2 hours per job, so at most **4 service units** for the two main jobs. One more hour for a smoke test of 20 requests brings the ceiling to **5**. This is a cap on what may be spent and not an estimate of what is needed.
- **Estimate afterwards**:

`GPU-hours = GPUs × (uncached input tokens / prefill rate + generated tokens / decode rate + load time) / 3600`

The rates are unknown until measured. Every response is stored as it arrives, so a job that hits its limit resumes without repeating work.

## 12.6 What must be built and settled first

1. **A local backend** implementing `Backend.complete_batch` around an offline engine, tested against the same contract tests as the scripted one. No server, no open port.
2. **An environment** that works on ARM with the installed CUDA version. Current vLLM builds may expect a newer CUDA than the PyTorch module provides, so a container is the likelier route. Two reported GH200 issues (vLLM #49158, #37096) need reading.
3. **Pinned versions**: checkpoint revision, tokenizer revision, engine version, precision. The harness already records them with each response.
4. **Model files downloaded in advance** to project storage. Network access from compute nodes was not verified, and the run should not need it.
5. **Reasoning output off**, checked on the raw text and not only on the setting. The parser rejects text with two answers in it, so a draft inside a reasoning block must be removed by a stated rule before parsing, and the raw text kept.
6. **Chat formatting** applied by the model's own template, with the formatted text stored.
7. **Batch effects**: a repeat of 20 requests in another order shows how often greedy answers differ.

### Job outline, not submitted

```bash
#SBATCH --partition=ghx4 --nodes=1 --gpus-per-node=1 --cpus-per-task=16 --mem=100G --time=02:00:00
# container and module names to be settled in step 2
python -m vfstudy.run --config configs/pilot.toml --model larger --out "$PROJECT/pilot/larger"
```

`--model` does not exist yet. It comes with the backend, so that the two jobs are independent.

## 12.7 What it cannot show

- With 42 worlds, a rate near 0.8 has a 95% interval of about ±12 points per model. That is enough for planning and not for claims.
- Two models of one family say little about others.
- Its worlds and wordings may be used to improve the design. That is why confirmatory worlds are separate.
