"""프로젝트 생성기의 배포 경계와 선택 항목을 검증한다."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from create_project import create_project


class CreateProjectTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_default_project_contains_documentation_and_validation_contracts(self):
        destination = self.root / "sample-project"
        create_project(destination, [], False)

        readme = destination / "README.md"
        self.assertTrue(readme.read_text(encoding="utf-8").startswith("# sample-project\n"))
        for path in (
            ".omp/config.yml",
            ".omp/RULES.md",
            "docs/engineering/RESEARCH.md",
            "docs/engineering/PLANS.md",
            "docs/engineering/QUALITY.md",
            "docs/engineering/REVIEW.md",
            "docs/engineering/GIT.md",
            "ci/check_repository_hygiene.py",
            "ci/check_omp.py",
            "ci/check_documentation.py",
            "ci/check_ci_layout.py",
            ".github/workflows/quality.yml",
        ):
            self.assertTrue((destination / path).is_file(), path)
        self.assertEqual(
            {path.stem for path in (destination / ".omp/agents").glob("*.md")},
            {"architect", "architecture-reviewer", "code-reviewer", "documentation",
             "implementer", "researcher", "test-engineer", "verifier"},
        )
        self.assertFalse((destination / ".omx").exists())

    def test_starters_are_deduplicated_and_codex_agents_are_optional(self):
        destination = self.root / "with-options"
        create_project(destination, ["python-cli", "python-cli", "rust-cli"], True)

        readme = (destination / "README.md").read_text(encoding="utf-8")
        self.assertEqual(readme.count("python-cli 실행 방법"), 1)
        self.assertEqual(readme.count("rust-cli 실행 방법"), 1)
        self.assertTrue((destination / "examples/python-cli/tests/test_cli.py").is_file())
        self.assertTrue((destination / "examples/rust-cli/tests/cli.rs").is_file())
        self.assertEqual(len(list((destination / ".codex/agents").glob("*.toml"))), 8)

    def test_excludes_runtime_directories_from_template_and_starter(self):
        template = self.root / "template"
        starter = self.root / "examples/python-cli"
        for source in (template, starter):
            (source / "var").mkdir(parents=True)
            (source / "var/local-run.json").touch()
        (template / "README.md").write_text("# 새 프로젝트\n", encoding="utf-8")
        (starter / "src").mkdir()
        (starter / "src/var").write_text("source file", encoding="utf-8")

        destination = self.root / "generated"
        with patch("create_project.ROOT", self.root):
            create_project(destination, ["python-cli"], False)

        self.assertFalse((destination / "var").exists())
        self.assertFalse((destination / "examples/python-cli/var").exists())
        self.assertTrue((destination / "examples/python-cli/src/var").is_file())

    def test_existing_destination_is_rejected_without_modification(self):
        destination = self.root / "existing"
        destination.mkdir()
        with self.assertRaises(FileExistsError):
            create_project(destination, [], False)
        self.assertEqual(list(destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
