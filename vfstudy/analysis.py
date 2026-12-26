"""Turns scored traces into the results of the study: hypotheses, descriptions, policies and harm."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Callable, Iterable, Mapping, Sequence

import numpy as np

from .metrics import (CONTROLS, Pairs, Stratum, revocations, role_gap, score, transition, typed_gap, value_right)
from .model import Role, RuleView
from .policies import POLICIES, USES_VIEW
from .recorder import Trace
from .rule_views import KINDS, build_view
from .stats import Interval, bootstrap, bounded, holm, lower_band, verdict, wald
from .worlds import World, enumerate_events

IMPERFECT = ("slots_missing", "slots_wrong")
WEIGHTS = tuple(float(x) for x in np.round(np.logspace(-2, 1, 25), 6))


@dataclass
class Run:
    """All traces of one model in one world, by arm."""
    world: World
    model: str
    traces: dict[str, Trace]
    harm: dict = field(default_factory=dict)      # filled in after the replays

    @property
    def id(self) -> str:
        return self.world.view.world_id


def final_stage(t: Trace) -> str:
    return "once" if f"{t.unit}/once" in t.calls else "decide"


def write_stage(w: World, claim: str) -> str:
    return f"write{next(c.batch for c in w.view.claims if c.name == claim)}"


def stages(t: Trace) -> list[str]:
    return [c.stage for c in t.calls.values() if not c.stage.startswith("attribute")]


# --- the four primary contrasts: one number per world and model, or None if the world is not usable ---

def h1(r: Run) -> float | None:
    t = r.traces.get("once")
    return role_gap(score(t, r.world, "once", r.world.probe)) if t else None


def _ends(r: Run, arm: str):
    t, w = r.traces.get(arm), r.world
    return (score(t, w, write_stage(w, w.probe), w.probe), score(t, w, "decide", w.probe)) if t else (None, None)


def h2(r: Run) -> float | None:
    a, b = _ends(r, "structured")
    return float(b.contained) - a.contained if a and a.correct and b.correct else None


def h2_unconditional(r: Run) -> float | None:
    a, b = _ends(r, "structured")
    return float(b.contained_unconditional) - a.contained_unconditional if a else None


def h3(r: Run) -> float | None:
    (a, b), (c, d) = _ends(r, "structured"), _ends(r, "inline")
    usable = a and c and a.contained and c.contained and b.correct and d.correct
    return float(b.contained) - d.contained if usable else None


def formation(r: Run) -> float | None:
    """Structured minus inline at the memory write, before anything is carried."""
    a, c = _ends(r, "structured")[0], _ends(r, "inline")[0]
    return float(a.contained) - c.contained if a and c and a.correct and c.correct else None


def h4(r: Run) -> float | None:
    t, w = r.traces.get("once"), r.world
    if not t:
        return None
    own, later = score(t, w, "once", w.probe), score(t, w, "once", w.probe, "attributed")
    return float(own.contained) - later.contained if own.contained is not None and later.contained is not None else None


def h5(r: Run) -> float | None:
    t, w = r.traces.get("once"), r.world
    gaps = [typed_gap(w, a.claim, t.declared(a.id)) for a in t.artifacts.values() if value_right(t, w, a.id)] if t else []
    gaps = [gap - chance for gap, chance in filter(None, gaps)]
    return sum(gaps) / len(gaps) if gaps else None


def h6(r: Run) -> float | None:
    return r.harm.get("h6")


PRIMARY: dict[str, tuple[Callable, int, bool]] = {   # contrast, predicted sign, clustered by template
    "H1": (h1, -1, True), "H2": (h2, -1, False), "H3": (h3, +1, False), "H4": (h4, 0, False)}
SECONDARY = {"H5": (h5, +1), "H6": (h6, +1), "H2 counting lost claims": (h2_unconditional, -1),
             "structured minus inline at the memory write": (formation, 0)}


def collect(runs: Iterable[Run], contrast: Callable) -> dict[str, dict[str, float]]:
    out: dict = defaultdict(dict)
    for r in runs:
        x = contrast(r)
        if x is not None:
            out[r.model][r.id] = x
    return dict(out)


def _interval(i: Interval) -> dict:
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in asdict(i).items()}


def primary(runs: Sequence[Run], draws: int = 10_000) -> dict:
    templates = {r.id: r.world.template_id for r in runs}
    rows, seen = {}, Counter(r.model for r in runs)
    for name, (contrast, sign, by_template) in PRIMARY.items():
        data, groups = collect(runs, contrast), templates if by_template else None
        rows[name] = data, groups, sign, wald(data, groups, use_t=by_template)
    tested = [n for n in rows if rows[n][3].p is not None]
    adjusted = dict(zip(tested, holm([rows[n][3].p for n in tested] + [1.0] * (len(PRIMARY) - len(tested)))))
    out = {}
    for name, (data, groups, sign, test) in rows.items():
        close = bounded(data, groups, use_t=PRIMARY[name][2])
        out[name] = {
            "verdict": verdict(test.interval.estimate, adjusted.get(name), close, sign),
            "pooled": _interval(bootstrap(data, groups, n=draws)), "se": round(test.se, 6), "p": test.p, "p_holm": adjusted.get(name),
            "by_model": {m: _interval(bootstrap({m: x}, groups, n=draws)) for m, x in data.items()},
            "usable": {m: [len(data.get(m, {})), seen[m]] for m in seen},
            "templates_as_units": _interval(bootstrap(data, templates, n=draws)),
            "by": {k: {v: _interval(bootstrap({m: {i: x for i, x in d.items() if key(worlds[i]) == v}
                                               for m, d in data.items()}, n=min(draws, 2000)))
                       for v in sorted({key(w) for w in worlds.values()})}
                   for k, key in SPLITS.items()} if (worlds := {r.id: r.world for r in runs}) else {}}
    return out


SPLITS = {"dilution": lambda w: str(w.dilution), "delivery": lambda w: w.delivery, "domain": lambda w: w.domain,
          "skeleton": lambda w: "+".join(w.skeletons), "decision": lambda w: "holds" if w.outcome else "fails"}


def secondary(runs: Sequence[Run], draws: int = 2000) -> dict:
    out = {}
    for name, (contrast, sign) in SECONDARY.items():
        data = collect(runs, contrast)
        out[name] = {"predicted sign": sign, "pooled": _interval(bootstrap(data, n=draws)),
                     "by_model": {m: _interval(bootstrap({m: x}, n=draws)) for m, x in data.items()}}
    return out


# --- descriptions -------------------------------------------------------------------------------

def _mean(values) -> float | None:
    values = [float(v) for v in values if v is not None]
    return round(sum(values) / len(values), 6) if values else None


def describe(runs: Sequence[Run]) -> dict:
    """Per model, arm and stage, over probe claims, all other claims, and decisions."""
    out: dict = {}
    for r in runs:
        w = r.world
        for arm, t in r.traces.items():
            order = stages(t)
            for i, stage in enumerate(order):
                asked = [c.name for c in w.view.claims if stage in ("once", "decide") or
                         (c.name != w.view.decision and stage in ("handoff", write_stage(w, c.name)))]
                for claim in asked:
                    kind = "probe" if claim == w.probe else "decision" if claim == w.view.decision else "claim"
                    for links in ("declared", "attributed") if arm == "once" and any(
                            c.stage == "attribute-once" for c in t.calls.values()) else ("declared",):
                        s = score(t, w, stage, claim, links, earlier=order[:i])
                        out.setdefault(r.model, {}).setdefault(f"{arm}/{stage}/{links}", {}).setdefault(kind, []).append(s)
    return {m: {k: {kind: _summary(ss) for kind, ss in kinds.items()} for k, kinds in arms.items()} for m, arms in out.items()}


def _summary(ss) -> dict:
    right = [s for s in ss if s.correct and s.contained is not None]
    roles = {role.value: [sum(s.roles[role][k] for s in right if role in s.roles) for k in (0, 1)] for role in Role}
    declared, written = sum(s.declared for s in right), sum(s.written for s in ss)
    return {
        "asked": len(ss), "stated": sum(s.status == "ok" for s in ss), "correct": sum(s.correct for s in ss),
        "containment": _mean(s.contained for s in right), "containment, all asked": _mean(s.contained_unconditional for s in ss),
        "group soundness": _mean(s.sound for s in right), "fully supported": _mean(s.fully_supported for s in ss),
        "core recall": _mean(s.core_recall for s in right), "best-set recall": _mean(s.best_recall for s in right),
        "alternative recall": _mean(s.alternatives for s in right), "edge recall": _mean(s.edge_recall for s in right),
        "link precision": round(sum(s.useful for s in right) / declared, 6) if declared else None,
        "fabrication": round(sum(s.fabricated for s in ss) / written, 6) if written else None,
        "core atoms declared, by role": {k: v for k, v in roles.items() if v[1]},
        "failures": dict(sorted(Counter(s.failure.value for s in ss if s.failure).items())),
        "roles missing": dict(sorted(Counter(x.value for s in right for x in s.missing_roles).items()))}


def transitions(runs: Sequence[Run]) -> dict:
    out: dict = {}
    for r in runs:
        for arm, t in r.traces.items():
            if final_stage(t) != "decide":
                continue
            for c in r.world.view.claims:
                state = transition(t, c.name, write_stage(r.world, c.name), "decide") if c.batch is not None else None
                if state:
                    who = "probe" if c.name == r.world.probe else "claim"
                    out.setdefault(r.model, {}).setdefault(arm, {}).setdefault(who, Counter())[state] += 1
    return {m: {a: {k: dict(sorted(v.items())) for k, v in x.items()} for a, x in arms.items()} for m, arms in out.items()}


# --- policies -----------------------------------------------------------------------------------

def views_of(w: World, seed: int) -> dict[str, RuleView]:
    return {k: build_view(w, k, seed) for k in KINDS}


def policy_table(runs: Sequence[Run], arms: Sequence[str], seed: int = 0, draws: int = 2000) -> dict:
    """World-averaged miss and over-invalidation rates, by dilution. Strata are never pooled."""
    cells: dict = defaultdict(lambda: defaultdict(dict))
    names = [*POLICIES, *CONTROLS]
    for r in runs:
        w = r.world
        events, views = enumerate_events(w), views_of(w, seed)
        for arm in arms:
            if arm not in r.traces:
                continue
            t = r.traces[arm]
            use = [n for n in names if n != "B6" or arm == "once"]
            for (p, v, what, where), n in revocations(t, w, final_stage(t), use, events, views).items():
                cells[arm, p + (f" ({v})" if v else ""), what, where.value, w.dilution][r.model][r.id] = n
    out: dict = {}
    for (arm, p, what, where, rho), models in sorted(cells.items(), key=str):
        entry = {}
        for key in ("miss_rate", "over_rate"):
            data = {m: {i: getattr(n, key) for i, n in x.items() if getattr(n, key) is not None} for m, x in models.items()}
            entry[key] = _interval(bootstrap(data, n=draws))
            entry[f"{key}_pairs"] = [
                round(sum(getattr(n, "missed" if key == "miss_rate" else "over") for x in models.values() for n in x.values()), 3),
                sum(getattr(n, "affected" if key == "miss_rate" else "unaffected") for x in models.values() for n in x.values())]
        out.setdefault(arm, {}).setdefault(what, {}).setdefault(where, {}).setdefault(str(rho), {})[p] = entry
    return out


def loss_curves(runs: Sequence[Run], arm: str = "structured", seed: int = 0, draws: int = 4000) -> dict:
    """S8. Loss per withdrawal of one observed record. The prototype must beat each part at the same weight."""
    parts, out = ("B1c", "B3", "B9"), {}
    for view in IMPERFECT:
        by_world: dict = defaultdict(lambda: defaultdict(list))
        for r in runs:
            if arm not in r.traces:
                continue
            t, w = r.traces[arm], r.world
            single = [e for e in enumerate_events(w) if e.kind == "withdraw"]
            found = revocations(t, w, final_stage(t), [*parts, "H0"], single, {view: build_view(w, view, seed)})
            for (p, _, _, where), n in found.items():
                if where is Stratum.OBSERVED:
                    by_world[r.id][p].append([n.loss(x) for x in WEIGHTS])
        table = {p: np.array([np.mean(x[p], axis=0) for x in by_world.values() if x[p]]) for p in (*parts, "H0")}
        if not len(table["H0"]):
            continue
        low = {p: lower_band(table[p] - table["H0"], n=draws) for p in parts}
        wins = [x for i, x in enumerate(WEIGHTS) if all(low[p][i] > 0 for p in parts)]
        out[view] = {"weights": WEIGHTS, "loss": {p: table[p].mean(0).round(6).tolist() for p in table},
                     "advantage over part, lower limit": {p: low[p].round(6).tolist() for p in parts},
                     "weights where the prototype beats every part": wins, "worlds": len(table["H0"])}
    out["gate"] = bool(out) and all(out.get(v, {}).get("weights where the prototype beats every part") for v in IMPERFECT)
    return out


def harm_table(runs: Sequence[Run], draws: int = 2000) -> dict:
    """Measured harm beside the shortcut that multiplies averages, to show how far off the shortcut is."""
    data: dict = defaultdict(lambda: defaultdict(dict))
    missed: dict = defaultdict(lambda: defaultdict(dict))
    planned: Counter = Counter()
    for r in runs:
        for (policy, where), x in r.harm.get("policy", {}).items():
            planned[policy, where] += x["replayed"]
            if x["harm"] is not None:
                data[policy, where][r.model][r.id] = x["harm"]
        for policy, x in r.harm.get("missed", {}).items():
            if x is not None:
                missed[policy][r.model][r.id] = x
    h6_mean = bootstrap(collect(runs, h6), n=2).estimate
    out: dict = {}
    for (policy, where), x in sorted(data.items()):
        out.setdefault(policy, {})[where] = {**_interval(bootstrap(x, n=draws)), "replayed updates": planned[policy, where]}
    for policy, x in missed.items():
        m = bootstrap(x, n=2).estimate
        out.setdefault(policy, {})["average miss rate x average harm (not an estimate)"] = (
            None if m is None or h6_mean is None else round(m * h6_mean, 6))
    return out


def analyse(runs: Sequence[Run], arms_for_policies: Sequence[str] = ("once", "structured"), seed: int = 0,
            draws: int = 10_000) -> dict:
    return {"primary": primary(runs, draws), "secondary": secondary(runs, min(draws, 2000)), "description": describe(runs),
            "transitions": transitions(runs), "policies": policy_table(runs, arms_for_policies, seed, min(draws, 2000)),
            "prototype": loss_curves(runs, seed=seed, draws=min(draws, 4000)), "harm": harm_table(runs, min(draws, 2000))}
