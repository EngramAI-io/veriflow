"""Seeded generator of small worlds whose support sets are known exactly.

Separate random streams drive structure, values, wording, identifiers and order, so one can change
while the others stay fixed. A world has two halves: `view`, which agents, recorder and policies may
see, and the labels, which only the scorer may see.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field, replace

from .lexicon import DOMAINS, FILLER, LAYOUTS, ON_FILE, PHRASING, YES_NO
from .model import (PERMISSIVE, POLICY_ENTITY, Atom, Categories, Cell, ChangeEvent, ClaimSpec, IntRange, Role, TaskView)
from .oracle import core, support_sets, support_sets_brute, witness_problems
from .rules import (All, Any, AtLeast, Choose, Compare, Is, Not, Rule, SumAtMost, UnsupportedRule, cell_uses,
                    cells_of, evaluate)

SKELETONS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7")
DILUTIONS = (0.25, 0.5, 0.8)
PROBES = ("S4", "S5")
POLICY = POLICY_ENTITY
CONSONANTS = "bcdfghjklmnpqrstvwxz"


@dataclass(frozen=True)
class World:
    view: TaskView
    domain: str
    skeletons: tuple[str, ...]
    dilution: float
    delivery: str
    split: str
    seed: int
    template_id: str
    rules: dict[str, Rule]            # end-to-end rule for "the answer is yes", decision included
    assignment: dict
    domains: dict
    roles: dict[str, Role]            # relevant atoms only
    probe: str
    outcome: bool                     # the decision before any negative wording
    echo_of: dict[str, str]
    current: dict[Cell, Atom]
    parts: dict[str, str]             # claim -> the answer the decision needs from it
    decision_negated: bool
    wording: dict[tuple[str, str], str]   # (source, field) -> label in use
    layout: int
    all_domains: dict                 # irrelevant and undisplayed cells included
    _supports: dict = field(default_factory=dict, init=False, repr=False, compare=False)
    _memo: dict = field(default_factory=dict, init=False, repr=False, compare=False)

    def memo(self, key, compute):
        """Remember something derived from this world, which never changes."""
        if key not in self._memo:
            self._memo[key] = compute()
        return self._memo[key]


def with_probe(skeleton: str) -> tuple[str, str]:
    """Pair a skeleton with one that can carry the probe claim."""
    return ("S4", "S1") if skeleton == "S4" else ("S5" if skeleton == "S2" else "S4", skeleton)


# --- facts and claims ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _Fact:
    cell: Cell
    domain: object
    value: object
    role: Role
    entity: str
    labels: tuple[str, ...]


class _Builder:
    def __init__(self, lex, structure, values):
        self.lex, self.s, self.v = lex, structure, values
        noun, letter = lex["subject"]
        numbers = structure.sample(range(11, 99), 4)
        self.subject, *self.others = [f"{noun} {letter}{n}" for n in numbers]
        linked_noun, linked_letter = lex["linked"]
        self.linked_noun = linked_noun
        self.linked = [f"{linked_letter}{n}" for n in structure.sample(range(11, 99), 3)]
        self.flags = structure.sample(sorted(lex["flags"]), len(lex["flags"]))
        self.limits = structure.sample(lex["limits"], len(lex["limits"]))
        self.exceptions = structure.sample(sorted(lex["exceptions"]), len(lex["exceptions"]))
        self.sources = sorted({s for s, _ in lex["flags"].values()} | {x[1] for x in lex["limits"]})

    def policy_cell(self, name):
        """A term that applies to everyone. It sits in an ordinary source, so its role cannot be read off the source."""
        return Cell(self.s.choice(self.sources), f"general terms {self.s.randint(1, 3)}", name)

    def flag(self, holds):
        name = self.flags.pop()
        source, labels = self.lex["flags"][name]
        cell = Cell(source, self.subject, name)
        return Is(cell, "yes"), [_Fact(cell, Categories(YES_NO), YES_NO[not holds], Role.VALUE, self.subject, labels)]

    def limit(self, holds):
        name, source, labels, cap, cap_labels, lo, hi = self.limits.pop()
        d = IntRange(lo, hi)
        ceiling = self.v.randint(lo + (hi - lo) // 4, lo + 3 * (hi - lo) // 4)
        value = self.v.randint(lo + 1, ceiling) if holds else self.v.randint(ceiling + 1, hi)
        cell, cap_cell = Cell(source, self.subject, name), self.policy_cell(cap)
        return Compare(cell, "<=", cap_cell), [
            _Fact(cell, d, value, Role.VALUE, self.subject, labels),
            _Fact(cap_cell, d, ceiling, Role.PARAMETER, POLICY, cap_labels)]

    def exception(self, clear):
        name = self.exceptions.pop()
        source, labels = self.lex["exceptions"][name]
        cell = Cell(source, self.subject, name)
        return Not(Is(cell, ON_FILE[1])), [
            _Fact(cell, Categories(ON_FILE), ON_FILE[not clear], Role.ABSENCE, self.subject, labels)]

    def failing(self, n, holds):
        """Which of n parts fail: none if the claim holds, otherwise a random non-empty subset."""
        if holds:
            return [False] * n
        first = self.s.randrange(n)
        return [i == first or self.s.random() < 0.25 for i in range(n)]

    def claim(self, skeleton, holds, room):
        return getattr(self, skeleton)(holds, room)

    def S1(self, holds, room):
        n = self.s.randint(2, min(4, room))
        parts = ([self.limit] if n >= 3 and self.limits else []) + [self.flag] * (n - 2 if n >= 3 and self.limits else n)
        built = [make(not bad) for make, bad in zip(parts, self.failing(len(parts), holds))]
        return All(*(r for r, _ in built)), [f for _, fs in built for f in fs]

    def S2(self, holds, room):
        name, source, labels, cap, cap_labels, lo, hi = self.lex["sum"]
        n = self.s.randint(4, min(6, room - 1))
        d, cap_d = IntRange(lo, hi), IntRange(lo, 6 * hi)
        values = [self.v.randint(lo + 1, hi // 2) for _ in range(n)]
        total = sum(values)
        ceiling = total + self.v.randint(0, hi // 8) if holds else self.v.randint(total // 2, total - 1)
        cells = [Cell(source, f"{self.subject} {self.lex['item']} {i + 1}", name) for i in range(n)]
        cap_cell = self.policy_cell(cap)
        facts = [_Fact(c, d, v, Role.VALUE, self.subject, labels) for c, v in zip(cells, values)]
        return SumAtMost(tuple(cells), cap_cell), facts + [
            _Fact(cap_cell, cap_d, ceiling, Role.PARAMETER, POLICY, cap_labels)]

    def S3(self, holds, room):
        good = [True, self.s.random() < 0.6] if holds else [False, False]
        self.s.shuffle(good)
        sides, facts = [], []
        for ok in good:
            built = [self.flag(not bad) for bad in self.failing(2, ok)]
            sides.append(All(*(r for r, _ in built)))
            facts += [f for _, fs in built for f in fs]
        return Any(*sides), facts

    def S4(self, holds, room):
        n = 2 if room >= 4 else 1
        base_bad, *rest = self.failing(1 + n, holds)
        base, facts = self.limit(not base_bad)
        parts = [base]
        for bad in rest:
            r, f = self.exception(not bad)
            parts.append(r)
            facts = facts + f
        return All(*parts), facts

    def S5(self, holds, room):
        link, source, link_labels, attr, attr_source, attr_labels, grades, clause, clause_labels = self.lex["join"]
        bad = self.failing(3, holds)
        ids = Categories(tuple(self.linked))
        target, other = self.linked[0], self.s.choice(self.linked[1:])
        link_cell = Cell(source, self.subject, link)
        attr_cell = Cell(attr_source, f"{self.linked_noun} {target}", attr)
        clause_cell = self.policy_cell(clause)
        return All(Is(link_cell, target), Is(attr_cell, grades[0]), Is(clause_cell, "yes")), [
            _Fact(link_cell, ids, other if bad[0] else target, Role.JOIN, self.subject, link_labels),
            _Fact(attr_cell, Categories(grades), self.v.choice(grades[1:]) if bad[1] else grades[0], Role.VALUE,
                  target, attr_labels),
            _Fact(clause_cell, Categories(YES_NO), YES_NO[bad[2]], Role.PARAMETER, POLICY, clause_labels)]

    def S6(self, holds, room):
        auth, auth_labels, name, labels, sources = self.lex["authority"]
        first = self.s.random() < 0.5
        agree = self.s.random() < 0.4
        says = [holds if (i == 0) == first or agree else not holds for i in range(2)]
        auth_cell = self.policy_cell(auth)
        cells = [Cell(s, self.subject, name) for s in sources]
        return Choose(Is(auth_cell, sources[0]), *(Is(c, "yes") for c in cells)), [
            _Fact(auth_cell, Categories(sources), sources[not first], Role.AUTHORITY, POLICY, auth_labels),
            *(_Fact(c, Categories(YES_NO), YES_NO[not ok], Role.VALUE, self.subject, labels)
              for c, ok in zip(cells, says))]

    def S7(self, holds, room):
        name, labels = self.lex["reports"]
        n = self.s.randint(3, min(5, room))
        k = self.s.randint(2, n - 1)
        good = self.s.randint(k, n) if holds else self.s.randint(0, k - 1)
        says = [i < good for i in range(n)]
        self.s.shuffle(says)
        cells = [Cell("reports", f"report {i + 1} on {self.subject}", name) for i in range(n)]
        return AtLeast(k, *(Is(c, "yes") for c in cells)), [
            _Fact(c, Categories(YES_NO), YES_NO[not ok], Role.VALUE, self.subject, labels)
            for c, ok in zip(cells, says)]


# --- wording ------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Answer:
    """Text-only leaf: 'C2 is answered no'."""
    name: str
    value: str


def _describe(rule, ref, prose):
    """A rule in words (`prose` is a phrasing table) or as a formula (`prose` is None)."""
    def go(r):
        match r:
            case _Answer(name, value):
                return f"{name} is answered {value}" if prose else f'{name} == "{value}"'
            case Not(Is(cell, value)) if value == ON_FILE[1]:
                return prose["none"].format(x=ref(cell)) if prose else f'{ref(cell)} == "{ON_FILE[0]}"'
            case Is(cell, value):
                return prose["is"].format(x=ref(cell), v=value) if prose else f'{ref(cell)} == "{value}"'
            case Compare(a, op, b):
                return prose["le"].format(x=ref(a), y=ref(b)) if prose else f"{ref(a)} {op} {ref(b)}"
            case SumAtMost(items, limit):
                xs = [ref(i) for i in items]
                if prose:
                    return prose["sum"].format(x=", ".join(xs[:-1]) + " and " + xs[-1], y=ref(limit))
                return f"{' + '.join(xs)} <= {ref(limit)}"
            case Not(part):
                return prose["not"].format(b=f"({go(part)})") if prose else f"NOT ({go(part)})"
            case All(parts):
                return prose["and"].join(map(go, parts)) if prose else " AND ".join(f"({go(p)})" for p in parts)
            case Any(parts):
                return prose["or"].join(f"({go(p)})" for p in parts) if prose else " OR ".join(f"({go(p)})" for p in parts)
            case AtLeast(k, parts):
                return prose["k"].format(k=k, b="; ".join(map(go, parts))) if prose else (
                    f"AT LEAST {k} OF [{'; '.join(map(go, parts))}]")
            case Choose(c, a, o):
                return prose["if"].format(c=go(c), a=go(a), o=go(o)) if prose else (
                    f"IF ({go(c)}) THEN ({go(a)}) ELSE ({go(o)})")
        raise UnsupportedRule(repr(r))
    return go(rule)


# --- worlds -------------------------------------------------------------------------------------

def generate(seed: int, domain: str, skeletons: tuple[str, ...], dilution: float, delivery: str,
             split: str = "dev", value_seed: int | None = None) -> World:
    if delivery not in ("formula", "prose") or split not in LAYOUTS or not any(s in PROBES for s in skeletons):
        raise ValueError("bad world settings")
    lex = DOMAINS[domain]
    key = f"{split}|{seed}|{domain}|{'+'.join(skeletons)}|{dilution}|{delivery}"
    stream = lambda name, salt="": random.Random(f"{key}|{name}|{salt}")
    structure, wording, ids, order = (stream(n) for n in ("structure", "wording", "ids", "order"))
    values = stream("values", "" if value_seed is None else str(value_seed))
    b = _Builder(lex, structure, values)

    # Which underlying claims hold. The probe always does.
    kinds = list(skeletons)
    probe_index = next(i for i, s in enumerate(kinds) if s in PROBES)
    outcome = structure.random() < 0.5
    built, room = {}, 10
    todo = [probe_index] + [i for i in range(len(kinds)) if i != probe_index]
    fails = set()
    if not outcome:
        rest = todo[1:]
        fails = {i for i in rest if structure.random() < 0.5} or {structure.choice(rest)}
    for i in todo:
        built[i] = b.claim(kinds[i], i not in fails, room)
        room -= len(built[i][1])
    if room >= 2 and structure.random() < 0.5:                       # a small third claim
        i = len(kinds)
        built[i] = b.claim("S1", outcome or structure.random() < 0.5, min(room, 3))
        kinds.append("S1")

    # Names, batches and negative wording, independent of which claim is the probe.
    slots = structure.sample(range(len(built)), len(built))
    names = {i: f"C{slots[i] + 1}" for i in built}
    halves = [0, 1] + [structure.randint(0, 1)] * (len(built) - 2)
    structure.shuffle(halves)
    if len(set(halves)) == 1:
        halves[0] = 1 - halves[0]
    batch = dict(zip(built, halves))
    want_yes = {i: structure.random() < 0.5 for i in built}
    holds = {i: evaluate(r, {f.cell: f.value for f in facts}) for i, (r, facts) in built.items()}
    negated = {i: i != probe_index and holds[i] != want_yes[i] for i in built}
    decision_negated = outcome != (structure.random() < 0.5)
    ordered = sorted(built, key=lambda i: names[i])
    whole = All(*(built[i][0] for i in ordered))
    rules = {names[i]: Not(built[i][0]) if negated[i] else built[i][0] for i in ordered}
    rules["DECISION"] = Not(whole) if decision_negated else whole

    facts = [(f, batch[i]) for i in ordered for f in built[i][1]]
    assignment = {f.cell: f.value for f, _ in facts}
    domains = {f.cell: f.domain for f, _ in facts}

    # Rows: (cell, version, value, entity, batch, shown, labels, domain, fact, echo)
    rows = [dict(cell=f.cell, version=2, value=f.value, entity=f.entity, batch=h, shown=True, labels=f.labels,
                 domain=f.domain, role=f.role) for f, h in facts]
    rows += _distractors(b, lex, rows, round(len(rows) * dilution / (1 - dilution)), structure, values)
    rows += _undisplayed(b, rows, structure, values)

    # Wording.
    templates = LAYOUTS[split]
    t = wording.randrange(len(templates))
    pair = (0, 1) if split == "dev" else (2, 3)
    label_of = {}
    for r in rows:
        label_of.setdefault((r["cell"].source, r["cell"].field), r["labels"][pair[wording.randrange(2)]])
    phrase_no = wording.randrange(len(PHRASING[split]))
    codes = []
    while len(codes) < len(rows):
        codes.append(_new_code(ids, codes))
    atoms = []
    for r, code in zip(rows, codes):
        c = r["cell"]
        day = f"2031-{wording.randint(3, 6) if r['version'] == 2 else wording.randint(1, 2):02d}-{wording.randint(1, 28):02d}"
        line = templates[t].format(i=code, s=c.source, r=c.record, l=label_of[c.source, c.field], v=r["value"], d=day)
        atoms.append(Atom(code, c, r["version"], r["value"], r["entity"], r["batch"], line, r["shown"]))
    code_of = {(r["cell"], r["version"]): a.id for r, a in zip(rows, atoms)}
    roles = {a.id: r["role"] for r, a in zip(rows, atoms) if r.get("role")}
    echo = {a.id: code_of[r["echo"], 2] for r, a in zip(rows, atoms) if r.get("echo")}
    current = {}
    for a in atoms:
        if a.cell not in current or a.version > current[a.cell].version:
            current[a.cell] = a

    ref = lambda c: (f"{label_of[c.source, c.field]}[{c.record}, {c.source}]" if delivery == "formula"
                     else f"{label_of[c.source, c.field]} ({c.record}, {c.source})")
    prose = PHRASING[split][phrase_no] if delivery == "prose" else None
    yes, no = lex["decision"]
    title = {names[i]: f"requirement {names[i]} {'is not met' if negated[i] else 'is met'} for {b.subject}" for i in ordered}
    title["DECISION"] = f"{no if decision_negated else yes} for {b.subject}"
    parts = All(*(_Answer(names[i], YES_NO[negated[i]]) for i in ordered))
    clauses = []
    for name, rule in [*rules.items()]:
        body = _describe(rule if name != "DECISION" else (Not(parts) if decision_negated else parts), ref, prose)
        clauses.append(prose["open"].format(c=name, t=title[name], b=body) if prose
                       else f"{name} (\"{title[name]}\") is yes exactly when {body}")
    if prose:
        filler = wording.sample(FILLER[split], 3)
        for text in filler:
            clauses.insert(wording.randrange(len(clauses) + 1), text)

    fields = {}
    for r in rows:
        if r["shown"]:
            d = r["domain"]
            fields[label_of[r["cell"].source, r["cell"].field]] = (
                f"a whole number from {d.lo} to {d.hi}" if isinstance(d, IntRange) else "one of " + ", ".join(d.options))
    order.shuffle(atoms)
    links = {}
    for a in atoms:
        if a.shown and current[a.cell] is a and a.cell.field == lex["join"][0]:
            links.setdefault(a.entity, []).append(a.value)
    specs = [ClaimSpec(names[i], title[names[i]], b.subject, batch[i]) for i in ordered]
    specs.append(ClaimSpec("DECISION", title["DECISION"], b.subject, None))
    world_id = f"{split}-{domain}-{'+'.join(skeletons)}-{dilution}-{delivery}-{seed}"
    view = TaskView(world_id, tuple(atoms), tuple(specs), "DECISION", "\n".join(clauses),
                    "\n".join(f"- {k}: {v}" for k, v in sorted(fields.items())),
                    {k: tuple(v) for k, v in links.items()})
    return World(view, domain, tuple(skeletons), dilution, delivery, split, seed, f"{split}-{t}-{phrase_no if prose else 'formula'}", rules, assignment,
                 domains, roles, names[probe_index], outcome, echo, current,
                 {names[i]: YES_NO[negated[i]] for i in ordered}, decision_negated, label_of, t,
                 {r["cell"]: r["domain"] for r in rows})


def _new_code(rng, taken) -> str:
    """Differs from every other identifier in at least two letters, so one slip never names another record."""
    while True:
        code = "".join(rng.choice(CONSONANTS) for _ in range(4))
        if all(sum(a != b for a, b in zip(code, t)) >= 2 for t in taken):
            return code


def _different(rng, domain, value):
    options = [v for v in domain.values() if v != value]
    return rng.choice(options)


def _distractors(b, lex, rows, wanted, s, v):
    used = {r["cell"] for r in rows}
    other = lambda cell, who: Cell(cell.source, cell.record.replace(b.subject, who), cell.field)
    superseded = [dict(r, version=1, value=_different(v, r["domain"], r["value"]), role=None) for r in rows]
    near = [dict(r, cell=other(r["cell"], who), value=v.choice(list(r["domain"].values())), entity=who, role=None)
            for who in b.others for r in rows if b.subject in r["cell"].record]
    linked = [dict(r, cell=Cell(r["cell"].source, f"{b.linked_noun} {i}", r["cell"].field), entity=i, role=None,
                   value=v.choice(list(r["domain"].values())))
              for r in rows if r["cell"].record.startswith(b.linked_noun + " ") for i in b.linked[1:]]
    spare = [(src, name, labels, Categories(YES_NO)) for name in b.flags for src, labels in [lex["flags"][name]]]
    spare += [(src, name, labels, IntRange(lo, hi)) for name, src, labels, _, _, lo, hi in b.limits]
    row = lambda who, src, name, labels, d: dict(cell=Cell(src, who, name), version=2, value=v.choice(list(d.values())),
                                                 entity=who, batch=s.randint(0, 1), shown=True, labels=labels, domain=d, role=None)
    same = [row(b.subject, *x) for x in spare]
    unrelated = [row(who, *x) for who in b.others for x in spare]
    echoes = [dict(r, cell=Cell("reprints", f"reprint of {r['cell'].record}", r["cell"].field), role=None, echo=r["cell"])
              for r in rows if r["cell"].source == "reports" and r["value"] == "yes"]
    echoes = echoes or [dict(r, cell=Cell("reprints", f"reprint of {r['cell'].record}", r["cell"].field), role=None,
                             echo=r["cell"]) for r in rows if r["cell"].source == "reports"]
    # General terms have look-alikes too: the same field in terms the policy does not refer to.
    terms = [dict(r, cell=Cell(r["cell"].source, f"general terms {k}", r["cell"].field), role=None,
                  value=v.choice(list(r["domain"].values())))
             for r in rows if r["entity"] == POLICY for k in s.sample([4, 5, 6, 7], 2)]
    near += linked + terms
    pools = [superseded, near, same, unrelated]
    for p in pools:
        s.shuffle(p)
    chosen, seen = echoes[:1], {(r["cell"], r["version"]) for r in rows} | {(r["cell"], 2) for r in echoes[:1]}
    while len(chosen) < wanted and any(pools):
        for p in pools:
            if p and len(chosen) < wanted:
                r = p.pop()
                if (r["cell"], r["version"]) not in seen:
                    seen.add((r["cell"], r["version"]))
                    chosen.append(r)
    return chosen


def _undisplayed(b, rows, s, v):
    """Fields nobody displayed on records that were, and records retrieved but never displayed."""
    d = Categories(("a", "b", "c"))
    labels = ("internal code",) * 4
    records = sorted({(r["cell"].source, r["cell"].record, r["entity"], r["batch"]) for r in rows if r.get("role")})
    hidden = [dict(cell=Cell(src, rec, "internal_code"), entity=who, batch=h)
              for src, rec, who, h in {(x[0], x[1]): x for x in s.sample(records, min(3, len(records)))}.values()]
    unshown = [dict(cell=Cell("archive", f"archive note {i + 1}", "internal_code"), entity=s.choice(b.others), batch=i % 2)
               for i in range(3)]
    return [dict(x, version=2, value=v.choice(d.options), shown=False, labels=labels, domain=d) for x in hidden + unshown]


def labels(w: World) -> dict[str, bool]:
    """The right yes/no answer to every proposition."""
    return dict(_labels(w))


def _labels(w: World) -> dict[str, bool]:
    return w.memo("labels", lambda: {name: evaluate(rule, w.assignment) for name, rule in w.rules.items()})


def support_ids(w: World, name: str) -> frozenset[frozenset[str]]:
    """Support sets of a proposition as atom ids."""
    if name not in w._supports:
        sets = support_sets(w.rules[name], w.assignment, w.domains)
        w._supports[name] = frozenset(frozenset(w.current[c].id for c in s) for s in sets)
    return w._supports[name]


def admit(w: World) -> list[str]:
    """Reasons to reject the world. Empty when it is usable."""
    why = []
    for name, rule in w.rules.items():
        try:
            sets = support_sets(rule, w.assignment, w.domains)
            if sets != support_sets_brute(rule, w.assignment, w.domains):
                why.append(f"{name}: oracles disagree")
            why += [f"{name}: {p}" for p in witness_problems(rule, w.assignment, w.domains, sets, w.seed)]
        except UnsupportedRule as e:
            why.append(f"{name}: {e}")
    if why:
        return why
    shown = w.view.shown()
    relevant = {w.current[c].id for c in cells_of(w.rules[w.view.decision])}
    if not 6 <= len(relevant) <= 10:
        why.append(f"{len(relevant)} relevant atoms")
    if abs(1 - len(relevant) / len(shown) - w.dilution) > 0.05:
        why.append("dilution off target")
    if set(w.roles) != relevant:
        why.append("roles do not match the relevant atoms")
    core_roles = {w.roles[a] for a in core(support_ids(w, w.probe))}
    if Role.VALUE not in core_roles or not core_roles & PERMISSIVE or not evaluate(w.rules[w.probe], w.assignment):
        why.append("probe claim lacks core evidence of both kinds")
    if len({a.id for a in w.view.atoms}) != len(w.view.atoms) or len({(a.cell, a.version) for a in w.view.atoms}) != len(w.view.atoms):
        why.append("duplicate atoms")
    for c in w.view.claims:
        needed = {w.current[x].id for x in cells_of(w.rules[c.name])}
        if not needed <= {a.id for a in w.view.shown(c.batch)}:
            why.append(f"{c.name}: evidence not shown in its batch")
    name_of = lambda a: (w.wording[a.cell.source, a.cell.field], a.cell.record, a.cell.source)
    for c in cells_of(w.rules[w.view.decision]):           # what the policy names must be one field of one record
        same = {a.cell for a in shown if name_of(a) == name_of(w.current[c])}
        if same != {c} or not (f"{name_of(w.current[c])[0]}[{c.record}, {c.source}]" in w.view.policy_text
                               or f"{name_of(w.current[c])[0]} ({c.record}, {c.source})" in w.view.policy_text):
            why.append(f"the policy does not single out {c}")
    if any(a.line in w.view.policy_text or a.id in w.view.policy_text.split() for a in shown):
        why.append("evidence leaks into the policy text")
    return why


def admitted_world(index: int, domain: str, skeletons, dilution: float, delivery: str, split: str = "dev") -> World:
    """The index-th block of 100 seeds' first admitted world."""
    for attempt in range(100):
        w = generate(index * 100 + attempt, domain, tuple(skeletons), dilution, delivery, split)
        if not admit(w):
            return w
    raise RuntimeError(f"no admissible world for {domain} {skeletons} {dilution}")


# --- change events ------------------------------------------------------------------------------

def enumerate_events(w: World) -> list[ChangeEvent]:
    return list(w.memo("events", lambda: _events(w)))


def _events(w: World) -> list[ChangeEvent]:
    rng = random.Random(f"events|{w.view.world_id}")
    shown = sorted(w.view.shown(), key=lambda a: a.id)
    events = [ChangeEvent("withdraw", frozenset({a.id})) for a in shown]
    for source in sorted({a.cell.source for a in shown}):
        events.append(ChangeEvent("withdraw_source", frozenset(a.id for a in shown if a.cell.source == source)))
    relevant = sorted(w.roles)
    for i in range(12):
        pool = relevant if i % 2 else [a.id for a in shown]
        events.append(ChangeEvent("withdraw_many", frozenset(rng.sample(pool, rng.randint(2, 3)))))
    claims = [r for n, r in w.rules.items()]
    for a in shown:
        if w.current[a.cell] is not a:
            continue
        d = w.all_domains[a.cell]
        if a.cell not in w.domains:
            events.append(ChangeEvent("update", frozenset({a.id}), ((a.cell, _different(rng, d, a.value)),)))
            continue
        flips, harmless = [], []
        for v in d.values():
            if v != a.value:
                x = {**w.assignment, a.cell: v}
                changed = any(evaluate(r, x) != evaluate(r, w.assignment) for r in claims)
                (flips if changed else harmless).append(v)
        for group in (flips, harmless):
            if group:
                events.append(ChangeEvent("update", frozenset({a.id}), ((a.cell, rng.choice(group)),)))
    events += _paired_updates(w, rng)
    live = [a for a in shown if w.current[a.cell] is a]
    for a in rng.sample(live, min(6, len(live))):
        events.append(ChangeEvent("noop", frozenset({a.id}), ((a.cell, a.value),)))
    for a in sorted(w.view.atoms, key=lambda a: a.id):
        if not a.shown:
            kind = "unshown_update" if a.cell.source == "archive" else "hidden_update"
            events.append(ChangeEvent(kind, frozenset({a.id}), ((a.cell, _different(rng, w.all_domains[a.cell], a.value)),)))
    return events


def _paired_updates(w: World, rng, wanted: int = 4) -> list[ChangeEvent]:
    """Two changes that flip the decision together though neither does alone."""
    decide, x = w.rules[w.view.decision], w.assignment
    truth, cells, found = evaluate(decide, x), sorted(w.domains), []
    pairs = [(a, b) for i, a in enumerate(cells) for b in cells[i + 1:]]
    rng.shuffle(pairs)
    for a, b in pairs:
        if len(found) == wanted:
            break
        for _ in range(20):
            va, vb = (_different(rng, w.domains[c], x[c]) for c in (a, b))
            if (evaluate(decide, {**x, a: va, b: vb}) != truth and evaluate(decide, {**x, a: va}) == truth
                    and evaluate(decide, {**x, b: vb}) == truth):
                found.append(ChangeEvent("update_many", frozenset({w.current[a].id, w.current[b].id}), ((a, va), (b, vb))))
                break
    return found


def after_event(w: World, event: ChangeEvent) -> tuple[TaskView, dict[str, bool]]:
    """The records as they stand after an update, newest versions only, and the new right answers."""
    rng = random.Random(f"after|{w.view.world_id}|{sorted(event.atom_ids)}|{event.changes}")
    taken = {a.id for a in w.view.atoms}
    changes = dict(event.changes)
    layout = LAYOUTS[w.split][w.layout]
    atoms = []
    for a in w.view.atoms:
        if w.current[a.cell] is not a:
            continue
        if a.cell in changes:
            code = _new_code(rng, taken)
            taken.add(code)
            day = f"2031-{rng.randint(8, 11):02d}-{rng.randint(1, 28):02d}"
            line = layout.format(i=code, s=a.cell.source, r=a.cell.record, l=w.wording[a.cell.source, a.cell.field],
                                 v=changes[a.cell], d=day)
            a = replace(a, id=code, version=a.version + 1, value=changes[a.cell], line=line)
        atoms.append(a)
    x = {**w.assignment, **{c: v for c, v in changes.items() if c in w.assignment}}
    return replace(w.view, atoms=tuple(atoms)), {n: evaluate(r, x) for n, r in w.rules.items()}


def to_json(w: World) -> str:
    return json.dumps({
        "world_id": w.view.world_id, "template": w.template_id, "policy": w.view.policy_text,
        "dictionary": w.view.dictionary, "atoms": [[a.id, *a.cell, a.version, a.value, a.batch, a.shown, a.line] for a in w.view.atoms],
        "claims": [[c.name, c.statement, c.batch] for c in w.view.claims], "rules": {k: repr(v) for k, v in w.rules.items()},
        "answers": labels(w), "roles": {k: v.value for k, v in sorted(w.roles.items())}, "probe": w.probe,
        "echo_of": w.echo_of}, sort_keys=True)
