from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from ci.check_comments import check_comments


class CommentsTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, name: str, lines: list[str]) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def flagged(self, name: str) -> list[int]:
        with self.assertRaises(ValueError) as caught:
            check_comments(self.root)
        message = str(caught.exception)
        self.assertIn("ci/README.md#주석-검사", message)
        return [int(line) for line in re.findall(rf"^{re.escape(name)}:(\d+):", message, re.MULTILINE)]

    def test_python_comment_lines_each_need_a_url(self):
        self.write("app.py", [
            "#!/usr/bin/env python3",
            "# https://peps.python.org/pep-0008/ 이름 규칙",
            "# 설명만 있는 줄",
            "# https://example.com/spec",
            "value = 1  # 뒤따르는 설명",
            'text = "# 문자열 안의 기호"',
            'link = "https://example.com/#fragment"  # https://example.com/why',
            "#!/usr/bin/env python3",
        ])
        self.assertEqual(self.flagged("app.py"), [3, 5, 8])
        self.write("app.py", ["#!/usr/bin/env python3", "value = 1  # https://example.com/spec"])
        self.assertEqual(check_comments(self.root), {"files": 1, "allowed": 1})
        (self.root / "app.py").write_bytes("\ufeffvalue = 1  # https://example.com/spec\n".encode("utf-8"))
        self.assertEqual(check_comments(self.root), {"files": 1, "allowed": 1})

    def test_python_docstrings_and_bare_strings_are_rejected_even_with_a_url(self):
        self.write("module.py", [
            '"""모듈 설명 https://example.com"""',
            "class Service:",
            '    """클래스 설명"""',
            "    def run(self):",
            "        '''함수 설명'''",
            "        value = '''값으로 쓰는 문자열'''",
            '        "문장 사이의 설명"',
            "        return value",
        ])
        self.assertEqual(self.flagged("module.py"), [1, 3, 5, 7])

    def test_unreadable_source_is_an_error_not_a_pass(self):
        self.write("broken.py", ["def broken(:", "    pass"])
        (self.root / "latin.py").write_bytes(b"value = '\xff'\n")
        with self.assertRaises(ValueError) as caught:
            check_comments(self.root)
        for name in ("broken.py: 구문", "latin.py: 구문"):
            self.assertIn(name, str(caught.exception))

    def test_rust_comments_are_found_outside_strings_chars_and_lifetimes(self):
        self.write("src/lib.rs", [
            "// 설명",
            "/// 문서 주석",
            "/* 여러 줄",
            "   https://example.com/second-line */",
            "fn pick<'a>(x: &'a str) -> &'a str { x } // https://doc.rust-lang.org/book/",
            'const URL: &str = "https://example.com/a//b";',
            'const RAW: &str = r#"// "quoted" text"#; // 뒤따르는 설명',
            "const QUOTE: char = '\"'; const SLASH: char = '/'; // 문자 뒤",
            'const ESCAPED: &str = "say \\"//\\" loudly";',
            "const TICK: char = '\\''; // 이스케이프 뒤",
            "/* 바깥 /* 안쪽 */ 아직 주석 */ fn after() {}",
        ])
        self.assertEqual(self.flagged("src/lib.rs"), [1, 2, 3, 7, 8, 10, 11])

    def test_yaml_comments_ignore_quoted_text_and_block_scalar_content(self):
        workflow = ".github/workflows/build.yml"
        self.write(workflow, [
            "name: it's fine # 뒤따르는 설명",
            "env:",
            '  QUOTED: "# 따옴표 안"',
            "  SINGLE: 'it''s # 안'",
            "  LINK: https://example.com/#fragment",
            "steps:",
            "  - uses: actions/checkout@abc # https://github.com/actions/checkout/releases/tag/v4.4.0",
            "  - run: |",
            "      # 블록 스칼라 안의 셸 주석",
            "",
            "      echo done",
            "    name: 블록 다음 키 # 형제 키의 주석",
            "  - |",
            "    # 시퀀스 항목인 블록",
            "  - run: >-",
            "    name: 내용 없는 블록 다음 # 주석",
            "# 줄 전체 주석",
        ])
        self.assertEqual(self.flagged(workflow), [1, 9, 12, 16, 17])
        (self.root / workflow).unlink()
        self.write("config.yaml", [
            'text: "첫 줄',
            "  # 여전히 따옴표 안",
            '  끝" # 닫힌 뒤',
            "key: !!str 'tag # 안' # 밖",
        ])
        self.assertEqual(self.flagged("config.yaml"), [3, 4])

    def test_shell_comments_in_run_blocks_are_found_outside_quotes_and_heredocs(self):
        workflow = ".github/workflows/build.yml"
        self.write(workflow, [
            "steps:",
            "  - run: |",
            "      # 설명",
            "      echo \"# 따옴표 안\" '# 작은따옴표 안' # 뒤따르는 설명",
            "      echo $# ${#items[@]} ${name#prefix} a#b \\# 이스케이프",
            "      echo \"$(basename \"a # b\")\"  # https://example.com/why",
            "      cat <<'EOF' > notes.txt",
            "      # heredoc 본문",
            "      EOF",
            "      text=\"여러 줄",
            "      # 따옴표가 열린 줄",
            "      끝\"",
            "      value=$'it\\'s # ansi'; echo done # 끝난 뒤",
            "      mask=$(( 1 << bits )) # 시프트 뒤",
            "      sort <<< \"here-string # 따옴표 안\" # 뒤",
            "    name: 다음 키",
            "  - uses: actions/github-script@abc",
            "    with:",
            "      script: |",
            "        # run이 아닌 블록",
            "  - run: >-",
            "      echo folded",
            "      # 접힌 블록의 주석",
        ])
        self.assertEqual(self.flagged(workflow), [3, 4, 13, 14, 15, 23])

    def test_toml_comments_ignore_every_string_form(self):
        self.write("pyproject.toml", [
            'title = "a # b \\" c"  # 뒤따르는 설명',
            "path = 'c:\\#d'",
            'text = """',
            "# 여러 줄 문자열 안",
            'quote "" inside""" # 닫힌 뒤',
            "raw = '''",
            "# 리터럴 안 '",
            "'''",
            "# https://toml.io/en/v1.0.0",
            "[section] # 표 머리",
        ])
        self.assertEqual(self.flagged("pyproject.toml"), [1, 5, 10])

    def test_only_known_code_types_outside_dependency_directories_are_scanned(self):
        for name in ("node_modules/pkg/index.py", "target/debug/build.rs", ".venv/lib/site.py"):
            self.write(name, ["# 외부 코드의 주석"])
        self.write("Cargo.lock", ["# This file is automatically @generated by Cargo."])
        self.write("docs/guide.md", ["<!-- 문서의 주석 -->"])
        with self.assertRaisesRegex(ValueError, "검사할 코드 파일이 없습니다"):
            check_comments(self.root)
        self.write("src/main.rs", ["fn main() {}"])
        self.write("config.toml", ["name = 'x'"])
        self.assertEqual(check_comments(self.root), {"files": 2, "allowed": 0})


if __name__ == "__main__":
    unittest.main()
