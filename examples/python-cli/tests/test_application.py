from __future__ import annotations

import unittest
from collections.abc import Iterable, Sequence

from boilerplate_cli.application import run_pipeline
from boilerplate_cli.config import PipelineConfig
from boilerplate_cli.errors import AppError
from boilerplate_cli.ports import OutputRecord


class FakeSource:
    def __init__(self, lines: list[str]) -> None:
        self.lines = lines

    def read_lines(self) -> Iterable[str]:
        return iter(self.lines)


class FakeSink:
    def __init__(self) -> None:
        self.records: list[OutputRecord] = []

    def write_all(self, records: Sequence[OutputRecord]) -> None:
        self.records = list(records)


class PipelineTests(unittest.TestCase):
    def test_transforms_lines_through_ports(self) -> None:
        sink = FakeSink()
        summary = run_pipeline(
            PipelineConfig(operation="upper", prefix="item:"),
            FakeSource([" first\n", "\n", "second\n"]),
            sink,
        )

        self.assertEqual(summary.read, 3)
        self.assertEqual(summary.written, 2)
        self.assertEqual(summary.skipped, 1)
        self.assertEqual(
            sink.records,
            [{"line": 1, "value": "item:FIRST"}, {"line": 3, "value": "item:SECOND"}],
        )

    def test_limit_failure_does_not_call_sink(self) -> None:
        sink = FakeSink()
        with self.assertRaisesRegex(AppError, "input_record_limit_exceeded"):
            run_pipeline(PipelineConfig(max_records=1), FakeSource(["one\n", "two\n"]), sink)
        self.assertEqual(sink.records, [])


if __name__ == "__main__":
    unittest.main()
