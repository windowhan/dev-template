from __future__ import annotations

from dataclasses import dataclass

from .config import PipelineConfig
from .errors import AppError
from .ports import LineSource, OutputRecord, RecordSink


@dataclass(frozen=True)
class RunSummary:
    read: int
    written: int
    skipped: int


def run_pipeline(config: PipelineConfig, source: LineSource, sink: RecordSink) -> RunSummary:
    records: list[OutputRecord] = []
    read = 0
    skipped = 0
    for line_number, raw_line in enumerate(source.read_lines(), start=1):
        read += 1
        line = raw_line.rstrip("\r\n")
        if len(line) > config.max_line_length:
            raise AppError("input_line_too_long")
        value = line.strip()
        if config.skip_blank and not value:
            skipped += 1
            continue
        if len(records) >= config.max_records:
            raise AppError("input_record_limit_exceeded")
        records.append({"line": line_number, "value": config.prefix + _transform(value, config.operation)})
    sink.write_all(records)
    return RunSummary(read=read, written=len(records), skipped=skipped)


def _transform(value: str, operation: str) -> str:
    if operation == "upper":
        return value.upper()
    if operation == "lower":
        return value.lower()
    return value
