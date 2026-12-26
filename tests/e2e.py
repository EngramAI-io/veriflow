"""Shared by the end-to-end tests: one pool of worlds, and a short way to run agents with known faults."""
from functools import lru_cache

from vfstudy.model import Role
from vfstudy.run import Config, execute, make_worlds

ALL = {r.value: 1.0 for r in Role}


@lru_cache
def pool(n=126):
    return make_worlds(Config("t", "scripted", n, {"m": {}}))


def run(arms, n=126, analysis=False, seed=0, draws=1000, **faults):
    more = {k: faults.pop(k) for k in ("h6", "replay_policies", "replay_most") if k in faults}
    c = Config("t", "scripted", n, {"m": faults}, arms=tuple(arms), seed=seed, draws=draws, **more)
    return execute(c, worlds=pool()[:n], analysis=analysis)


def blind(rate):
    return {r.value: rate for r in Role}
