from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .adapters import make_sink, open_source
from .application import run_pipeline
from .config import load_config
from .errors import AppError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Process bounded text input into JSONL records.")
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate-config", help="parse and validate configuration")
    validate.add_argument("--config", type=Path, required=True)

    run = commands.add_parser("run", help="run the configured pipeline")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--input", default="-", help="input text file or - for stdin")
    run.add_argument("--output", default="-", help="output JSONL file or - for stdout")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command == "validate-config":
            print(json.dumps({"status": "ok"}, sort_keys=True))
            return 0

        source, stream = open_source(args.input)
        try:
            summary = run_pipeline(config, source, make_sink(args.output))
        finally:
            if stream is not None:
                stream.close()
        print(json.dumps({"summary": summary.__dict__}, sort_keys=True), file=sys.stderr)
        return 0
    except AppError as error:
        print(json.dumps({"error": error.code}, sort_keys=True), file=sys.stderr)
        return 2


def entrypoint() -> int:
    return main()
