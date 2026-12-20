"""ADR 양식과 대체 관계를 검사하고 기준 시점의 결정 원문을 보호한다."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re

if __package__:
    from . import check_markdown_links as md
else:
    import check_markdown_links as md


DIRECTORY = Path("docs/decisions")
NAME = re.compile(r"([0-9]{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
FIELD = re.compile(r"- (상태|날짜|결정자|대체 대상|후속 결정):[ \t]*(.*)")
REFERENCE = re.compile(r"\[ADR-([0-9]{4})\]\((\1-[a-z0-9-]+\.md)\)")
SECTIONS = ("맥락", "비교한 대안", "결정", "결과")


@dataclass(frozen=True)
class _Decision:
    status: str
    replaces: Path | None
    successor: Path | None


def approved_before(body: str) -> bool:
    """기준 시점에도 승인된 기록인지를 본문 예시와 구분한다."""
    for line in md.prose_lines(body):
        if line.startswith("### "):
            break
        field = FIELD.fullmatch(line.rstrip())
        if field and field[1] == "상태":
            return field[2] == "승인"
    return False


def _reference(path: Path, fields: dict[str, str], key: str) -> Path | None:
    if key not in fields:
        return None
    match = REFERENCE.fullmatch(fields[key])
    if not match:
        raise ValueError(f"{path}: {key}에는 번호가 일치하는 [ADR-NNNN](NNNN-title.md) 링크를 쓰세요")
    return DIRECTORY / match[2]


def _parse(path: Path, number: str, body: str) -> _Decision:
    lines = (line.rstrip() for line in md.prose_lines(body) if line.strip())
    if not re.fullmatch(rf"## ADR-{number} \S.*", next(lines, "")):
        raise ValueError(f"{path}: '## ADR-{number} 제목'으로 시작해야 합니다")
    fields = {}
    sections = {}
    section = None
    for line in lines:
        if line.startswith(("# ", "## ")):
            raise ValueError(f"{path}: 한 파일에는 ADR 제목을 하나만 쓰세요")
        if line.startswith("### "):
            section = line[4:]
            if section in SECTIONS:
                if section in sections:
                    raise ValueError(f"{path}: '### {section}' 중복")
                sections[section] = False
        elif field := FIELD.fullmatch(line):
            if section is not None or field[1] in fields:
                raise ValueError(f"{path}: {field[1]} 항목은 제목 아래에 한 번만 쓰세요")
            fields[field[1]] = field[2]
        elif section in sections:
            sections[section] = True
    for name in SECTIONS:
        if not sections.get(name):
            raise ValueError(f"{path}: '### {name}' 항목이 없거나 비어 있습니다")
    status = fields.get("상태")
    if status not in ("제안", "승인", "대체됨"):
        raise ValueError(f"{path}: 상태는 제안, 승인, 대체됨 중 하나여야 합니다")
    try:
        value = fields.get("날짜", "")
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError
    except ValueError:
        raise ValueError(f"{path}: 날짜는 유효한 YYYY-MM-DD 형식이어야 합니다") from None
    if not fields.get("결정자"):
        raise ValueError(f"{path}: 결정자를 적으세요")
    replaces = _reference(path, fields, "대체 대상")
    successor = _reference(path, fields, "후속 결정")
    if (status == "대체됨") != (successor is not None):
        raise ValueError(f"{path}: 대체됨 상태에만 후속 결정 링크가 반드시 있어야 합니다")
    if status == "제안" and replaces:
        raise ValueError(f"{path}: 제안 상태의 ADR은 다른 결정을 대체할 수 없습니다")
    return _Decision(status, replaces, successor)


def _check_chain(records: dict[Path, _Decision]) -> None:
    for path, record in records.items():
        old, new = record.replaces, record.successor
        if old and (old not in records or records[old].successor != path):
            raise ValueError(f"{path}: 대체 대상 {old} 또는 그 후속 결정 링크가 없습니다")
        if new and (new not in records or records[new].replaces != path):
            raise ValueError(f"{path}: 후속 결정 {new} 또는 그 대체 대상 링크가 없습니다")

    # 양방향이 일치하면 각 기록의 선행·후속 결정은 최대 하나다. 시작점이 없는 사슬은 순환이다.
    unseen = set(records)
    for path, record in records.items():
        if record.replaces is None:
            node: Path | None = path
            while node is not None:
                unseen.remove(node)
                node = records[node].successor
    if unseen:
        raise ValueError(f"{min(unseen)}: ADR 대체 관계가 순환합니다")


def _without_local_target(match: re.Match) -> str:
    target = match["angle"] or match["bare"]
    if not target or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|/|#", target):
        return match[0]
    start, end = match.span("angle" if match["angle"] else "bare")
    return match.string[match.start():start] + match.string[end:match.end()]


def _protected(body: str) -> list[str]:
    """상태 전환과 본문 상대 링크 경로 수정을 제외한 원문(코드 예시 포함)."""
    result = []
    fence = ""
    for line in body.splitlines():
        marker = md.FENCE.match(line)
        if marker or fence:
            if marker and not fence:
                fence = marker["marker"]
            elif marker and marker["marker"].startswith(fence) and not marker["info"].strip():
                fence = ""
        elif line.startswith(("- 상태:", "- 후속 결정:")):
            continue
        elif "](" in line and not FIELD.fullmatch(line):
            line = md.INLINE_LINK.sub(_without_local_target, line)
        result.append(line)
    return result


def check_adr(root: Path, previous: dict[Path, str] | None = None) -> set[Path]:
    """현재 승인된 ADR의 저장소 상대 경로를 반환한다."""
    records = {}
    numbers = {}
    for file in md.markdown_files(root / DIRECTORY, excludes=frozenset()):
        path = file.relative_to(root)
        if path == DIRECTORY / "README.md":
            continue
        name = NAME.fullmatch(path.name)
        if path.parent != DIRECTORY or not name or name[1] == "0000":
            raise ValueError(f"{path}: {DIRECTORY}/NNNN-short-title.md 형식과 양수 번호를 사용하세요")
        number = name[1]
        if number in numbers:
            raise ValueError(f"{path}: {numbers[number]}와 ADR 번호 중복")
        numbers[number] = path
        try:
            body = file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise ValueError(f"{path}: ADR을 읽을 수 없습니다: {error}") from error
        current = records[path] = _parse(path, number, body)
        if previous is None or path not in previous or previous[path] == body:
            continue
        before = _parse(path, number, previous[path])
        if before.status == "제안":
            continue
        if current.status == "제안" or (before.status == "대체됨" and current.status != "대체됨"):
            raise ValueError(f"{path}: ADR 상태를 {before.status}에서 {current.status}으로 되돌릴 수 없습니다")
        if (
            before.successor and before.successor != current.successor
            or _protected(previous[path]) != _protected(body)
        ):
            raise ValueError(f"{path}: 승인된 결정 원문을 수정하지 말고 새 ADR로 대체하세요")
    if previous is not None:
        removed = previous.keys() - records.keys()
        if removed:
            raise ValueError(f"{min(removed)}: 기존 ADR은 삭제하거나 이름을 바꿀 수 없습니다")
    _check_chain(records)
    return {path for path, record in records.items() if record.status == "승인"}
