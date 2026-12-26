# 00. Research direction

**Status, 2026-12-26: the pilots do not support this direction. Section 14 recommends abandoning it. The text below is the original plan.**

## In one paragraph

When a source is withdrawn or corrected, an agent system has to decide which stored claims and decisions fall with it. Tracking everything an agent *saw* is safe but discards too much. Tracking what the agent *said it relied on* is precise, but only if the agent said enough. This project measures whether it does: whether links declared by the acting agent contain a sufficient set of evidence, which kinds of evidence are left out, and how that changes as claims pass through memory and handoffs. Only if those measurements justify it will we build a hybrid mechanism.

## What changed from the original question

| Original | Now | Why |
|---|---|---|
| How complete are declared links? | Do they contain a *sufficient support set*? | High omission can be harmless. Chae et al. (2611.35443) found link recall of 0.69 with near-perfect repair |
| Can combining the three signals make revocation precise and safe? | Can *partial* rules reveal harmful omissions without constant false alarms? | Complete rules make declared links redundant. With no rules, omissions are undetectable (`02`, Propositions 3 and 4) |
| Novel mechanism | Matched measurement study first | Most pairs of the hybrid's parts already exist (`01`) |

## Contributions we aim for

1. A measurement, with an established metric, of self-declared support against exact, independent ground truth with joint and alternative evidence, by evidence role and by transformation.
2. A matched comparison of context tracking, screening, declared links, attribution, rules and re-reading on identical traces.
3. A released generator, oracle and trace set.
4. Conditional on the results: a hybrid tracker, evaluated where it could plausibly help and where it should not.

## Two studies

- **Study 1, measurement.** The subject of this specification.
- **Study 2, hybrid system.** Starts only if declared links prove incomplete *and* an offline prototype beats each of its parts under imperfect rules (`03`, section 3.6).

## Relation to the repository README

The README originally described a general multi-agent framework. That is not this project. It has been revised to describe the measurement study and its actual status.

## Principles

- Ground truth never comes from a language model.
- All experimental inference uses open-weight models hosted on DeltaAI. No paid or proprietary services.
- An interval that includes zero is inconclusive, not a refutation.
- Negative results are planned for and reported (`03`, section 3.5).
- Conditions where our own approach should lose are part of the design (`04`, section 4.10).
- Verified findings, assumptions, hypotheses and open questions are labelled.
- Veriflow stays separate from the Lineage repositories, environment and services.

## Publication

Suitable venues include ML and NLP conferences with evaluation or benchmark tracks, and data-management venues for the provenance angle. Deadlines were not checked. The field is moving quickly, so a workshop paper or preprint of Study 1 would reduce the risk of being overtaken.

## Reading order

`01` novelty, `02` definitions, `03` hypotheses, `04` benchmark, `05` evaluation, `06` baselines, `07` architecture, `08` what Phase 1B built, `09` threats, `10` open questions, `11` harness validation report, `12` pilot proposal. `00-consolidated.md` holds everything in one file.
