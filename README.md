# Veriflow

**When an AI agent says which evidence its conclusions rest on, is that enough to know what to withdraw when the evidence changes?**

Veriflow is a research project that measures this. Suppose a record is corrected or a source is withdrawn. Every stored claim and decision that depended on it should be revisited, and the rest should be left alone.

- Tracking everything an agent *saw* is safe but discards too much.
- Tracking what the agent *said it relied on* is precise, but only if the agent said enough.

We measure whether it does, which kinds of evidence get left out, and what happens to the links as claims pass through memory and handoffs.

## Status

| Part | State |
|---|---|
| Research specification | Written and independently reviewed |
| Measurement harness (`vfstudy/`) | Built and tested offline with scripted agents. See the [validation report](research/11-harness-validation.md) |
| Backend for open-weight models | Built and tested with a fake engine. Installed on DeltaAI with both checkpoints verified. No model has been loaded. See the [deployment guide](deltaai/README.md) |
| Pilot with real models | Prepared in the [pilot proposal](research/12-deltaai-pilot-proposal.md). Not started |
| External benchmarks (FEVER and RECON, both adapted) | [Planned](research/13-external-benchmark-plan.md). Not implemented |
| Confirmatory study | Not started |
| Hybrid tracking system | Not designed. It depends on what the measurements show |

**There are no empirical results yet.** Scripted agents have known faults and are used to check that the instrument recovers them. They say nothing about language models.

An earlier version of this README described a general multi-agent framework. That is not what this repository contains.

## How it works

1. A seeded generator writes small fictional cases: records, a policy, and yes/no questions. Because the rule is known, so is every minimal set of records that would justify each answer.
2. An agent answers and lists its evidence, in one step or across memory writes, a handoff and a decision. Everything it was shown and everything it declared is recorded.
3. A scorer compares the declared evidence with the exact ground truth.
4. Revocation policies are replayed on the same frozen traces, for every possible withdrawal and a wide range of updates.

Ground truth never comes from a language model. Experimental inference will use only open-weight models hosted on DeltaAI, with no paid or proprietary services.

## Running it

Needs Python 3.12 or later, `numpy` and `pytest`.

```bash
python -m venv .venv && .venv/bin/pip install numpy pytest

scripts/test.sh                                                          # all tests, several files at a time
.venv/bin/python -m vfstudy.run --config configs/scripted.toml --out runs/scripted
.venv/bin/python -m vfstudy.run --config configs/pilot.toml --dry-run    # counts requests, runs nothing
```

Real models run only inside a SLURM job on DeltaAI, in two steps: collect answers on a GPU, then analyse them anywhere. [`deltaai/README.md`](deltaai/README.md) explains both. Outside a job, the program refuses to load a model.

## Where to read more

| | |
|---|---|
| [Research direction](research/00-research-direction.md) | Start here |
| [Related work and novelty](research/01-related-work-and-novelty.md) | What is already known, and what is not claimed |
| [Definitions](research/02-formal-problem-definition.md), [hypotheses](research/03-research-questions-and-hypotheses.md) | What is measured and what would count as an answer |
| [Benchmark](research/04-benchmark-design.md), [evaluation](research/05-evaluation-methodology.md), [baselines](research/06-baselines.md) | How it is measured |
| [Pilot](research/12-deltaai-pilot-proposal.md), [external benchmarks](research/13-external-benchmark-plan.md) | What comes next |
| [Threats to validity](research/09-threats-to-validity.md) | What could be wrong |
| [Everything in one file](research/00-consolidated.md) | |
