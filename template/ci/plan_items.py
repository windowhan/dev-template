from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re

if __package__:
    from . import check_markdown_links as md
    from .change_set import project_files
    from .policy import path_pattern
else:
    import check_markdown_links as md
    from change_set import project_files
    from policy import path_pattern


PLANS = Path("docs/plans")
STAGES = ("future", "active", "completed")
NAME = re.compile(r"([0-9]{4})-[a-z][a-z0-9]*(?:-[a-z0-9]+)*\.md")
FIELD = re.compile(r"- (승인|답변|판정|선행|상태):[ \t]*(.*)")
SIGNED = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}) \S.*")
VERDICT = re.compile(r"(완료|중단) ([0-9]{4}-[0-9]{2}-[0-9]{2})")
AFTER = re.compile(r"PLAN-([0-9]{4})")
CONDITION = re.compile(r"- \[([ xX])\] (\S.*)")
GLOB = re.compile(r"- `([^`]+)`(?: .*)?")
SCOPES = {
    False: ("변경 범위", "반영", "작업 항목은 바꿀 경로를 '## 변경 범위'에 적습니다"),
    True: ("반영", "변경 범위", "질문 항목은 답을 옮겨 적을 경로를 '## 반영'에 적습니다"),
}
SIGNERS = (
    ("승인", "승인자", "질문 항목에는 '- 승인:' 줄을 쓰지 않습니다. 받은 답은 '- 답변:' 줄과 '## 답'에 적습니다"),
    ("답변", "답변자", "작업 항목에는 '- 답변:' 줄을 쓰지 않습니다. 승인은 '- 승인:' 줄에 적습니다"),
)


@dataclass(frozen=True)
class Plan:
    path: Path
    number: str
    title: str
    question: bool
    approval: str | None
    answer: str | None
    judged: bool
    verdict: str
    after: tuple[str, ...]
    scope: tuple[str, ...]
    sections: dict[str, tuple[str, ...]]

    @property
    def stage(self) -> str:
        return self.path.parent.name

    @property
    def stamp(self) -> str | None:
        return self.answer if self.question else self.approval

    @property
    def decided(self) -> dict[str, tuple[str, ...]]:
        names = ("질문", "선택지", "답", "반영") if self.question else ("목표", "완료 조건", "변경 범위")
        return {
            name: tuple(CONDITION.sub(r"- [ ] \2", line) for line in self.sections.get(name, ()))
            for name in names
        }

    @property
    def conditions(self) -> list[tuple[str, bool]]:
        marks = map(CONDITION.fullmatch, self.sections.get("완료 조건", ()))
        return [(mark[2], mark[1] != " ") for mark in marks if mark]

    def filled(self, section: str) -> bool:
        return bool(self.sections.get(section))


def plan_number(path: Path) -> str | None:
    name = NAME.fullmatch(path.name)
    if name and name[1] != "0000" and path.parent.parent == PLANS and path.parent.name in STAGES:
        return name[1]
    return None


def plan_files(root: Path) -> list[Path]:
    listed = project_files(root)
    if listed is None:
        listed = {
            (directory / name).relative_to(root)
            for directory, names in md.project_directories(root / PLANS)
            for name in names
        }
    return sorted(path for path in listed if path.is_relative_to(PLANS) and (root / path).is_file())


def _dated(pattern: re.Pattern[str], value: str, group: int) -> re.Match[str] | None:
    match = pattern.fullmatch(value)
    try:
        return match if match and date.fromisoformat(match[group]).isoformat() == match[group] else None
    except ValueError:
        return None


def _glob_problem(glob: str) -> str | None:
    try:
        pattern = path_pattern(glob)
    except ValueError:
        return "경로 패턴을 해석할 수 없습니다"
    if any(pattern.fullmatch("/".join("\0" * depth)) for depth in range(1, 5)):
        return "어느 경로에나 맞는 패턴은 쓸 수 없습니다. 바꿀 폴더나 파일을 적으세요"
    return None


def parse(path: Path, number: str, body: str) -> tuple[Plan, list[str]]:
    head, *rest = [line.rstrip() for line in md.prose_lines(body) if line.strip()] or [""]
    title = re.fullmatch(rf"# PLAN-{number} (\S.*)", head)
    problems = [] if title else [f"첫 줄은 '# PLAN-{number} 제목'이어야 합니다"]
    fields: dict[str, str] = {}
    sections: dict[str, list[str]] = {}
    section = None
    for line in rest:
        if line.startswith("# "):
            problems.append("한 파일에는 항목 하나만 적습니다")
        elif line.startswith("## "):
            section = line[3:].strip()
            if section in sections:
                problems.append(f"'## {section}' 절이 중복됩니다")
            sections.setdefault(section, [])
        elif field := FIELD.fullmatch(line):
            if field[1] == "상태":
                problems.append("상태는 폴더가 나타냅니다. '- 상태:' 줄을 지우세요")
            elif section is not None or field[1] in fields:
                problems.append(f"'- {field[1]}:' 줄은 제목 아래에 한 번만 씁니다")
            else:
                fields[field[1]] = field[2]
        elif section is not None:
            sections[section].append(" ".join(line.split()))

    question = "질문" in sections
    if question and "목표" in sections:
        problems.append("'## 질문'과 '## 목표'를 함께 쓰지 않습니다. 질문 하나나 작업 하나만 적습니다")
    elif question and not sections["질문"]:
        problems.append("'## 질문'에 사용자에게 물을 내용을 적으세요")
    elif not question and not sections.get("목표"):
        problems.append("'## 목표'에 할 일을 적으세요. 사용자에게 물을 내용이면 '## 질문'에 적습니다")
    if question and not sections.get("선택지"):
        problems.append("'## 선택지'에 고를 수 있는 답과 각 답의 결과를 적으세요")
    for (key, signer, misplaced), wrong in zip(SIGNERS, (question, not question)):
        if key in fields:
            if wrong:
                problems.append(misplaced)
            if not _dated(SIGNED, fields[key], 1):
                problems.append(f"{key}은 '- {key}: YYYY-MM-DD {signer}' 형식으로 적습니다")
    verdict = _dated(VERDICT, fields.get("판정", ""), 2)
    if "판정" in fields and not verdict:
        problems.append("판정은 '- 판정: 완료 YYYY-MM-DD' 또는 '- 판정: 중단 YYYY-MM-DD' 형식으로 적습니다")
    after = tuple(AFTER.findall(fields.get("선행", "")))
    if "선행" in fields and (not after or fields["선행"] != ", ".join(f"PLAN-{other}" for other in after)):
        problems.append("선행은 '- 선행: PLAN-NNNN, PLAN-NNNN' 형식으로 적습니다")
    own, misplaced, hint = SCOPES[question]
    if misplaced in sections:
        problems.append(hint)
    scope = []
    for line in sections.get(own, ()):
        entry = GLOB.fullmatch(line)
        if not entry:
            problems.append(f"'## {own}'에는 '- `경로 패턴`' 줄만 적습니다: {line}")
        elif problem := _glob_problem(entry[1]):
            problems.append(f"'## {own}'의 `{entry[1]}`: {problem}")
        else:
            scope.append(entry[1])
    plan = Plan(
        path, number, title[1] if title else "", question, fields.get("승인"), fields.get("답변"),
        "판정" in fields, verdict[1] if verdict else "", after, tuple(scope),
        {name: tuple(lines) for name, lines in sections.items()},
    )
    return plan, problems
