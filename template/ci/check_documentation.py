"""문서 링크, 도달성, 담당 문서 색인을 함께 검증한다."""

from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path
import re

if __package__:
    from .check_markdown_links import (
        DEFAULT_EXCLUDES,
        check_markdown_links,
        link_targets,
        markdown_files,
        resolve_local_target,
    )
else:
    from check_markdown_links import (  # type: ignore[no-redef]
        DEFAULT_EXCLUDES,
        check_markdown_links,
        link_targets,
        markdown_files,
        resolve_local_target,
    )


INDEX_ROW = re.compile(r"^\|\s*`(?P<path>[^`]+\.md)`\s*\|", re.MULTILINE)


def _relative_markdown_target(root: Path, document: Path, target: str) -> Path | None:
    resolved = resolve_local_target(root, document, target)
    if resolved is None:
        return None
    if resolved.is_dir():
        resolved = resolved / "README.md"
    if resolved.suffix.lower() != ".md":
        return None
    return resolved.relative_to(root)


def _reachable_documents(root: Path, entries: tuple[Path, ...]) -> set[Path]:
    queue = deque(entries)
    visited: set[Path] = set()
    while queue:
        relative = queue.popleft()
        if relative in visited:
            continue
        visited.add(relative)
        document = root / relative
        if not document.is_file():
            continue
        for target in link_targets(document.read_text(encoding="utf-8")):
            linked = _relative_markdown_target(root, document, target)
            if linked is not None and linked not in visited:
                queue.append(linked)
    return visited


def check_documentation(root: Path) -> dict[str, int]:
    """모든 현재 문서가 진입점에서 도달되고 색인에 한 번씩 기록됐는지 확인한다."""
    root = root.resolve()
    link_result = check_markdown_links(root)
    documents = {
        path.relative_to(root)
        for path in markdown_files(root, DEFAULT_EXCLUDES)
    }
    entries = tuple(path for path in (Path("README.md"), Path("AGENTS.md")) if path in documents)
    if not entries:
        raise ValueError("README.md 또는 AGENTS.md 문서 진입점이 필요합니다")

    # OMP loads role definitions by filename. Their outgoing links were checked above.
    unlinked = documents - _reachable_documents(root, entries)
    unreachable = sorted(path for path in unlinked if path.parent != Path(".omp/agents"))
    if unreachable:
        listed = "\n".join(f"- {path}" for path in unreachable)
        raise ValueError(f"문서 진입점에서 도달할 수 없는 Markdown 문서가 있습니다\n{listed}")

    index_path = root / "docs/AGENTS.md"
    if not index_path.is_file():
        raise ValueError("docs/AGENTS.md 문서 색인이 필요합니다")
    indexed = [Path(value) for value in INDEX_ROW.findall(index_path.read_text(encoding="utf-8"))]
    duplicates = sorted({path for path in indexed if indexed.count(path) > 1})
    if duplicates:
        raise ValueError("문서 색인 중복: " + ", ".join(map(str, duplicates)))

    required_index = {
        path for path in documents
        if path == Path("ARCHITECTURE.md") or path.parts[:1] == ("docs",)
    }
    missing = sorted(required_index - set(indexed))
    stale = sorted(set(indexed) - required_index)
    if missing or stale:
        details = []
        if missing:
            details.append("색인 누락: " + ", ".join(map(str, missing)))
        if stale:
            details.append("존재하지 않거나 색인 대상이 아님: " + ", ".join(map(str, stale)))
        raise ValueError("문서별 용도 색인 검증 실패\n" + "\n".join(details))

    return {
        "documents": link_result["documents"],
        "local_links": link_result["local_links"],
        "indexed": len(indexed),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_documentation(args.root)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"Markdown {result['documents']}개, 로컬 링크 {result['local_links']}개, "
        f"색인 {result['indexed']}개 확인"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
