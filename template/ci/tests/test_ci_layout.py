"""CI 파일 배치와 워크플로 계약을 검증한다."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci.check_ci_layout import ROOT_FILES, check_ci_layout


class CiLayoutTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "ci/tests").mkdir(parents=True)
        for name in ROOT_FILES:
            (self.root / "ci" / name).write_text("", encoding="utf-8")
        (self.root / "ci/README.md").write_text(
            "`python3 ci/run.py` · `.github/workflows/quality.yml`\n",
            encoding="utf-8",
        )
        workflow = self.root / ".github/workflows/quality.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text(
            "permissions:\n  contents: read\nsteps:\n  - uses: actions/checkout@x\n"
            "    with:\n      persist-credentials: false\n"
            "  - run: python3 ci/run.py\n",
            encoding="utf-8",
        )

    def test_accepts_shared_entrypoint_layout(self):
        self.assertEqual(check_ci_layout(self.root)["workflows"], 1)

    def test_accepts_separate_release_workflow(self):
        (self.root / ".github/workflows/release.yml").write_text(
            "on: workflow_dispatch\njobs:\n  release:\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - run: echo release\n",
            encoding="utf-8",
        )
        self.assertEqual(check_ci_layout(self.root)["workflows"], 2)

    def test_requires_quality_yml_even_if_another_workflow_runs_checks(self):
        quality = self.root / ".github/workflows/quality.yml"
        quality.rename(quality.with_name("release.yml"))
        with self.assertRaisesRegex(ValueError, r"\.github/workflows/quality\.yml"):
            check_ci_layout(self.root)

    def test_rejects_unlisted_ci_file_and_divergent_workflow(self):
        (self.root / "ci/random.py").write_text("", encoding="utf-8")
        workflow = self.root / ".github/workflows/quality.yml"
        workflow.write_text("permissions:\n  contents: write\n", encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            check_ci_layout(self.root)
        message = str(caught.exception)
        self.assertIn("random.py", message)
        self.assertIn("python3 ci/run.py", message)
        self.assertIn("contents: read", message)

    def test_rejects_missing_required_checker(self):
        (self.root / "ci/check_documentation.py").unlink()
        with self.assertRaisesRegex(ValueError, "필수 CI 파일 누락"):
            check_ci_layout(self.root)


if __name__ == "__main__":
    unittest.main()
