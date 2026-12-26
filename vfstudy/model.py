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


PERMISSIVE = frozenset({Role.PARAMETER, Role.ABSENCE, Role.JOIN})
