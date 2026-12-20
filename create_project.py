"""독립된 새 디렉터리에 개발 템플릿과 선택한 예시를 복사한다."""

import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
STARTERS = ("python-cli", "rust-cli")
IGNORE = shutil.ignore_patterns(
    ".git", ".omx", ".runtime", ".DS_Store", ".venv", "__pycache__", "node_modules",
    "*.py[cod]", "target", "*.egg-info", "build", "dist", ".pytest_cache",
    ".ruff_cache", ".mypy_cache", ".env", ".env.*", "*.local.toml", "*.local.json",
)


def exclude_local_files(directory: str, names: list[str]) -> set[str]:
    ignored = IGNORE(directory, names)
    ignored.discard(".env.example")
    if "var" in names and (Path(directory) / "var").is_dir():
        ignored.add("var")
    ignored.update(name for name in names if (Path(directory) / name).is_symlink())
    return ignored


def create_project(destination: Path, starters: list[str], codex_agents: bool) -> None:
    starters = list(dict.fromkeys(starters))
    sources = [(ROOT / "template", Path("."))]
    for starter in starters:
        relative = Path("examples", starter)
        sources.append((ROOT / relative, relative))
    if codex_agents:
        sources.append((ROOT / "extras/codex-agents/.codex", Path(".codex")))

    for reserved in ("template", "examples", "extras", "resell-hub", ".omx"):
        if destination.resolve().is_relative_to(ROOT / reserved):
            raise ValueError(f"이 위치는 템플릿 제작에 사용합니다: {destination}")

    destination.mkdir()
    try:
        for source, relative in sources:
            shutil.copytree(source, destination / relative, dirs_exist_ok=True, ignore=exclude_local_files)
        readme = destination / "README.md"
        title = " ".join(destination.name.splitlines())
        content = readme.read_text(encoding="utf-8").replace("# 새 프로젝트", f"# {title}", 1)
        if starters:
            content += "\n## 실행 예시\n\n"
        for starter in starters:
            content += f"- [{starter} 실행 방법](examples/{starter}/README.md)\n"
        readme.write_text(content, encoding="utf-8")
    except BaseException:
        shutil.rmtree(destination)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="기존 상위 폴더 아래 만들 새 디렉터리")
    parser.add_argument("--starter", action="append", choices=STARTERS, default=[],
                        help="추가할 실행 예시. 여러 번 지정할 수 있습니다.")
    parser.add_argument("--codex-agents", action="store_true", help="프로젝트용 Codex 역할 8개 포함")
    args = parser.parse_args()
    try:
        create_project(args.destination.expanduser(), args.starter, args.codex_agents)
    except (OSError, ValueError) as error:
        parser.exit(1, f"프로젝트 생성 실패: {error}\n")
    print(f"생성 완료: {args.destination}")


if __name__ == "__main__":
    main()
