"""문서 도달성과 담당 색인 검증을 회귀 테스트한다."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci.check_documentation import check_documentation


class DocumentationTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, name: str, content: str = "") -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def write_valid_project(self) -> None:
        self.write("README.md", "[Architecture](ARCHITECTURE.md)\n[Docs](docs/README.md)\n")
        self.write("AGENTS.md", "[Doc rules](docs/AGENTS.md)\n")
        self.write("ARCHITECTURE.md", "# Architecture\n")
        self.write("docs/README.md", "[Rules](AGENTS.md)\n")
        self.write(
            "docs/AGENTS.md",
            "# Rules\n\n## 문서별 용도\n\n"
            "| 파일 경로 | 용도 |\n|---|---|\n"
            "| `ARCHITECTURE.md` | 구조 |\n"
            "| `docs/README.md` | 지도 |\n"
            "| `docs/AGENTS.md` | 규칙 |\n",
        )

    def test_accepts_reachable_documents_with_exact_index(self):
        self.write_valid_project()
        result = check_documentation(self.root)
        self.assertEqual(result["documents"], 5)
        self.assertEqual(result["indexed"], 3)

    def test_reports_unreachable_document(self):
        self.write_valid_project()
        self.write("orphan.md", "# Orphan\n")
        with self.assertRaisesRegex(ValueError, "도달할 수 없는"):
            check_documentation(self.root)

    def test_discovered_omp_role_needs_no_incoming_link_but_checks_its_links(self):
        self.write_valid_project()
        role = ".omp/agents/maintainer.md"
        self.write(role, "[Guide](../../docs/README.md)\n")
        self.assertEqual(check_documentation(self.root)["documents"], 6)
        self.write(role, "[Guide](../../docs/missing.md)\n")
        with self.assertRaisesRegex(ValueError, "missing.md"):
            check_documentation(self.root)

    def test_reports_missing_and_stale_index_rows(self):
        self.write_valid_project()
        agents = self.root / "docs/AGENTS.md"
        agents.write_text(
            agents.read_text(encoding="utf-8")
            .replace("| `docs/README.md` | 지도 |\n", "")
            + "| `docs/missing.md` | 과거 문서 |\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError) as caught:
            check_documentation(self.root)
        self.assertIn("색인 누락", str(caught.exception))
        self.assertIn("존재하지 않거나", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
