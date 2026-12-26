import dataclasses
import json
import sys
from types import SimpleNamespace

import pytest

from fake_engine import CLOSE, END, OPEN, Engine, Params, Tokenizer
from vfstudy.backend import Decoding, Request, ResponseStore, Usage, run_batch
from vfstudy.local import LocalBackend, LocalModel, NotAllocated, load, mark_checked, model_folder, require_allocation

MODEL = LocalModel("org/name", "a" * 40, stop_token_ids=(END,), prompt_ends_with="</think>\n\n")
ENV = {"SLURM_JOB_ID": "7", "SLURMD_NODENAME": "gh001", "HF_HUB_OFFLINE": "1", "VLLM_NO_USAGE_STATS": "1",
       "VLLM_COMPUTE_NANS_IN_LOGITS": "1",
       "VLLM_ENABLE_V1_MULTIPROCESSING": "0"}


def backend(engine=None, model=MODEL):
    return LocalBackend(engine or Engine(), Tokenizer(), Params, model, engine_version="0.0")


def ask(*prompts, **decoding):
    return [Request(p, Decoding(**decoding)) for p in prompts]


def test_what_was_sent_and_what_came_back_are_kept_exactly():
    r, = backend().complete_batch(ask("abc"))
    assert r.text == "ABC" and r.finish == "stop"
    d = r.detail
    assert d["sent"] == OPEN + "abc" + CLOSE and d["sent_ids"] == [ord(c) for c in d["sent"]]
    assert d["raw"] == "ABC<|im_end|>" and d["ids"] == [65, 66, 67, END]
    assert (r.prompt_tokens, r.cached_prompt_tokens, r.generated_tokens) == (len(d["sent"]), 5, 4)


def test_detail_survives_storage(tmp_path):
    run_batch(ask("abc"), backend(), ResponseStore(tmp_path / "r.db"))
    r, = run_batch(ask("abc"), backend(Engine({})), ResponseStore(tmp_path / "r.db"))
    assert r.detail["ids"] == [65, 66, 67, END] and r.detail["sent"].startswith(OPEN)


def test_every_decoding_setting_is_passed_and_none_is_left_to_the_checkpoint():
    e = Engine()
    backend(e).complete_batch(ask("abc", temperature=0.0, top_p=0.9, seed=3, max_tokens=50))
    (p,) = e.batches[0][1]
    assert (p.temperature, p.top_p, p.seed, p.max_tokens) == (0.0, 0.9, 3, 50)
    assert p.top_k in (0, -1) and p.repetition_penalty == 1.0


def test_stop_tokens_are_ours_and_not_the_checkpoints():
    e = Engine()
    backend(e).complete_batch(ask("abc"))
    assert e.batches[0][1][0].stop_token_ids == [END]


def test_a_prompt_that_would_switch_reasoning_on_is_refused():
    e = Engine()
    on = dataclasses.replace(MODEL, template={"enable_thinking": True})
    with pytest.raises(ValueError, match="does not end with"):
        backend(e, on).complete_batch(ask("abc"))
    assert e.batches == []


def test_an_answer_with_corrupted_numbers_is_an_engine_error():
    good, bad = backend(Engine(corrupted={"b"})).complete_batch(ask("a", "b"))
    assert good.finish == "stop" and good.detail["preemptions"] == 1 and bad.finish == "error"
    assert good.detail["corruption_checked"] is True
    unchecked, = backend(Engine(metrics=False)).complete_batch(ask("a"))
    assert unchecked.detail["corruption_checked"] is False                  # the smoke test counts these


def test_answers_in_the_wrong_order_are_noticed():
    class Shuffled(Engine):
        def generate(self, *a, **k):
            return super().generate(*a, **k)[::-1]
    with pytest.raises(RuntimeError, match="another prompt"):
        backend(Shuffled()).complete_batch(ask("a", "b"))


def test_an_answer_that_hits_the_limit_is_marked_and_kept():
    r, = backend().complete_batch(ask("abcdef", max_tokens=3))
    assert r.finish == "length" and r.text == "ABC" and r.generated_tokens == 3


@pytest.mark.parametrize("why", ["abort", "error", None, "something new"])
def test_an_unknown_ending_is_an_engine_error(why):
    r, = backend(Engine(finish={"abc": why})).complete_batch(ask("abc"))
    assert r.finish == "error"


def test_model_output_is_never_edited():
    messy = "<think>first {\"claims\": []}</think>\n```json\n{\"claims\": []}```  "
    r, = backend(Engine({"abc": messy})).complete_batch(ask("abc"))
    assert r.text == messy


def test_the_engine_enforces_a_schema_only_if_it_leaves_the_reasoning_free():
    e, schema = Engine(), '{"type": "object"}'
    asked = ask("abc", output_mode="json_schema", schema=schema)
    made = lambda model: LocalBackend(e, Reasoner(), type("P", (Params,), {"__init__": lambda self, structured_outputs=None, **k: (
        Params.__init__(self, **k), setattr(self, "structured_outputs", structured_outputs))[0]}), model, "0", constraint=lambda json: ("schema", json))
    with pytest.raises(ValueError, match="reasoning free"):
        made(REASONS).complete_batch(asked)
    good = dataclasses.replace(REASONS, engine={"structured_outputs_config": {"reasoning_parser": "deepseek_r1"}})
    made(good).complete_batch(asked)
    assert e.batches[-1][1][0].structured_outputs == ("schema", schema)
    made(good).complete_batch(ask("abc"))
    assert e.batches[-1][1][0].structured_outputs is None                       # nothing is enforced unless asked for
    for wrong in (dict(output_mode="json_schema"), dict(schema=schema)):
        with pytest.raises(ValueError, match="output_mode"):
            made(good).complete_batch(ask("abc", **wrong))


def test_sampling_is_passed_and_every_prompt_has_its_own_random_numbers():
    e = Engine()
    b = backend(e)
    b.complete_batch(ask("abc", "abd", "abc", temperature=0.6, top_p=0.95, top_k=20))
    p, q, again = e.batches[0][1]
    assert (p.temperature, p.top_p, p.top_k) == (0.6, 0.95, 20) and p.seed == again.seed != q.seed and 0 <= p.seed < 2 ** 31
    b.complete_batch(ask("abc", seed=1, temperature=0.6))
    assert e.batches[1][1][0].seed != p.seed
    with pytest.raises(ValueError, match="sampling"):
        dataclasses.replace(MODEL, sampling={"presence": 1})


def test_answers_stored_before_top_k_existed_are_still_found():
    r = ask("abc")[0]
    assert r.key(backend().info) == ask("abc", top_k=-1)[0].key(backend().info) != ask("abc", top_k=20)[0].key(backend().info)
    import hashlib
    known = {k: v for k, v in dataclasses.asdict(backend().info).items() if v != ""}
    old = {"temperature": 0.0, "top_p": 1.0, "seed": 0, "max_tokens": 1500, "output_mode": "free", "schema": ""}
    assert r.key(backend().info) == hashlib.sha256(json.dumps(["abc", old, known], sort_keys=True).encode()).hexdigest()


# --- models that reason first ----------------------------------------------------------------------

class Reasoner(Tokenizer):
    """Has one token that ends the reasoning, like the real ones."""
    CLOSED = 1

    def encode(self, text, add_special_tokens):
        out, parts = [], text.split("</think>")
        for i, p in enumerate(parts):
            out += ([self.CLOSED] if i else []) + super().encode(p, add_special_tokens)
        return out

    def decode(self, ids, skip_special_tokens):
        return "".join("</think>" if i == self.CLOSED else super(Reasoner, self).decode([i], skip_special_tokens) for i in ids)


REASONS = dataclasses.replace(MODEL, template={"enable_thinking": True}, prompt_ends_with="<|im_start|>assistant\n", reasoning_ends_with="</think>")


def reason(written, max_tokens=5000):
    class Thinks(Engine):
        def generate(self, prompts, sampling_params, use_tqdm):
            out = []
            for p, s in zip(prompts, sampling_params):
                ids = (Reasoner().encode(written, False) + [END])[:s.max_tokens]
                out.append(SimpleNamespace(prompt_token_ids=p["prompt_token_ids"], num_cached_tokens=0, metrics=None, outputs=[SimpleNamespace(
                    text=Tokenizer().decode([i for i in ids if i > 1], True), token_ids=ids, finish_reason="stop" if ids[-1] == END else "length", stop_reason=None)]))
            return out
    r, = LocalBackend(Thinks(), Reasoner(), Params, REASONS, "0.0").complete_batch(ask("abc", max_tokens=max_tokens))
    return r


def test_only_what_follows_the_reasoning_is_the_answer():
    """Evidence that is named only in the reasoning is not declared evidence."""
    from vfstudy.schema import parse
    said = '{"claims": [{"claim": "C1", "answer": "yes", "note": "", "evidence": ["bdfg", "cdfg"]}]}'
    answer = '{"claims": [{"claim": "C1", "answer": "no", "note": "", "evidence": ["bdfg"]}]}'
    r = reason(f"First I thought {said}. No.</think>\n\n{answer}")
    assert r.text == f"\n\n{answer}" and r.finish == "stop" and r.detail["reasoning_closed"] is True
    assert said in r.detail["raw"] and r.detail["raw"].endswith("<|im_end|>") and r.generated_tokens == len(r.detail["ids"])
    c, = parse(r.text, ("C1",)).claims
    assert c.value == "no" and c.groups == (frozenset({"bdfg"}),)
    assert r.detail["reasoning_tokens"] == len(f"First I thought {said}. No.") + 1


def test_reasoning_that_never_ends_is_no_answer():
    from vfstudy.schema import parse
    said = '{"claims": [{"claim": "C1", "answer": "yes", "note": "", "evidence": ["bdfg"]}]}'
    r = reason(said + " but wait" * 50, max_tokens=200)
    assert r.text == "" and r.finish == "length" and r.detail["reasoning_closed"] is False and said in r.detail["raw"]
    assert parse(r.text, ("C1",), finish=r.finish).status == "truncated"
    r = reason(said)                                                 # stopped by itself inside the reasoning
    assert r.text == "" and parse(r.text, ("C1",), finish=r.finish).status == "unparseable"


def test_the_first_end_of_reasoning_counts_and_the_rest_is_left_as_it_is():
    assert reason("a</think>b</think>c").text == "b</think>c"


def test_the_end_of_reasoning_must_be_one_token_and_is_part_of_the_key():
    with pytest.raises(ValueError, match="one token"):
        LocalBackend(Engine(), Tokenizer(), Params, REASONS, "0.0")
    a, b = (LocalBackend(Engine(), Reasoner(), Params, m, "0.0").info for m in (REASONS, dataclasses.replace(REASONS, reasoning_ends_with="")))
    assert ask("p")[0].key(a) != ask("p")[0].key(b) and "reasoning_ends_with" not in b.settings


def test_a_checkpoint_without_a_template_is_known_by_what_its_encoder_writes():
    one, two = Tokenizer(), Tokenizer()
    one.chat_template = two.chat_template = None
    two.apply_chat_template = lambda *a, **k: "Effort: high\n" + Tokenizer().apply_chat_template(*a, **k)
    assert LocalBackend(Engine(), one, Params, MODEL, "0").info.template != LocalBackend(Engine(), two, Params, MODEL, "0").info.template


def test_a_prompt_that_does_not_fit_is_refused_before_anything_is_sent():
    e = Engine()
    small = dataclasses.replace(MODEL, max_model_len=150)
    with pytest.raises(ValueError, match="does not fit"):
        backend(e, small).complete_batch(ask("ok", "x" * 100, max_tokens=20))
    assert e.batches == []


def test_constrained_output_is_refused():
    with pytest.raises(ValueError, match="output_mode"):
        backend().complete_batch(ask("abc", output_mode="json_schema"))


def test_the_cache_key_knows_the_model_the_template_and_the_engine():
    base = ask("p")[0]
    keys = {base.key(backend().info)}
    keys.add(base.key(backend(model=dataclasses.replace(MODEL, revision="b" * 40)).info))
    keys.add(base.key(backend(model=dataclasses.replace(MODEL, dtype="float16")).info))
    keys.add(base.key(backend(model=dataclasses.replace(MODEL, template={"enable_thinking": True})).info))
    keys.add(base.key(LocalBackend(Engine(), Tokenizer(), Params, MODEL, "0.1").info))
    keys.add(base.key(LocalBackend(Engine(), Tokenizer(), Params, MODEL, "0.0", modes={"VLLM_BATCH_INVARIANT": "1"}).info))
    keys.add(base.key(LocalBackend(Engine(), Tokenizer(), Params, MODEL, "0.0", packages={"torch": "2"}).info))
    other = Tokenizer()
    other.chat_template = "another"
    keys.add(base.key(LocalBackend(Engine(), other, Params, MODEL, "0.0").info))
    assert len(keys) == 8
    assert backend().info.checkpoint == "org/name" and backend().info.checkpoint_revision == "a" * 40


@pytest.mark.parametrize("bad", [dict(revision="main"), dict(revision=""), dict(revision="abc123"), dict(gpus=0)])
def test_a_model_must_be_pinned(bad):
    with pytest.raises(ValueError):
        dataclasses.replace(MODEL, **bad)


# --- where it may run -----------------------------------------------------------------------------

def test_inference_needs_an_allocated_compute_node():
    require_allocation(ENV, "gh001.delta.ncsa.illinois.edu")
    for env, host in [({}, "gh001"), ({"SLURM_JOB_ID": "7"}, "gh001"), (ENV, "login01"),
                      ({**ENV, "SLURM_JOB_ID": ""}, "gh001")]:
        with pytest.raises(NotAllocated):
            require_allocation(env, host)


def test_inference_needs_downloads_and_telemetry_off_and_the_check_for_corrupted_numbers_on():
    for name in ("HF_HUB_OFFLINE", "VLLM_NO_USAGE_STATS", "VLLM_COMPUTE_NANS_IN_LOGITS"):
        with pytest.raises(NotAllocated, match=name):
            require_allocation({**ENV, name: "0"}, "gh001")


def fake_vllm(monkeypatch, seen):
    def LLM(**kw):
        seen.update(kw)
        return Engine()
    monkeypatch.setitem(sys.modules, "vllm", SimpleNamespace(LLM=LLM, SamplingParams=Params, __version__="9.9"))
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(
        AutoTokenizer=SimpleNamespace(from_pretrained=lambda path, **kw: Tokenizer())))


def test_loading_uses_the_pinned_folder_and_our_settings(tmp_path, monkeypatch):
    seen = {}
    fake_vllm(monkeypatch, seen)
    folder = model_folder(tmp_path, MODEL)
    assert folder.name == "org--name@" + "a" * 40
    with pytest.raises(FileNotFoundError):
        load(MODEL, tmp_path, ENV, "gh001")
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    with pytest.raises(FileNotFoundError, match="preflight"):              # its files were never compared with the list
        load(MODEL, tmp_path, ENV, "gh001")
    mark_checked(folder)
    (folder / "config.json").write_text("{ }")
    with pytest.raises(FileNotFoundError, match="changed"):
        load(MODEL, tmp_path, ENV, "gh001")
    mark_checked(folder)
    assert not seen
    b = load(MODEL, tmp_path, ENV, "gh001")
    assert seen["model"] == str(folder) and seen["dtype"] == "bfloat16" and seen["max_model_len"] == MODEL.max_model_len
    assert seen["tensor_parallel_size"] == 1 and seen["seed"] == 0 and seen["trust_remote_code"] is False
    assert seen["generation_config"] == "vllm"                # no sampling defaults from the checkpoint
    assert seen["disable_log_stats"] is False
    assert json.loads(b.info.settings)["modes"] == {"VLLM_ENABLE_V1_MULTIPROCESSING": "0"}
    assert set(json.loads(b.info.settings)["packages"]) == {"torch", "transformers", "flashinfer-python", "flashinfer-cubin", "xgrammar"}
    assert b.info.engine == "vllm" and b.info.engine_version == "9.9" and b.load_seconds >= 0
    assert b.complete_batch(ask("abc"))[0].text == "ABC"


def test_loading_is_refused_outside_an_allocation_before_the_engine_is_imported(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "vllm", None)              # importing it would raise ImportError
    with pytest.raises(NotAllocated):
        load(MODEL, tmp_path, {}, "login01")


# --- accounting -----------------------------------------------------------------------------------

def test_time_is_logged_with_the_answers_and_survives_a_restart(tmp_path):
    clock = iter([0.0, 2.0, 10.0, 13.0]).__next__
    store = ResponseStore(tmp_path / "r.db")
    run_batch(ask("a", "b", "c"), backend(), store, batch_size=2, clock=clock)
    log = ResponseStore(tmp_path / "r.db").log("batch")
    assert [(b["requests"], b["seconds"], b["gpus"]) for b in log] == [(2, 2.0, 1), (1, 3.0, 1)]


def test_a_failed_request_is_logged_the_others_are_kept_and_the_run_stops(tmp_path):
    store = ResponseStore(tmp_path / "r.db")
    with pytest.raises(RuntimeError, match="1 of 3"):
        run_batch(ask("a", "b", "c"), backend(Engine(finish={"b": "abort"})), store)
    (f,) = store.log("failure")
    assert f["key"] == ask("b")[0].key(backend().info) and f["finish"] == "error"
    again = Engine()
    assert [r.text for r in run_batch(ask("a", "b", "c"), backend(again), store)] == ["A", "B", "C"]
    assert len(again.batches[0][0]) == 1                          # only the failed one is asked again


def test_an_engine_crash_is_logged_too(tmp_path):
    class Dies(Engine):
        def generate(self, *a, **k):
            raise RuntimeError("out of memory")
    store = ResponseStore(tmp_path / "r.db")
    with pytest.raises(RuntimeError, match="out of memory"):
        run_batch(ask("a"), backend(Dies()), store)
    assert "out of memory" in store.log("failure")[0]["error"]


def test_the_log_cannot_be_changed(tmp_path):
    import sqlite3
    store = ResponseStore(tmp_path / "r.db")
    store.note("session", {"job": "7"})
    for sql in ("DELETE FROM log", "UPDATE log SET body=''"):
        with pytest.raises(sqlite3.IntegrityError):
            store.db.execute(sql)
    assert store.log("session") == [{"job": "7"}] and json.loads(json.dumps(store.log("session")))
