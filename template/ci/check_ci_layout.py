"""CI 파일 배치와 로컬/Actions 검증 진입점의 일치를 검사한다."""

from __future__ import annotations

import argparse
from pathlib import Path


ROOT_FILES = {
    "AGENTS.md",
    "README.md",
    "__init__.py",
    "check_ci_layout.py",
    "check_documentation.py",
    "check_markdown_links.py",
    "check_omp.py",
    "check_repository_hygiene.py",
    "run.py",
}


def check_ci_layout(root: Path) -> dict[str, int]:
    root = root.resolve()
    ci = root / "ci"
    workflows = root / ".github/workflows"
    errors: list[str] = []

    missing = sorted(name for name in ROOT_FILES if not (ci / name).is_file())
    if missing:
        errors.append("필수 CI 파일 누락: " + ", ".join(missing))

    unexpected = sorted(
        path.name for path in ci.iterdir()
        if path.is_file() and path.name not in ROOT_FILES
    )
    if unexpected:
        errors.append("ci/ 바로 아래의 승인되지 않은 파일: " + ", ".join(unexpected))

    misplaced_tests = sorted(
        path.relative_to(root)
        for path in ci.rglob("test_*.py")
        if path.relative_to(ci).parts[:1] != ("tests",)
    )
    if misplaced_tests:
        errors.append("CI 테스트는 ci/tests/에 둡니다: " + ", ".join(map(str, misplaced_tests)))

    workflow_files = sorted(
        path for path in workflows.iterdir()
        if path.is_file() and path.suffix in {".yml", ".yaml"}
    ) if workflows.is_dir() else []
    if not workflow_files:
        errors.append(".github/workflows/에 검증 워크플로가 필요합니다")
    for workflow in workflow_files:
        body = workflow.read_text(encoding="utf-8")
        if "python3 ci/run.py" not in body:
            errors.append(f"{workflow.relative_to(root)}: 로컬과 동일한 python3 ci/run.py를 실행해야 합니다")
        if "contents: read" not in body:
            errors.append(f"{workflow.relative_to(root)}: contents: read 권한을 명시해야 합니다")
        if "persist-credentials: false" not in body:
            errors.append(f"{workflow.relative_to(root)}: checkout 자격 증명을 보존하지 않아야 합니다")

    readme = ci / "README.md"
    if not readme.is_file():
        errors.append("ci/README.md에 검사 목록과 로컬 명령을 기록해야 합니다")
    else:
        body = readme.read_text(encoding="utf-8")
        for required in ("python3 ci/run.py", ".github/workflows/quality.yml"):
            if required not in body:
                errors.append(f"ci/README.md에 {required!r} 안내가 없습니다")

    if errors:
        raise ValueError("CI 배치 검증 실패\n" + "\n".join(errors))
    return {"workflows": len(workflow_files), "root_files": len(list(ci.iterdir()))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_ci_layout(args.root)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"워크플로 {result['workflows']}개와 CI 배치 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
