from __future__ import annotations

import argparse
import ast
from collections.abc import Callable, Iterator
from dataclasses import dataclass
import fnmatch
import io
from pathlib import Path
import re
import tokenize

if __package__:
    from . import check_markdown_links as md
    from .change_set import project_files
    from .policy import load_policy, policy_error
else:
    import check_markdown_links as md
    from change_set import project_files
    from policy import load_policy, policy_error


DESCRIPTION = "코드에 URL도 등록된 지시도 없는 주석이나 docstring이 없는지 검사한다."
SHAPE = {
    "formats": [{"syntax": str, "names": str}],
    "directives": {str: str},
    "shebangs": {str: str},
    "syntaxes": {str: {"comments": [str], "strings?": [str], "nested?": [str]}},
}
URL = re.compile(r"https?://\S")
YAML_BLOCK_SCALAR = re.compile(r"(?:^|\s)[|>](?:[+-]?([1-9])?|([1-9])[+-]?)$")
YAML_SCALAR_OPENERS = ":-[{,?"
YAML_RUN_KEY = re.compile(r"(?:^|[\s-])run:\s*$")
SHELL_HEREDOC = re.compile(r"<<(-?)\s*(?:'([^']+)'|\"([^\"]+)\"|\\?([A-Za-z_][^\s;|&<>()'\"\\]*))")
SHEBANG = re.compile(rb"#!\s*(?:\S*/)?(?:env\s+(?:-\S+\s+)*)?([A-Za-z]+)")
QUOTED = r'"(?:\\[\s\S]|[^"\\\n])*(?:"|$)'
TICKED = r"'(?:\\[\s\S]|[^'\\\n])*(?:'|$)"
RAW_TICKED = r"'[^'\n]*(?:'|$)"
MULTILINE_QUOTED = r'"(?:\\[\s\S]|[^"\\])*(?:"|\Z)'
TRIPLE_QUOTED = r'"""(?:\\[\s\S]|[^\\])*?(?:"""|\Z)'
TRIPLE_TICKED = r"'''[\s\S]*?(?:'''|\Z)"
BACKTICKED = r"`(?:\\[\s\S]|[^`\\])*(?:`|\Z)"
RAW_BACKTICKED = r"`[^`]*(?:`|\Z)"
CHARACTER = r"'(?:\\[^\n]+?|[^\\'\n])'"
ESCAPED = r"\\[\s\S]"
REGEX_LITERAL = r"(?:[(,=:\[!&|?>]|\breturn)\s*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/"
TEMPLATE_PART = re.compile(r"\\[\s\S]|\$\{|`")
HEREDOC = r"<<[~-]?(?P<quote>['\"`]?)(?P<tag>[A-Z_][A-Z0-9_]*)(?P=quote)[^\n]*\n[\s\S]*?^[ \t]*(?P=tag)$"
SLASHES = r"(?<![:\\/])//[^\n]*"
SLASH_STAR = r"(?<!\\)/\*[\s\S]*?(?:\*/|\Z)"
HASH = r"(?<![^\s])#(?!\{)[^\n]*"
MARKUP = r"<!--[\s\S]*?(?:-->|\Z)"
EMBEDDED_CODE = re.compile(rf"{MARKUP}|<(script|style)\b[^>]*>([\s\S]*?)</\1\s*>", re.IGNORECASE)
Comment = tuple[int, str]
Scanner = Callable[[str], Iterator[Comment]]


def lexer(
    comments: tuple[str, ...],
    strings: tuple[str, ...] = (),
    nested: tuple[str, str] = ("", ""),
    interpolated: bool = False,
) -> Scanner:
    opener = nested[0]
    parts = [f"(?P<comment>{'|'.join(comments)})", *strings]
    if opener:
        parts.append(f"(?P<nested>{re.escape(opener)})")
    if interpolated:
        parts.append("(?P<template>`)|(?P<brace>[{}])")
    tokens = re.compile("|".join(parts), re.MULTILINE)
    edges = re.compile("|".join(map(re.escape, nested)))

    def scan(text: str) -> Iterator[Comment]:
        position, line = 0, 1
        braces: list[int] = []

        def template_end(index: int) -> int:
            while part := TEMPLATE_PART.search(text, index):
                index = part.end()
                if part[0] == "`":
                    return index
                if part[0] == "${":
                    braces.append(0)
                    return index
            return len(text)

        while token := tokens.search(text, position):
            start, end = token.span()
            depth = int(token.lastgroup == "nested")
            while depth and (edge := edges.search(text, end)):
                depth += 1 if edge[0] == opener else -1
                end = edge.end()
            if depth:
                end = len(text)
            if token.lastgroup == "template":
                end = template_end(end)
            elif token.lastgroup == "brace" and braces:
                braces[-1] += 1 if token[0] == "{" else -1
                if braces[-1] < 0:
                    braces.pop()
                    end = template_end(end)
            line += text.count("\n", position, start)
            if token.lastgroup in ("comment", "nested"):
                for offset, part in enumerate(text[start:end].split("\n")):
                    yield line + offset, part
            line += text.count("\n", start, end)
            position = end

    return scan


def python_comments(text: str) -> Iterator[Comment]:
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.COMMENT:
            yield token.start[0], token.string


def string_statements(text: str) -> Iterator[int]:
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            yield node.lineno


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


def shell_script_comments(text: str) -> Iterator[Comment]:
    for offset, comment in shell_comments(text.split("\n")):
        yield offset + 1, comment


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


C_STRINGS = (ESCAPED, TRIPLE_QUOTED, TRIPLE_TICKED, QUOTED, TICKED, BACKTICKED)
C_FAMILY = lexer((SLASHES, SLASH_STAR), C_STRINGS)
JAVASCRIPT = lexer((SLASHES, SLASH_STAR), (REGEX_LITERAL, ESCAPED, QUOTED, TICKED), interpolated=True)
NESTED_C_FAMILY = lexer((SLASHES,), C_STRINGS, ("/*", "*/"))
GO = lexer((SLASHES, SLASH_STAR), (QUOTED, TICKED, RAW_BACKTICKED))
RUST = lexer(
    (SLASHES,),
    (r'(?<![0-9A-Za-z_])[bc]?r(?P<hashes>#*)"[\s\S]*?(?:"(?P=hashes)|\Z)', MULTILINE_QUOTED, CHARACTER),
    ("/*", "*/"),
)
CSS = lexer((SLASH_STAR,), (QUOTED, TICKED))
PHP = lexer((r"(?<![^\s])#(?!\[)[^\n]*", SLASHES, SLASH_STAR), (QUOTED, TICKED))
HASH_OR_C = lexer((HASH, SLASHES, SLASH_STAR), (QUOTED,))
SQL = lexer((r"--[^\n]*", SLASH_STAR), (RAW_TICKED, QUOTED))
XML = lexer((MARKUP,), (r"<!\[CDATA\[[\s\S]*?(?:\]\]>|\Z)",))
TOML = lexer((r"#[^\n]*",), (TRIPLE_QUOTED, TRIPLE_TICKED, QUOTED, RAW_TICKED))
RUBY = lexer((r"^=begin\b[\s\S]*?(?:^=end\b[^\n]*|\Z)", HASH), (HEREDOC, r"\$['\"`]", QUOTED, TICKED))
HASH_SCRIPT = lexer((HASH,), (TRIPLE_QUOTED, TRIPLE_TICKED, QUOTED, TICKED))
HASH_COMMANDS = lexer((HASH,), (QUOTED, TICKED))
HASH_LINES = lexer((HASH,))
INI = lexer((r"^[ \t]*[#;][^\n]*",))


def html_comments(text: str) -> Iterator[Comment]:
    for block in EMBEDDED_CODE.finditer(text):
        if block[1] is None:
            yield from enumerate(block[0].split("\n"), text.count("\n", 0, block.start()) + 1)
            continue
        scan = JAVASCRIPT if block[1].lower() == "script" else CSS
        skipped = text.count("\n", 0, block.start(2))
        for line, comment in scan(block[2]):
            yield skipped + line, comment


SYNTAXES: dict[str, Scanner | None] = {
    "skip": None, "python": python_comments, "yaml": yaml_comments, "shell": shell_script_comments,
    "html": html_comments, "toml": TOML, "rust": RUST, "go": GO, "javascript": JAVASCRIPT,
    "c_family": C_FAMILY, "nested_c_family": NESTED_C_FAMILY, "css": CSS, "php": PHP, "hash_or_c": HASH_OR_C,
    "sql": SQL, "xml": XML, "ruby": RUBY, "hash_script": HASH_SCRIPT, "hash_commands": HASH_COMMANDS,
    "hash_lines": HASH_LINES, "ini": INI,
}


@dataclass(frozen=True)
class Rules:
    formats: tuple[tuple[re.Pattern[str], Scanner | None], ...]
    shebangs: dict[str, Scanner | None]
    directive: re.Pattern[str]


def _custom_syntax(where: str, syntax: dict) -> Scanner:
    nested = tuple(syntax.get("nested", ("", "")))
    strings = tuple(syntax.get("strings", ()))
    if not syntax["comments"] or len(nested) != 2 or ("nested" in syntax and not all(nested)):
        raise policy_error(where, "주석 정규식이 하나 이상, nested에는 여는 기호와 닫는 기호가 필요합니다")
    try:
        for pattern in (*syntax["comments"], *strings):
            if re.compile(pattern, re.MULTILINE).fullmatch(""):
                raise policy_error(where, f"정규식 {pattern!r}가 빈 문자열과 일치합니다")
        return lexer(tuple(syntax["comments"]), strings, nested)
    except re.error as error:
        raise policy_error(where, f"정규식을 해석할 수 없습니다: {error}") from error


def comment_rules(policy: dict | None = None) -> Rules:
    if policy is None:
        policy = load_policy("comments", SHAPE)
    syntaxes = dict(SYNTAXES)
    for name, syntax in policy["syntaxes"].items():
        if name in SYNTAXES:
            raise policy_error(f"comments.syntaxes.{name}", "기본 문법과 같은 이름입니다")
        syntaxes[name] = _custom_syntax(f"comments.syntaxes.{name}", syntax)
    formats = []
    for index, row in enumerate(policy["formats"]):
        names = row["names"].lower().split()
        if row["syntax"] not in syntaxes or not names:
            raise policy_error(
                f"comments.formats[{index}]", f"등록된 문법 이름과 파일 이름 패턴이 필요합니다: {row['syntax']}",
            )
        formats.append((re.compile("|".join(map(fnmatch.translate, names))), syntaxes[row["syntax"]]))
    for program, name in policy["shebangs"].items():
        if name not in syntaxes:
            raise policy_error(f"comments.shebangs.{program}", f"등록되지 않은 문법입니다: {name}")
    try:
        directive = re.compile("|".join(policy["directives"].values()) or "(?!)", re.ASCII)
    except re.error as error:
        raise policy_error("comments.directives", f"정규식을 해석할 수 없습니다: {error}") from error
    return Rules(
        tuple(formats), {program: syntaxes[name] for program, name in policy["shebangs"].items()}, directive,
    )


def _scanner(path: Path, rules: Rules) -> Scanner | None:
    name = path.name.lower()
    for names, scan in rules.formats:
        if names.match(name):
            return scan
    with path.open("rb") as stream:
        head = stream.read(8192)
    if not head.strip() or b"\0" in head:
        return None
    program = SHEBANG.match(head)
    if program and program[1].decode() in rules.shebangs:
        return rules.shebangs[program[1].decode()]
    raise LookupError(f"*{path.suffix.lower()}" if path.suffix else name)


def _project_files(root: Path) -> list[Path]:
    listed = project_files(root)
    if listed is None:
        listed = {
            (directory / name).relative_to(root)
            for directory, names in md.project_directories(root)
            for name in names
        }
    return sorted(path for path in listed if (root / path).is_file() and not (root / path).is_symlink())


def code_files(
    root: Path, unknown: dict[str, list[Path]], rules: Rules | None = None,
) -> Iterator[tuple[Path, Scanner]]:
    rules = rules or comment_rules()
    for relative in _project_files(root):
        try:
            scan = _scanner(root / relative, rules)
        except LookupError as missing:
            unknown.setdefault(missing.args[0], []).append(relative)
            continue
        if scan is not None:
            yield relative, scan


def check_comments(root: Path, policy: dict | None = None) -> dict[str, int]:
    root = root.resolve()
    rules = comment_rules(policy)
    errors: list[str] = []
    unknown: dict[str, list[Path]] = {}
    files = allowed = directives = 0
    for relative, scan in code_files(root, unknown, rules):
        files += 1
        try:
            text = (root / relative).read_text(encoding="utf-8-sig")
            comments = list(scan(text))
            strings = list(string_statements(text)) if scan is python_comments else []
        except (SyntaxError, tokenize.TokenError, UnicodeError) as error:
            errors.append(f"{relative}: 구문을 읽지 못해 주석을 판별할 수 없습니다: {error}")
            continue
        for line, comment in comments:
            if line == 1 and text.startswith("#!"):
                continue
            if URL.search(comment):
                allowed += 1
            elif rules.directive.fullmatch(comment.strip()):
                directives += 1
            else:
                errors.append(f"{relative}:{line}: URL 없는 주석: {comment.strip()[:80]}")
        errors += [f"{relative}:{line}: docstring 또는 문자열만 있는 문장" for line in strings]
    errors += [
        f"{paths[0]}: 형식 표에 없어 주석을 판별할 수 없습니다 ({kind}, 파일 {len(paths)}개). "
        "ci/policy.toml의 [[comments.formats]]에 등록하세요"
        for kind, paths in sorted(unknown.items())
    ]
    if errors:
        raise ValueError("주석 검증 실패\n" + "\n".join(errors) + "\n기준: ci/README.md#주석-검사")
    if not files:
        raise ValueError(f"검사할 코드 파일이 없습니다: {root}")
    return {"files": files, "allowed": allowed, "directives": directives}


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_comments(args.root)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"코드 파일 {result['files']}개에 허용되지 않은 주석과 docstring 없음 "
        f"(URL 주석 {result['allowed']}개, 지시 주석 {result['directives']}개)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
