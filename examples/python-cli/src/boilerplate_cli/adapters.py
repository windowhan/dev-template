from __future__ import annotations

import json
import os
import sys
import tempfile
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TextIO

from .errors import AppError
from .ports import OutputRecord


class TextLineSource:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream

    def read_lines(self) -> Iterable[str]:
        try:
            yield from self._stream
        except (OSError, UnicodeError) as error:
            raise AppError("input_read_failed") from error


class JsonlStreamSink:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream

    def write_all(self, records: Sequence[OutputRecord]) -> None:
        try:
            for record in records:
                print(json.dumps(record, ensure_ascii=False, sort_keys=True), file=self._stream)
        except OSError as error:
            raise AppError("output_write_failed") from error


class AtomicJsonlFileSink:
    def __init__(self, path: Path) -> None:
        self._path = path

    def write_all(self, records: Sequence[OutputRecord]) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary_name = tempfile.mkstemp(
                dir=self._path.parent,
                prefix=f".{self._path.name}.",
                suffix=".tmp",
                text=True,
            )
            temporary = Path(temporary_name)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
                    JsonlStreamSink(output).write_all(records)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary, self._path)
            finally:
                temporary.unlink(missing_ok=True)
        except OSError as error:
            raise AppError("output_write_failed") from error


def open_source(path: str) -> tuple[TextLineSource, TextIO | None]:
    if path == "-":
        return TextLineSource(sys.stdin), None
    try:
        stream = Path(path).open(encoding="utf-8")
    except OSError as error:
        raise AppError("input_read_failed") from error
    return TextLineSource(stream), stream


def make_sink(path: str) -> JsonlStreamSink | AtomicJsonlFileSink:
    if path == "-":
        return JsonlStreamSink(sys.stdout)
    return AtomicJsonlFileSink(Path(path))
