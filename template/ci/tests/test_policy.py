from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci import (
    check_ci_layout, check_comments, check_doc_impact, check_documentation, check_file_size,
    check_markdown_links, check_plans, review_docs,
)
from ci.policy import load_policy, path_pattern


SHAPE = {
    "limit": int, "cost": (int, float), "names": [str], "caps": {str: int},
    "rules": [{"path": str, "owner?": str}],
}
VALID = (
    'limit = 3\ncost = 0.5\nnames = ["a"]\ncaps = { "src/a.py" = 9 }\n'
    'rules = [{ path = "a" }, { path = "b", owner = "c" }]\n'
)
SECTIONS = {
    "files": check_markdown_links.SHAPE,
    "file_size": check_file_size.SHAPE,
    "documentation": check_documentation.SHAPE,
    "doc_impact": check_doc_impact.SHAPE,
    "plans": check_plans.SHAPE,
    "comments": check_comments.SHAPE,
    "ci_layout": check_ci_layout.SHAPE,
    "review": review_docs.SHAPE,
}


class PolicyTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name, "policy.toml")

    def load(self, body: str) -> dict:
        self.path.write_text(body, encoding="utf-8")
        return load_policy("check", SHAPE, self.path)

    def test_shipped_policy_matches_every_checker(self):
        for section, shape in SECTIONS.items():
            with self.subTest(section=section):
                self.assertIsInstance(load_policy(section, shape), dict)

    def test_shipped_policy_builds_its_rules_and_names_existing_owner_documents(self):
        root = Path(__file__).resolve().parents[2]
        self.assertTrue(check_comments.comment_rules().formats)
        rules = check_doc_impact.scope_rules(load_policy("doc_impact", check_doc_impact.SHAPE))
        owners = [rule["owner"] for _, rule in rules if "{" not in rule.get("owner", "{")]
        self.assertTrue(owners)
        for owner in owners:
            with self.subTest(owner=owner):
                self.assertTrue((root / owner).is_file())

    def test_path_patterns_match_whole_paths_segment_by_segment(self):
        cases = {
            "ci/**": (("ci/run.py", "ci/tests/test_a.py", "CI/Run.py"), ("ci", "src/ci/run.py", "cix/run.py")),
            "**/tests/**": (("tests/a.py", "pkg/tests/unit/a.py"), ("tests", "pkg/tests", "pkg/mytests/a.py")),
            "**/test_*": (("test_a.py", "pkg/test_a.py"), ("pkg/a_test.py", "test_dir/a.py")),
            "**/*.md": (("README.md", "docs/a/b.md"), ("docs/a.mdx", "md")),
            "examples/{name}/**": (("examples/tool/src/app.py",), ("examples/tool", "examples/app.py")),
            "apps/*": (("apps/web",), ("apps", "apps/web/src")),
            "src/?.py": (("src/a.py",), ("src/ab.py", "src/a/b.py")),
            "docs/a+b.md": (("docs/a+b.md",), ("docs/aab.md",)),
            "**": (("a", "a/b/c"), ()),
        }
        for glob, (matching, other) in cases.items():
            pattern = path_pattern(glob)
            for path in matching:
                with self.subTest(glob=glob, path=path):
                    self.assertIsNotNone(pattern.fullmatch(path))
            for path in other:
                with self.subTest(glob=glob, path=path):
                    self.assertIsNone(pattern.fullmatch(path))
        self.assertEqual(path_pattern("examples/{name}/**").fullmatch("examples/tool/src/app.py")["name"], "tool")

    def test_returns_the_requested_table(self):
        policy = self.load("[other]\nvalue = 1\n\n[check]\n" + VALID)
        self.assertEqual(policy["caps"], {"src/a.py": 9})
        self.assertEqual(policy["rules"], [{"path": "a"}, {"path": "b", "owner": "c"}])

    def test_names_the_value_that_breaks_the_shape(self):
        cases = {
            "[other]\nvalue = 1\n": "check: 표가 필요합니다",
            "[check]\n" + VALID.replace("limit = 3", 'limit = "3"'): "check.limit: 정수 값이 필요합니다",
            "[check]\n" + VALID.replace("limit = 3", "limit = true"): "check.limit: 정수 값이 필요합니다",
            "[check]\n" + VALID.replace("cost = 0.5", 'cost = "0.5"'): "check.cost: 정수 또는 소수 값이 필요합니다",
            "[check]\n" + VALID.replace('["a"]', '["a", 2]'): r"check.names\[1\]: 문자열 값이 필요합니다",
            "[check]\n" + VALID.replace("= 9", '= "9"'): r"check.caps.src/a\.py: 정수 값이 필요합니다",
            "[check]\n" + VALID.replace('owner = "c"', "owner = 1"): r"check.rules\[1\].owner: 문자열",
            "[check]\n" + VALID.replace('path = "a"', 'paths = "a"'): r"check.rules\[0\]: 키는 owner\?, path여야",
            "[check]\n" + VALID.replace("limit = 3\n", ""): "check: 키는 caps, cost, limit, names, rules여야",
            "[check]\n" + VALID + "extra = 1\n": "check: 키는 caps, cost, limit, names, rules여야",
            "[check]\n" + VALID.replace('["a"]', '"a"'): "check.names: 배열이 필요합니다",
        }
        for body, expected in cases.items():
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(ValueError, "policy.toml: " + expected):
                    self.load(body)

    def test_unreadable_policy_fails(self):
        with self.assertRaisesRegex(ValueError, "정책을 읽을 수 없습니다"):
            self.load("[check\n")
        with self.assertRaisesRegex(ValueError, "정책을 읽을 수 없습니다"):
            load_policy("check", SHAPE, self.path.with_name("missing.toml"))


if __name__ == "__main__":
    unittest.main()
