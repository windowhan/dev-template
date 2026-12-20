"""프로젝트 안의 Markdown 상대 링크가 실제 경로를 가리키는지 검사한다."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


DEFAULT_EXCLUDES = frozenset({".git", ".omx", ".runtime", ".venv", "node_modules", "target", "var", "__pycache__"})
FENCE = re.compile(r"^ {0,3}(?P<marker>`{3,}|~{3,})(?P<info>.*)$")
INLINE_LINK = re.compile(
    r"(?P<code>`+).*?(?P=code)|"
    r"!?\[(?:\\.|[^\[\]\\]|\[[^\]]*\])*\]\(\s*"
    r"(?:<(?P<angle>[^>\n]+)>|(?P<bare>(?:[^\s()]|\([^()\s]*\))+))"
    r"(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?\s*\)"
)
REFERENCE_LINK = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(?:<([^>]+)>|(\S+))", re.MULTILINE)


def project_directories(root: Path, excludes: frozenset[str] = DEFAULT_EXCLUDES):
    """의존성·런타임 트리를 내려가기 전에 제외한다."""
    for directory, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in excludes)
        yield Path(directory), files


def markdown_files(root: Path, excludes: frozenset[str] = DEFAULT_EXCLUDES) -> list[Path]:
    """검사 루트 안의 작성된 Markdown 파일을 안정된 순서로 반환한다."""
    return sorted(
        directory / name
        for directory, files in project_directories(root, excludes)
        for name in files if name.lower().endswith(".md")
    )


def prose_lines(body: str):
    """코드 블록 밖의 줄만 반환한다."""
    fence = ""
    for line in body.splitlines():
        marker = FENCE.match(line)
        if fence:
            candidate = marker.group("marker") if marker else ""
            if (
                candidate.startswith(fence[0])
                and len(candidate) >= len(fence)
                and not marker.group("info").strip()
            ):
                fence = ""
            continue
        if marker:
            fence = marker.group("marker")
            continue
        yield line


def link_targets(body: str):
    """코드 예시를 제외한 인라인 링크와 참조 링크의 대상을 반환한다."""
    visible = "\n".join(prose_lines(body))
    for match in INLINE_LINK.finditer(visible):
        target = match.group("angle") or match.group("bare")
        if target:
            yield target
    for match in REFERENCE_LINK.finditer(visible):
        yield match.group(1) or match.group(2)


def resolve_local_target(root: Path, document: Path, target: str) -> Path | None:
    """외부 링크와 문서 내부 앵커를 제외하고 로컬 경로를 해석한다."""
    url = urlsplit(target)
    if url.scheme or url.netloc or not url.path:
        return None
    if url.path.startswith("/"):
        raise ValueError("저장소 기준 절대 경로 대신 문서 기준 상대 경로를 사용하세요")
    resolved = (document.parent / unquote(url.path)).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise ValueError("링크가 프로젝트 밖을 가리킵니다") from error
    return resolved


def local_links(root: Path, document: Path, body: str, errors: list[str]):
    """검증한 로컬 경로를 반환하고 잘못된 링크는 문서별로 모은다."""
    for target in link_targets(body):
        try:
            path = resolve_local_target(root, document, target)
        except ValueError as error:
            errors.append(f"{document.relative_to(root)}: {target!r} - {error}")
            continue
        if path is None:
            continue
        if not path.exists():
            errors.append(f"{document.relative_to(root)}: {target!r} - 대상이 없습니다")
        else:
            yield path


def check_markdown_links(root: Path, excludes: frozenset[str] = DEFAULT_EXCLUDES) -> dict[str, int]:
    """깨졌거나 프로젝트 경계를 벗어난 링크를 모아 한 번에 보고한다."""
    root = root.resolve()
    documents = markdown_files(root, excludes)
    errors: list[str] = []
    checked = sum(
        1 for document in documents
        for _ in local_links(root, document, document.read_text(encoding="utf-8"), errors)
    )
    if errors:
        raise ValueError("Markdown 링크 검증 실패\n" + "\n".join(errors))
    return {"documents": len(documents), "local_links": checked}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--exclude", action="append", default=[])
    args = parser.parse_args()
    excludes = DEFAULT_EXCLUDES | frozenset(args.exclude)
    try:
        result = check_markdown_links(args.root, excludes)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Markdown {result['documents']}개, 로컬 링크 {result['local_links']}개 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
