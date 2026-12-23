from __future__ import annotations

import argparse
import os
from pathlib import Path
import re

if __package__:
    from .change_set import ChangeSet, push_base
    from .check_adr import approved_before, check_adr
    from .policy import load_policy, path_pattern, policy_error
else:
    from change_set import ChangeSet, push_base
    from check_adr import approved_before, check_adr
    from policy import load_policy, path_pattern, policy_error


DESCRIPTION = "Git 변경별 담당 문서 갱신 또는 해당 변경의 면제 사유를 검증한다."
SHAPE = {
    "manifests": [str],
    "scopes": [{"paths": [str], "scope?": str, "owner?": str, "structural?": bool}],
}
PLAN_SCOPE = "plan"
ARCHITECTURE = Path("ARCHITECTURE.md")
DECISIONS = Path("docs/decisions")
FIELD = re.compile(r"\{(\w+)\}")
Rule = tuple[list[re.Pattern[str]], dict]


def scope_rules(policy: dict) -> list[Rule]:
    rules = []
    for index, rule in enumerate(policy["scopes"]):
        patterns = [path_pattern(glob) for glob in rule["paths"]]
        fields = set(FIELD.findall(rule.get("scope", "") + rule.get("owner", "")))
        where = f"doc_impact.scopes[{index}]"
        if not patterns or ("scope" in rule) != ("owner" in rule) or ("structural" in rule and "scope" not in rule):
            raise policy_error(where, "경로 패턴이 하나 이상 필요하고 scope와 owner는 함께 적어야 합니다")
        if any(fields - pattern.groupindex.keys() for pattern in patterns):
            raise policy_error(where, "scope와 owner의 {이름}은 모든 경로 패턴에 있어야 합니다")
        if rule.get("scope") == PLAN_SCOPE:
            raise policy_error(where, f"scope 이름 {PLAN_SCOPE}은 계획 검사의 면제 범위로 씁니다")
        rules.append((patterns, rule))
    return rules


def _owners(rules: list[Rule], manifests: list[str], path: Path, structural: bool):
    name = path.as_posix()
    for patterns, rule in rules:
        match = next((found for pattern in patterns if (found := pattern.fullmatch(name))), None)
        if match is None:
            continue
        if "scope" in rule:
            scope, owner = (FIELD.sub(lambda field: match[field[1]], rule[key]) for key in ("scope", "owner"))
            yield scope, Path(owner)
            if rule.get("structural") and (structural or path.name in manifests):
                yield "architecture", ARCHITECTURE
        return


def _content(body: str) -> str:
    return "".join(re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL).split())


def _updated(root: Path, changes: ChangeSet, doc: Path) -> bool:
    path = root / doc
    if doc not in changes.paths or not path.is_file() or path.is_symlink():
        return False
    current = _content(path.read_text(encoding="utf-8"))
    return bool(current) and current != _content(changes.old_text(doc) or "")


def exemptions(values: list[str]) -> dict[str, str]:
    reasons = {}
    for value in values:
        scope, _, reason = value.partition("=")
        scope, reason = scope.strip(), reason.strip()
        if not scope or not any(c.isalnum() for c in reason) or reason.lower() in {"n/a", "todo"}:
            raise ValueError("면제에는 범위와 구체적인 사유가 필요합니다: 범위=사유")
        reasons[scope] = reason
    return reasons


def exemption_source(changes: ChangeSet, local: dict[str, str]):
    committed: dict[Path, dict[str, str]] = {}

    def lookup(path: Path) -> dict[str, str]:
        if path in changes.dirty:
            return local
        if path not in committed:
            committed[path] = exemptions(changes.exempt_lines(path))
        return committed[path]

    return lookup


def impact_scopes(
    root: Path, changes: ChangeSet, policy: dict | None = None,
) -> tuple[dict[tuple[str, Path], set[Path]], set[Path]]:
    if policy is None:
        policy = load_policy("doc_impact", SHAPE)
    rules = scope_rules(policy)
    required: dict[tuple[str, Path], set[Path]] = {}
    for path in changes.paths:
        for owner in _owners(rules, policy["manifests"], path, path in changes.structural):
            required.setdefault(owner, set()).add(path)
    owners = {doc for _, doc in required}
    owners.add(ARCHITECTURE)
    updated = {doc for doc in owners if _updated(root, changes, doc)}
    if ARCHITECTURE in updated:
        required["adr", DECISIONS] = {ARCHITECTURE}
    return required, updated


def check_impact(
    root: Path, changes: ChangeSet, exempt: list[str], policy: dict | None = None,
) -> dict[str, int]:
    local = exemptions(exempt)
    previous = None
    if any(p.is_relative_to(DECISIONS) and p.name != "README.md" for p in changes.paths):
        previous = changes.previous_adrs()
    approved = check_adr(root, previous)
    required, updated = impact_scopes(root, changes, policy)
    if ARCHITECTURE in updated and previous is not None and any(
        not approved_before(previous.get(path, "")) for path in approved & changes.paths
    ):
        updated.add(DECISIONS)

    errors = []
    waived = 0
    used = set()
    lookup = exemption_source(changes, local)
    for (scope, doc), paths in sorted(required.items()):
        if doc in updated:
            continue
        for path in sorted(paths):
            if scope in lookup(path):
                waived += 1
                if path in changes.dirty:
                    used.add(scope)
            else:
                action = "새 ADR 승인" if scope == "adr" else "원문 갱신"
                errors.append(f"{path}: {doc} {action} 필요 (면제 범위: {scope})")
    unused = local.keys() - used - {PLAN_SCOPE}
    if unused:
        errors.append("적용되지 않은 로컬 면제: " + ", ".join(sorted(unused)))
    if errors:
        raise ValueError("문서 영향 검증 실패\n" + "\n".join(errors) + "\n면제 절차: ci/README.md")
    return {"scopes": len(required), "waived": waived, "approved": len(approved)}


def cli_parser(description: str | None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--base", help="작업 트리와 비교할 Git ref (기본 HEAD)")
    parser.add_argument("--exempt", action="append", default=[], metavar="범위=사유",
                        help="커밋 전 변경에 대한 로컬 면제 예행 검사")
    return parser


def compared_changes(root: Path, base: str | None, exempt: list[str]) -> ChangeSet:
    if "DOCS_BASE" in os.environ:
        if base is not None or exempt or not os.environ["DOCS_BASE"]:
            raise ValueError("CI에서는 DOCS_BASE만 사용하고 로컬 면제를 허용하지 않습니다")
        base = push_base(root, os.environ["DOCS_BASE"], os.environ.get("DOCS_DEFAULT_BRANCH", "main"))
    return ChangeSet(root, base)


def main() -> int:
    parser = cli_parser(DESCRIPTION)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        changes = compared_changes(root, args.base, args.exempt)
        result = check_impact(root, changes, args.exempt)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    baseline = changes.base or "독립 저장소 또는 첫 커밋 없음: 변경 비교 생략"
    print(f"문서 영향 기준 {baseline}, {result['scopes']}개 범위, "
          f"면제 {result['waived']}건, 승인 ADR {result['approved']}개")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
