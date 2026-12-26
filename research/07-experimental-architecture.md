# 07. Minimal experimental architecture

This is a measurement instrument, not a general agent framework. It has no scheduler, no agent registry, no plug-in system and no enforcement. Phase 1B implements it, except for live inference (`08`).

## 7.1 Shape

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

## 7.2 Components

### Evidence recorder
- Append-only. Records every atom, artifact, model call, output and change event.
- **Context can only be built through the recorder.** A `ContextBuilder` accepts segments that carry their atom or artifact identifiers, and renders the prompt. There is no other route to the backend, so assumption A1 (complete recording) holds by construction inside the harness.
- Text with no identifiers (instructions, templates) is recorded as an unattributed segment. The builder rejects an unattributed segment that contains a rendered evidence line.

### Context tracker
- Computes `Obs(d)` from the recorded calls and `Obs*(d)` by closure through memories and handoffs.
- Offers two granularities, record and cell. It performs no filtering. Content screening is a policy, not part of tracking.

### Claim and evidence schema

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
- `proposition` comes from the world's vocabulary. A name is the short name or an exact copy of the question line, which is recorded as `normalized`. Any other is kept as `unmapped` and counted.
- `completeness` is the agent's own confidence, from 0 to 100, that the listed evidence is enough. It lets us measure calibration (S2).
- Identifiers shown to the agent are random strings, fixed within a world. Evidence order is random per world and the same across arms, so position and naming carry no hint.
- In the inline condition the model writes identifiers in its text, and an exact matcher reads them back.

### Persistent dependency graph
- One append-only SQLite file per run. Tables: `units`, `calls`, `artifacts`, `links`. Worlds and events are regenerated from the seed.
- Observed links follow from the calls. Written links have a kind, `declared` or `attributed`. Kinds are never merged, because the study is about their disagreement.
- Declared identifiers that were never observed are stored and flagged, not discarded.
- **Required dependencies are not in this database.** They stay in the sealed oracle file.

### Ground-truth oracle
- Evaluates rules exactly and enumerates `𝓔(d)`.
- Two implementations in the harness: a symbolic one on the rule tree, and brute-force enumeration with number ranges reduced to their ends. A world is admitted only if both agree. The test suite adds a third, separately written one over full domains.
- Agent-facing modules may not import the oracle. A test enforces this on the import graph, and another checks that role tags, support sets and rule-view contents never appear in a prompt. The rule reaches the agent only as the policy text.

### Model backend

```python
class Backend(Protocol):
    info: BackendInfo
    def complete_batch(self, requests: Sequence[Request]) -> list[Response]: ...
```

- **Batched by design.** Chains advance in lockstep and each step is submitted as one batch, which suits an offline engine such as vLLM.
- `BackendInfo` holds the exact checkpoint and revision, tokenizer revision, engine and version, precision and quantization. `Decoding` holds temperature, top-p, seed, output limit and output mode.
- **Cache key**: a hash of the prompt, `BackendInfo` and `Decoding`. Any change to one of them is a cache miss, so responses are never reused across settings.
- **Structured output** is a recorded mode (`free` or `json_schema`). Truncated and invalid outputs are kept as they are. Nothing is repaired or retried.
- **Resuming**: every response is written to an append-only store as it arrives. Restarting an unfinished run with the same configuration continues from it. Finished runs are never overwritten.
- **Sharding**: work is split by world, deterministically, and stores can be merged, so a SLURM array can run shards independently. The command line does not start shards yet.
- **Replays** are in the response store and the harm table, not in the trace store.
- **Accounting**: input, cached input and generated tokens, wall time, GPU count and derived GPU-hours, per request and per campaign.

| Backend | Status |
|---|---|
| `ScriptedAgent`: agents with known faults | Phase 1B |
| `CachedBackend`: serves stored responses, fails on a miss | Phase 1B |
| Local engine on DeltaAI | Interface only. Not implemented, not installed |

There is no backend for hosted services, and none is planned.

### Evaluation harness
- Runs one fixed pipeline with fixed roles (see `04-benchmark-design.md`): claim, remember, hand off, decide, act.
- Actions change only an in-memory table. There are no external side effects.
- A failed or unparseable response is an outcome, never retried. Only a crashed job is resumed.

### Tracking policies
`policy(trace, event) -> set[artifact_id]`. Pure, deterministic and unable to read oracle labels. The rule-based policies receive a *rule view* that the experiment deliberately restricts (complete, partial or none), as Proposition 4 requires. A separate module builds the views, so policies never touch the oracle.

## 7.3 Reproducibility

- **Configuration**: one TOML file per experiment. Its hash, the git commit, the generator version and the prompt hashes go into the run manifest.
- **Seeds**: separate streams for world structure, surface text, ordering and identifier shuffling, so one can vary while others are fixed.
- **Determinism**: worlds and all offline analysis must be byte-identical across runs. Batched inference is not guaranteed to be bit-identical even with greedy decoding, so reproducibility of model behaviour rests on the released cache.
- **Splits**: development worlds and confirmatory worlds use disjoint seed ranges and disjoint surface templates. Confirmatory oracle labels are not opened until the analysis code is frozen.
- **Storage**: traces are written once. Derived tables can always be rebuilt from them.

## 7.4 Isolation

- All work stays in this repository and its own `.venv`.
- Python standard library, plus `numpy` for resampling and `pytest` for tests. No services, daemons, containers or system packages.
- No code, data, configuration or credentials are shared with the Lineage repositories.

## 7.5 Deliberately left out

| Left out | Reason |
|---|---|
| General agent orchestration, adapters, tool plug-ins | Not needed to answer the research questions |
| Hybrid enforcement | Its design should follow from the measurements |
| Vector retrieval | Retrieval misses would be confounded with declaration misses. Retrieval is replaced by controlled selection |
| LLM judge for primary endpoints | Ground truth is deterministic |
| Web interface, dashboards | No research value at this stage |

The package is named `vfstudy`, so the `veriflow` name stays free for a later system.
