from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Protocol, TypedDict


class OutputRecord(TypedDict):
    line: int
    value: str


class LineSource(Protocol):
    def read_lines(self) -> Iterable[str]: ...


class RecordSink(Protocol):
    def write_all(self, records: Sequence[OutputRecord]) -> None: ...
