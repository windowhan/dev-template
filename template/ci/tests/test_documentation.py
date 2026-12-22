from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ci import check_documentation as checker


RULES_LIMIT, GUIDE_LIMIT, CHAIN_LIMIT = 1024, 1536, 4096
POLICY = {
    "rules_limit": RULES_LIMIT, "guide_limit": GUIDE_LIMIT, "chain_limit": CHAIN_LIMIT,
    "required": [
        "README.md", "ARCHITECTURE.md", "AGENTS.md", "ci/AGENTS.md", "docs/AGENTS.md", "docs/plans/AGENTS.md",
        "docs/product/REQUIREMENTS.md", "docs/operations/SAFETY.md", "docs/operations/RUNBOOK.md",
    ],
    "guide_roots": ["src", "apps/*", "packages/*", "examples/*"],
}
check_documentation = partial(checker.check_documentation, policy=POLICY)


class DocumentationTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        excludes = frozenset({".git", "var", ".runtime"})
        self.enterContext(patch("ci.check_markdown_links.walk_excludes", return_value=excludes))
        self.write("README.md", "[Docs](docs/)\n")
        self.write(".omp/RULES.md", "- Respect approval boundaries.\n")
        self.write("AGENTS.md", "- Assign one owner per file.\n")
        self.write("ci/AGENTS.md", "- Keep checks offline.\n")
        self.write("docs/AGENTS.md", "- Use relative links.\n")
        self.write("docs/plans/AGENTS.md", "- Archive the evidence.\n")
        rows = []
        for target in (
            "../ARCHITECTURE.md", "product/REQUIREMENTS.md", "operations/SAFETY.md",
            "operations/RUNBOOK.md", "decisions/", "plans/active/", "plans/completed/",
        ):
            path = target + "README.md" if target.endswith("/") else target
            self.write("docs/" + path, f"# {target}\n")
            rows.append(f"| [Guide]({target}) | Purpose of {target} |\n")
        self.write("docs/README.md", "".join(rows))

    def write(self, name: str, content: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def append(self, name: str, content: str) -> None:
        with (self.root / name).open("a", encoding="utf-8") as document:
            document.write(content)

    def test_reports_unreachable_document(self):
        self.write("orphan.md", "# Orphan\n")
        with self.assertRaisesRegex(ValueError, "도달할 수 없는"):
            check_documentation(self.root)

    def test_discovered_omp_role_needs_no_incoming_link_but_checks_its_links(self):
        role = ".omp/agents/maintainer.md"
        self.write(role, "[Guide](../../docs/README.md)\n")
        self.assertEqual(check_documentation(self.root)["indexed"], 7)
        self.write(role, "[Guide](../../docs/missing.md)\n")
        with self.assertRaisesRegex(ValueError, "missing.md"):
            check_documentation(self.root)

    def test_index_requires_purpose_and_one_real_row_per_document(self):
        self.write("docs/new.md", "# New\n")
        self.append("docs/README.md", "| [New](new.md) |   |\n```\n| [New](new.md) | Example |\n```\n")
        with self.assertRaisesRegex(ValueError, "색인 누락: docs/new.md"):
            check_documentation(self.root)
        self.append("docs/README.md", "| [New](new.md) | What changed? |\n")
        self.assertEqual(check_documentation(self.root)["indexed"], 8)
        self.append("docs/README.md", "| [Alias](./new.md#heading) | Another question |\n")
        with self.assertRaisesRegex(ValueError, "색인 중복: docs/new.md"):
            check_documentation(self.root)

    def test_directory_row_must_lead_to_a_document(self):
        (self.root / "docs/empty").mkdir()
        self.append("docs/README.md", "| [Empty](empty/) | Where is the guide? |\n")
        with self.assertRaisesRegex(ValueError, "색인 대상 문서가 없습니다: docs/empty/README.md"):
            check_documentation(self.root)

    def test_decision_rows_belong_only_to_local_index_and_cannot_go_stale(self):
        self.write("docs/decisions/0001-job.md", "Past choice.\n")
        local = "docs/decisions/README.md"
        self.append(local, "| [Job](0001-job.md) | Result |\n")
        self.assertEqual(check_documentation(self.root)["indexed"], 8)
        self.append("docs/README.md", "| [Job](decisions/0001-job.md) | Old job |\n")
        with self.assertRaisesRegex(ValueError, "색인 위치 오류"):
            check_documentation(self.root)
        (self.root / "docs/decisions/0001-job.md").unlink()
        with self.assertRaisesRegex(ValueError, "0001-job.md.*대상이 없습니다"):
            check_documentation(self.root)

    def test_plan_records_need_no_index_row_or_incoming_link_but_check_their_links(self):
        record = "docs/plans/active/0001-job.md"
        self.write(record, "[Guide](../../README.md)\n")
        self.write("docs/plans/TODO.md", "Stray list.\n")
        self.assertEqual(check_documentation(self.root)["indexed"], 7)
        self.append("docs/README.md", "| [Job](plans/active/0001-job.md) | Result |\n")
        with self.assertRaisesRegex(ValueError, "색인 위치 오류: docs/plans/active/0001-job.md"):
            check_documentation(self.root)
        self.write(record, "[Guide](../../missing.md)\n")
        with self.assertRaisesRegex(ValueError, "0001-job.md: '../../missing.md' - 대상이 없습니다"):
            check_documentation(self.root)

    def test_required_guides_cannot_disappear_or_be_heading_only(self):
        for name in ("AGENTS.md", "docs/AGENTS.md", "docs/plans/AGENTS.md", "ci/AGENTS.md", ".omp/RULES.md"):
            with self.subTest(name=name):
                original = (self.root / name).read_text(encoding="utf-8")
                (self.root / name).unlink()
                with self.assertRaisesRegex(ValueError, f"필수 문서 누락: {name}"):
                    check_documentation(self.root)
                self.write(name, "# Rules\n\n")
                with self.assertRaisesRegex(ValueError, "지침 본문"):
                    check_documentation(self.root)
                self.write(name, original)

    def test_component_needs_one_guide_not_one_per_directory(self):
        self.write("var/AGENTS.md", "@private.md")
        self.write(".runtime/log.md", "[Broken](private.md)")
        for boundary in ("src", "packages/api", "apps/web", "examples/cli"):
            with self.subTest(boundary=boundary):
                self.write(f"{boundary}/lib/nested/main.py", "print('ok')")
                with self.assertRaisesRegex(ValueError, f"{boundary}/AGENTS.md"):
                    check_documentation(self.root)
                self.write(f"{boundary}/AGENTS.md", "- Check the public interface.\n")
        self.assertEqual(check_documentation(self.root)["indexed"], 7)

    def test_required_documents_guide_boundaries_and_limits_come_from_policy(self):
        self.write("services/billing/src/main.py", "print('ok')")
        self.write("src/main.py", "print('ok')")
        policy = POLICY | {
            "required": [*POLICY["required"], "docs/product/API.md"], "guide_roots": ["services/*"],
            "guide_limit": 16,
        }
        with self.assertRaises(ValueError) as caught:
            checker.check_documentation(self.root, policy)
        message = str(caught.exception)
        for expected in (
            "필수 문서 누락: docs/product/API.md", "필수 문서 누락: services/billing/AGENTS.md",
            "AGENTS.md: 29바이트, 지침 한도 16바이트 초과",
        ):
            self.assertIn(expected, message)
        self.assertNotIn("src/AGENTS.md", message)

    def test_rejects_inherited_duplicates_but_not_unrelated_scopes(self):
        self.write("ci/AGENTS.md", "- Use relative links.\n")
        self.assertEqual(check_documentation(self.root)["indexed"], 7)
        self.append("docs/plans/AGENTS.md", "* Use  relative links.\nRespect approval boundaries.\n")
        with self.assertRaises(ValueError) as caught:
            check_documentation(self.root)
        self.assertIn("docs/AGENTS.md와 지침 중복", str(caught.exception))
        self.assertIn(".omp/RULES.md와 지침 중복", str(caught.exception))

    def test_import_examples_are_literal_but_live_imports_fail(self):
        self.append("AGENTS.md", "Write `@docs/README.md` or user@example.com.\n~~~\n@docs/README.md\n~~~\n")
        self.assertEqual(check_documentation(self.root)["indexed"], 7)
        self.append("AGENTS.md", "Read @docs/README.md.\n")
        with self.assertRaisesRegex(ValueError, "AGENTS.md: 자동 삽입"):
            check_documentation(self.root)

    def test_shadowing_native_and_alternative_contexts_are_rejected(self):
        self.write(".omp/AGENTS.md", "Hidden override.")
        self.write("ci/.omp/config.yml", "modelRoles: {}")
        self.write("docs/.claude/CLAUDE.md", "Alternative.")
        with self.assertRaises(ValueError) as caught:
            check_documentation(self.root)
        for name in (".omp/AGENTS.md", "ci/.omp", "docs/.claude/CLAUDE.md"):
            self.assertIn(name, str(caught.exception))

    def test_budget_counts_utf8_and_only_the_current_ancestor_chain(self):
        def filled(korean: str, size: int) -> str:
            return korean * (size // 3) + "x" * (size % 3)

        self.write(".omp/RULES.md", filled("가", RULES_LIMIT))
        self.write("AGENTS.md", filled("나", GUIDE_LIMIT))
        self.write("docs/AGENTS.md", filled("다", CHAIN_LIMIT - RULES_LIMIT - GUIDE_LIMIT - 256))
        self.write("docs/plans/AGENTS.md", "x" * 256)
        self.assertEqual(check_documentation(self.root)["peak_bytes"], CHAIN_LIMIT)
        self.append("docs/plans/AGENTS.md", "x")
        with self.assertRaisesRegex(ValueError, f"경로 지침 합계 {CHAIN_LIMIT + 1}"):
            check_documentation(self.root)
        self.append(".omp/RULES.md", "x")
        self.append("AGENTS.md", "x")
        with self.assertRaises(ValueError) as caught:
            check_documentation(self.root)
        self.assertIn(f"{RULES_LIMIT + 1}바이트, 지침 한도 {RULES_LIMIT}", str(caught.exception))
        self.assertIn(f"{GUIDE_LIMIT + 1}바이트, 지침 한도 {GUIDE_LIMIT}", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
