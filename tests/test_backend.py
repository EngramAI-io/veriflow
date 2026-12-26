import dataclasses

import pytest

from vfstudy.backend import (BackendInfo, CacheMiss, CachedBackend, Decoding, Request, Response, ResponseStore,
                             Usage, run_batch, shard)

INFO = BackendInfo("scripted", "rev1", "tok1", "none", "0", "none", "none")


class Echo:
    info = INFO

    def __init__(self):
        self.seen = []

    def complete_batch(self, requests):
        self.seen += requests
        return [Response(r.prompt.upper(), "stop", prompt_tokens=len(r.prompt), generated_tokens=2) for r in requests]


def reqs(*prompts):
    return [Request(p, Decoding()) for p in prompts]


def test_cache_key_covers_everything_that_can_change_the_output():
    base = Request("p", Decoding())
    key = base.key(INFO)
    assert key == Request("p", Decoding(), tags={"stage": "x"}).key(INFO)
    others = [Request("q", Decoding()).key(INFO)]
    others += [Request("p", dataclasses.replace(Decoding(), **{f: v})).key(INFO) for f, v in
               dict(temperature=0.5, top_p=0.9, seed=1, max_tokens=5, output_mode="json_schema", schema="{}").items()]
    others += [base.key(dataclasses.replace(INFO, **{f.name: "other"})) for f in dataclasses.fields(INFO)]
    assert len({key, *others}) == 1 + len(others)


def test_finished_requests_are_not_repeated(tmp_path):
    backend, store = Echo(), ResponseStore(tmp_path / "r.db")
    assert [r.text for r in run_batch(reqs("a", "b"), backend, store)] == ["A", "B"]
    again = ResponseStore(tmp_path / "r.db")
    assert [r.text for r in run_batch(reqs("b", "c", "a"), backend, again)] == ["B", "C", "A"]
    assert [r.prompt for r in backend.seen] == ["a", "b", "c"]


def test_identical_requests_in_a_batch_are_sent_once(tmp_path):
    backend = Echo()
    out = run_batch(reqs("a", "a"), backend, ResponseStore(tmp_path / "r.db"))
    assert len(backend.seen) == 1 and out[0] == out[1]


def test_interrupted_batch_keeps_what_was_finished(tmp_path):
    class Dies(Echo):
        def complete_batch(self, requests):
            if any(r.prompt == "c" for r in requests):
                raise RuntimeError("node failure")
            return super().complete_batch(requests)
    store = ResponseStore(tmp_path / "r.db")
    with pytest.raises(RuntimeError):
        run_batch(reqs("a", "b", "c"), Dies(), store, batch_size=2)
    backend = Echo()
    run_batch(reqs("a", "b", "c"), backend, ResponseStore(tmp_path / "r.db"))
    assert [r.prompt for r in backend.seen] == ["c"]


def test_wrong_number_of_answers_is_an_error(tmp_path):
    class Short(Echo):
        def complete_batch(self, requests):
            return super().complete_batch(requests)[:-1]
    with pytest.raises(RuntimeError):
        run_batch(reqs("a", "b"), Short(), ResponseStore(tmp_path / "r.db"))


def test_cached_backend_fails_on_a_miss(tmp_path):
    store = ResponseStore(tmp_path / "r.db")
    run_batch(reqs("a"), Echo(), store)
    cached = CachedBackend(store, INFO)
    assert cached.complete_batch(reqs("a"))[0].text == "A"
    with pytest.raises(CacheMiss):
        cached.complete_batch(reqs("z"))


def test_stored_responses_cannot_be_changed(tmp_path):
    import sqlite3
    store = ResponseStore(tmp_path / "r.db")
    run_batch(reqs("a"), Echo(), store)
    with pytest.raises(sqlite3.IntegrityError):
        store.db.execute("UPDATE responses SET body=''")
    with pytest.raises(sqlite3.IntegrityError):
        store.db.execute("DELETE FROM responses")


def test_shards_partition_the_work():
    ids = [f"w{i}" for i in range(100)]
    parts = [shard(ids, i, 7) for i in range(7)]
    assert sorted(x for p in parts for x in p) == sorted(ids)
    assert parts[3] == shard(list(reversed(ids)), 3, 7)


def test_usage_adds_up_and_derives_gpu_hours():
    u = Usage()
    u.add(Response("x", "stop", prompt_tokens=100, cached_prompt_tokens=60, generated_tokens=20))
    u.add(Response("x", "length", prompt_tokens=50, generated_tokens=30))
    u.add_wall(seconds=1800, gpus=2)
    assert (u.requests, u.prompt_tokens, u.cached_prompt_tokens, u.generated_tokens) == (2, 150, 60, 50)
    assert u.gpu_hours == 1.0 and u.generated_per_second == pytest.approx(50 / 1800) and u.truncated == 1


def test_engine_errors_are_never_stored(tmp_path):
    class Broken(Echo):
        def complete_batch(self, requests):
            return [Response("", "error") for _ in requests]
    store = ResponseStore(tmp_path / "r.db")
    with pytest.raises(RuntimeError):
        run_batch(reqs("a"), Broken(), store)
    assert run_batch(reqs("a"), Echo(), store)[0].text == "A"


def test_shards_can_be_merged(tmp_path):
    a, b = ResponseStore(tmp_path / "a.db"), ResponseStore(tmp_path / "b.db")
    run_batch(reqs("a", "b"), Echo(), a)
    run_batch(reqs("b", "c"), Echo(), b)
    assert a.merge(b) == 1 and a.merge(b) == 0
    assert [r.text for r in CachedBackend(a, INFO).complete_batch(reqs("a", "b", "c"))] == ["A", "B", "C"]


def test_usage_covers_stored_answers_and_counts_each_once(tmp_path):
    first, store = Usage(), ResponseStore(tmp_path / "r.db")
    run_batch(reqs("a", "bb"), Echo(), store, usage=first)
    resumed = Usage()
    run_batch(reqs("a", "bb"), Echo(), ResponseStore(tmp_path / "r.db"), usage=resumed)
    run_batch(reqs("a", "a"), Echo(), ResponseStore(tmp_path / "r.db"), usage=resumed)
    assert resumed == first and first.requests == 2 and first.prompt_tokens == 3
