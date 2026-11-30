from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from boilerplate_cli.cli import main
from boilerplate_cli.config import load_config
from boilerplate_cli.errors import AppError


class CliTests(unittest.TestCase):
    def test_file_to_file_run(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            source = root / "input.txt"
            output = root / "nested" / "output.jsonl"
            config.write_text('[pipeline]\noperation="lower"\nprefix="v:"\n', encoding="utf-8")
            source.write_text(" Alpha \nBETA\n", encoding="utf-8")

            exit_code = main(
                ["run", "--config", str(config), "--input", str(source), "--output", str(output)]
            )

            self.assertEqual(exit_code, 0)
            records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(records, [{"line": 1, "value": "v:alpha"}, {"line": 2, "value": "v:beta"}])
            self.assertEqual(list(output.parent.glob("*.tmp")), [])

    def test_unknown_config_key_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text('[pipeline]\noperation="upper"\nsurprise=true\n', encoding="utf-8")
            with self.assertRaisesRegex(AppError, "config_unknown_pipeline_key"):
                load_config(path)

    def test_collection_operation_is_rejected_with_stable_error(self) -> None:
        for value in ["[]", "{ name = 'upper' }"]:
            with self.subTest(value=value), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "config.toml"
                path.write_text(f"[pipeline]\noperation={value}\n", encoding="utf-8")
                with self.assertRaisesRegex(AppError, "config_operation_invalid"):
                    load_config(path)

    def test_boolean_numeric_limits_are_rejected(self) -> None:
        for key in ["max_line_length", "max_records"]:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "config.toml"
                path.write_text(f"[pipeline]\n{key}=true\n", encoding="utf-8")
                with self.assertRaisesRegex(AppError, f"config_{key}_invalid"):
                    load_config(path)

    def test_oversized_config_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text("[pipeline]\n#" + "x" * (16 * 1024), encoding="utf-8")
            with self.assertRaisesRegex(AppError, "config_too_large"):
                load_config(path)

    def test_invalid_utf8_is_reported_as_an_expected_input_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            source = root / "input.txt"
            output = root / "output.jsonl"
            config.write_text("[pipeline]\n", encoding="utf-8")
            source.write_bytes(b"valid\n\xff")

            exit_code = main(
                ["run", "--config", str(config), "--input", str(source), "--output", str(output)]
            )

            self.assertEqual(exit_code, 2)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
