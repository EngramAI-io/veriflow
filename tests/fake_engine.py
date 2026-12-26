"""Stands in for vLLM: same call shape, no model. Answers come from a table of prompt -> text."""
from dataclasses import dataclass, field
from types import SimpleNamespace

OPEN, CLOSE = "<|im_start|>user\n", "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
END = 0                                         # id of the end token


class Tokenizer:
    """One id per character. The template writes an empty reasoning block when reasoning is off."""
    chat_template = "fake template"

    def apply_chat_template(self, messages, tokenize, add_generation_prompt, enable_thinking=True):
        assert tokenize is False and add_generation_prompt is True and [m["role"] for m in messages] == ["user"]
        return OPEN + messages[0]["content"] + (CLOSE if not enable_thinking else CLOSE.split("<think>")[0])

    def encode(self, text, add_special_tokens):
        assert add_special_tokens is False       # the template has already added them
        return [ord(c) for c in text]

    def decode(self, ids, skip_special_tokens):
        return "".join("" if i == END and skip_special_tokens else "<|im_end|>" if i == END else chr(i) for i in ids)


@dataclass
class Params:
    temperature: float = 1.0
    top_p: float = 1.0
    top_k: int = 20                              # unlike ours, so that a forgotten setting shows
    seed: int | None = None
    max_tokens: int = 16
    repetition_penalty: float = 1.1
    skip_special_tokens: bool = True
    stop_token_ids: list | None = None


@dataclass
class Engine:
    answers: dict | None = None                  # prompt -> text. None: echo in capitals
    finish: dict = field(default_factory=dict)   # prompt -> finish reason
    corrupted: set = field(default_factory=set)  # prompts whose numbers went wrong inside the engine
    metrics: bool = True                         # False: the engine keeps no figures for a request
    batches: list = field(default_factory=list)

    def generate(self, prompts, sampling_params, use_tqdm):
        self.batches.append((prompts, sampling_params))
        out = []
        for p, s in zip(prompts, sampling_params, strict=True):
            ids = p["prompt_token_ids"]
            asked = "".join(map(chr, ids)).removeprefix(OPEN).split("<|im_end|>")[0]
            text, why = asked.upper() if self.answers is None else self.answers[asked], self.finish.get(asked, "stop")
            made = [ord(c) for c in text][:s.max_tokens]
            why = "length" if len(made) < len(text) else why
            made += [END] if why == "stop" else []
            text = Tokenizer().decode(made, True)
            out.append(SimpleNamespace(prompt_token_ids=ids, num_cached_tokens=5,
                                       metrics=SimpleNamespace(
                                           num_preemptions=1, is_corrupted=asked in self.corrupted) if self.metrics else None, outputs=[
                SimpleNamespace(text=text, token_ids=made, finish_reason=why, stop_reason=None)]))
        return out
