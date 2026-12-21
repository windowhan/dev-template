from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci.check_file_size import check_file_size


class FileSizeTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, name: str, lines: int, ending: str = "\n") -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(["value = 1"] * lines) + ending, encoding="utf-8")

    def check(self, caps: dict[str, int] | None = None) -> dict[str, int]:
        return check_file_size(self.root, {"max_lines": 5, "caps": caps or {}})

    def test_file_at_the_limit_passes_and_one_more_line_fails(self):
        self.write("src/app.py", 5)
        self.assertEqual(self.check(), {"files": 1, "largest": 5, "capped": 0})
        self.write("src/app.py", 6)
        with self.assertRaisesRegex(ValueError, r"src/app\.py: 6줄, 상한 5줄 초과"):
            self.check()

    def test_last_line_without_newline_is_counted(self):
        self.write("app.py", 6, ending="")
        with self.assertRaisesRegex(ValueError, "app.py: 6줄"):
            self.check()

    def test_documents_data_and_lock_files_are_not_counted(self):
        self.write("app.py", 1)
        for name in ("README.md", "data/rows.csv", "uv.lock"):
            self.write(name, 50)
        self.assertEqual(self.check()["files"], 1)

    def test_every_checked_format_is_limited(self):
        for name in ("settings.toml", "deploy/job.yml", "src/lib.rs", "web/app.ts"):
            with self.subTest(name=name):
                self.write(name, 6)
                with self.assertRaisesRegex(ValueError, f"{name}: 6줄"):
                    self.check()
                (self.root / name).unlink()

    def test_registered_exception_allows_growth_only_up_to_its_cap(self):
        self.write("src/generated.py", 8)
        self.assertEqual(self.check({"src/generated.py": 8})["capped"], 1)
        self.write("src/generated.py", 9)
        with self.assertRaisesRegex(ValueError, r"src/generated\.py: 9줄, 예외 상한 8줄 초과"):
            self.check({"src/generated.py": 8})

    def test_exception_does_not_cover_another_file(self):
        self.write("src/generated.py", 8)
        self.write("src/other.py", 8)
        with self.assertRaisesRegex(ValueError, r"src/other\.py: 8줄, 상한 5줄 초과"):
            self.check({"src/generated.py": 8})

    def test_exception_that_is_no_longer_needed_must_be_removed(self):
        self.write("src/shrunk.py", 5)
        with self.assertRaises(ValueError) as caught:
            self.check({"src/shrunk.py": 8, "src/deleted.py": 8})
        message = str(caught.exception)
        self.assertIn("src/shrunk.py: 5줄로 상한 5줄 이내입니다. 예외를 지우세요", message)
        self.assertIn("src/deleted.py: 예외로 등록한 코드 파일이 없습니다", message)


if __name__ == "__main__":
    unittest.main()
