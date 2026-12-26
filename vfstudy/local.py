"""Runs an open-weight model with vLLM's offline interface, inside a SLURM allocation and nowhere else.

This is the only module that touches an inference engine, a tokenizer or environment variables. There is no
server, no download and no remote service. The engine is imported only after `require_allocation` has passed.
Output is recorded as it came and never edited: extra text and cut-off answers reach the parser. A model that reasons
first is split at the token that ends its reasoning. Only what follows is its answer. The raw output keeps both.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import time
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Mapping, Sequence

from .backend import BackendInfo, Request, Response

# These must be "1": no downloads, no telemetry, and the engine looks for corrupted numbers. By default it does not.
REQUIRED = ("HF_HUB_OFFLINE", "VLLM_NO_USAGE_STATS", "VLLM_COMPUTE_NANS_IN_LOGITS")
MODES = ("VLLM_ENABLE_V1_MULTIPROCESSING", "VLLM_BATCH_INVARIANT")     # change how requests are scheduled, so they are recorded


class NotAllocated(RuntimeError):
    pass


@dataclass(frozen=True)
class LocalModel:
    checkpoint: str
    revision: str                                 # full commit hash. A branch name can move
    gpus: int = 1
    dtype: str = "bfloat16"                       # of whatever the checkpoint does not store in another format
    quantization: str = "none"                    # as the checkpoint is stored. Only a record: the engine reads it from there
    max_model_len: int = 8192
    template: Mapping[str, object] = field(default_factory=lambda: {"enable_thinking": False})
    prompt_ends_with: str = ""                    # refuse prompts that end otherwise, since reasoning would be on
    reasoning_ends_with: str = ""                 # the token that ends the reasoning. "": the model does not reason
    tokenizer: str = ""                           # "deepseek_v4": the checkpoint has an encoder in place of a template
    stop_token_ids: tuple[int, ...] = ()          # stated here, because the two sizes ship different defaults
    sampling: Mapping[str, object] = field(default_factory=dict)   # temperature, top_p, top_k. Part of every request. Empty: greedy
    engine: Mapping[str, object] = field(default_factory=dict)     # further engine arguments, recorded with every answer

    def __post_init__(self):
        if not re.fullmatch(r"[0-9a-f]{40}", self.revision):
            raise ValueError(f"{self.checkpoint}: the revision must be a full commit hash")
        if self.gpus < 1:
            raise ValueError("at least one GPU is needed")
        if self.tokenizer not in ("", "deepseek_v4"):
            raise ValueError(f"unknown tokenizer {self.tokenizer}")
        if set(self.sampling) - {"temperature", "top_p", "top_k"}:
            raise ValueError(f"unknown sampling settings {sorted(self.sampling)}")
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
    for name in REQUIRED:
        if env.get(name) != "1":
            raise NotAllocated(f"{name}=1 must be set")


def _files(folder: Path) -> dict:
    """Size and time of every file. `.cache` is where the download tool keeps its notes."""
    found = [p for p in folder.rglob("*") if p.is_file() and ".cache" not in p.relative_to(folder).parts]
    return {str(p.relative_to(folder)): [p.stat().st_size, p.stat().st_mtime_ns] for p in found}


def _mark(folder: Path) -> Path:
    return folder.with_name(folder.name + ".checked.json")


def mark_checked(folder: Path) -> None:
    """Called by `preflight` once every file matches the list of checksums."""
    _mark(folder).write_text(json.dumps(_files(folder), sort_keys=True))


def require_checked(folder: Path) -> None:
    """The name of a folder proves nothing about its content, and reading 56 GB again would waste GPU time."""
    if not _mark(folder).exists():
        raise FileNotFoundError(f"{folder} was never checked: run vfstudy.preflight first")
    if json.loads(_mark(folder).read_text()) != _files(folder):
        raise FileNotFoundError(f"files in {folder} have changed since they were checked: run vfstudy.preflight again")


def _packages() -> dict:
    out = {}
    for name in ("torch", "transformers", "flashinfer-python", "flashinfer-cubin", "xgrammar"):     # flashinfer holds GPU kernels, xgrammar enforces the form
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "unknown"
    return out


def _environment(given: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if given is None else given


def session(env: Mapping[str, str] | None = None) -> dict:
    """Where this process runs. Only these names are read."""
    env, driver = _environment(env), Path("/proc/driver/nvidia/version")
    return {"driver": driver.read_text().splitlines()[0] if driver.exists() else "unknown"} | {k: env[k] for k in ("SLURM_JOB_ID", "SLURMD_NODENAME", "SLURM_JOB_PARTITION", "SLURM_JOB_NUM_NODES") if k in env}


def load_tokenizer(folder: Path, model: LocalModel | None = None):
    if model is not None and model.tokenizer == "deepseek_v4":
        from vllm.tokenizers.deepseek_v4 import DeepseekV4Tokenizer
        return DeepseekV4Tokenizer.from_pretrained(str(folder), local_files_only=True)
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(str(folder), local_files_only=True, trust_remote_code=False)


def rendered(tokenizer, model: LocalModel, prompt: str) -> tuple[str, list[int]]:
    """The exact text and token ids the model receives."""
    text = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                         add_generation_prompt=True, **model.template)
    if not text.endswith(model.prompt_ends_with):
        raise ValueError(f"the prompt does not end with {model.prompt_ends_with!r}: is reasoning set as intended?")
    return text, list(tokenizer.encode(text, add_special_tokens=False))


def _one_token(tokenizer, text: str) -> int:
    ids = list(tokenizer.encode(text, add_special_tokens=False))
    if len(ids) != 1:
        raise ValueError(f"{text!r} is not one token of this model")
    return ids[0]


def seed_for(r: Request) -> int:
    """With one seed for all requests, they would share their random numbers and worlds would not be independent."""
    if r.decoding.temperature == 0:
        return r.decoding.seed
    return int.from_bytes(hashlib.sha256(f"{r.decoding.seed}|{r.prompt}".encode()).digest()[:4]) >> 1


class LocalBackend:
    def __init__(self, engine, tokenizer, sampling_params, model: LocalModel, engine_version: str, load_seconds: float = 0.0,
                 modes: Mapping[str, str] = {}, packages: Mapping[str, str] = {}, effective: Mapping[str, object] = {}, constraint=None):
        self.constraint = constraint                   # makes the engine enforce a schema on what follows the reasoning
        self.engine, self.tokenizer, self.sampling_params, self.model = engine, tokenizer, sampling_params, model
        self.gpus, self.load_seconds, self.effective = model.gpus, load_seconds, dict(effective)
        self.reasoning_end = _one_token(tokenizer, model.reasoning_ends_with) if model.reasoning_ends_with else None
        how = tokenizer.chat_template or rendered(tokenizer, model, "x")[0]          # an encoder is known by what it writes
        template = json.dumps([how, dict(model.template)], sort_keys=True)
        self.info = BackendInfo(
            model.checkpoint, model.revision, model.revision, "vllm", engine_version, model.dtype, model.quantization,
            template=hashlib.sha256(template.encode()).hexdigest(), settings=json.dumps(
                {**model.engine_args(), **({"reasoning_ends_with": model.reasoning_ends_with} if model.reasoning_ends_with else {}), "stop_token_ids": model.stop_token_ids, "modes": dict(modes),
                 "packages": dict(packages)}, sort_keys=True))

    def complete_batch(self, requests: Sequence[Request]) -> list[Response]:
        inputs, params = [], []
        for r in requests:
            d = r.decoding
            if d.output_mode not in ("free", "json_schema") or (d.output_mode == "json_schema") != bool(d.schema):
                raise ValueError(f"output_mode {d.output_mode} is not supported, or does not fit the schema")
            form = {}
            if d.schema:
                config = self.model.engine.get("structured_outputs_config", {})
                if self.constraint is None or self.reasoning_end is not None and not config.get("reasoning_parser"):
                    raise ValueError("output_mode json_schema: the engine is not set up to leave the reasoning free")
                form = {"structured_outputs": self.constraint(json=d.schema)}
            text, ids = rendered(self.tokenizer, self.model, r.prompt)
            if len(ids) + d.max_tokens > self.model.max_model_len:
                raise ValueError(f"a prompt of {len(ids)} tokens with {d.max_tokens} to generate does not fit {self.model.max_model_len}")
            inputs.append((text, ids))
            params.append(self.sampling_params(temperature=d.temperature, top_p=d.top_p, top_k=d.top_k, seed=seed_for(r),
                                               max_tokens=d.max_tokens, repetition_penalty=1.0,
                                               stop_token_ids=list(self.model.stop_token_ids), **form))
        outputs = self.engine.generate([{"prompt_token_ids": ids} for _, ids in inputs], params, use_tqdm=False)
        return [self._response(*i, o) for i, o in zip(inputs, outputs, strict=True)]

    def _response(self, sent: str, sent_ids: list[int], output) -> Response:
        if list(output.prompt_token_ids) != sent_ids:
            raise RuntimeError("the engine returned the answer to another prompt")
        o, = output.outputs
        ids, m = list(o.token_ids), output.metrics
        sound = o.finish_reason in ("stop", "length") and not (m and m.is_corrupted)
        text, more = o.text, {}
        if self.reasoning_end is not None:
            closed = self.reasoning_end in ids
            n = ids.index(self.reasoning_end) + 1 if closed else len(ids)
            text = self.tokenizer.decode(ids[n:], skip_special_tokens=True)          # nothing if the reasoning never ended
            more = {"reasoning_tokens": n, "reasoning_closed": closed}
        return Response(
            text, o.finish_reason if sound else "error",
            prompt_tokens=len(sent_ids), cached_prompt_tokens=output.num_cached_tokens or 0, generated_tokens=len(ids),
            detail={"sent": sent, "sent_ids": sent_ids, "raw": self.tokenizer.decode(ids, skip_special_tokens=False),
                    "ids": ids, "finish_reason": o.finish_reason, "stop_reason": o.stop_reason,
                    "preemptions": m.num_preemptions if m else None, "corruption_checked": m is not None, **more})


EFFECTIVE = {"scheduler_config": ("max_num_seqs", "max_num_batched_tokens", "max_num_scheduled_tokens", "enable_chunked_prefill",
                                  "policy", "async_scheduling", "long_prefill_token_threshold"),
             "cache_config": ("block_size", "mamba_block_size", "num_gpu_blocks", "enable_prefix_caching", "cache_dtype"),
             "compilation_config": ("mode", "cudagraph_mode", "cudagraph_capture_sizes", "use_breakable_cudagraph"),
             "kernel_config": ("enable_flashinfer_autotune",), "attention_config": ("backend",), "model_config": ("seed", "enforce_eager")}


def effective(engine) -> dict:
    """What the engine decided for itself and what shapes its batches. Kept in the log and not part of a request's key."""
    c = getattr(getattr(engine, "llm_engine", None), "vllm_config", None)
    plain = lambda x: x if x is None or isinstance(x, (bool, int, float, str)) else [plain(i) for i in x] if isinstance(x, (list, tuple)) else str(x)
    return {part: {k: plain(getattr(getattr(c, part, None), k, "unknown")) for k in names} for part, names in EFFECTIVE.items()}


def load(model: LocalModel, root: Path | str, env: Mapping[str, str] | None = None, host: str | None = None) -> LocalBackend:
    env = _environment(env)
    require_allocation(env, platform.node() if host is None else host)
    folder = model_folder(root, model)
    if not (folder / "config.json").exists():
        raise FileNotFoundError(f"no checkpoint in {folder}")
    require_checked(folder)
    start = time.monotonic()
    import vllm
    tokenizer = load_tokenizer(folder, model)
    engine, constraint = vllm.LLM(model=str(folder), **model.engine_args()), None
    if "structured_outputs_config" in model.engine:
        from vllm.sampling_params import StructuredOutputsParams as constraint
    return LocalBackend(engine, tokenizer, vllm.SamplingParams, model, vllm.__version__, time.monotonic() - start,
                        {k: env[k] for k in MODES if k in env}, _packages(), effective(engine), constraint)
