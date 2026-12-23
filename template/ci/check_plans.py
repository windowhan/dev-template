from __future__ import annotations

from pathlib import Path
import re

if __package__:
    from . import check_markdown_links as md
    from .check_doc_impact import cli_parser, compared_changes
    from .plan_items import PLANS, STAGES, Plan, parse, plan_files, plan_number
else:
    import check_markdown_links as md
    from check_doc_impact import cli_parser, compared_changes
    from plan_items import PLANS, STAGES, Plan, parse, plan_files, plan_number


DESCRIPTION = "계획 항목의 배치, 폴더별 조건, 선행 관계, 번호 참조와 이동 이력을 검사한다."
MENTION = re.compile(r"(?<![A-Za-z0-9-])PLAN-([0-9]{4})(?![0-9])")
GROUPS = ("답을 기다리는 질문", "승인을 기다리는 작업", "진행 중인 작업", "끝난 항목")
STRAY = (
    "docs/plans/에는 AGENTS.md, 단계 폴더의 README.md와 항목 파일만 둡니다. "
    "항목은 future/, active/, completed/ 바로 아래에 NNNN-short-title.md로 하나씩 만듭니다"
)


def _question_problems(plan: Plan) -> list[str]:
    answered = plan.answer is not None
    if plan.stage == "active":
        return ["질문 항목은 active/에 두지 않습니다. 답을 받으면 completed/로 옮깁니다"]
    problems = []
    if plan.stage == "future":
        if answered:
            problems.append("답을 적은 질문은 completed/로 옮깁니다")
        if plan.judged:
            problems.append("판정을 적은 항목은 completed/로 옮깁니다")
    elif answered and plan.judged:
        problems.append("답변 줄과 판정 줄을 함께 쓰지 않습니다")
    elif answered:
        if not plan.filled("답"):
            problems.append("'## 답'에 받은 답을 그대로 적으세요")
    elif plan.judged:
        if plan.verdict == "완료":
            problems.append("질문 항목의 판정은 중단만 씁니다. 답을 받았으면 '- 답변:' 줄을 적습니다")
        if not plan.filled("최종 판정"):
            problems.append("'## 최종 판정'에 판정 근거를 적으세요")
    else:
        problems.append(
            "completed/의 질문에는 '- 답변: YYYY-MM-DD 답변자'가 필요합니다. "
            "답하지 않기로 했으면 '- 판정: 중단 YYYY-MM-DD'를 적습니다"
        )
    return problems


def _work_problems(plan: Plan) -> list[str]:
    approved = plan.approval is not None
    done = [checked for _, checked in plan.conditions]
    problems = []
    if plan.stage == "completed":
        if not plan.judged:
            problems.append("completed/에는 '- 판정: 완료 YYYY-MM-DD' 또는 '- 판정: 중단 YYYY-MM-DD'가 필요합니다")
        if not plan.filled("최종 판정"):
            problems.append("'## 최종 판정'에 판정 근거를 적으세요")
        if plan.verdict == "완료" and not approved:
            problems.append("판정이 완료인 항목에는 승인 줄이 필요합니다")
        if plan.verdict == "완료" and not (done and all(done)):
            problems.append("판정이 완료이면 완료 조건을 모두 체크해야 합니다. 남은 조건이 있으면 중단으로 적습니다")
        return problems
    if plan.judged:
        problems.append("판정을 적은 항목은 completed/로 옮깁니다")
    if plan.stage == "future":
        if approved:
            problems.append("승인을 적은 항목은 active/로 옮깁니다")
        return problems
    if not approved:
        problems.append("active/에는 '- 승인: YYYY-MM-DD 승인자'가 필요합니다. 승인 전이면 future/에 둡니다")
    if not done:
        problems.append("'## 완료 조건'에 '- [ ] 조건'을 하나 이상 적으세요")
    elif all(done) and not plan.judged:
        problems.append("완료 조건을 모두 충족했습니다. 판정을 적고 completed/로 옮깁니다")
    return problems


def _proceeding(plan: Plan) -> bool:
    if plan.stage == "completed":
        return plan.verdict == "완료" or (plan.question and plan.answer is not None)
    return plan.stage == "active"


def scan(root: Path, previous: set[Path] | None = None) -> tuple[list[Plan], list[str]]:
    root = root.resolve()
    guides = {PLANS / stage / "README.md" for stage in STAGES}
    files = plan_files(root)
    errors = [f"필수 문서 누락: {path}" for path in sorted(guides.difference(files))]
    plans: dict[str, Plan] = {}
    for path in files:
        number = plan_number(path)
        if number is None:
            if path not in guides and path != PLANS / "AGENTS.md":
                errors.append(f"{path}: {STRAY}")
        elif number in plans:
            errors.append(
                f"{path}: PLAN-{number} 번호가 {plans[number].path}와 겹칩니다. "
                "항목은 복사하지 않고 옮기며 새 항목에는 새 번호를 씁니다"
            )
        else:
            plan, problems = parse(path, number, (root / path).read_text(encoding="utf-8"))
            plans[number] = plan
            problems += _question_problems(plan) if plan.question else _work_problems(plan)
            errors += [f"{path}: {problem}" for problem in problems]

    for plan in plans.values():
        if not _proceeding(plan):
            continue
        for number in plan.after:
            if number in plans and plans[number].stage != "completed":
                errors.append(
                    f"{plan.path}: 선행 PLAN-{number} 항목이 아직 {plans[number].stage}/에 있습니다. "
                    "선행 항목이 completed/로 간 뒤에 진행합니다"
                )

    for old in sorted(previous or ()):
        number = plan_number(old)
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


def _numbers(numbers: list[str]) -> str:
    return ", ".join(f"PLAN-{number}" for number in numbers)


def board(plans: list[Plan]) -> list[str]:
    unfinished = {plan.number for plan in plans if plan.stage != "completed"}
    blocked: dict[str, list[str]] = {}
    for plan in plans:
        if plan.number in unfinished:
            for number in plan.after:
                blocked.setdefault(number, []).append(plan.number)
    groups: dict[str, list[str]] = {name: [] for name in GROUPS}
    for plan in plans:
        notes = []
        if plan.stage == "completed":
            group = GROUPS[3]
            notes.append("답변" if plan.answer is not None else plan.verdict)
        else:
            group = GROUPS[2] if plan.stage == "active" else GROUPS[0] if plan.question else GROUPS[1]
            conditions = plan.conditions
            if plan.stage == "active" and conditions:
                notes.append(f"조건 {sum(checked for _, checked in conditions)}/{len(conditions)}")
            waiting = [number for number in plan.after if number in unfinished]
            if waiting:
                notes.append("선행 대기: " + _numbers(waiting))
            if plan.number in blocked:
                notes.append("막는 항목: " + _numbers(blocked[plan.number]))
        note = "; ".join(filter(None, notes))
        groups[group].append(f"  PLAN-{plan.number} {plan.title}" + (f" ({note})" if note else ""))
    lines = [line for name, items in groups.items() if items for line in (name, *items)]
    following = max((int(plan.number) for plan in plans), default=0) + 1
    return [*lines, f"다음 번호: {following:04d}"]


def main() -> int:
    parser = cli_parser(DESCRIPTION)
    parser.add_argument("--list", action="store_true", help="기다리는 항목, 진행 중인 항목과 다음에 쓸 번호를 출력")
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
