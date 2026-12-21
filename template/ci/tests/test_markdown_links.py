from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci.check_markdown_links import check_markdown_links


class MarkdownLinksTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def write(self, name: str, content: str = "") -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_checks_relative_inline_image_and_reference_links_without_git(self):
        self.write("docs/image.png")
        self.write("docs/guide.md", "# Guide\n")
        self.write(
            "README.md",
            "[Guide](docs/guide.md#start)\n![Image](docs/image.png)\n"
            "[Again][guide]\n[guide]: <docs/guide.md>\n",
        )
        self.assertEqual(check_markdown_links(self.root), {"documents": 2, "local_links": 3})

    def test_reports_every_missing_and_escaping_target(self):
        self.write("README.md", "[Missing](missing.md)\n[Outside](../outside.md)\n")
        with self.assertRaises(ValueError) as caught:
            check_markdown_links(self.root)
        message = str(caught.exception)
        self.assertIn("missing.md", message)
        self.assertIn("프로젝트 밖", message)

    def test_ignores_external_anchor_code_and_dependency_directories(self):
        self.write("node_modules/package/README.md", "[Missing](absent.md)\n")
        self.write(".runtime/state/README.md", "[Missing](absent.md)\n")
        self.write(
            "README.md",
            "[Web](https://example.invalid/missing.md)\n[Section](#section)\n"
            "`[Example](missing.md)`\n```markdown\n[Fixture](missing.md)\n```\n",
        )
        excludes = frozenset({"node_modules", ".runtime"})
        self.assertEqual(check_markdown_links(self.root, excludes), {"documents": 1, "local_links": 0})
        with self.assertRaisesRegex(ValueError, r"node_modules/package/README\.md"):
            check_markdown_links(self.root, frozenset({".runtime"}))

    def test_long_fence_is_not_closed_by_a_shorter_or_decorated_marker(self):
        self.write(
            "README.md",
            "````markdown\n[Fixture](missing.md)\n```\n```` trailing\n"
            "[Still fixture](missing.md)\n````\n",
        )
        self.assertEqual(check_markdown_links(self.root), {"documents": 1, "local_links": 0})

    def test_rejects_host_root_paths_that_are_not_portable(self):
        self.write("README.md", "[Ambiguous](/docs/guide.md)\n")
        with self.assertRaisesRegex(ValueError, "상대 경로"):
            check_markdown_links(self.root)


if __name__ == "__main__":
    unittest.main()
