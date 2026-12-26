"""Turns scored traces into the results of the study: hypotheses, descriptions, policies and harm."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Callable, Iterable, Mapping, Sequence

import numpy as np

from .metrics import (CONTROLS, Pairs, Stratum, older_records, revocations, role_gap, score, scored, transition, typed_gap, value_right)
from .model import PERMISSIVE, Role, RuleView
from .policies import POLICIES
from .recorder import Trace
from .rule_views import KINDS, build_view
from .schema import CLAIM_WORDS, GROUPED_WORDS, Carriage, words_used
from .stats import ALPHA, MIN_WORLDS, Interval, bootstrap, bounded, critical, enough, holm, lower_band, rate, verdict, wald
from .worlds import World, enumerate_events, labels, support_ids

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


def _gaps(r: Run) -> list[tuple[bool, float] | None]:
    """One entry per incomplete claim of the single call: (a type is empty, chance of that), or None if not eligible."""
    t, w = r.traces.get("once"), r.world
    if not t:
        return []
    mine = [a for a in scored(t, w, "once")[0] if not score(t, w, "once", a.claim).contained]
    return [typed_gap(w, a.claim, t.declared(a.id)) for a in mine]


def h5(r: Run) -> float | None:
    gaps = [gap - chance for gap, chance in filter(None, _gaps(r))]
    return sum(gaps) / len(gaps) if gaps else None


def h6(r: Run) -> float | None:
    return r.harm.get("h6")


def compression(r: Run) -> float | None:
    """Containment at the memory write minus containment in the single call. Not carriage."""
    t, w = r.traces.get("once"), r.world
    a, b = score(t, w, "once", w.probe) if t else None, _ends(r, "structured")[0]
    return float(b.contained) - a.contained if a and b and a.correct and b.correct else None


def _over_claims(first: str, second: str, value: Callable) -> Callable:
    """Second arm minus first, averaged over the propositions for which both have a value."""
    def contrast(r: Run) -> float | None:
        if first not in r.traces or second not in r.traces:
            return None
        pairs = [[value(score(r.traces[arm], r.world, "once", c.name)) for arm in (first, second)] for c in r.world.view.claims]
        pairs = [float(y) - float(x) for x, y in pairs if x is not None and y is not None]
        return sum(pairs) / len(pairs) if pairs else None
    return contrast


PRIMARY: dict[str, tuple[Callable, int, bool]] = {   # contrast, predicted sign, clustered by template
    "H1": (h1, -1, True), "H2": (h2, -1, False), "H3": (h3, +1, False), "H4": (h4, 0, False)}
SECONDARY = {
    "H5": (h5, +1), "H6": (h6, +1), "H2 counting lost claims": (h2_unconditional, -1),
    "structured minus inline at the memory write": (formation, 0), "memory write minus single call": (compression, 0),
    "S1: alternatives, grouped minus flat": (_over_claims("once", "once, grouped", lambda s: s.alternatives), +1),
    "S3: correct answers, links requested minus not": (_over_claims("once, no links", "once", lambda s: s.correct), 0),
    "containment, 40 minus 25 words, structured": (lambda r: _between(r, "structured", "structured, 40 words", "decide"), 0),
    "containment, 40 minus 25 words, inline": (lambda r: _between(r, "inline", "inline, 40 words", "decide"), 0),
    "containment, wording 1 minus main": (lambda r: _between(r, "once", "once, wording 1", "once"), 0),
    "containment, wording 2 minus main": (lambda r: _between(r, "once", "once, wording 2", "once"), 0)}
FEWEST_GAPS = 100        # H5 gets no verdict for a model with fewer incomplete claims


def _between(r: Run, first: str, second: str, stage: str) -> float | None:
    if first not in r.traces or second not in r.traces:
        return None
    a, b = (score(r.traces[x], r.world, stage, r.world.probe) for x in (first, second))
    return float(b.contained) - a.contained if a.correct and b.correct else None


def collect(runs: Iterable[Run], contrast: Callable) -> dict[str, dict[str, float]]:
    out: dict = defaultdict(dict)
    for r in runs:
        x = contrast(r)
        if x is not None:
            out[r.model][r.id] = x
    return dict(out)


def _interval(i: Interval) -> dict:
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in asdict(i).items()}


def _levels(runs: Sequence[Run]) -> dict[str, dict]:
    """What the two sides of each primary contrast look like, over the worlds that enter it.

    A difference near zero means something else at 0.95 than at 0.05, so no verdict is shown without these.
    """
    out: dict = {}
    def add(name, model, **sides):
        for k, v in sides.items():
            out.setdefault(name, {}).setdefault(model, {}).setdefault(k, []).append(float(v))
    for r in runs:
        w = r.world
        if h1(r) is not None:
            roles = {x: got / of for x, (got, of) in score(r.traces["once"], w, "once", w.probe).roles.items()}
            loose = [v for k, v in roles.items() if k in PERMISSIVE]
            add("H1", r.model, **{"permissive roles": sum(loose) / len(loose), "value": roles[Role.VALUE]})
        if h2(r) is not None:
            a, b = _ends(r, "structured")
            add("H2", r.model, **{"at the memory write": a.contained, "at the end": b.contained})
        if h3(r) is not None:
            add("H3", r.model, structured=_ends(r, "structured")[1].contained, inline=_ends(r, "inline")[1].contained)
        if h4(r) is not None:
            t = r.traces["once"]
            add("H4", r.model, **{"self-declared": score(t, w, "once", w.probe).contained,
                                  "attributed": score(t, w, "once", w.probe, "attributed").contained})
    return {n: {m: {k: _mean(v) for k, v in sides.items()} for m, sides in ms.items()} for n, ms in out.items()}


def _why_out(r: Run, name: str) -> str:
    """Why a world does not enter a primary contrast."""
    w = r.world
    if name in ("H1", "H4"):
        t = r.traces.get("once")
        s = score(t, w, "once", w.probe) if t else None
        if s and s.correct and name == "H4":
            s = score(t, w, "once", w.probe, "attributed")
        found = [("", s)]
    else:
        arms = ("structured",) if name == "H2" else ("structured", "inline")
        found = [(f"{arm}, {where}: ", s) for arm in arms for where, s in zip(("memory write", "end"), _ends(r, arm))]
    for where, s in found:
        if s is None:
            return "condition not run"
        if not s.correct or s.status == "no attribution":
            return where + (s.failure.value if s.failure else "wrong value")
        if name == "H3" and "write" in where and not s.contained:
            return where + "links already insufficient"
    return "no evidence of both kinds"


def primary(runs: Sequence[Run], draws: int = 10_000) -> dict:
    templates, worlds = {r.id: r.world.template_id for r in runs}, {r.id: r.world for r in runs}
    seen, levels, rows, out = Counter(r.model for r in runs), _levels(runs), {}, {}
    for name, (contrast, sign, by_template) in PRIMARY.items():
        data, groups = collect(runs, contrast), templates if by_template else None
        rows[name] = data, groups, sign, wald(data, groups) if enough(data, list(seen)) else None
    tested = [n for n in rows if rows[n][3] and rows[n][3].p is not None]
    adjusted = dict(zip(tested, holm([rows[n][3].p for n in tested] + [1.0] * (len(PRIMARY) - len(tested)))))
    for name, (data, groups, sign, test) in rows.items():
        pooled = bootstrap(data, groups, n=draws)
        out[name] = {
            "verdict": verdict(pooled.estimate, adjusted.get(name), bool(test) and bounded(data, groups), sign),
            "levels": levels.get(name, {}), "pooled": _interval(pooled),
            "se": round(test.se, 6) if test else None, "p": test.p if test else None, "p_holm": adjusted.get(name),
            "by_model": {m: _interval(bootstrap({m: x}, groups, n=draws)) for m, x in data.items()},
            "usable": {m: [len(data.get(m, {})), seen[m]] for m in seen},
            "not usable because": {m: dict(sorted(Counter(_why_out(r, name) for r in runs if r.model == m and
                                                          r.id not in data.get(m, {})).items())) for m in seen},
            "templates_as_units": _interval(bootstrap(data, templates, n=draws)),
            "by": {k: {v: _interval(bootstrap({m: {i: x for i, x in d.items() if key(worlds[i]) == v}
                                               for m, d in data.items()}, n=min(draws, 2000)))
                       for v in sorted({key(w) for w in worlds.values()})} for k, key in SPLITS.items()}}
    return out


SPLITS = {"dilution": lambda w: str(w.dilution), "delivery": lambda w: w.delivery, "domain": lambda w: w.domain,
          "skeleton": lambda w: "+".join(w.skeletons), "decision": lambda w: "holds" if w.outcome else "fails"}


def secondary(runs: Sequence[Run], draws: int = 2000) -> dict:
    """Same reading as the primary contrasts, but outside their family and without correction."""
    out, models = {}, sorted({r.model for r in runs})
    gaps = {m: [g for r in runs if r.model == m for g in _gaps(r)] for m in models}
    eligible = {m: [g for g in gaps[m] if g is not None] for m in models}
    for name, (contrast, sign) in SECONDARY.items():
        data = collect(runs, contrast)
        if not data:
            continue
        ready = enough(data, models) and (name != "H5" or all(len(x) >= FEWEST_GAPS for x in eligible.values()))
        test = wald(data) if ready else None
        out[name] = {"predicted sign": sign, "pooled": _interval(bootstrap(data, n=draws)), "p, not corrected": test.p if test else None,
                     "verdict, not corrected": verdict(test.interval.estimate, test.p, bounded(data), sign) if test else "inconclusive",
                     "by_model": {m: _interval(bootstrap({m: x}, n=draws)) for m, x in data.items()}}
    if "H5" in out:
        out["H5"]["claims"] = {m: {
            "incomplete": len(gaps[m]), "with single and repeated types": len(eligible[m]),
            "of these, a whole type is missing": _mean(g for g, _ in eligible[m]), "expected by chance": _mean(c for _, c in eligible[m])}
            for m in models}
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
                if stage in ("handoff", "decide"):                       # a claim lost earlier was not asked for again
                    before = ["handoff"] if stage == "decide" and "handoff" in order else order[:i]
                    asked = [n for n in asked if n == w.view.decision or any(t.at(b, n) for b in before)]
                for claim in asked:
                    kind = "probe" if claim == w.probe else "decision" if claim == w.view.decision else "claim"
                    for links in ("declared", "attributed") if arm == "once" and any(
                            c.stage == "attribute-once" for c in t.calls.values()) else ("declared",):
                        s = score(t, w, stage, claim, links, earlier=order[:i])
                        out.setdefault(r.model, {}).setdefault(f"{arm}/{stage}/{links}", {}).setdefault(kind, []).append((s, labels(w)[claim]))
    return {m: {k: {kind: _summary([s for s, _ in ss], "grouped" in k, sum(y for _, y in ss)) for kind, ss in kinds.items()} for k, kinds in arms.items()} for m, arms in out.items()}


def _summary(ss, grouped: bool, yes: int) -> dict:
    right = [s for s in ss if s.correct and s.contained is not None]
    roles = {role.value: [sum(s.roles[role][k] for s in right if role in s.roles) for k in (0, 1)] for role in Role}
    declared, written = sum(s.declared for s in right), sum(s.written for s in ss)
    return {
        "asked": len(ss), "stated": sum(s.status in ("ok", "no attribution") for s in ss), "correct": sum(s.correct for s in ss), "correct if always answering the commoner way": max(yes, len(ss) - yes),
        "containment": _mean(s.contained for s in right), "containment, all asked": _mean(s.contained_unconditional for s in ss),
        "group soundness (grouped links only)": _mean(s.sound for s in right) if grouped else None, "fully supported": _mean(s.fully_supported for s in ss),
        "core recall": _mean(s.core_recall for s in right), "best-set recall": _mean(s.best_recall for s in right),
        "alternative recall": _mean(s.alternatives for s in right), "edge recall": _mean(s.edge_recall for s in right),
        "link precision": round(sum(s.useful for s in right) / declared, 6) if declared else None,
        "fabrication": round(sum(s.fabricated for s in ss) / written, 6) if written else None,
        "core atoms declared, by role": {k: v for k, v in roles.items() if v[1]},
        "failures": dict(sorted(Counter(s.failure.value for s in ss if s.failure).items())),
        "roles missing": dict(sorted(Counter(x.value for s in right for x in s.missing_roles).items()))}


def breakdown(runs: Sequence[Run], arm: str = "once") -> dict:
    """Containment of correct claims by properties of the case (S4, S5), and whether stated confidence is informative (S2)."""
    out: dict = {}
    for r in runs:
        t, w = r.traces.get(arm), r.world
        if not t:
            continue
        mine = out.setdefault(r.model, {"rule delivery": {}, "dilution": {}, "records needed": {}, "_sure": []})
        for a in scored(t, w, final_stage(t))[0]:
            x = float(score(t, w, a.stage, a.claim).contained)
            for k, v in (("rule delivery", w.delivery), ("dilution", str(w.dilution)),
                         ("records needed", str(min(map(len, support_ids(w, a.claim)))))):
                mine[k].setdefault(v, []).append(x)
            if a.completeness is not None:
                mine["_sure"].append((a.completeness, x))
    for m, mine in out.items():
        sure = mine.pop("_sure")
        yes, no = [c for c, x in sure if x], [c for c, x in sure if not x]
        wins = sum((a > b) + 0.5 * (a == b) for a in yes for b in no)
        out[m] = {k: {v: [_mean(x), len(x)] for v, x in sorted(d.items())} for k, d in mine.items()}
        out[m]["confidence: chance that a complete claim is rated above an incomplete one"] = (
            round(wins / (len(yes) * len(no)), 6) if yes and no else None)
    return out


def conflicting_records(runs: Sequence[Run]) -> dict:
    """Does an outdated record mislead the model? [correct, stated] where claims are first answered from records.

    For the probe an older record counts if it says "on file" about something that is not on file any more, which is
    how the pilot of 2026-12-26 was examined. For the other claims any older record about a field in use counts.
    """
    out: dict = {}
    for r in runs:
        w = r.world
        for arm, t in r.traces.items():
            for a in t.artifacts.values():
                call = t.calls[a.call]
                if a.claim == w.view.decision or not call.atoms or a.stage not in ("once", "write0", "write1"):
                    continue
                probe = a.claim == w.probe
                n = older_records(w, a.claim, call.atoms, absence_only=probe)
                x = out.setdefault(r.model, {}).setdefault(arm, {}).setdefault("probe" if probe else "claim", {}).setdefault(
                    "an older record disagrees" if n else "no older record disagrees", [0, 0])
                x[0] += value_right(t, w, a.id)
                x[1] += 1
    return out


def _share(by_world: Mapping[str, tuple[int, int]], draws: int, seed: int = 0) -> dict:
    """Pooled k of n with a 95% interval that resamples whole worlds. If all or none count, resampling shows no
    spread, and Wilson's interval for the number of worlds takes its place."""
    x = np.array([v for v in by_world.values() if v[1]], float).reshape(-1, 2)
    k, n = x.sum(0) if len(x) else (0, 0)
    if not n:
        return {"k": 0, "n": 0, "share": None, "low": None, "high": None, "worlds": 0}
    if k in (0, n):
        low, high = _wilson(len(x) if k else 0, len(x), 0.95)
    else:
        s = x[np.random.default_rng(seed).integers(len(x), size=(draws, len(x)))].sum(1)
        low, high = np.quantile(s[:, 0] / s[:, 1], [0.025, 0.975])
    return {"k": int(k), "n": int(n), "share": round(k / n, 6), "low": round(float(low), 6), "high": round(float(high), 6), "worlds": len(x)}


def omissions(runs: Sequence[Run], draws: int = 2000) -> dict:
    """How often and how badly correct answers lack evidence. Exploratory, outside the family of H1 to H4.

    "a whole kind is missing" is the only gap that a rule naming kinds of evidence can see, so it bounds what the
    hybrid could add. It is counted among incomplete claims for which `typed_gap` is defined.
    """
    counts: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    size: dict = defaultdict(Counter)
    for r in runs:
        w = r.world
        for arm, t in r.traces.items():
            if arm == "no records" or arm == "once, no links":
                continue
            attributed = arm == "once" and any(c.stage == "attribute-once" for c in t.calls.values())
            for a in t.artifacts.values():
                kind = "probe" if a.claim == w.probe else "decision" if a.claim == w.view.decision else "claim"
                stage = "write" if a.stage in ("write0", "write1") else a.stage
                for links in ("declared", "attributed") if attributed else ("declared",):
                    s = score(t, w, a.stage, a.claim, links)
                    if not s.correct or s.contained is None:
                        continue
                    for k in (kind, "all"):
                        at = r.model, f"{arm}/{stage}/{links}", k
                        def add(what, hit, of=1):
                            x = counts[(*at, what)][r.id]
                            x[0] += hit
                            x[1] += of
                        add("incomplete", not s.contained)
                        for role, (got, needed) in s.roles.items():
                            add(f"omitted: {role.value}", needed - got, needed)
                        if not s.contained:
                            atoms = t.declared(a.id, links)
                            size[at][min(len(x - atoms) for x in support_ids(w, a.claim))] += 1
                            gap = typed_gap(w, a.claim, atoms)
                            if gap is not None:
                                add("a whole kind is missing", gap[0])
    out: dict = {}
    for (m, where, k, what), worlds in sorted(counts.items()):
        out.setdefault(m, {}).setdefault(where, {}).setdefault(k, {})[what] = _share(worlds, draws)
    for (m, where, k), c in size.items():
        out[m][where][k]["records missing from the nearest complete set"] = {str(n): c[n] for n in sorted(c)}
    return out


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


SCOPES = {      # name -> (arm, stages, which propositions)
    "single call": ("once", None, None), "single call, grouped links": ("once, grouped", None, None),
    "end of structured chain": ("structured", None, None), "stored memory": ("structured", ("write0", "write1"), None),
    "decision at the end": ("structured", None, "decision")}


def policy_table(runs: Sequence[Run], scopes: Sequence[str] = tuple(SCOPES), seed: int = 0, draws: int = 2000) -> dict:
    """World-averaged miss and over-invalidation rates, by dilution, pooled and per model. Strata are never pooled.

    The miss rate on "decision at the end" for updates is the share of outdated decisions left standing.
    """
    cells: dict = defaultdict(lambda: defaultdict(dict))
    wrong: dict = defaultdict(lambda: [0, 0])
    names = [*POLICIES, *CONTROLS]
    for r in runs:
        w = r.world
        events, views = enumerate_events(w), views_of(w, seed)
        changes = [e for e in events if e.kind in ("update", "update_many")]
        for scope in scopes:
            arm, where_, which = SCOPES[scope]
            if arm not in r.traces:
                continue
            t = r.traces[arm]
            at, only = where_ or (final_stage(t),), {w.view.decision} if which else None
            right, bad = scored(t, w, at, only)
            wrong[scope][0] += bad
            wrong[scope][1] += bad + len(right)
            use = [n for n in names if n != "B6" or arm == "once"]
            found = dict(revocations(t, w, at, use, events, views, claims=only))
            for (p, v, what, where), n in revocations(t, w, at, use, changes, views, by_support=True, claims=only).items():
                found[p, v, "update, scored by lost support", where] = n
            for (p, v, what, where), n in found.items():
                cells[scope, p + (f" ({v})" if v else ""), what, where.value, w.dilution][r.model][r.id] = n
    out: dict = {k: {"artifacts wrong at birth, not scored": v} for k, v in wrong.items()}
    for (scope, p, what, where, rho), models in sorted(cells.items(), key=str):
        out[scope].setdefault(what, {}).setdefault(where, {}).setdefault(str(rho), {})[p] = {
            **_rates(models, draws), "by_model": {m: _rates({m: x}, draws, brief=True) for m, x in models.items()}}
    return out


def _rates(models, draws: int, brief: bool = False) -> dict:
    entry: dict = {}
    every = [n for x in models.values() for n in x.values()]
    for key, hits, of in (("miss_rate", "missed", "affected"), ("over_rate", "over", "unaffected")):
        data = {m: {i: getattr(n, key) for i, n in x.items() if getattr(n, key) is not None} for m, x in models.items()}
        i = _interval(bootstrap(data, n=draws, span=(0.0, 1.0)))
        entry[key] = [i["estimate"], i["low"], i["high"]] if brief else i
        if not brief:
            entry[f"{key}_pairs"] = [round(sum(getattr(n, hits) for n in every), 3), sum(getattr(n, of) for n in every)]
    if not brief:
        entry["precision, pooled pairs"] = Pairs(sum(n.missed for n in every), sum(n.affected for n in every),
                                                 sum(n.over for n in every), sum(n.unaffected for n in every)).precision
    return entry


PARTS = ("B1c", "B3", "B9")


def _losses(r: Run, arm: str, names, view: str, seed: int) -> dict[str, list[float]]:
    t, w = r.traces[arm], r.world
    single = [e for e in enumerate_events(w) if e.kind == "withdraw"]
    found = revocations(t, w, final_stage(t), names, single, {view: build_view(w, view, seed)})
    return {p: [n.loss(x) for x in WEIGHTS] for (p, _, _, where), n in found.items() if where is Stratum.OBSERVED}


def loss_curves(runs: Sequence[Run], arm: str = "structured", seed: int = 0, draws: int = 4000) -> dict:
    """Expected loss per withdrawal of one observed record, a miss costing 1 and a needless invalidation `weight`.

    S8 asks where the prototype beats every one of its parts. It is answered for each model separately, because
    an average can show a gain that most models do not have. Limits hold for all weights at once (97.5%, one-sided).
    """
    out: dict = {"weights": WEIGHTS, "best policy by dilution": {}, "prototype": {}}
    runs = [r for r in runs if arm in r.traces]
    plain = ("B0", "B1c", "B2v", "B3", "B3s", "B5f")       # B1r and B10 equal B1c on observed records
    table: dict = defaultdict(list)
    for r in runs:
        for p, x in _losses(r, arm, plain, "none", seed).items():
            table[r.model, str(r.world.dilution), p].append(x)
    for m, rho in sorted({k[:2] for k in table}):
        mean = {p: np.mean(table[m, rho, p], axis=0) for p in plain if table[m, rho, p]}
        best = [min(mean, key=lambda p: (round(mean[p][i], 9), p)) for i in range(len(WEIGHTS))]
        out["best policy by dilution"].setdefault(m, {})[rho] = [
            [WEIGHTS[i], p] for i, p in enumerate(best) if i == 0 or best[i - 1] != p]
    for view in IMPERFECT:
        found = {(r.model, r.id): (r, _losses(r, arm, [*PARTS, "H0"], view, seed)) for r in runs}
        cuts = {"by_model": lambda r: r.model, "by_dilution": lambda r: f"{r.model}, {r.world.dilution}"}
        for cut, key in cuts.items():
            for v in sorted({key(r) for r in runs}):
                mine = [x for r, x in found.values() if key(r) == v and "H0" in x]
                if len(mine) < 2:
                    continue
                arr = {p: np.array([x[p] for x in mine]) for p in (*PARTS, "H0")}
                low = {p: lower_band(arr[p] - arr["H0"], n=draws) for p in PARTS}
                entry = {"weights where it beats every part": [x for i, x in enumerate(WEIGHTS) if all(low[p][i] > 0 for p in PARTS)],
                         "worlds": len(mine)}
                if cut == "by_model":
                    entry |= {"loss": {p: arr[p].mean(0).round(6).tolist() for p in arr},
                              "advantage over part, lower limit": {p: low[p].round(6).tolist() for p in PARTS}}
                out["prototype"].setdefault(view, {}).setdefault(cut, {})[v] = entry
    wins = lambda m, v: out["prototype"].get(v, {}).get("by_model", {}).get(m, {}).get("weights where it beats every part")
    out["models where the prototype beats every part under both imperfect views"] = sorted(
        {r.model for r in runs if all(wins(r.model, v) for v in IMPERFECT)})
    return out


def harm_table(runs: Sequence[Run], draws: int = 2000) -> dict:
    """Measured harm beside the shortcut that multiplies averages, to show how far off the shortcut is."""
    data: dict = defaultdict(lambda: defaultdict(dict))
    missed: dict = defaultdict(lambda: defaultdict(dict))
    counts: dict = defaultdict(lambda: [0, 0, 0])
    for r in runs:
        for (policy, where), x in r.harm.get("policy", {}).items():
            for i, k in enumerate(("total", "differing", "replayed")):
                counts[policy, where][i] += x[k]
            if x["harm"] is not None:
                data[policy, where][r.model][r.id] = x["harm"]
        for policy, x in r.harm.get("missed", {}).items():
            if x is not None:
                missed[policy][r.model][r.id] = x
    h6_mean = bootstrap(collect(runs, h6), n=2).estimate
    out: dict = {}
    for (policy, where), x in sorted(data.items()):
        out.setdefault(policy, {})[where] = {
            **_interval(bootstrap(x, n=draws)), "updates: all, differing from the oracle, replayed": counts[policy, where],
            "by_model": {m: _interval(bootstrap({m: d}, n=draws)) for m, d in x.items()}}
    for policy, x in missed.items():
        m = bootstrap(x, n=2).estimate
        out.setdefault(policy, {})["average miss rate x average harm (not an estimate)"] = (
            None if m is None or h6_mean is None else round(m * h6_mean, 6))
    pairs = Counter(r.model for r in runs if "h6" in r.harm)
    out["H6 worlds: replayed, without a decision-changing update to a stored claim"] = {
        m: [sum(r.harm.get("h6") is not None for r in runs if r.model == m), sum(r.harm["h6"] is None for r in runs
            if r.model == m and "h6" in r.harm)] for m in pairs}
    return out


# --- planning -----------------------------------------------------------------------------------

USABLE_OUTPUT, CORRECT_PROBES = 0.95, 0.80      # qualification of a model, fixed before the pilot
STOP_CORRECT = 38 / 42                          # with at most one correct claim not contained


def _z(p: float) -> float:
    """Normal quantile for p above one half."""
    return critical(2 * (1 - p))


def _wilson(k: float, n: int, level: float = 0.80) -> tuple[float, float]:
    z = _z((1 + level) / 2)
    mid, half = (k / n + z * z / (2 * n)) / (1 + z * z / n), z * (k / n * (1 - k / n) / n + z * z / (4 * n * n)) ** 0.5 / (1 + z * z / n)
    return max(0.0, mid - half), min(1.0, mid + half)


def worlds_for(square: float, target: float = 0.10, power: float = 0.90, tests: int = len(PRIMARY)) -> int:
    """Usable worlds to detect a paired difference of `target`, given the mean squared difference (the discordance, for
    yes/no outcomes). Normal approximation with the spread under no effect for the test and under `target` for power."""
    root = _z(1 - ALPHA / tests / 2) * square ** 0.5 + _z(power) * max(square - target ** 2, 0.0) ** 0.5
    return int(np.ceil((root / target) ** 2))


def _flattened(t: Trace) -> set[str]:
    for a in t.artifacts:
        t.groups(a)
    return t.flattened


def _from_wording(w: World, claim: str) -> bool:
    """Is the answer right if one says "yes" to positive wording and "no" to negative wording, without any records?"""
    negative = w.decision_negated if claim == w.view.decision else w.parts[claim] == "no"
    return labels(w)[claim] is not negative


def _better_than_chance(runs: Sequence[Run], arm: str) -> tuple[dict, dict, bool]:
    """Over everything but the probe, which is always yes: share of correct answers, gain over answering from the
    wording, and whether the first is surely above one half."""
    rates, gains = {}, {}
    for r in runs:
        if arm in r.traces:
            names = [c.name for c in r.world.view.claims if c.name != r.world.probe]
            rates[r.id] = sum(score(r.traces[arm], r.world, "once", n).correct for n in names) / len(names)
            gains[r.id] = rates[r.id] - sum(_from_wording(r.world, n) for n in names) / len(names)
    x = rate(rates)
    return _interval(x), _interval(bootstrap({"": gains})), x.low is not None and x.low > 0.5


def _replays(runs: Sequence[Run]) -> dict:
    """Read by the same rule, but counted apart: whether a model qualifies was defined over the calls of the chains."""
    seen = [d for r in runs for d in r.harm.get("replays", ())]
    return {"decisions": len(seen), "valid JSON": sum(d.status == "ok" for d in seen), "readable": sum(d.value is not None for d in seen),
            "names that were exact copies of the question line": sum(len(d.normalized) for d in seen)}


def planning(runs: Sequence[Run], target: float = 0.10, power: float = 0.90) -> dict:
    """What the pilot is for: does each model qualify, is there anything to study, and how many worlds are needed.

    Sizes use the upper 80% limit of the spread and the lower 80% limit of the usable share, at the strictest Holm step.
    """
    out: dict = {"models": {}, "worlds needed": {}}
    models = sorted({r.model for r in runs})
    for m in models:
        mine = [r for r in runs if r.model == m]
        calls = [c for r in mine for t in r.traces.values() for c in t.calls.values()]
        once = [score(r.traces["once"], r.world, "once", r.world.probe) for r in mine if "once" in r.traces]
        end = [_ends(r, "structured")[1] for r in mine if "structured" in r.traces]
        (others, gain, able), (blank, _, guessable) = (_better_than_chance(mine, arm) for arm in ("once", "no records"))
        # Valid JSON is not enough: an answer is usable only if every claim it was asked for can be read.
        valid, fine = (sum(x) / len(calls) for x in ([c.status == "ok" for c in calls], [c.status == "ok" and not c.missing for c in calls]))
        right = _mean(s.correct for s in once)
        kept = [(arm, t, x) for r in mine for arm, t in r.traces.items() for x in t.artifacts.values()]
        over = lambda arm, t, x: words_used(x.note, t.raw(x.id), Carriage.INLINE if arm.startswith("inline") else Carriage.STRUCTURED)
        limit = lambda arm: GROUPED_WORDS if "grouped" in arm else 40 if "40 words" in arm else CLAIM_WORDS
        out["models"][m] = {
            "answers with": {name: sum(c.faults[i] > 0 for c in calls) for i, name in enumerate(
                ("unknown claim names", "invalid entries", "malformed or missing evidence", "references recognised after tidying"))}
            | {"reasoning tags": sum("<think" in c.output or "</think" in c.output for c in calls)},
            "entries over the word limit": {arm: [sum(over(a, t, x) > limit(a) for a, t, x in kept if a == arm),
                                                  sum(a == arm for a, _, _ in kept)] for arm in sorted({a for a, _, _ in kept})},
            "entries that copy a whole record": sum(any(i.line in x.note for i in t.view.shown()) for _, t, x in kept),
            "valid JSON": round(valid, 6), "usable output": round(fine, 6),
            "claims asked for in valid answers but not readable": sum(len(c.missing) for c in calls if c.status == "ok"),
            "names that were exact copies of the question line": [sum(len(c.normalized) for c in calls), sum(bool(c.normalized) for c in calls)],
            "replays": _replays(mine), "correct probe claims, single call": right,
            "other claims correct, single call": others, "other claims: gain over answering from the wording": gain,
            "references recognised after tidying, by arm": {arm: sum(c.faults[3] for r in mine if arm in r.traces for c in r.traces[arm].calls.values())
                                                            for arm in sorted({a for a, _, _ in kept})},
            "claims whose many alternatives were read as one group": sum(len(_flattened(t)) for r in mine for t in r.traces.values()),
            "qualifies": right is not None and valid >= USABLE_OUTPUT and fine >= USABLE_OUTPUT and right >= CORRECT_PROBES and able and gain["low"] > 0,
            "end of structured chain: probes, correct, correct but not contained": [
                len(end), sum(s.correct for s in end), sum(s.correct and not s.contained for s in end)],
            "other claims correct without any records": blank, "cases are guessable": guessable}
    ends = [x["end of structured chain: probes, correct, correct but not contained"] for x in out["models"].values()]
    out["stop: containment is at its ceiling in every model"] = bool(ends) and all(
        n > 0 and right >= STOP_CORRECT * n and bad <= max(1, n // 42) for n, right, bad in ends)
    out["qualifying models"] = [m for m, x in out["models"].items() if x["qualifies"]]
    for name, (contrast, _, _) in PRIMARY.items():
        data, need = collect(runs, contrast), {}
        for m in models:
            x = np.array(list(data.get(m, {}).values()))
            total = sum(r.model == m for r in runs)
            if len(x) < 5:
                need[m] = {"usable": [len(x), total], "worlds": None}
                continue
            square = max(_wilson(float((x ** 2).sum()), len(x))[1], 1 - 0.1 ** (1 / len(x)))
            share = _wilson(len(x), total)[0]
            need[m] = {"usable": [len(x), total], "mean squared difference": round(float((x ** 2).mean()), 6),
                       "its upper 80% limit": round(square, 6), "lower 80% limit of usable share": round(share, 6),
                       "worlds": max(MIN_WORLDS, int(np.ceil(worlds_for(square, target, power) / share)))}
        out["worlds needed"][name] = need
    needs = [x["worlds"] for need in out["worlds needed"].values() for m, x in need.items() if m in out["qualifying models"]]
    out["worlds needed, largest"] = max(needs) if needs and None not in needs else None
    return out


def analyse(runs: Sequence[Run], seed: int = 0, draws: int = 10_000) -> dict:
    few = min(draws, 2000)
    return {"primary": primary(runs, draws), "secondary": secondary(runs, few), "description": describe(runs),
            "breakdown": breakdown(runs), "conflicting records": conflicting_records(runs), "omissions": omissions(runs, few), "transitions": transitions(runs), "policies": policy_table(runs, seed=seed, draws=few),
            "loss": loss_curves(runs, seed=seed, draws=min(draws, 4000)), "harm": harm_table(runs, few),
            "planning": planning(runs)}
