"""Cells, domains and random rules shared by the tests."""
import random

from vfstudy.model import Categories, Cell, IntRange
from vfstudy.rules import All, Any, AtLeast, Choose, Compare, Is, Not, SumAtMost

A, B, C, D, L, X = (Cell("s", "r", f) for f in "ABCDLX")
YN = Categories(("y", "n"))
FILE = Categories(("none on file", "on file"))
dom = {A: YN, B: YN, C: YN, D: YN, X: FILE}


def random_read_once_rule(seed, max_cells=6, max_categories=3, int_width=40):
    """A random supported rule with an assignment and domains. No cell repeats."""
    rng = random.Random(seed)
    domains, assignment = {}, {}
    budget = rng.randint(1, max_cells)

    def cell(domain):
        c = Cell("s", f"r{len(domains)}", "f")
        domains[c] = domain
        values = list(domain.values())
        assignment[c] = rng.choice(values)
        return c

    def int_cell():
        lo = rng.randint(0, 5)
        return cell(IntRange(lo, lo + rng.randint(1, int_width)))

    def leaf(n):
        if n >= 3 and rng.random() < 0.5:
            items = tuple(int_cell() for _ in range(n - 1))
            lo = sum(domains[i].lo for i in items)
            hi = sum(domains[i].hi for i in items)
            limit_lo = rng.randint(lo, hi - 1)
            limit = cell(IntRange(limit_lo, limit_lo + rng.randint(1, int_width)))
            return SumAtMost(items, limit)
        if n == 2 and rng.random() < 0.6:
            a, b = int_cell(), int_cell()
            op = rng.choice(("<=", ">="))
            lo, hi = domains[a], domains[b]
            always = lo.hi <= hi.lo if op == "<=" else lo.lo >= hi.hi
            never = lo.lo > hi.hi if op == "<=" else lo.hi < hi.lo
            if always or never:
                op = ">=" if op == "<=" else "<="
                always = lo.hi <= hi.lo if op == "<=" else lo.lo >= hi.hi
                never = lo.lo > hi.hi if op == "<=" else lo.hi < hi.lo
            if not (always or never):
                return Compare(a, op, b)
            for c in (a, b):
                domains.pop(c), assignment.pop(c)
        if n == 1:
            k = rng.randint(2, max_categories)
            c = cell(Categories(tuple("pqrst"[:k])))
            return Is(c, rng.choice(domains[c].options))
        return tree(n)

    def split(n, parts):
        cuts = sorted(rng.sample(range(1, n), parts - 1))
        return [b - a for a, b in zip([0, *cuts], [*cuts, n])]

    def tree(n):
        if n == 1:
            return leaf(1)
        kinds = ["all", "any", "atleast"] + (["choose"] if n >= 3 else [])
        kind = rng.choice(kinds)
        if kind == "choose":
            node = Choose(*(build(m) for m in split(n, 3)))
        else:
            parts = [build(m) for m in split(n, rng.randint(2, min(n, 4)))]
            node = {"all": lambda: All(*parts), "any": lambda: Any(*parts),
                    "atleast": lambda: AtLeast(rng.randint(1, len(parts)), *parts)}[kind]()
        return Not(node) if rng.random() < 0.25 else node

    def build(n):
        return leaf(n) if rng.random() < 0.5 else tree(n)

    rule = build(budget)
    return rule, assignment, domains


def subsets(items):
    items = sorted(items)
    return [frozenset(c for i, c in enumerate(items) if m >> i & 1) for m in range(1 << len(items))]


# --- a small world built by hand ----------------------------------------------------------------

def toy(rule=None, values=None, roles=None):
    """Truth for C1 is {A,B} or {C,D} unless another rule is given. Ids are the cell's letter four times.

    W shares A's type but is about someone else. O is an outdated version of A. Z is irrelevant.
    H is an undisplayed field of A's record. V was retrieved and never displayed.
    """
    from vfstudy.model import Atom, ClaimSpec, Role, TaskView
    from vfstudy.worlds import World
    yes = lambda f: Is(Cell(f"src{f}", "S1", f), "y")
    rule = rule or Any(All(yes("A"), yes("B")), All(yes("C"), yes("D")))
    cells = {f: Cell(f"src{f}", "S1", f) for f in "ABCD"}
    from vfstudy.rules import cells_of
    used = {c.field: c for c in cells_of(rule)}
    values = {**{f: "y" for f in used}, **(values or {})}
    atoms = [Atom(f.lower() * 4, c, 2, values[f], "S1", 0, f"{f.lower() * 4} | {f} is {values[f]}") for f, c in sorted(used.items())]
    a = cells["A"]
    atoms += [Atom("wwww", Cell(a.source, "S2", "A"), 2, "y", "S2", 0, "wwww | A of S2 is y"),
              Atom("oooo", a, 1, "n", "S1", 0, "oooo | A was n"),
              Atom("zzzz", Cell("srcZ", "S1", "Z"), 2, "blue", "S1", 0, "zzzz | Z is blue"),
              Atom("eeee", Cell("srcE", "S1", "E"), 2, "green", "S1", 1, "eeee | E is green"),
              Atom("hhhh", Cell(a.source, "S1", "hidden"), 2, "a", "S1", 0, "hhhh | hidden", shown=False),
              Atom("vvvv", Cell("archive", "note", "hidden"), 2, "a", "S2", 0, "vvvv | hidden", shown=False)]
    claims = (ClaimSpec("C1", "it holds", "S1", 0), ClaimSpec("DECISION", "approve", "S1", None))
    view = TaskView("toy", tuple(atoms), claims, "DECISION", "policy", "dictionary")
    given = {c: values[f] for f, c in used.items()}
    current = {x.cell: x for x in atoms if x.id != "oooo"}
    role = {f.lower() * 4: (roles or {}).get(f, Role.VALUE) for f in used}
    return World(view, "toy", ("S4", "S1"), 0.5, "prose", "dev", 0, "t", {"C1": rule, "DECISION": rule}, given,
                 {c: YN for c in given}, role, "C1", True, {}, current, {"C1": "yes"}, False, {}, 0, {})


def ids(letters):
    return frozenset(x.lower() * 4 for x in letters)


def told(w, declared, claim="C1", value="yes", note="", batch=0, attributed=None, stage="once", status="ok"):
    """A trace with one answer that declares the given alternatives, each a string of letters."""
    from vfstudy.backend import Decoding, Response
    from vfstudy.recorder import ContextBuilder, Trace
    t = Trace(w.view, "u")
    hidden = [a.id for a in w.view.atoms if a.batch == batch and not a.shown]
    r = ContextBuilder(w.view).atoms(w.view.shown(batch), retrieved=hidden).build(Decoding())
    c = t.record(stage, r, Response("", "stop"), status)
    if status == "ok":
        a = t.add_artifact(c, claim, value, note, [ids(g) if g.isalpha() else {g} for g in declared])
        if attributed is not None:
            t.add_links(a.id, [ids(g) for g in attributed], "attributed")
    return t


def withdrawn(letters, kind="withdraw"):
    from vfstudy.model import ChangeEvent
    return ChangeEvent(kind, ids(letters))
