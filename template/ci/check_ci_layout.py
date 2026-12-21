from __future__ import annotations

import argparse
from pathlib import Path


DESCRIPTION = "CI 파일 배치와 로컬/Actions 검증 진입점의 일치를 검사한다."
ROOT_FILES = {
    "AGENTS.md",
    "README.md",
    "__init__.py",
    "check_ci_layout.py",
    "change_set.py",
    "check_adr.py",
    "check_comments.py",
    "check_doc_impact.py",
    "check_documentation.py",
    "check_file_size.py",
    "check_markdown_links.py",
    "check_omp.py",
    "check_repository_hygiene.py",
    "policy.py",
    "policy.toml",
    "review_docs.py",
    "run.py",
}
WORKFLOWS = {"quality.yml": "python3 ci/run.py", "doc-review.yml": "python3 ci/review_docs.py"}
COMPARISON = (
    "contents: read",
    "persist-credentials: false",
    "fetch-depth: 0",
    "DOCS_BASE: ${{ github.event.pull_request.base.sha || github.event.before }}",
    "DOCS_DEFAULT_BRANCH: ${{ github.event.repository.default_branch }}",
)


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

    documented = []
    for name, command in WORKFLOWS.items():
        workflow = workflows / name
        relative = workflow.relative_to(root)
        documented += [command, relative.as_posix()]
        if not workflow.is_file():
            errors.append(f"필수 워크플로 누락: {relative}")
            continue
        body = "\n".join(
            line.split(" #", 1)[0] for line in workflow.read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith("#")
        )
        for required in (command, *COMPARISON):
            if required not in body:
                errors.append(f"{relative}: 로컬과 같은 실행과 비교 기준에 {required!r}가 필요합니다")
        if "pull_request_target" in body:
            errors.append(f"{relative}: pull_request_target은 검토 전 변경에 비밀값과 쓰기 권한을 노출합니다")

    readme = ci / "README.md"
    if not readme.is_file():
        errors.append("ci/README.md에 검사 목록과 로컬 명령을 기록해야 합니다")
    else:
        body = readme.read_text(encoding="utf-8")
        for required in documented:
            if required not in body:
                errors.append(f"ci/README.md에 {required!r} 안내가 없습니다")

    if errors:
        raise ValueError("CI 배치 검증 실패\n" + "\n".join(errors))
    workflow_count = sum(
        1 for path in workflows.iterdir() if path.suffix in {".yml", ".yaml"} and path.is_file()
    )
    return {"workflows": workflow_count, "root_files": len(list(ci.iterdir()))}


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_ci_layout(args.root)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"필수 워크플로와 CI 배치 확인 (전체 워크플로 {result['workflows']}개)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
