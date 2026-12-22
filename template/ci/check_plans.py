from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re

if __package__:
    from . import check_markdown_links as md
    from .change_set import project_files
    from .check_doc_impact import cli_parser, compared_changes
else:
    import check_markdown_links as md
    from change_set import project_files
    from check_doc_impact import cli_parser, compared_changes


DESCRIPTION = "계획 항목의 배치, 폴더별 조건, 번호 참조와 이동 이력을 검사한다."
PLANS = Path("docs/plans")
STAGES = ("future", "active", "completed")
NAME = re.compile(r"([0-9]{4})-[a-z][a-z0-9]*(?:-[a-z0-9]+)*\.md")
FIELD = re.compile(r"- (승인|판정|상태):[ \t]*(.*)")
APPROVAL = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}) \S.*")
VERDICT = re.compile(r"(완료|중단) ([0-9]{4}-[0-9]{2}-[0-9]{2})")
CONDITION = re.compile(r"- \[([ xX])\] \S.*")
MENTION = re.compile(r"(?<![A-Za-z0-9-])PLAN-([0-9]{4})(?![0-9])")
STRAY = (
    "docs/plans/에는 AGENTS.md, 단계 폴더의 README.md와 항목 파일만 둡니다. "
    "항목은 future/, active/, completed/ 바로 아래에 NNNN-short-title.md로 하나씩 만듭니다"
)


@dataclass(frozen=True)
class Plan:
    path: Path
    number: str
    title: str
    approved: bool
    judged: bool
    verdict: str
    reasoned: bool
    done: int
    total: int

    @property
    def stage(self) -> str:
        return self.path.parent.name


def _number(path: Path) -> str | None:
    name = NAME.fullmatch(path.name)
    if name and name[1] != "0000" and path.parent.parent == PLANS and path.parent.name in STAGES:
        return name[1]
    return None


def _files(root: Path) -> list[Path]:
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


def _parse(path: Path, number: str, body: str, problems: list[str]) -> Plan:
    head, *rest = [line.rstrip() for line in md.prose_lines(body) if line.strip()] or [""]
    title = re.fullmatch(rf"# PLAN-{number} (\S.*)", head)
    if not title:
        problems.append(f"첫 줄은 '# PLAN-{number} 제목'이어야 합니다")
    fields: dict[str, str] = {}
    filled: dict[str, bool] = {}
    section = None
    done = total = 0
    for line in rest:
        if line.startswith("# "):
            problems.append("한 파일에는 항목 하나만 적습니다")
        elif line.startswith("## "):
            section = line[3:].strip()
            if section in filled:
                problems.append(f"'## {section}' 절이 중복됩니다")
            filled[section] = False
        elif field := FIELD.fullmatch(line):
            if field[1] == "상태":
                problems.append("상태는 폴더가 나타냅니다. '- 상태:' 줄을 지우세요")
            elif section is not None or field[1] in fields:
                problems.append(f"'- {field[1]}:' 줄은 제목 아래에 한 번만 씁니다")
            else:
                fields[field[1]] = field[2]
        elif section is not None:
            filled[section] = True
            if section == "완료 조건" and (mark := CONDITION.fullmatch(line)):
                total += 1
                done += mark[1] != " "
    if "승인" in fields and not _dated(APPROVAL, fields["승인"], 1):
        problems.append("승인은 '- 승인: YYYY-MM-DD 승인자' 형식으로 적습니다")
    verdict = _dated(VERDICT, fields.get("판정", ""), 2)
    if "판정" in fields and not verdict:
        problems.append("판정은 '- 판정: 완료 YYYY-MM-DD' 또는 '- 판정: 중단 YYYY-MM-DD' 형식으로 적습니다")
    if not filled.get("목표"):
        problems.append("'## 목표'에 답할 질문이나 할 일을 적으세요")
    return Plan(
        path, number, title[1] if title else "", "승인" in fields, "판정" in fields,
        verdict[1] if verdict else "", bool(filled.get("최종 판정")), done, total,
    )


def _unmet(plan: Plan) -> list[str]:
    problems = []
    if plan.stage == "completed":
        if not plan.judged:
            problems.append("completed/에는 '- 판정: 완료 YYYY-MM-DD' 또는 '- 판정: 중단 YYYY-MM-DD'가 필요합니다")
        if not plan.reasoned:
            problems.append("'## 최종 판정'에 판정 근거를 적으세요")
        if plan.verdict == "완료" and not plan.approved:
            problems.append("판정이 완료인 항목에는 승인 줄이 필요합니다")
        if plan.verdict == "완료" and plan.done < max(plan.total, 1):
            problems.append("판정이 완료이면 완료 조건을 모두 체크해야 합니다. 남은 조건이 있으면 중단으로 적습니다")
        return problems
    if plan.judged:
        problems.append("판정을 적은 항목은 completed/로 옮깁니다")
    if plan.stage == "future":
        if plan.approved:
            problems.append("승인을 적은 항목은 active/로 옮깁니다")
        return problems
    if not plan.approved:
        problems.append("active/에는 '- 승인: YYYY-MM-DD 승인자'가 필요합니다. 승인 전이면 future/에 둡니다")
    if not plan.total:
        problems.append("'## 완료 조건'에 '- [ ] 조건'을 하나 이상 적으세요")
    elif plan.done == plan.total and not plan.judged:
        problems.append("완료 조건을 모두 충족했습니다. 판정을 적고 completed/로 옮깁니다")
    return problems


def scan(root: Path, previous: set[Path] | None = None) -> tuple[list[Plan], list[str]]:
    root = root.resolve()
    guides = {PLANS / stage / "README.md" for stage in STAGES}
    files = _files(root)
    errors = [f"필수 문서 누락: {path}" for path in sorted(guides.difference(files))]
    plans: dict[str, Plan] = {}
    for path in files:
        number = _number(path)
        if number is None:
            if path not in guides and path != PLANS / "AGENTS.md":
                errors.append(f"{path}: {STRAY}")
        elif number in plans:
            errors.append(
                f"{path}: PLAN-{number} 번호가 {plans[number].path}와 겹칩니다. "
                "항목은 복사하지 않고 옮기며 새 항목에는 새 번호를 씁니다"
            )
        else:
            problems: list[str] = []
            plans[number] = _parse(path, number, (root / path).read_text(encoding="utf-8"), problems)
            errors += [f"{path}: {problem}" for problem in problems + _unmet(plans[number])]

    for old in sorted(previous or ()):
        number = _number(old)
        if number is None:
            continue
        if number not in plans:
            errors.append(
                f"{old}: PLAN-{number} 항목이 사라졌습니다. 항목은 지우거나 새 문서로 다시 쓰지 않고 옮깁니다. "
                "그만둘 항목은 '- 판정: 중단 YYYY-MM-DD'를 적어 completed/에 둡니다"
            )
        elif old.parent.name == "completed" and plans[number].stage != "completed":
            errors.append(
                f"{plans[number].path}: completed/에 있던 항목은 꺼낼 수 없습니다. 후속 작업은 새 번호로 만듭니다"
            )

    for document in md.markdown_files(root):
        prose = "\n".join(md.prose_lines(document.read_text(encoding="utf-8")))
        for number in sorted(set(MENTION.findall(prose)) - plans.keys()):
            errors.append(f"{document.relative_to(root)}: PLAN-{number} 항목이 없습니다")
    return sorted(plans.values(), key=lambda plan: (STAGES.index(plan.stage), plan.number)), errors


def _failure(errors: list[str]) -> str:
    return "계획 검증 실패\n" + "\n".join(errors) + "\n기준: ci/README.md#계획-검사"


def check_plans(root: Path, previous: set[Path] | None = None) -> list[Plan]:
    plans, errors = scan(root, previous)
    if errors:
        raise ValueError(_failure(errors))
    return plans


def board(plans: list[Plan]) -> list[str]:
    lines = []
    for plan in plans:
        note = plan.verdict if plan.stage == "completed" else f"조건 {plan.done}/{plan.total}" if plan.total else ""
        lines.append(f"{plan.stage:<9} PLAN-{plan.number} {plan.title}" + (f" ({note})" if note else ""))
    following = max((int(plan.number) for plan in plans), default=0) + 1
    return [*lines, f"다음 번호: {following:04d}"]


def main() -> int:
    parser = cli_parser(DESCRIPTION)
    parser.add_argument("--list", action="store_true", help="폴더별 항목과 다음에 쓸 번호를 출력")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        plans, errors = scan(root, compared_changes(root, args.base, args.exempt).base_files(PLANS))
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    if args.list:
        print("\n".join(board(plans)), flush=True)
    if errors:
        parser.exit(1, _failure(errors) + "\n")
    counts = ", ".join(f"{stage} {sum(plan.stage == stage for plan in plans)}" for stage in STAGES)
    print(f"계획 항목 {len(plans)}개 확인 ({counts})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
