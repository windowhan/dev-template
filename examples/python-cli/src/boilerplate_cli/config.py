from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .errors import AppError

_ROOT_KEYS = {"pipeline"}
_PIPELINE_KEYS = {
    "operation",
    "prefix",
    "skip_blank",
    "max_line_length",
    "max_records",
}
_OPERATIONS = {"identity", "lower", "upper"}


@dataclass(frozen=True)
class PipelineConfig:
    operation: str = "identity"
    prefix: str = ""
    skip_blank: bool = True
    max_line_length: int = 4096
    max_records: int = 10_000


def load_config(path: Path) -> PipelineConfig:
    try:
        with path.open("rb") as config_file:
            payload = config_file.read(16 * 1024 + 1)
    except OSError as error:
        raise AppError("config_read_failed") from error
    if len(payload) > 16 * 1024:
        raise AppError("config_too_large")
    try:
        document = tomllib.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise AppError("config_invalid_toml") from error
    if set(document) - _ROOT_KEYS:
        raise AppError("config_unknown_section")
    pipeline = document.get("pipeline")
    if not isinstance(pipeline, dict):
        raise AppError("config_pipeline_missing")
    if set(pipeline) - _PIPELINE_KEYS:
        raise AppError("config_unknown_pipeline_key")

    config = PipelineConfig(**pipeline)
    _validate(config)
    return config


def _validate(config: PipelineConfig) -> None:
    if not isinstance(config.operation, str) or config.operation not in _OPERATIONS:
        raise AppError("config_operation_invalid")
    if not isinstance(config.prefix, str) or len(config.prefix) > 256:
        raise AppError("config_prefix_invalid")
    if not isinstance(config.skip_blank, bool):
        raise AppError("config_skip_blank_invalid")
    if type(config.max_line_length) is not int or not 1 <= config.max_line_length <= 1_000_000:
        raise AppError("config_max_line_length_invalid")
    if type(config.max_records) is not int or not 1 <= config.max_records <= 1_000_000:
        raise AppError("config_max_records_invalid")
