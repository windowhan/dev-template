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
        create_project(destination, [])

        readme = destination / "README.md"
        self.assertTrue(readme.read_text(encoding="utf-8").startswith("# sample-project\n"))
        for path in (
            "AGENTS.md",
            "ci/AGENTS.md",
            "docs/AGENTS.md",
            "docs/plans/AGENTS.md",
            "docs/plans/future/README.md",
            "docs/plans/active/README.md",
            "docs/plans/completed/README.md",
            "ci/check_plans.py",
            "ci/plan_items.py",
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
            "ci/check_comments.py",
            "ci/check_file_size.py",
            "ci/policy.toml",
            "ci/check_doc_impact.py",
            "ci/review_docs.py",
            ".github/workflows/doc-review.yml",
            "ci/check_adr.py",
            "ci/change_set.py",
            "docs/decisions/README.md",
            "ci/check_ci_layout.py",
            ".github/workflows/quality.yml",
        ):
            self.assertTrue((destination / path).is_file(), path)
        self.assertEqual(
            {path.stem for path in (destination / ".omp/agents").glob("*.md")},
            {"architect", "architecture-reviewer", "code-reviewer", "doc-reviewer", "documentation",
             "implementer", "researcher", "test-engineer", "verifier"},
        )

    def test_starters_are_deduplicated(self):
        destination = self.root / "with-options"
        create_project(destination, ["python-cli", "python-cli", "rust-cli"])

        readme = (destination / "README.md").read_text(encoding="utf-8")
        self.assertEqual(readme.count("python-cli 실행 방법"), 1)
        self.assertEqual(readme.count("rust-cli 실행 방법"), 1)
        for starter in ("python-cli", "rust-cli"):
            self.assertTrue((destination / "examples" / starter / "AGENTS.md").is_file())
        self.assertTrue((destination / "examples/python-cli/tests/test_cli.py").is_file())
        self.assertTrue((destination / "examples/rust-cli/tests/cli.rs").is_file())

    def test_excludes_runtime_directories_from_template_and_starter(self):
        template = self.root / "template"
        starter = self.root / "examples/python-cli"
        for source in (template, starter):
            for runtime in ("var", ".runtime", "node_modules"):
                (source / runtime).mkdir(parents=True)
                (source / runtime / "AGENTS.md").write_text("Local only", encoding="utf-8")
        (template / "README.md").write_text("# 새 프로젝트\n", encoding="utf-8")
        (starter / "src").mkdir()
        (starter / "src/var").write_text("source file", encoding="utf-8")

        destination = self.root / "generated"
        with patch("create_project.ROOT", self.root):
            create_project(destination, ["python-cli"])

        for project in (destination, destination / "examples/python-cli"):
            for runtime in ("var", ".runtime", "node_modules"):
                self.assertFalse((project / runtime).exists())
        self.assertTrue((destination / "examples/python-cli/src/var").is_file())

    def test_existing_destination_is_rejected_without_modification(self):
        destination = self.root / "existing"
        destination.mkdir()
        with self.assertRaises(FileExistsError):
            create_project(destination, [])
        self.assertEqual(list(destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
