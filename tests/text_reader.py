"""Reads a case from the text an agent would see, and nothing else. Used to check that the text says what the oracle knows.

Understands the formula style. Knows the line layout, as a reader does after seeing one line.
"""
import re

from vfstudy.model import Categories, Cell, IntRange
from vfstudy.rules import All, Any, AtLeast, Choose, Compare, Is, Not, SumAtMost

PLAIN = {"i": r"[a-z]{4}", "d": r"2031-\d\d-\d\d"}


def split(text, sep):
    """Split on a separator outside every bracket."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(text):
        depth += (text[i] in "([") - (text[i] in ")]")
        if depth == 0 and text.startswith(sep, i):
            out.append(text[start:i])
            i = start = i + len(sep)
            continue
        i += 1
    return [*out, text[start:]]


class Case:
    def __init__(self, dictionary, policy, lines, layout):
        self.domains = {}
        for row in dictionary.splitlines():
            label, what = row.removeprefix("- ").split(": ", 1)
            numbers = re.fullmatch(r"a whole number from (\d+) to (\d+)", what)
            self.domains[label] = IntRange(*map(int, numbers.groups())) if numbers else Categories(tuple(what.removeprefix("one of ").split(", ")))
        labels = "|".join(sorted(map(re.escape, self.domains), key=len, reverse=True))
        pattern = re.escape(layout)
        for k in "isrlvd":
            pattern = pattern.replace(re.escape("{%s}" % k), f"(?P<{k}>{labels if k == 'l' else PLAIN.get(k, '.+?')})")
        newest = {}
        for line in lines:
            m = re.fullmatch(pattern, line)
            key = m["l"], m["r"], m["s"]
            if key not in newest or m["d"] > newest[key][0]:
                newest[key] = m["d"], m["i"], m["v"]
        self.ids = {Cell(s, r, l): i for (l, r, s), (_, i, _) in newest.items()}
        self.values = {Cell(s, r, l): int(v) if isinstance(self.domains[l], IntRange) else v
                       for (l, r, s), (_, _, v) in newest.items()}
        bodies = dict(re.findall(r'^(C\d+|DECISION) \(".*?"\) is yes exactly when (.*)$', policy, re.M))
        self.rules = {}
        for name in sorted(bodies, key=lambda n: n == "DECISION"):
            self.rules[name] = self.rule(bodies[name])

    def cell(self, text):
        label, record, source = re.fullmatch(r"(.+)\[(.+), (.+?)\]", text).groups()
        c = Cell(source, record, label)
        assert c in self.values, f"nothing shown matches {text}"
        return c

    def rule(self, t):
        t = t.strip()
        if t.startswith("NOT ("):
            return Not(self.rule(t[5:-1]))
        if t.startswith("IF ("):
            m = [x[1:-1] for x in split(t[3:].replace(") THEN (", ")\0(").replace(") ELSE (", ")\0("), "\0")]
            return Choose(*map(self.rule, m))
        if m := re.fullmatch(r"AT LEAST (\d+) OF \[(.*)\]", t):
            return AtLeast(int(m[1]), *map(self.rule, split(m[2], "; ")))
        for sep, node in ((" AND ", All), (" OR ", Any)):
            if len(parts := split(t, sep)) > 1:
                return node(*(self.rule(p[1:-1]) for p in parts))
        if t.startswith("("):
            return self.rule(t[1:-1])
        if m := re.fullmatch(r'(C\d+) == "(yes|no)"', t):
            return self.rules[m[1]] if m[2] == "yes" else Not(self.rules[m[1]])
        if m := re.fullmatch(r'(.+) == "(.+)"', t):
            return Is(self.cell(m[1]), m[2])
        left, right = t.split(" <= ")
        items = split(left, " + ")
        return SumAtMost(tuple(map(self.cell, items)), self.cell(right)) if len(items) > 1 else Compare(self.cell(left), "<=", self.cell(right))
