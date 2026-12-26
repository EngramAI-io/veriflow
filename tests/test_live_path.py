"""The path a real model takes, with a fake engine: collect answers on a node, analyse them elsewhere."""
import dataclasses
import json
import re

import pytest

from fake_engine import Engine, Params, Tokenizer
from vfstudy import local, run
from vfstudy.accounting import main as accounting, service_units, summary
from vfstudy.backend import Decoding, Request, ResponseStore, run_batch
from vfstudy.local import LocalBackend, NotAllocated
from vfstudy.preflight import check, sizes
from vfstudy.run import ConfigError, collect, example_requests, load_config, main, scripted_agent, make_worlds
from vfstudy.smoke import compare, spread

REVISION = "c" * 40
SCRIPTED = '''name = "small"
backend = "scripted"
worlds = 6
arms = ["once", "structured", "inline", "automatic"]
h6 = true
replay_policies = ["B3"]
draws = 200
[models.a]
omit = { absence = 0.5 }
[models.b]
carry_loss = 0.2
'''
LOCAL = SCRIPTED.split("[models")[0].replace('"scripted"', '"local"') + f'''[models.a]
checkpoint = "org/a"
revision = "{REVISION}"
[models.b]
checkpoint = "org/b"
revision = "{REVISION}"
'''


@pytest.fixture(scope="module")
def answers():
    """What the scripted agents say to every prompt, so that the engine can say the same."""
    c = load_config({**run.tomllib.loads(SCRIPTED)})
    out = {}
    for name, settings in c.models.items():
        agent = scripted_agent(make_worlds(c), settings, c.seed)
        collect(c, name, agent, ResponseStore(":memory:"), make_worlds(c))
        out[name] = {r.prompt: agent._complete(r).text for r in list(agent.answered)}
    return out


@pytest.fixture
def node(monkeypatch, answers):
    """Pretends that `load` found a node, a checkpoint and an engine."""
    engines = {}

    def load(model, root, env=None, host=None):
        name = model.checkpoint[-1]
        engines[name] = Engine(dict(answers[name]))
        return LocalBackend(engines[name], Tokenizer(), Params, dataclasses.replace(model, max_model_len=20_000), "0.0", 12.5)
    monkeypatch.setattr(run, "load", load)
    return engines


def files(tmp_path):
    a, b = tmp_path / "scripted.toml", tmp_path / "local.toml"
    a.write_text(SCRIPTED)
    b.write_text(LOCAL)
    return str(a), str(b)


def gather(config, tmp_path, name):
    return main(["--config", config, "--model", name, "--weights", str(tmp_path), "--out", str(tmp_path / name)])


def gather_more(config, tmp_path, name, out, *more):
    return main(["--config", config, "--model", name, "--weights", str(tmp_path), "--out", str(tmp_path / out), *more])


def test_the_live_path_gives_exactly_the_results_of_the_scripted_path(tmp_path, node):
    scripted, live = files(tmp_path)
    assert main(["--config", scripted, "--out", str(tmp_path / "s")]) == 0
    for name in "ab":
        assert gather(live, tmp_path, name) == 0
    assert main(["--config", live, "--answers", str(tmp_path / "a"), str(tmp_path / "b"), "--out", str(tmp_path / "l")]) == 0
    for name in ("results.json", "harm.json", "worlds_with_answers.jsonl"):
        assert (tmp_path / "s" / name).read_bytes() == (tmp_path / "l" / name).read_bytes(), name
    m = json.loads((tmp_path / "l" / "manifest.json").read_text())
    assert m["scripted"] is False and m["backends"]["a"]["checkpoint_revision"] == REVISION
    assert m["usage"]["a"]["requests"] > 50 and set(m["collected_with"]) == {"a", "b"}


def test_a_killed_job_continues_where_it_stopped(tmp_path, node, monkeypatch):
    _, live = files(tmp_path)
    assert gather(live, tmp_path, "a") == 0
    whole = ResponseStore(tmp_path / "a" / "responses.db").db.execute("SELECT key, body FROM responses ORDER BY key").fetchall()
    # the same job, killed in the middle
    generate, left = Engine.generate, [3]

    def dies(self, *a, **k):
        left[0] -= 1
        if left[0] < 0:
            raise KeyboardInterrupt
        return generate(self, *a, **k)
    monkeypatch.setattr(Engine, "generate", dies)
    args = ["--config", live, "--model", "a", "--weights", str(tmp_path), "--out", str(tmp_path / "k")]
    with pytest.raises(KeyboardInterrupt):
        main(args)
    done = ResponseStore(tmp_path / "k" / "responses.db").db.execute("SELECT count(*) FROM responses").fetchone()[0]
    assert 0 < done < len(whole) and not (tmp_path / "k" / "collected.json").exists()
    monkeypatch.setattr(Engine, "generate", generate)
    assert main(args) == 0
    store = ResponseStore(tmp_path / "k" / "responses.db")
    assert store.db.execute("SELECT key, body FROM responses ORDER BY key").fetchall() == whole
    assert len(store.log("session")) == 2
    a, k = (json.loads((tmp_path / d / "collected.json").read_text()) for d in "ak")
    assert a["traces_sha256"] == k["traces_sha256"] and a["usage"] == k["usage"]
    monkeypatch.setattr(run, "load", lambda *a: pytest.fail("a model was loaded for nothing"))
    assert main(args) == 2                                                             # finished runs are left alone


def test_analysis_refuses_missing_or_foreign_answers(tmp_path, node, capsys):
    _, live = files(tmp_path)
    assert gather(live, tmp_path, "a") == 0
    out = ["--out", str(tmp_path / "l")]
    assert main(["--config", live, "--answers", str(tmp_path / "a"), *out]) == 2                     # model b is missing
    assert main(["--config", live, "--answers", str(tmp_path / "a"), str(tmp_path / "a"), *out]) == 2
    (tmp_path / "a" / "collected.json").unlink()
    assert main(["--config", live, "--answers", str(tmp_path / "a"), *out]) == 2
    assert "unfinished" in capsys.readouterr().err and not (tmp_path / "l").exists()


def test_analysis_refuses_answers_collected_with_another_configuration(tmp_path, node, capsys):
    _, live = files(tmp_path)
    for name in "ab":
        assert gather(live, tmp_path, name) == 0
    other = tmp_path / "other.toml"
    other.write_text(LOCAL.replace("draws = 200", "draws = 300"))
    folders = [str(tmp_path / "a"), str(tmp_path / "b")]
    assert main(["--config", str(other), "--answers", *folders, "--out", str(tmp_path / "l")]) == 2
    assert "another configuration" in capsys.readouterr().err


def test_answers_can_be_carried_into_a_new_run_after_a_program_change(tmp_path, node):
    _, live = files(tmp_path)
    assert gather(live, tmp_path, "a") == 0
    assert main(["--config", live, "--model", "a", "--weights", str(tmp_path), "--out", str(tmp_path / "n"),
                 "--reuse", str(tmp_path / "a")]) == 0
    assert node["a"].batches == []
    note, = ResponseStore(tmp_path / "n" / "responses.db").log("reused")
    assert note["answers"] > 50 and note["from"] == str(tmp_path / "a")
    assert gather_more(live, tmp_path, "b", "m", "--reuse", str(tmp_path / "a")) == 0             # nothing in it fits this model
    note, = ResponseStore(tmp_path / "m" / "responses.db").log("reused")
    assert note["answers"] == 0


def test_mistakes_are_found_before_a_model_is_loaded(tmp_path, monkeypatch, capsys):
    _, live = files(tmp_path)
    monkeypatch.setattr(run, "load", lambda *a: pytest.fail("a model was loaded for nothing"))
    (tmp_path / "empty").mkdir()
    for old in ("missing", "empty"):
        assert gather_more(live, tmp_path, "a", "n", "--reuse", str(tmp_path / old)) == 2
        assert "no answers" in capsys.readouterr().err
    assert not (tmp_path / "n").exists() and not list((tmp_path / "empty").iterdir())
    (tmp_path / "n").mkdir()
    (tmp_path / "n" / "config.toml").write_text("another")
    assert gather_more(live, tmp_path, "a", "n") == 2


def test_analysis_says_so_if_it_reads_the_answers_differently_and_never_touches_them(tmp_path, node, monkeypatch, capsys):
    _, live = files(tmp_path)
    for name in "ab":
        assert gather(live, tmp_path, name) == 0
    folders = [str(tmp_path / "a"), str(tmp_path / "b")]
    before = [(tmp_path / x / "responses.db").read_bytes() for x in "ab"]
    capsys.readouterr()
    assert main(["--config", live, "--answers", *folders, "--out", str(tmp_path / "same")]) == 0
    assert capsys.readouterr().err == ""
    same = json.loads((tmp_path / "same" / "manifest.json").read_text())
    assert same["read_as_when_collected"] == {"a": True, "b": True}
    x = json.loads((tmp_path / "a" / "collected.json").read_text())
    (tmp_path / "a" / "collected.json").write_text(json.dumps({**x, "traces_sha256": "0" * 64}))
    assert main(["--config", live, "--answers", *folders, "--out", str(tmp_path / "other")]) == 0
    assert "read differently" in capsys.readouterr().err
    assert json.loads((tmp_path / "other" / "manifest.json").read_text())["read_as_when_collected"] == {"a": False, "b": True}
    # a request that was never answered
    monkeypatch.setattr("vfstudy.schema.INTRO", "x")
    monkeypatch.setattr("vfstudy.pipeline.INTRO", "x")
    assert main(["--config", live, "--answers", *folders, "--out", str(tmp_path / "miss")]) == 2
    assert [(tmp_path / x / "responses.db").read_bytes() for x in "ab"] == before


def test_without_an_allocation_nothing_is_created(tmp_path, monkeypatch, capsys):
    _, live = files(tmp_path)
    for name in ("SLURM_JOB_ID", "SLURMD_NODENAME"):
        monkeypatch.delenv(name, raising=False)
    assert gather(live, tmp_path, "a") == 2
    assert "compute node" in capsys.readouterr().err and not (tmp_path / "a").exists()


def test_a_local_run_needs_one_named_model_and_its_weights(tmp_path):
    _, live = files(tmp_path)
    out = ["--out", str(tmp_path / "o")]
    for args in ([], ["--model", "a"], ["--model", "zzz", "--weights", "w"], ["--weights", "w"]):
        assert main(["--config", live, *args, *out]) == 2
    with pytest.raises(ConfigError):
        load_config({**run.tomllib.loads(LOCAL), "models": {"a": {"checkpoint": "org/a", "revision": "main"}}})


# --- accounting, preflight, smoke test --------------------------------------------------------------

def test_accounting_reports_time_tokens_and_failures(tmp_path, node, capsys):
    _, live = files(tmp_path)
    assert gather(live, tmp_path, "a") == 0
    capsys.readouterr()
    assert accounting([str(tmp_path / "a")]) == 0
    x = json.loads(capsys.readouterr().out)[str(tmp_path / "a")]
    c = json.loads((tmp_path / "a" / "collected.json").read_text())
    assert x["sessions"] == 1 and x["load_seconds"] == 12.5 and x["failures"] == 0
    assert (x["requests"], x["prompt_tokens"], x["generated_tokens"]) == tuple(
        c["usage"][k] for k in ("requests", "prompt_tokens", "generated_tokens"))
    assert x["gpu_seconds"] == pytest.approx(12.5 + x["batch_seconds"], abs=1e-3) and x["truncated"] == 0


def test_accounting_counts_only_the_answers_the_run_rests_on(tmp_path):
    store = ResponseStore(tmp_path / "responses.db")
    old, new = (LocalBackend(Engine(), Tokenizer(), Params, local.LocalModel("o/a", REVISION), v) for v in ("1", "2"))
    ask = [Request(p, Decoding(max_tokens=9)) for p in "abc"]
    for b, n in ((old, 3), (new, 2)):
        store.note("session", {"info": dataclasses.asdict(b.info), "load_seconds": 1, "gpus": 1})
        run_batch(ask[:n], b, store)
    x = summary(tmp_path)
    assert x["requests"] == 2 and x["answers under other settings, not used"] == 3 and x["preemptions"] == 2


def test_an_unreadable_job_list_is_not_reported_as_over_budget(tmp_path, capsys):
    (tmp_path / "jobs.tsv").write_text("end\t9\t100\n")
    assert accounting(["--jobs", str(tmp_path / "jobs.tsv"), "--request", "1", "--limit", "5"]) == 2
    assert "job 9" in capsys.readouterr().err


def test_service_units_count_unfinished_jobs_in_full(tmp_path):
    jobs = tmp_path / "jobs.tsv"
    jobs.write_text("start\t1\t1000\t1\t2\nend\t1\t4600\nstart\t2\t5000\t2\t1.5\n")
    assert service_units(jobs) == pytest.approx(1 * 1 + 2 * 1.5)
    assert service_units(tmp_path / "none.tsv") == 0
    ask = lambda hours, limit: accounting(["--jobs", str(jobs), "--request", str(hours), "--limit", str(limit)])
    assert ask(1, 5) == 0 and ask(1.5, 5) == 3


def test_preflight_measures_the_real_prompts_and_checks_files(tmp_path):
    c = load_config(run.tomllib.loads(LOCAL))
    model = c.local("a")
    requests = example_requests(c)
    x = sizes(Tokenizer(), dataclasses.replace(model, max_model_len=20_000), requests)
    assert x["requests"] == len(requests) and x["longest"] <= 20_000 and x["too_long"] == 0
    assert "</think>" in x["prompt_ends_with"] and x["tokens"] > x["longest"]
    assert sizes(Tokenizer(), dataclasses.replace(model, max_model_len=2000), requests)["too_long"] > 0
    folder = local.model_folder(tmp_path, model)
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    good = {"config.json": "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"}
    assert check(folder, good) == []
    assert check(folder, {**good, "model.safetensors": "0" * 64}) == ["missing: model.safetensors"]
    assert check(folder, {"config.json": "0" * 64}) == ["wrong content: config.json"]
    (folder / "extra.py").write_text("")
    assert check(folder, good) == ["unexpected: extra.py"]


def test_smoke_test_compares_two_orders_and_reports_what_would_break_the_pilot(tmp_path, answers):
    c = load_config(run.tomllib.loads(LOCAL))
    requests = example_requests(c)
    assert "attribute" in {r.tags["kind"] for r in spread(requests, 20)}
    told = {r.prompt: '{"claims": []}' for r in requests}
    model = dataclasses.replace(c.local("a"), max_model_len=20_000)
    steady = LocalBackend(Engine(told), Tokenizer(), Params, model, "0")
    x = compare(steady, requests, ResponseStore(tmp_path / "1.db"), ResponseStore(tmp_path / "2.db"), ResponseStore(tmp_path / "3.db"), n=20)
    assert x["requests"] == 20 and x["same text in both orders"] == 20 and x["reasoning tags"] == 0
    assert x["answers checked for corrupted numbers"] == 20
    assert x["status"] == {"ok": 20} and len({len(b[0]) for b in steady.engine.batches}) == 2
    assert x["same text when repeated in the same order"] == 20
    assert x["valid JSON"] == 20 and x["usable answers"] == 0 and x["claims readable"] == 0 and x["format qualifies"] is False
    odd = Engine({p: "<think>hm</think>" for p in told})
    x = compare(LocalBackend(odd, Tokenizer(), Params, model, "0"), requests, *(ResponseStore(":memory:") for _ in range(3)), n=20)
    assert x["reasoning tags"] == 20 and x["status"] == {"unparseable": 20}


def test_stored_smoke_answers_can_be_read_again_without_an_engine(tmp_path, answers, monkeypatch, capsys):
    """The failure of 2026-12-26: whole question lines as names. The stored answers stay as they are."""
    from vfstudy import smoke
    c = load_config(run.tomllib.loads(LOCAL))
    requests = example_requests(c)
    text = lambda r: json.dumps({"claims": [{"claim": r.tags["lines"][n], "answer": "yes", "note": ""} for n in r.tags["asked"]]})
    b = LocalBackend(Engine({r.prompt: text(r) for r in requests}), Tokenizer(), Params, dataclasses.replace(c.local("a"), max_model_len=20_000), "0")
    folder = tmp_path / "s"
    folder.mkdir()
    compare(b, requests, *(ResponseStore(folder / f"{x}.db") for x in ("first", "second", "again")), n=20)
    before = (folder / "first.db").read_bytes()
    monkeypatch.setattr(smoke, "load", lambda *a: pytest.fail("no model is needed"))
    (tmp_path / "c.toml").write_text(LOCAL)
    assert smoke.main(["--config", str(tmp_path / "c.toml"), "--answers", str(folder)]) == 0
    x = json.loads(capsys.readouterr().out)["first"]
    assert x["usable answers"] == 20 and x["claims readable"] == x["claims asked"] == len(x["names normalized"]) and x["format qualifies"]
    assert all(short == long.split(":")[0] for long, short in x["names normalized"])
    assert (folder / "first.db").read_bytes() == before


def test_the_smoke_test_uses_worlds_the_pilot_does_not():
    from vfstudy.smoke import dated, smoke_config
    c = load_config({**run.tomllib.loads(LOCAL), "first": 42, "smoke_first": 84})
    s = smoke_config(c)
    assert (s.first, s.worlds) == (84, c.worlds) and smoke_config(load_config(run.tomllib.loads(LOCAL))).first == 0
    q = load_config("configs/qualification.toml")
    assert set(range(q.first, q.first + q.worlds)).isdisjoint(range(q.smoke_first, q.smoke_first + q.worlds)) and q.first >= 42
    p = load_config("configs/pilot.toml")
    same = ("worlds", "split", "domains", "skeletons", "dilutions", "arms", "arm_worlds", "h6", "replay_policies", "replay_most", "replay_worlds", "seed", "draws", "batch")
    assert all(getattr(p, k) == getattr(q, k) for k in same)                                    # the design is unchanged
    worlds = make_worlds(s)
    agent = scripted_agent(worlds, {})
    requests = [r for r in example_requests(s) if r.tags["kind"] == "agent"]
    x = dated(requests, [agent._complete(r) for r in requests], worlds)
    assert all(right == n > 0 for by in x.values() for right, n in by.values()) and set(x) == {"probe", "claim"}


def test_every_request_has_the_limit_and_the_sampling_of_its_model():
    """Replays once kept the default limit of 1,500 tokens, which would cut off a model that reasons."""
    c = load_config("configs/qualification.toml")
    for model, want in (("deepseek", (1.0, 1.0, -1)), ("qwen", (0.6, 0.95, 20))):
        requests = example_requests(c, model)
        assert {r.tags["stage"] for r in requests} >= {"replay", "once", "attribute-once", "decide"}
        assert {(r.decoding.max_tokens, r.decoding.temperature, r.decoding.top_p, r.decoding.top_k) for r in requests} == {(16384, *want)}
    p = load_config("configs/pilot.toml")
    assert {(r.decoding.max_tokens, r.decoding.temperature) for r in example_requests(p, "larger")} == {(1500, 0.0)}


def test_the_enforced_form_is_that_of_the_prompt_and_gives_no_hint_about_evidence():
    c = load_config("configs/qualification.toml")
    assert c.output_mode == "json_schema" and load_config("configs/pilot.toml").output_mode == "free"
    assert len({json.dumps(m["engine"]["structured_outputs_config"], sort_keys=True) for m in c.models.values()}) == 1
    worlds = {w.view.world_id: w for w in make_worlds(c)}
    requests = {m: example_requests(c, m) for m in c.models}
    a, b = ({(r.prompt, r.decoding.schema) for r in x if r.tags["kind"] == "agent" and not r.tags["artifacts"]} for x in requests.values())
    assert a == b and len(a) > 200                                                                               # the same for both families
    for r in requests["qwen"]:
        assert r.decoding.output_mode == "json_schema"
        entry = json.loads(r.decoding.schema)["properties"]["claims"]["items"]
        assert entry["properties"]["claim"]["enum"] == list(r.tags["asked"]) and entry["properties"]["answer"]["enum"] == ["yes", "no"]
        wanted = [f for f in ("claim", "answer", "note", "evidence", "evidence_sets", "completeness") if f'"{f}": ' in r.prompt.split("Reply with one JSON object")[1]]
        assert list(entry["properties"]) == entry["required"] == wanted
        for f in ("evidence", "evidence_sets"):                                                 # any text, any number, none included
            assert entry["properties"].get(f, {}) in ({}, {"type": "array", "items": {"type": "string"}},
                                                      {"type": "array", "items": {"type": "array", "items": {"type": "string"}}})
        words = set(re.findall(r"\w+", r.decoding.schema))
        assert not words & {x.id for x in worlds[r.tags["world"]].view.atoms}
    free = example_requests(dataclasses.replace(c, output_mode="free"), "qwen")
    first = lambda x: {r.prompt for r in x if not r.tags["artifacts"]}                          # later ones quote scripted answers
    assert first(free) == first(requests["qwen"]) and not any(r.decoding.schema for r in free)


def test_sessions_and_batches_say_how_requests_were_scheduled(tmp_path, node):
    _, live = files(tmp_path)
    assert gather(live, tmp_path, "a") == 0
    store = ResponseStore(tmp_path / "a" / "responses.db")
    s, = store.log("session")
    assert s["batch"] == 256 and s["order_seed"] == 0 and "engine" in s
    sent = [k for b in store.log("batch") for k in b["keys"]]
    assert len(sent) == len(set(sent)) and set(sent) == {k for k, in store.db.execute("SELECT key FROM responses")}
    assert all(len(b["keys"]) == b["requests"] <= b["limit"] for b in store.log("batch"))
    assert gather_more(live, tmp_path, "a", "a2") == 0                                         # a second run sends the same batches
    assert [b["keys"] for b in ResponseStore(tmp_path / "a2" / "responses.db").log("batch")] == [b["keys"] for b in store.log("batch")]


def test_the_settings_an_engine_chose_for_itself_are_read_from_it():
    from types import SimpleNamespace as N
    engine = N(llm_engine=N(vllm_config=N(scheduler_config=N(max_num_seqs=64, policy="fcfs"), cache_config=N(num_gpu_blocks=619))))
    x = local.effective(engine)
    assert x["scheduler_config"]["max_num_seqs"] == 64 and x["cache_config"]["num_gpu_blocks"] == 619
    assert x["kernel_config"]["enable_flashinfer_autotune"] == "unknown" and json.dumps(x)


def test_the_pilot_configuration_is_pinned_and_fits_its_limits():
    c = load_config("configs/pilot.toml")
    assert set(c.models) == {"larger", "smaller"} and c.worlds == 42
    for name in c.models:
        m = c.local(name)
        assert m.gpus == 1 and m.template == {"enable_thinking": False} and m.prompt_ends_with == "<think>\n\n</think>\n\n"
        assert m.stop_token_ids == (248046, 248044) and m.engine["enable_prefix_caching"] is False
        assert m.engine == c.local("larger").engine and m.engine["max_num_seqs"] == 64            # the same settings for both
        listed = json.loads(open("deltaai/checkpoints.json").read())[f"{m.checkpoint}@{m.revision}"]
        assert {"config.json", "tokenizer.json", "chat_template.jinja", "LICENSE"} <= set(listed["files"])
        assert all(len(h) == 64 for h in listed["files"].values())


def test_reasoning_tags_are_counted_in_the_pilot_report(tmp_path):
    from vfstudy.analysis import planning
    c = load_config({"name": "x", "backend": "local", "worlds": 3, "arms": ["once"],
                     "models": {"a": {"checkpoint": "o/a", "revision": REVISION, "max_model_len": 20000}}})
    requests = example_requests(c)
    b = LocalBackend(Engine({r.prompt: "<think>x</think> no" for r in requests}), Tokenizer(), Params, c.local("a"), "0")
    runs, _ = collect(c, "a", b, ResponseStore(":memory:"), make_worlds(c))
    assert planning(runs)["models"]["a"]["answers with"]["reasoning tags"] == 3
