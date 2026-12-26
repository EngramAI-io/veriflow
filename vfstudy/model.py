"""Plain data types shared by the whole harness. Nothing here knows ground truth."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Mapping, NamedTuple, Union


class Cell(NamedTuple):
    """One field of one record in one source: the unit of change."""
    source: str
    record: str
    field: str


Value = Union[str, int]
Assignment = Mapping[Cell, Value]


@dataclass(frozen=True)
class Categories:
    options: tuple[str, ...]

    def __post_init__(self):
        if len(set(self.options)) != len(self.options) or not self.options:
            raise ValueError("categories must be distinct and not empty")

    def __contains__(self, value) -> bool:
        return isinstance(value, str) and value in self.options

    def values(self) -> tuple[str, ...]:
        return self.options


@dataclass(frozen=True)
class IntRange:
    lo: int
    hi: int

    def __post_init__(self):
        if self.lo > self.hi:
            raise ValueError("empty range")

    def __contains__(self, value) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and self.lo <= value <= self.hi

    def values(self) -> range:
        return range(self.lo, self.hi + 1)


Domains = Mapping[Cell, Union[Categories, IntRange]]


class Role(StrEnum):
    VALUE = "value"
    PARAMETER = "parameter"
    ABSENCE = "absence"
    JOIN = "join"
    AUTHORITY = "authority"


POLICY_ENTITY = "policy"
PERMISSIVE = frozenset({Role.PARAMETER, Role.ABSENCE, Role.JOIN})


@dataclass(frozen=True)
class Atom:
    """One version of one cell. Everything here is public. Roles are kept in the world, not here."""
    id: str
    cell: Cell
    version: int
    value: Value
    entity: str          # what the record is about; "policy" for general terms
    batch: int           # 0 or 1
    line: str            # exactly how an agent sees it
    shown: bool = True   # False: retrieved but never put in a prompt

    @property
    def record(self) -> tuple[str, str]:
        return self.cell.source, self.cell.record


EvidenceType = tuple[str, str]


def type_of(atom: Atom) -> EvidenceType:
    """(source kind, field). All line items of one sum share a type."""
    return atom.cell.source, atom.cell.field


@dataclass(frozen=True)
class ClaimSpec:
    """A proposition agents are asked about."""
    name: str
    statement: str
    entity: str
    batch: int | None    # None for the decision, which needs both batches


@dataclass(frozen=True)
class TaskView:
    """All that the pipeline, recorder and policies may know about a world. No labels."""
    world_id: str
    atoms: tuple[Atom, ...]          # in display order, unshown ones included
    claims: tuple[ClaimSpec, ...]    # in display order, decision last
    decision: str
    policy_text: str
    dictionary: str
    links: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # entity -> entities its shown records name

    def atom(self, atom_id: str) -> Atom:
        return self._index[atom_id]

    @property
    def _index(self) -> dict[str, Atom]:
        cached = self.__dict__.get("_cache")
        if cached is None:
            cached = {a.id: a for a in self.atoms}
            object.__setattr__(self, "_cache", cached)
        return cached

    def shown(self, batch: int | None = None) -> tuple[Atom, ...]:
        return tuple(a for a in self.atoms if a.shown and (batch is None or a.batch == batch))


@dataclass(frozen=True)
class RuleView:
    """What a rule-based policy is told about requirements, by proposition. Built by `rule_views`."""
    kind: str = "none"       # none | slots | slots_missing | slots_wrong | complete
    slots: Mapping[str, tuple[frozenset[EvidenceType], ...]] = field(default_factory=dict)
    supports: Mapping[str, frozenset[frozenset[str]]] = field(default_factory=dict)


@dataclass(frozen=True)
class ChangeEvent:
    """`changes` is empty for withdrawals. `atom_ids` are the versions that stop being valid."""
    kind: str            # withdraw | withdraw_source | withdraw_many | update | update_many | noop | hidden_update | unshown_update
    atom_ids: frozenset[str]
    changes: tuple[tuple[Cell, Value], ...] = ()

    @property
    def is_withdrawal(self) -> bool:
        return self.kind.startswith("withdraw")
