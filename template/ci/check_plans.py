from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
import os
from pathlib import Path
import re

if __package__:
    from . import check_markdown_links as md
    from .change_set import ChangeSet
    from .check_doc_impact import PLAN_SCOPE, cli_parser, compared_changes, exemption_source, exemptions
    from .plan_items import PLANS, STAGES, Plan, parse, plan_files, plan_number
    from .policy import load_policy, path_pattern
else:
    import check_markdown_links as md
    from change_set import ChangeSet
    from check_doc_impact import PLAN_SCOPE, cli_parser, compared_changes, exemption_source, exemptions
    from plan_items import PLANS, STAGES, Plan, parse, plan_files, plan_number
    from policy import load_policy, path_pattern


DESCRIPTION = "계획 항목의 배치, 폴더별 조건, 선행 관계, 변경 범위, 승인 뒤 수정과 이동 이력을 검사한다."
SHAPE = {"coverage": [{"paths": [str], "plan": bool}]}
MENTION = re.compile(r"(?<![A-Za-z0-9-])PLAN-([0-9]{4})(?![0-9])")
GROUPS = ("답을 기다리는 질문", "승인을 기다리는 작업", "진행 중인 작업", "끝난 항목")
STRAY = (
    "docs/plans/에는 AGENTS.md, 단계 폴더의 README.md와 항목 파일만 둡니다. "
    "항목은 future/, active/, completed/ 바로 아래에 NNNN-short-title.md로 하나씩 만듭니다"
)
AGAIN = {
    "승인": "고치려면 사용자의 승인을 다시 받아 '- 승인:' 줄을 새로 적습니다",
    "답변": "고치려면 사용자에게 다시 물어 '- 답변:' 줄을 새로 적습니다",
}


@dataclass
class Report:
    plans: list[Plan] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    decisions: list[tuple[Path, int, str]] = field(default_factory=list)
    waived: set[Path] = field(default_factory=set)
    planned: set[Path] = field(default_factory=set)
    covering: dict[Path, set[Path]] = field(default_factory=dict)
    claims: dict[Path, tuple[str, ...]] = field(default_factory=dict)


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
    if not plan.scope:
        problems.append("'## 변경 범위'에 바꿀 경로를 '- `경로 패턴`' 줄로 하나 이상 적으세요")
    if not done:
        problems.append("'## 완료 조건'에 '- [ ] 조건'을 하나 이상 적으세요")
    elif all(done) and not plan.judged:
        problems.append("완료 조건을 모두 충족했습니다. 판정을 적고 completed/로 옮깁니다")
    return problems


def _proceeding(plan: Plan) -> bool:
    if plan.stage == "completed":
        return plan.verdict == "완료" or (plan.question and plan.answer is not None)
    return plan.stage == "active"


def _history(previous: dict[Path, str], plans: dict[str, Plan], errors: list[str]) -> dict[str, Plan]:
    before = {}
    for old, text in sorted(previous.items()):
        number = plan_number(old)
        if number is None:
            continue
        if number not in plans:
            errors.append(
                f"{old}: PLAN-{number} 항목이 사라졌습니다. 항목은 지우거나 새 문서로 다시 쓰지 않고 옮깁니다. "
                "그만둘 항목은 '- 판정: 중단 YYYY-MM-DD'를 적어 completed/에 둡니다"
            )
            continue
        if old.parent.name == "completed" and plans[number].stage != "completed":
            errors.append(
                f"{plans[number].path}: completed/에 있던 항목은 꺼낼 수 없습니다. 후속 작업은 새 번호로 만듭니다"
            )
        before[number] = parse(old, number, text)[0]
    return before


def _decision(old: Plan | None, new: Plan, text: str, report: Report) -> None:
    if new.stamp is None:
        return
    label = "답변" if new.question else "승인"
    line = next((index for index, row in enumerate(text.splitlines(), 1) if row.startswith(f"- {label}:")), 1)
    if old is None or old.stamp is None:
        report.decisions.append((new.path, line, f"사용자 {label}으로 기록됨: {new.stamp}"))
        return
    sections = [name for name, lines in new.decided.items() if lines != old.decided.get(name, ())]
    dropped = [number for number in old.after if number not in new.after]
    if old.stamp != new.stamp:
        changed = [f"'## {name}' 절" for name in sections] + [f"선행에서 뺀 PLAN-{number}" for number in dropped]
        note = f"사용자 {label}을 다시 받은 것으로 기록됨: {new.stamp} (이전: {old.stamp})"
        report.decisions.append((new.path, line, note + (", 바뀐 곳: " + ", ".join(changed) if changed else "")))
        return
    report.errors += [
        f"{new.path}: '## {name}' 절이 {label} 뒤에 바뀌었습니다. {AGAIN[label]}" for name in sections
    ]
    report.errors += [
        f"{new.path}: 선행의 PLAN-{number} 항목이 {label} 뒤에 빠졌습니다. 선행은 더할 수만 있습니다. {AGAIN[label]}"
        for number in dropped
    ]


def _claims(old: Plan | None, new: Plan) -> tuple[str, ...]:
    earlier = {text for text, checked in old.conditions if checked} if old else set()
    return tuple(text for text, checked in new.conditions if checked and text not in earlier)


def _authorizes(plan: Plan, old: Plan | None) -> bool:
    if plan.stamp is None:
        return False
    return plan.stage == "active" or (plan.stage == "completed" and (old is None or old.stage != "completed"))


def _coverage(
    plans: dict[str, Plan], before: dict[str, Plan], changed: Iterable[Path],
    exempt: Callable[[Path], str | None], policy: dict, report: Report,
) -> None:
    rules = [([path_pattern(glob) for glob in rule["paths"]], rule["plan"]) for rule in policy["coverage"]]
    scopes = {
        plan.path: [path_pattern(glob) for glob in plan.scope]
        for number, plan in plans.items() if _authorizes(plan, before.get(number))
    }
    for path in sorted(changed):
        name = path.as_posix()
        if not next((needed for patterns, needed in rules if any(p.fullmatch(name) for p in patterns)), False):
            continue
        report.planned.add(path)
        items = [item for item, patterns in scopes.items() if any(p.fullmatch(name) for p in patterns)]
        for item in items:
            report.covering.setdefault(item, set()).add(path)
        if items:
            continue
        reason = exempt(path)
        if reason:
            report.waived.add(path)
            report.decisions.append((path, 0, f"계획 없이 바꾼 것으로 기록됨: {reason}"))
        else:
            report.errors.append(
                f"{path}: 승인된 작업의 변경 범위에도, 이번에 답을 받은 질문의 반영 경로에도 없습니다 "
                f"(면제 범위: {PLAN_SCOPE})"
            )


def scan(
    root: Path, previous: dict[Path, str] | None = None, changed: Iterable[Path] = (),
    exempt: Callable[[Path], str | None] = lambda path: None, policy: dict | None = None,
) -> Report:
    root = root.resolve()
    if policy is None:
        policy = load_policy("plans", SHAPE)
    report = Report()
    errors = report.errors
    guides = {PLANS / stage / "README.md" for stage in STAGES}
    files = plan_files(root)
    errors += [f"필수 문서 누락: {path}" for path in sorted(guides.difference(files))]
    plans: dict[str, Plan] = {}
    texts: dict[str, str] = {}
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
            texts[number] = (root / path).read_text(encoding="utf-8")
            plan, problems = parse(path, number, texts[number])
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

    before = _history(previous or {}, plans, errors)
    if previous is not None:
        for number, plan in plans.items():
            _decision(before.get(number), plan, texts[number], report)
            if claims := _claims(before.get(number), plan):
                report.claims[plan.path] = claims
    _coverage(plans, before, changed, exempt, policy, report)
    report.decisions += [
        (item, 0, "변경 범위 안의 파일을 바꾸지 않고 충족한 것으로 표시한 조건: " + "; ".join(claims))
        for item, claims in report.claims.items() if item not in report.covering
    ]

    for document in md.markdown_files(root):
        prose = "\n".join(md.prose_lines(document.read_text(encoding="utf-8")))
        for number in sorted(set(MENTION.findall(prose)) - plans.keys()):
            errors.append(f"{document.relative_to(root)}: PLAN-{number} 항목이 없습니다")
    report.plans = sorted(plans.values(), key=lambda plan: (STAGES.index(plan.stage), plan.number))
    return report


def survey(root: Path, changes: ChangeSet, exempt: list[str], policy: dict | None = None) -> Report:
    local = exemptions(exempt)
    lookup = exemption_source(changes, local)
    previous = changes.base_documents(PLANS) if changes.base else None
    report = scan(root, previous, changes.paths, lambda path: lookup(path).get(PLAN_SCOPE), policy)
    if PLAN_SCOPE in local and not report.waived & changes.dirty:
        report.errors.append(f"적용되지 않은 로컬 면제: {PLAN_SCOPE}")
    return report


def _failure(errors: list[str]) -> str:
    return "계획 검증 실패\n" + "\n".join(errors) + "\n기준: ci/README.md#계획-검사"


def check_plans(
    root: Path, previous: dict[Path, str] | None = None, changed: Iterable[Path] = (),
    exempt: Callable[[Path], str | None] = lambda path: None, policy: dict | None = None,
) -> list[Plan]:
    report = scan(root, previous, changed, exempt, policy)
    if report.errors:
        raise ValueError(_failure(report.errors))
    return report.plans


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


def _inert(text: str) -> str:
    return "".join(char if char.isprintable() else "?" for char in " ".join(text.split()))


def announce(decisions: list[tuple[Path, int, str]]) -> None:
    actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for path, line, message in decisions:
        name, message = _inert(path.as_posix()), _inert(message)
        if actions:
            name = name.replace("%", "%25").replace(":", "%3A").replace(",", "%2C")
            position = f"file={name},line={line}" if line else f"file={name}"
            print(f"::notice {position}::{message.replace('%', '%25')}", flush=True)
        else:
            print(f"결정 기록: {name}: {message}", flush=True)


def main() -> int:
    parser = cli_parser(DESCRIPTION)
    parser.add_argument("--list", action="store_true", help="기다리는 항목, 진행 중인 항목과 다음에 쓸 번호를 출력")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        report = survey(root, compared_changes(root, args.base, args.exempt), args.exempt)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    plans = report.plans
    if args.list:
        print("\n".join(board(plans)), flush=True)
    announce(report.decisions)
    if report.errors:
        parser.exit(1, _failure(report.errors) + "\n")
    counts = ", ".join(f"{stage} {sum(plan.stage == stage for plan in plans)}" for stage in STAGES)
    print(f"계획 항목 {len(plans)}개 확인 ({counts}), 이번 변경의 결정 기록 {len(report.decisions)}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
