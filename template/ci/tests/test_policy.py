from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci import check_file_size
from ci.policy import load_policy


SHAPE = {"limit": int, "names": [str], "caps": {str: int}, "rules": [{"path": str, "owner?": str}]}
VALID = 'limit = 3\nnames = ["a"]\ncaps = { "src/a.py" = 9 }\nrules = [{ path = "a" }, { path = "b", owner = "c" }]\n'
SECTIONS = {"file_size": check_file_size.SHAPE}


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

    def test_returns_the_requested_table(self):
        policy = self.load("[other]\nvalue = 1\n\n[check]\n" + VALID)
        self.assertEqual(policy["caps"], {"src/a.py": 9})
        self.assertEqual(policy["rules"], [{"path": "a"}, {"path": "b", "owner": "c"}])

    def test_names_the_value_that_breaks_the_shape(self):
        cases = {
            "[other]\nvalue = 1\n": "check: 표가 필요합니다",
            "[check]\n" + VALID.replace("limit = 3", 'limit = "3"'): "check.limit: 정수 값이 필요합니다",
            "[check]\n" + VALID.replace("limit = 3", "limit = true"): "check.limit: 정수 값이 필요합니다",
            "[check]\n" + VALID.replace('["a"]', '["a", 2]'): r"check.names\[1\]: 문자열 값이 필요합니다",
            "[check]\n" + VALID.replace("= 9", '= "9"'): r"check.caps.src/a\.py: 정수 값이 필요합니다",
            "[check]\n" + VALID.replace('owner = "c"', "owner = 1"): r"check.rules\[1\].owner: 문자열",
            "[check]\n" + VALID.replace('path = "a"', 'paths = "a"'): r"check.rules\[0\]: 키는 owner\?, path여야",
            "[check]\n" + VALID.replace("limit = 3\n", ""): "check: 키는 caps, limit, names, rules여야",
            "[check]\n" + VALID + "extra = 1\n": "check: 키는 caps, limit, names, rules여야",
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
