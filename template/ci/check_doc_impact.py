"""Git 변경별 담당 문서 갱신 또는 해당 변경의 면제 사유를 검증한다."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re

if __package__:
    from .change_set import ChangeSet, first_push_base
    from .check_adr import approved_before, check_adr
else:
    from change_set import ChangeSet, first_push_base
    from check_adr import approved_before, check_adr


ARCHITECTURE = Path("ARCHITECTURE.md")
DECISIONS = Path("docs/decisions")
MANIFESTS = {"Cargo.toml", "pyproject.toml", "package.json", "go.mod", "requirements.txt"}


def _owners(path: Path, structural: bool):
    """파일별로 필요한 (면제 범위, 담당 원문)을 반환한다. 미분류 코드는 제품으로 본다."""
    area = path.parts[0]
    if path.parts[:2] in {(".omp", "agents"), (".codex", "agents")}:
        yield "roles", Path(".omp/README.md")
    elif path.suffix.lower() == ".md" and path != Path(".omp/RULES.md"):
        return
    elif area == ".omp":
        yield "omp", Path("docs/engineering/OMP.md")
    elif area == "ci" or path.parts[:2] == (".github", "workflows"):
        yield "ci", Path("ci/README.md")
    elif area == "examples" and len(path.parts) >= 3:
        name = path.parts[1]
        yield f"examples/{name}", Path("examples", name, "README.md")
    elif area in {"deploy", "infra", "ops"} or path.name.startswith("Dockerfile"):
        yield "operations", Path("docs/operations/RUNBOOK.md")
    elif "tests" in path.parts[:-1] or path.name.startswith("test_"):
        yield "testing", Path("docs/engineering/TESTING.md")
    else:
        yield "product", Path("docs/product/REQUIREMENTS.md")
        if structural or path.name in MANIFESTS:
            yield "architecture", ARCHITECTURE


def _content(body: str) -> str:
    return "".join(re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL).split())


def _updated(root: Path, changes: ChangeSet, doc: Path) -> bool:
    path = root / doc
    if doc not in changes.paths or not path.is_file() or path.is_symlink():
        return False
    current = _content(path.read_text(encoding="utf-8"))
    return bool(current) and current != _content(changes.old_text(doc) or "")


def exemptions(values: list[str]) -> dict[str, str]:
    """`범위=사유` 목록을 범위별 사유로 바꾼다."""
    reasons = {}
    for value in values:
        scope, _, reason = value.partition("=")
        scope, reason = scope.strip(), reason.strip()
        if not scope or not any(c.isalnum() for c in reason) or reason.lower() in {"n/a", "todo"}:
            raise ValueError("면제에는 범위와 구체적인 사유가 필요합니다: 범위=사유")
        reasons[scope] = reason
    return reasons


def exemption_source(changes: ChangeSet, local: dict[str, str]):
    """경로별 유효 면제를 찾는다. 미커밋 변경은 로컬 인수, 커밋된 변경은 그 파일의 마지막 커밋만 본다."""
    committed: dict[Path, dict[str, str]] = {}

    def lookup(path: Path) -> dict[str, str]:
        if path in changes.dirty:
            return local
        if path not in committed:
            committed[path] = exemptions(changes.trailers(path))
        return committed[path]

    return lookup


def impact_scopes(root: Path, changes: ChangeSet) -> tuple[dict[tuple[str, Path], set[Path]], set[Path]]:
    """(면제 범위, 담당 원문)별 변경 경로와 이번 비교에서 내용이 달라진 원문을 반환한다."""
    required: dict[tuple[str, Path], set[Path]] = {}
    for path in changes.paths:
        for owner in _owners(path, path in changes.structural):
            required.setdefault(owner, set()).add(path)
    owners = {doc for _, doc in required}
    owners.add(ARCHITECTURE)
    updated = {doc for doc in owners if _updated(root, changes, doc)}
    if ARCHITECTURE in updated:
        required["adr", DECISIONS] = {ARCHITECTURE}
    return required, updated


def check_impact(root: Path, changes: ChangeSet, exempt: list[str]) -> dict[str, int]:
    """문서 증거는 전체 diff, 면제 근거는 변경한 각 파일의 마지막 커밋에만 적용한다."""
    local = exemptions(exempt)
    previous = None
    if any(p.is_relative_to(DECISIONS) and p.name != "README.md" for p in changes.paths):
        previous = changes.previous_adrs()
    approved = check_adr(root, previous)
    required, updated = impact_scopes(root, changes)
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
    unused = local.keys() - used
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
    """로컬은 --base, CI는 DOCS_BASE로 비교 범위를 정한다."""
    if "DOCS_BASE" in os.environ:
        if base is not None or exempt or not os.environ["DOCS_BASE"]:
            raise ValueError("CI에서는 DOCS_BASE만 사용하고 로컬 면제를 허용하지 않습니다")
        base = os.environ["DOCS_BASE"]
        if base == "0" * 40:
            base = first_push_base(root, os.environ.get("DOCS_DEFAULT_BRANCH", "main"))
    return ChangeSet(root, base)


def main() -> int:
    parser = cli_parser(__doc__)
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
