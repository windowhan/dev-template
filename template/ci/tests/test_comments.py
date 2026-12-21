import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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
        self.assertEqual(check_comments(self.root), {"files": 1, "allowed": 1, "directives": 0})
        (self.root / "app.py").write_bytes("\ufeffvalue = 1  # https://example.com/spec\n".encode("utf-8"))
        self.assertEqual(check_comments(self.root), {"files": 1, "allowed": 1, "directives": 0})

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

    def test_documents_lock_files_and_dependency_directories_are_not_scanned(self):
        excludes = frozenset({".git", "node_modules", "target", ".venv"})
        self.enterContext(patch("ci.check_markdown_links.walk_excludes", return_value=excludes))
        for name in ("node_modules/pkg/index.py", "target/debug/build.rs", ".venv/lib/site.py"):
            self.write(name, ["# 외부 코드의 주석"])
        self.write("Cargo.lock", ["# This file is automatically @generated by Cargo."])
        self.write(".env", ["# TOKEN=local-secret"])
        self.write("docs/guide.md", ["<!-- 문서의 주석 -->"])
        with self.assertRaisesRegex(ValueError, "검사할 코드 파일이 없습니다"):
            check_comments(self.root)
        self.write("src/main.rs", ["fn main() {}"])
        self.write("config.toml", ["name = 'x'"])
        self.assertEqual(check_comments(self.root), {"files": 2, "allowed": 0, "directives": 0})

    def test_registered_syntaxes_find_comments_outside_strings(self):
        cases = {
            "web/app.ts": ([
                "#!/usr/bin/env node",
                "// 설명",
                "const pattern = /^https?:\\/\\//.test(url); // 정규식 뒤",
                "const quotes = text.replace(/[`'\"]/g, ''); // 따옴표가 든 정규식 뒤",
                "const starts = (s) => /^\\/\\*`/.test(s);",
                "const quoted = `'${name.replace(/'/g, `'\\\\''`)}'`; // 중첩 템플릿 뒤",
                "const list = `${[1, 2].map((n) => { return `${n}`; }).join(\", \")}`; // 중괄호가 든 보간 뒤",
                "const text = \"a // b\" + 'c /* d */' + `e // ${f}",
                "  // 템플릿 안`;",
                "/* 여러 줄",
                "   https://example.com/spec */",
                'const link = <a href="https://example.com/a">https://example.com/b</a>;',
                "const value = 1; // https://example.com/why",
            ], [2, 3, 4, 6, 7, 10]),
            "svc/main.go": ([
                "package main",
                "var path = `C:\\` // 원시 문자열 뒤",
                "var quote = '\"' // https://go.dev/ref/spec#Rune_literals",
                "/* 설명 */",
            ], [2, 4]),
            "app/Lib.kt": ([
                "/* 바깥 /* 안쪽 */ 아직 주석 */ val x = 1",
                'val s = """',
                "// 문자열 안",
                '""" // 닫힌 뒤',
            ], [1, 4]),
            "web/style.css": ([
                "a { background: url(//cdn.example.com/a.png); }",
                "/* 설명 */",
                'b::after { content: "/* 문자열 */"; }',
            ], [2]),
            "web/index.php": (["<?php", "#[Attribute]", "# 설명", '$a = "x # y"; // 뒤따르는 설명'], [3, 4]),
            "infra/main.tf": ([
                "# 설명",
                "// 설명",
                'name = "a # b // c" /* 설명 */',
                'url = "https://example.com" # https://example.com/why',
            ], [1, 2, 3]),
            "db/schema.sql": ([
                "-- 설명",
                "SELECT 'it''s -- 안', \"col--umn\" FROM t; /* 설명 */",
                "SELECT 1; -- https://example.com/why",
            ], [1, 2]),
            "cfg/pom.xml": ([
                "<project>",
                "  <!-- 설명 -->",
                "  <a><![CDATA[ <!-- 데이터 --> ]]></a>",
                "  <!-- https://example.com/spec -->",
                "</project>",
            ], [2]),
            "web/App.vue": ([
                "<template>",
                "  <!-- 설명 -->",
                '  <a href="https://example.com/a">don\'t https://example.com/b</a>',
                "  <p>// 본문 글자 /* 주석 아님 */</p>",
                "</template>",
                '<script setup lang="ts">',
                "const a = 1; // 스크립트 설명",
                "const s = `<!-- 템플릿 리터럴 -->`;",
                "</script>",
                "<style>",
                "a { color: red; } /* 스타일 설명 */",
                "</style>",
            ], [2, 7, 11]),
            "Makefile": ([
                "# 설명",
                "build: ## 도움말",
                "\techo \"# 안\" '\\# 안' \\# 이스케이프",
                "\trm -rf build/* # https://example.com/why",
            ], [1, 2]),
            "Dockerfile": (["FROM scratch", "# 설명", 'RUN echo "a # b"'], [2]),
            ".gitignore": (["# 설명", "build/*", "!build/keep", "it's#fine"], [1]),
            ".env.example": (["# 설명", "TOKEN=abc#123"], [1]),
            "setup.cfg": (["[flake8]", "; 설명", "# 설명", "select = E;W # 값의 일부"], [2, 3]),
            "app.rb": ([
                "=begin",
                "설명",
                "=end",
                'name = "x # y #{z}" # 뒤따르는 설명',
                "text = <<~TEXT",
                "  hello #{name}",
                "  # 본문의 기호",
                "TEXT",
                "rest = $' # 특수 변수 뒤",
            ], [1, 2, 3, 4, 9]),
            "schema.graphql": (['"""', "# 설명 문자열 안", '"""', "type Query { a: Int } # 설명"], [4]),
            "tsconfig.json": (["{", "  // 설명", '  "url": "http://example.com//x"', "}"], [2]),
            "scripts/run.sh": ([
                "#!/bin/sh",
                "# 설명",
                "cat <<EOF",
                "# heredoc 본문",
                "EOF",
                "echo $# # https://example.com/why",
            ], [2]),
            "scripts/deploy": (["#!/usr/bin/env bash", 'echo "${#items[@]}" # 뒤따르는 설명'], [2]),
            "scripts/tool": (["#!/usr/bin/env python3", '"""설명"""', "value = 1  # 설명"], [2, 3]),
        }
        for name, (lines, _) in cases.items():
            self.write(name, lines)
        for name, (_, expected) in cases.items():
            with self.subTest(name=name):
                self.assertEqual(sorted(self.flagged(name)), expected)

    def test_registered_directives_pass_only_in_their_exact_form(self):
        cases = {
            "svc/main.go": ([
                "//go:build linux && amd64",
                "// SPDX-License-Identifier: MIT OR Apache-2.0",
                "package main",
                "// #cgo LDFLAGS: -lm",
                "// #include <math.h>",
                'import "C"',
                "//go:embed static/*",
                "var files embed.FS",
                "//export Add",
                "//line gen.go:12",
            ], ["// go:build linux", "// SPDX-License-Identifier: MIT 라이선스 설명", "//export Add 덧붙인 설명"]),
            "Dockerfile": (["# syntax=docker/dockerfile:1", "FROM scratch"], ["# syntax 설명"]),
            "token.vy": (
                ["# pragma version ^0.4.0", "#pragma evm-version cancun", "# @version ^0.3.10"],
                ["# pragma no cover"],
            ),
            "app.rb": (["# frozen_string_literal: true"], ["# frozen_string_literal: true 설명"]),
            "types.d.ts": (['/// <reference types="node" />'], ["/// 문서 주석"]),
            "Token.sol": (
                ["// SPDX-License-Identifier: UNLICENSED", "/* SPDX-License-Identifier: MIT */"],
                ["/// @notice 설명"],
            ),
            "lib.py": (["value = 1"], ["other = 2  # noqa: E501", "third = 3  # type: ignore[misc]"]),
        }
        for name, (accepted, _) in cases.items():
            self.write(name, accepted)
        self.assertEqual(check_comments(self.root), {"files": 7, "allowed": 0, "directives": 15})
        for name, (accepted, rejected) in cases.items():
            self.write(name, accepted + rejected)
        for name, (accepted, rejected) in cases.items():
            with self.subTest(name=name):
                expected = list(range(len(accepted) + 1, len(accepted) + len(rejected) + 1))
                self.assertEqual(self.flagged(name), expected)

    def test_unregistered_text_formats_fail_while_binary_and_empty_files_are_skipped(self):
        self.write("src/main.rs", ["fn main() {}"])
        (self.root / "logo.bin").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        (self.root / "py.typed").write_bytes(b"")
        self.assertEqual(check_comments(self.root), {"files": 1, "allowed": 0, "directives": 0})
        self.write("a/one.xyz", ["# 형식을 모르는 파일"])
        self.write("b/two.XYZ", ["text"])
        self.write("tool", ["#!/usr/bin/perl", "print 1;"])
        with self.assertRaises(ValueError) as caught:
            check_comments(self.root)
        message = str(caught.exception)
        for expected in ("a/one.xyz: ", "(*.xyz, 파일 2개)", "(tool, 파일 1개)", "[[comments.formats]]"):
            self.assertIn(expected, message)

    def test_project_syntax_directive_and_interpreter_come_from_policy(self):
        policy = {
            "formats": [{"syntax": "lua", "names": "*.LUA"}, {"syntax": "skip", "names": "*.md"}],
            "directives": {"luacheck": r"--\s*luacheck:\s.+"},
            "shebangs": {"lua": "lua"},
            "syntaxes": {"lua": {
                "comments": [r"--\[\[[\s\S]*?(?:\]\]|\Z)", r"--[^\n]*"],
                "strings": [r'"(?:\\.|[^"\\\n])*"'],
            }},
        }
        self.write("init.lua", [
            'local text = "-- 문자열 안의 기호"',
            "-- 설명",
            "--[[ 블록",
            "설명 ]]",
            "-- https://www.lua.org/manual/5.4/",
            "-- luacheck: globals vim",
        ])
        self.write("tool", ["#!/usr/bin/env lua", "-- 설명"])
        self.write("README.md", ["-- 문서"])
        with self.assertRaises(ValueError) as caught:
            check_comments(self.root, policy)
        message = str(caught.exception)
        flagged = re.findall(r"^(\S+:\d+):", message, re.MULTILINE)
        self.assertEqual(flagged, ["init.lua:2", "init.lua:3", "init.lua:4", "tool:2"])
        self.write("init.lua", ["-- https://www.lua.org/manual/5.4/", "-- luacheck: globals vim"])
        self.write("tool", ["#!/usr/bin/env lua", "print(1)"])
        self.assertEqual(check_comments(self.root, policy), {"files": 2, "allowed": 1, "directives": 1})
        self.write("app.py", ["value = 1"])
        with self.assertRaisesRegex(ValueError, r"app\.py: 형식 표에 없어"):
            check_comments(self.root, policy)

    def test_nested_block_comments_can_be_registered(self):
        policy = {
            "formats": [{"syntax": "haskell", "names": "*.hs"}], "directives": {}, "shebangs": {},
            "syntaxes": {"haskell": {"comments": [r"--[^\n]*"], "nested": ["{-", "-}"]}},
        }
        self.write("Main.hs", ["main = pure ()", "{- 바깥 {- 안쪽 -}", "아직 주석 -}", "value = 1"])
        with self.assertRaises(ValueError) as caught:
            check_comments(self.root, policy)
        self.assertEqual(re.findall(r"^Main\.hs:(\d+):", str(caught.exception), re.MULTILINE), ["2", "3"])

    def test_invalid_comment_policy_is_rejected(self):
        base = {"formats": [{"syntax": "python", "names": "*.py"}], "directives": {}, "shebangs": {}, "syntaxes": {}}
        cases = (
            ({"syntaxes": {"python": {"comments": ["#.*"]}}}, r"comments\.syntaxes\.python: 기본 문법과 같은 이름"),
            ({"syntaxes": {"lua": {"comments": []}}}, r"comments\.syntaxes\.lua: 주석 정규식이 하나 이상"),
            ({"syntaxes": {"lua": {"comments": ["--.*"], "nested": ["{-"]}}}, r"comments\.syntaxes\.lua: 주석 정규식"),
            ({"syntaxes": {"lua": {"comments": ["--.*"], "nested": ["{-", ""]}}}, r"comments\.syntaxes\.lua: 주석 정규식"),
            ({"syntaxes": {"lua": {"comments": ["-*"]}}}, r"comments\.syntaxes\.lua: 정규식 '-\*'가 빈 문자열과"),
            ({"syntaxes": {"lua": {"comments": ["--("]}}}, r"comments\.syntaxes\.lua: 정규식을 해석할 수 없습니다"),
            ({"formats": [{"syntax": "lua", "names": "*.lua"}]}, r"comments\.formats\[0\]: .*: lua"),
            ({"formats": [{"syntax": "python", "names": "  "}]}, r"comments\.formats\[0\]: "),
            ({"shebangs": {"lua": "lua"}}, r"comments\.shebangs\.lua: 등록되지 않은 문법입니다: lua"),
            ({"directives": {"broken": "//("}}, r"comments\.directives: 정규식을 해석할 수 없습니다"),
        )
        for change, expected in cases:
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, r"policy\.toml: " + expected):
                    check_comments(self.root, base | change)

    def test_git_repository_limits_the_scan_to_tracked_and_unignored_files(self):
        environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(patch.dict(os.environ, environment, clear=True))
        self.write(".gitignore", ["dist/", "nested/"])
        self.write("dist/bundle.js", ["// 무시한 생성물"])
        self.write("dist/report.unknown", ["text"])
        self.write("nested/app.js", ["// 바깥 저장소가 무시한 프로젝트"])
        self.write("src/app.js", ["// 추적 파일"])
        self.write("src/gone.js", ["// 지운 파일"])
        for arguments in (("init", "-q"), ("add", "-A")):
            subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)
        (self.root / "src/gone.js").unlink()
        self.write("src/new.js", ["// 추적하지 않은 새 파일"])
        with self.assertRaises(ValueError) as caught:
            check_comments(self.root)
        message = str(caught.exception)
        for scanned in ("src/app.js:1:", "src/new.js:1:"):
            self.assertIn(scanned, message)
        for skipped in ("dist/", "nested/", "gone.js"):
            self.assertNotIn(skipped, message)
        with self.assertRaisesRegex(ValueError, r"(?m)^app\.js:1:"):
            check_comments(self.root / "nested")


if __name__ == "__main__":
    unittest.main()
