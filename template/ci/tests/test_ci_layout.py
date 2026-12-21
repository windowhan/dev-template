from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci import check_ci_layout as checker


POLICY = {
    "files": ["AGENTS.md", "README.md", "check_documentation.py", "run.py"],
    "workflows": {"quality.yml": "python3 ci/run.py", "doc-review.yml": "python3 ci/review_docs.py"},
}
check_ci_layout = partial(checker.check_ci_layout, policy=POLICY)
WORKFLOW = (
    "permissions:\n  contents: read\nsteps:\n  - uses: actions/checkout@x\n"
    "    with:\n      persist-credentials: false\n      fetch-depth: 0\n"
    "  - run: COMMAND\n"
    "    env:\n"
    "      DOCS_BASE: ${{ github.event.pull_request.base.sha || github.event.before }}\n"
    "      DOCS_DEFAULT_BRANCH: ${{ github.event.repository.default_branch }}\n"
)


class CiLayoutTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "ci/tests").mkdir(parents=True)
        for name in POLICY["files"]:
            (self.root / "ci" / name).write_text("", encoding="utf-8")
        self.workflows = self.root / ".github/workflows"
        self.workflows.mkdir(parents=True)
        readme = []
        for name, command in POLICY["workflows"].items():
            (self.workflows / name).write_text(WORKFLOW.replace("COMMAND", command), encoding="utf-8")
            readme.append(f"`{command}` · `.github/workflows/{name}`\n")
        (self.root / "ci/README.md").write_text("".join(readme), encoding="utf-8")

    def test_accepts_shared_entrypoint_layout(self):
        self.assertEqual(check_ci_layout(self.root)["workflows"], 2)

    def test_registered_files_and_workflows_come_from_policy(self):
        (self.root / "ci/check_licenses.py").write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "승인되지 않은 파일: check_licenses.py"):
            check_ci_layout(self.root)
        policy = {
            "files": [*POLICY["files"], "check_licenses.py"],
            "workflows": POLICY["workflows"] | {"release.yml": "python3 ci/release.py"},
        }
        with self.assertRaises(ValueError) as caught:
            checker.check_ci_layout(self.root, policy)
        message = str(caught.exception)
        self.assertNotIn("check_licenses.py", message)
        self.assertIn("필수 워크플로 누락: .github/workflows/release.yml", message)
        self.assertIn("ci/README.md에 'python3 ci/release.py'", message)

    def test_accepts_separate_release_workflow(self):
        (self.workflows / "release.yml").write_text(
            "on: workflow_dispatch\njobs:\n  release:\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - run: echo release\n",
            encoding="utf-8",
        )
        self.assertEqual(check_ci_layout(self.root)["workflows"], 3)

    def test_each_required_workflow_must_exist_even_if_another_runs_its_command(self):
        for name in POLICY["workflows"]:
            with self.subTest(name=name):
                workflow = self.workflows / name
                workflow.rename(workflow.with_name("release.yml"))
                with self.assertRaisesRegex(ValueError, rf"필수 워크플로 누락: \.github/workflows/{name}"):
                    check_ci_layout(self.root)
                workflow.with_name("release.yml").rename(workflow)

    def test_rejects_unlisted_ci_file_and_divergent_workflow(self):
        (self.root / "ci/random.py").write_text("", encoding="utf-8")
        (self.workflows / "quality.yml").write_text("permissions:\n  contents: write\n", encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            check_ci_layout(self.root)
        message = str(caught.exception)
        for expected in ("random.py", "python3 ci/run.py", "contents: read", "fetch-depth: 0", "DOCS_BASE"):
            self.assertIn(expected, message)

    def test_rejects_missing_required_checker(self):
        (self.root / "ci/check_documentation.py").unlink()
        with self.assertRaisesRegex(ValueError, "필수 CI 파일 누락"):
            check_ci_layout(self.root)

    def test_review_workflow_cannot_run_unreviewed_changes_with_secrets(self):
        workflow = self.workflows / "doc-review.yml"
        workflow.write_text("on: pull_request_target\n" + workflow.read_text(encoding="utf-8"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"doc-review\.yml: pull_request_target"):
            check_ci_layout(self.root)

    def test_workflow_comments_neither_satisfy_nor_violate_rules(self):
        workflow = self.workflows / "doc-review.yml"
        body = workflow.read_text(encoding="utf-8")
        workflow.write_text("# pull_request_target은 쓰지 않는다\n" + body, encoding="utf-8")
        self.assertEqual(check_ci_layout(self.root)["workflows"], 2)
        disabled = body.replace("persist-credentials: false", "persist-credentials: true  # persist-credentials: false")
        workflow.write_text(disabled, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "persist-credentials: false"):
            check_ci_layout(self.root)

    def test_readme_must_document_every_required_entry_point(self):
        (self.root / "ci/README.md").write_text(
            "`python3 ci/run.py` · `.github/workflows/quality.yml`\n", encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, r"ci/README\.md에 'python3 ci/review_docs\.py'"):
            check_ci_layout(self.root)


if __name__ == "__main__":
    unittest.main()
