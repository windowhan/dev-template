from __future__ import annotations

import argparse
import ast
from collections.abc import Callable, Iterator
import io
from pathlib import Path
import re
import tokenize

if __package__:
    from . import check_markdown_links as md
else:
    import check_markdown_links as md


DESCRIPTION = "코드에 URL 없는 주석이나 docstring이 없는지 검사한다."
URL = re.compile(r"https?://\S")
RUST_RAW_STRING = re.compile(r'(?<![0-9A-Za-z_])[bc]?r(#*)"')
YAML_BLOCK_SCALAR = re.compile(r"(?:^|\s)[|>](?:[+-]?([1-9])?|([1-9])[+-]?)$")
YAML_SCALAR_OPENERS = ":-[{,?"
YAML_RUN_KEY = re.compile(r"(?:^|[\s-])run:\s*$")
SHELL_HEREDOC = re.compile(r"<<(-?)\s*(?:'([^']+)'|\"([^\"]+)\"|\\?([A-Za-z_][^\s;|&<>()'\"\\]*))")
TOML_QUOTES = ('"""', "'''", '"', "'")
Comment = tuple[int, str]


def _line_end(text: str, start: int) -> int:
    end = text.find("\n", start)
    return len(text) if end < 0 else end


def _closing(text: str, start: int, quote: str, *, escapes: bool, multiline: bool) -> int:
    index = start
    while index < len(text):
        if escapes and text[index] == "\\":
            index += 2
        elif text.startswith(quote, index):
            return index + len(quote)
        elif not multiline and text[index] == "\n":
            return index
        else:
            index += 1
    return len(text)


def python_comments(text: str) -> Iterator[Comment]:
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        shebang = token.start == (1, 0) and token.string.startswith("#!")
        if token.type == tokenize.COMMENT and not shebang:
            yield token.start[0], token.string


def string_statements(text: str) -> Iterator[int]:
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            yield node.lineno


def rust_comments(text: str) -> Iterator[Comment]:
    index, line, size = 0, 1, len(text)
    while index < size:
        raw = RUST_RAW_STRING.match(text, index)
        if text.startswith("//", index):
            end = _line_end(text, index)
            yield line, text[index:end]
        elif text.startswith("/*", index):
            end, depth = index + 2, 1
            while end < size and depth:
                if text.startswith("/*", end):
                    end, depth = end + 2, depth + 1
                elif text.startswith("*/", end):
                    end, depth = end + 2, depth - 1
                else:
                    end += 1
            for offset, part in enumerate(text[index:end].split("\n")):
                yield line + offset, part
        elif raw:
            closing = text.find('"' + raw[1], raw.end())
            end = size if closing < 0 else closing + 1 + len(raw[1])
        elif text[index] == '"':
            end = _closing(text, index + 1, '"', escapes=True, multiline=True)
        elif text[index] == "'" and text[index + 1:index + 2] == "\\":
            closing = text.find("'", index + 3)
            end = size if closing < 0 else closing + 1
        elif text[index] == "'" and text[index + 2:index + 3] == "'":
            end = index + 3
        else:
            end = index + 1
        line += text.count("\n", index, end)
        index = end


def toml_comments(text: str) -> Iterator[Comment]:
    index, line = 0, 1
    while index < len(text):
        quote = next((mark for mark in TOML_QUOTES if text.startswith(mark, index)), "")
        if quote:
            multiline = len(quote) == 3
            end = _closing(text, index + len(quote), quote, escapes=quote[0] == '"', multiline=multiline)
            trailing = 0
            while multiline and trailing < 2 and text.startswith(quote[0], end):
                end, trailing = end + 1, trailing + 1
        elif text[index] == "#":
            end = _line_end(text, index)
            yield line, text[index:end]
        else:
            end = index + 1
        line += text.count("\n", index, end)
        index = end


def shell_comments(lines: list[str]) -> Iterator[Comment]:
    contexts: list[str] = []
    heredocs: list[tuple[str, str]] = []
    for number, raw in enumerate(lines):
        line = raw.rstrip("\r")
        if heredocs:
            tabs, delimiter = heredocs[0]
            if (line.lstrip("\t") if tabs else line) == delimiter:
                del heredocs[0]
            continue
        index = 0
        while index < len(line):
            char = line[index]
            context = contexts[-1] if contexts else ""
            if char == "\\" and context != "'":
                index += 2
            elif context in ("'", "$'"):
                if char == "'":
                    contexts.pop()
                index += 1
            elif context == '"':
                if char == '"':
                    contexts.pop()
                elif line.startswith("$(", index):
                    contexts.append("(")
                    index += 1
                index += 1
            elif char == "#" and (index == 0 or line[index - 1] in " \t"):
                yield number, line[index:]
                break
            elif line.startswith("$'", index):
                contexts.append("$'")
                index += 2
            elif char in "'\"":
                contexts.append(char)
                index += 1
            elif context == "(" and char in "()":
                if char == "(":
                    contexts.append("(")
                else:
                    contexts.pop()
                index += 1
            elif line.startswith("<<<", index):
                index += 3
            elif (
                line.startswith("<<", index)
                and line.count("$((", 0, index) <= line.count("))", 0, index)
                and (heredoc := SHELL_HEREDOC.match(line, index))
            ):
                heredocs.append((heredoc[1], heredoc[2] or heredoc[3] or heredoc[4]))
                index = heredoc.end()
            else:
                index += 1


def _opens_yaml_scalar(prefix: str) -> bool:
    before = prefix.rstrip()
    return not before or before[-1] in YAML_SCALAR_OPENERS or before.split()[-1][0] in "!&"


def _yaml_block_parent(line: str) -> int:
    indent = len(line) - len(line.lstrip(" "))
    entries = re.match(r"(?:-\s+)*", line[indent:])[0]
    scalar_is_entry = entries and YAML_BLOCK_SCALAR.fullmatch(line[indent + len(entries):].strip())
    return indent + (entries.rstrip().rfind("-") if scalar_is_entry else len(entries))


def _run_block_comments(script: list[Comment], margin: int | None) -> Iterator[Comment]:
    for offset, comment in shell_comments([line[margin:] for _, line in script]):
        yield script[offset][0], comment


def yaml_comments(text: str) -> Iterator[Comment]:
    quote = ""
    block: tuple[int, int | None] | None = None
    script: list[Comment] | None = None
    for number, line in enumerate(text.split("\n"), 1):
        indent = len(line) - len(line.lstrip(" "))
        if block is not None:
            parent, content = block
            blank = not line.strip()
            if blank or indent >= (parent + 1 if content is None else content):
                if content is None and not blank:
                    block = (parent, indent)
                if script is not None:
                    script.append((number, line))
                continue
            if script:
                yield from _run_block_comments(script, content)
            block = script = None
        comment = -1
        index = 0
        while index < len(line) and comment < 0:
            char = line[index]
            if quote == '"':
                if char == "\\":
                    index += 1
                elif char == '"':
                    quote = ""
            elif quote == "'":
                if char == "'" and line[index + 1:index + 2] == "'":
                    index += 1
                elif char == "'":
                    quote = ""
            elif char == "#" and (index == 0 or line[index - 1] in " \t"):
                comment = index
            elif char in "\"'" and _opens_yaml_scalar(line[:index]):
                quote = char
            index += 1
        code = line
        if comment >= 0:
            yield number, line[comment:]
            code = line[:comment]
        header = None if quote else YAML_BLOCK_SCALAR.search(code.rstrip())
        if header:
            parent = _yaml_block_parent(code)
            width = header[1] or header[2]
            block = (parent, parent + int(width) if width else None)
            script = [] if YAML_RUN_KEY.search(code[:header.start()]) else None
    if block is not None and script:
        yield from _run_block_comments(script, block[1])


SCANNERS: dict[str, Callable[[str], Iterator[Comment]]] = {
    ".py": python_comments,
    ".rs": rust_comments,
    ".toml": toml_comments,
    ".yaml": yaml_comments,
    ".yml": yaml_comments,
}


def check_comments(root: Path) -> dict[str, int]:
    root = root.resolve()
    errors: list[str] = []
    files = allowed = 0
    for directory, names in md.project_directories(root):
        for name in sorted(names):
            scan = SCANNERS.get(Path(name).suffix)
            if scan is None:
                continue
            files += 1
            relative = (directory / name).relative_to(root)
            try:
                text = (directory / name).read_text(encoding="utf-8-sig")
                comments = list(scan(text))
                strings = list(string_statements(text)) if scan is python_comments else []
            except (SyntaxError, tokenize.TokenError, UnicodeError) as error:
                errors.append(f"{relative}: 구문을 읽지 못해 주석을 판별할 수 없습니다: {error}")
                continue
            for line, comment in comments:
                if URL.search(comment):
                    allowed += 1
                else:
                    errors.append(f"{relative}:{line}: URL 없는 주석: {comment.strip()[:80]}")
            errors += [f"{relative}:{line}: docstring 또는 문자열만 있는 문장" for line in strings]
    if not files:
        raise ValueError(f"검사할 코드 파일이 없습니다: {root}")
    if errors:
        raise ValueError("주석 검증 실패\n" + "\n".join(errors) + "\n기준: ci/README.md#주석-검사")
    return {"files": files, "allowed": allowed}


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_comments(args.root)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"코드 파일 {result['files']}개에 URL 없는 주석과 docstring 없음 (URL 주석 {result['allowed']}개)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
