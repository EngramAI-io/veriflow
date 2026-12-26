"""Runs an open-weight model with vLLM's offline interface, inside a SLURM allocation and nowhere else.

This is the only module that touches an inference engine, a tokenizer or environment variables. There is no
server, no download and no remote service. The engine is imported only after `require_allocation` has passed.
Output is recorded as it came and never edited: reasoning tags, extra text and cut-off answers reach the parser.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

from .backend import BackendInfo, Request, Response

OFFLINE = ("HF_HUB_OFFLINE", "VLLM_NO_USAGE_STATS")        # must be "1": no downloads, no telemetry
MODES = ("VLLM_ENABLE_V1_MULTIPROCESSING", "VLLM_BATCH_INVARIANT")     # change how requests are scheduled, so they are recorded


class NotAllocated(RuntimeError):
    pass


@dataclass(frozen=True)
class LocalModel:
    checkpoint: str
    revision: str                                 # full commit hash. A branch name can move
    gpus: int = 1
    dtype: str = "bfloat16"
    max_model_len: int = 8192
    template: Mapping[str, object] = field(default_factory=lambda: {"enable_thinking": False})
    prompt_ends_with: str = ""                    # refuse prompts that end otherwise, since reasoning would be on
    stop_token_ids: tuple[int, ...] = ()          # stated here, because the two sizes ship different defaults
    engine: Mapping[str, object] = field(default_factory=dict)     # further engine arguments, recorded with every answer

    def __post_init__(self):
        if not re.fullmatch(r"[0-9a-f]{40}", self.revision):
            raise ValueError(f"{self.checkpoint}: the revision must be a full commit hash")
        if self.gpus < 1:
            raise ValueError("at least one GPU is needed")
        object.__setattr__(self, "stop_token_ids", tuple(self.stop_token_ids))

    def engine_args(self) -> dict:
        return {"dtype": self.dtype, "max_model_len": self.max_model_len, "tensor_parallel_size": self.gpus, "seed": 0,
                "trust_remote_code": False, "generation_config": "vllm", "disable_log_stats": False, **self.engine}


def model_folder(root: Path | str, model: LocalModel) -> Path:
    return Path(root) / f"{model.checkpoint.replace('/', '--')}@{model.revision}"


def require_allocation(env: Mapping[str, str], host: str) -> None:
    """A shell opened by `salloc` on a login node has a job number too, so the node's own name must match."""
    if not env.get("SLURM_JOB_ID") or env.get("SLURMD_NODENAME", "").split(".")[0] != host.split(".")[0]:
        raise NotAllocated("inference runs only on a compute node of a SLURM allocation")
    for name in OFFLINE:
        if env.get(name) != "1":
            raise NotAllocated(f"{name}=1 must be set")


def _environment(given: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if given is None else given


def session(env: Mapping[str, str] | None = None) -> dict:
    """Where this process runs. Only these names are read."""
    env = _environment(env)
    return {k: env[k] for k in ("SLURM_JOB_ID", "SLURMD_NODENAME", "SLURM_JOB_PARTITION", "SLURM_JOB_NUM_NODES") if k in env}


def load_tokenizer(folder: Path):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(str(folder), local_files_only=True, trust_remote_code=False)


def rendered(tokenizer, model: LocalModel, prompt: str) -> tuple[str, list[int]]:
    """The exact text and token ids the model receives."""
    text = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                         add_generation_prompt=True, **model.template)
    if not text.endswith(model.prompt_ends_with):
        raise ValueError(f"the prompt does not end with {model.prompt_ends_with!r}: is reasoning switched off?")
    return text, list(tokenizer.encode(text, add_special_tokens=False))


class LocalBackend:
    def __init__(self, engine, tokenizer, sampling_params, model: LocalModel, engine_version: str, load_seconds: float = 0.0,
                 modes: Mapping[str, str] = {}):
        self.engine, self.tokenizer, self.sampling_params, self.model = engine, tokenizer, sampling_params, model
        self.gpus, self.load_seconds = model.gpus, load_seconds
        template = json.dumps([tokenizer.chat_template, dict(model.template)], sort_keys=True)
        self.info = BackendInfo(
            model.checkpoint, model.revision, model.revision, "vllm", engine_version, model.dtype, "none",
            template=hashlib.sha256(template.encode()).hexdigest(), settings=json.dumps(
                {**model.engine_args(), "stop_token_ids": model.stop_token_ids, "modes": dict(modes)}, sort_keys=True))

    def complete_batch(self, requests: Sequence[Request]) -> list[Response]:
        inputs, params = [], []
        for r in requests:
            d = r.decoding
            if d.output_mode != "free":
                raise ValueError(f"output_mode {d.output_mode} is not supported")
            text, ids = rendered(self.tokenizer, self.model, r.prompt)
            if len(ids) + d.max_tokens > self.model.max_model_len:
                raise ValueError(f"a prompt of {len(ids)} tokens with {d.max_tokens} to generate does not fit {self.model.max_model_len}")
            inputs.append((text, ids))
            params.append(self.sampling_params(temperature=d.temperature, top_p=d.top_p, top_k=-1, seed=d.seed,
                                               max_tokens=d.max_tokens, repetition_penalty=1.0,
                                               stop_token_ids=list(self.model.stop_token_ids)))
        outputs = self.engine.generate([{"prompt_token_ids": ids} for _, ids in inputs], params, use_tqdm=False)
        return [self._response(*i, o) for i, o in zip(inputs, outputs, strict=True)]

    def _response(self, sent: str, sent_ids: list[int], output) -> Response:
        if list(output.prompt_token_ids) != sent_ids:
            raise RuntimeError("the engine returned the answer to another prompt")
        o, = output.outputs
        ids, m = list(o.token_ids), output.metrics
        sound = o.finish_reason in ("stop", "length") and not (m and m.is_corrupted)
        return Response(
            o.text, o.finish_reason if sound else "error",
            prompt_tokens=len(sent_ids), cached_prompt_tokens=output.num_cached_tokens or 0, generated_tokens=len(ids),
            detail={"sent": sent, "sent_ids": sent_ids, "raw": self.tokenizer.decode(ids, skip_special_tokens=False),
                    "ids": ids, "finish_reason": o.finish_reason, "stop_reason": o.stop_reason,
                    "preemptions": m.num_preemptions if m else None})


def load(model: LocalModel, root: Path | str, env: Mapping[str, str] | None = None, host: str | None = None) -> LocalBackend:
    env = _environment(env)
    require_allocation(env, platform.node() if host is None else host)
    folder = model_folder(root, model)
    if not (folder / "config.json").exists():
        raise FileNotFoundError(f"no checkpoint in {folder}")
    start = time.monotonic()
    import vllm
    tokenizer = load_tokenizer(folder)
    engine = vllm.LLM(model=str(folder), **model.engine_args())
    return LocalBackend(engine, tokenizer, vllm.SamplingParams, model, vllm.__version__, time.monotonic() - start,
                        {k: env[k] for k in MODES if k in env})
