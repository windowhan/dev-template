from __future__ import annotations

import argparse
from pathlib import Path
import subprocess


DESCRIPTION = "무시 규칙에 걸리는 추적 파일, 현재 Git worktree의 기준 브랜치 포함 여부와 미추적 파일을 검사한다."


def _git(root: Path, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=check,
        capture_output=True,
        text=True,
    )


def check_repository_hygiene(
    root: Path,
    target: str | None = None,
    workspace: bool = False,
    strict_all_worktrees: bool = False,
) -> dict[str, int | str]:
    root = root.resolve()
    probe = _git(root, "rev-parse", "--show-toplevel", check=False)
    if probe.returncode or Path(probe.stdout.strip()).resolve() != root:
        return {"status": "skipped", "worktrees": 0, "untracked": 0}

    errors: list[str] = []
    worktree_output = _git(root, "worktree", "list", "--porcelain").stdout
    worktrees = [Path(line[9:]) for line in worktree_output.splitlines() if line.startswith("worktree ")]

    listed = _git(root, "ls-files", "-z", "--cached", "--ignored", "--exclude-per-directory=.gitignore").stdout
    ignored = [name for name in listed.split("\0") if name]
    if ignored:
        errors.append(
            "무시 규칙에 걸리는 파일을 추적하고 있습니다. 추적을 해제하거나 .gitignore를 고치세요: "
            + ", ".join(ignored)
        )

    if target:
        if _git(root, "rev-parse", "--verify", f"{target}^{{commit}}", check=False).returncode:
            errors.append(f"기준 commit을 찾을 수 없습니다: {target}")
        elif _git(root, "merge-base", "--is-ancestor", target, "HEAD", check=False).returncode:
            errors.append(f"현재 HEAD가 기준 {target}을 포함하지 않습니다")
        if strict_all_worktrees:
            for worktree in worktrees:
                if _git(worktree, "merge-base", "--is-ancestor", target, "HEAD", check=False).returncode:
                    errors.append(f"기준 {target}을 포함하지 않는 worktree: {worktree}")

    untracked = []
    if workspace:
        status = _git(root, "status", "--porcelain=v1", "--untracked-files=all").stdout
        untracked = [line[3:] for line in status.splitlines() if line.startswith("?? ")]
        if untracked:
            errors.append("비무시 미추적 파일을 추적하거나 .gitignore에 분류하세요: " + ", ".join(untracked))

    if errors:
        raise ValueError("저장소 위생 검증 실패\n" + "\n".join(errors))
    return {"status": "checked", "worktrees": len(worktrees), "untracked": len(untracked)}


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--target", help="먼저 fetch한 기준 ref 또는 commit")
    parser.add_argument("--workspace", action="store_true", help="비무시 미추적 파일도 실패 처리")
    parser.add_argument("--strict-all-worktrees", action="store_true")
    args = parser.parse_args()
    try:
        result = check_repository_hygiene(
            args.root, args.target, args.workspace, args.strict_all_worktrees
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    if result["status"] == "skipped":
        print("독립 Git 저장소가 아니어서 저장소 위생 검사를 건너뜀")
    else:
        print(
            f"worktree {result['worktrees']}개, 무시 규칙에 걸리는 추적 파일 없음"
            + (", 미추적 파일 없음" if args.workspace else "")
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
