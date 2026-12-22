from __future__ import annotations

import argparse
from pathlib import Path
import re

if __package__:
    from . import check_markdown_links as md
    from .policy import load_policy, path_pattern
else:
    import check_markdown_links as md
    from policy import load_policy, path_pattern


DESCRIPTION = "필수 문서, OMP 지침 범위, 문서별 단일 색인과 링크 도달성을 검사한다."
SHAPE = {
    "rules_limit": int, "guide_limit": int, "chain_limit": int, "required": [str], "guide_roots": [str],
}
RULES = Path(".omp/RULES.md")
INDEX = Path("docs/README.md")
RECORD_INDEX = Path("docs/decisions/README.md")
PLANS = Path("docs/plans")
INDEX_ROW = re.compile(r"^\|\s*\[[^\]]+\]\(([^\s()]+)\)\s*\|\s*[^\s|][^|]*\|\s*$")
INLINE_CODE = re.compile(r"(`+).*?\1")


def _inventory(root: Path, policy: dict, errors: list[str]) -> set[Path]:
    documents = set()
    required = {RULES, INDEX, RECORD_INDEX, *map(Path, policy["required"])}
    roots = [(glob.count("/") + 1, path_pattern(glob)) for glob in policy["guide_roots"]]
    for directory, files in md.project_directories(root):
        relative = directory.relative_to(root)
        parts = relative.parts
        if not files:
            continue
        if ".omp" in parts[1:]:
            errors.append(f"{relative}: 하위 .omp/가 루트 고정 규칙을 가립니다")
        for depth, pattern in roots:
            if len(parts) >= depth and pattern.fullmatch("/".join(parts[:depth])):
                required.add(Path(*parts[:depth], "AGENTS.md"))
        for name in files:
            if name.lower().endswith(".md"):
                documents.add(relative / name)
    for path in sorted(required - documents):
        errors.append(f"필수 문서 누락: {path}")
    return documents


def _guide_lines(path: Path, body: str, errors: list[str]) -> set[str]:
    lines = set()
    for line in md.prose_lines(body):
        if re.search(r"(?<!\S)@\S", INLINE_CODE.sub("", line)):
            errors.append(f"{path}: 자동 삽입 대신 상대 링크를 사용하세요: {line.strip()}")
        text = " ".join(line.split())
        if not text or text.startswith("#"):
            continue
        text = re.sub(r"^(?:[-*+]|\d+\.) ", "", text)
        if text in lines:
            errors.append(f"{path}: 지침 중복: {text}")
        lines.add(text)
    if not lines:
        errors.append(f"{path}: 지침 본문이 없습니다")
    return lines


def _check_context(guides: dict[Path, str], policy: dict, errors: list[str]) -> int:
    sizes = {}
    instructions = {}
    for path, body in guides.items():
        limit = policy["rules_limit"] if path == RULES else policy["guide_limit"]
        sizes[path] = len(body.encode("utf-8"))
        if sizes[path] > limit:
            errors.append(f"{path}: {sizes[path]}바이트, 지침 한도 {limit}바이트 초과")
        instructions[path] = _guide_lines(path, body, errors)

    peak = sizes.get(RULES, 0)
    for path in guides:
        if path == RULES:
            continue
        size = sizes[path]
        ancestors = [RULES, *(parent / "AGENTS.md" for parent in path.parent.parents)]
        for ancestor in ancestors:
            if ancestor not in guides:
                continue
            size += sizes[ancestor]
            for line in sorted(instructions[path] & instructions[ancestor]):
                errors.append(f"{path}: {ancestor}와 지침 중복: {line}")
        if size > policy["chain_limit"]:
            errors.append(f"{path}: 경로 지침 합계 {size}바이트, {policy['chain_limit']}바이트 초과")
        peak = max(peak, size)
    return peak


def _plan_record(path: Path) -> bool:
    return path.is_relative_to(PLANS) and path.parts[3:] != ("README.md",)


def _owner(path: Path) -> Path | None:
    if path == Path("ARCHITECTURE.md"):
        return INDEX
    if path == INDEX or path.name == "AGENTS.md" or not path.is_relative_to("docs") or _plan_record(path):
        return None
    if path != RECORD_INDEX and path.is_relative_to(RECORD_INDEX.parent):
        return RECORD_INDEX
    return INDEX


def _document_path(root: Path, target: Path) -> Path:
    if target.is_dir():
        target = target / "README.md"
    return target.relative_to(root)


def _index_rows(root: Path, path: Path, body: str, indexed: set[Path], errors: list[str]) -> None:
    for line in md.prose_lines(body):
        row = INDEX_ROW.fullmatch(line)
        if not row:
            continue
        target = md.resolve_local_target(root, root / path, row[1])
        if target is None:
            continue
        linked = _document_path(root, target)
        if not (root / linked).is_file():
            errors.append(f"{path}: 색인 대상 문서가 없습니다: {linked}")
        elif _owner(linked) != path:
            errors.append(f"{path}: 색인 위치 오류: {linked}")
        elif linked in indexed:
            errors.append(f"{path}: 문서 색인 중복: {linked}")
        else:
            indexed.add(linked)


def check_documentation(root: Path, policy: dict | None = None) -> dict[str, int]:
    root = root.resolve()
    if policy is None:
        policy = load_policy("documentation", SHAPE)
    errors: list[str] = []
    documents = _inventory(root, policy, errors)
    guides = {}
    links = {}
    indexed = set()
    count = 0
    for path in sorted(documents):
        body = (root / path).read_text(encoding="utf-8")
        if path.name == "CLAUDE.md" or (
            path.name == "AGENTS.md" and path.parent.name in {".omp", ".agents", ".agent"}
        ):
            errors.append(f"{path}: 같은 범위의 AGENTS.md와 경쟁하는 지침입니다")
        if path.name == "AGENTS.md" or path == RULES:
            guides[path] = body
        elif not body.strip():
            errors.append(f"{path}: 빈 문서입니다")
        if path in (INDEX, RECORD_INDEX):
            _index_rows(root, path, body, indexed, errors)
        links[path] = set()
        for target in md.local_links(root, root / path, body, errors):
            count += 1
            linked = _document_path(root, target)
            if linked in documents:
                links[path].add(linked)

    peak = _check_context(guides, policy, errors)
    reachable = {Path("README.md"), *guides}
    pending = list(reachable)
    while pending:
        for linked in links.get(pending.pop(), ()):
            if linked not in reachable:
                reachable.add(linked)
                pending.append(linked)
    for path in sorted(documents):
        if path not in reachable and path.parent != Path(".omp/agents") and not _plan_record(path):
            errors.append(f"진입점에서 도달할 수 없는 문서: {path}")
        owner = _owner(path)
        if owner and path not in indexed:
            errors.append(f"{owner}: 색인 누락: {path}")
    if errors:
        raise ValueError("문서 검증 실패\n" + "\n".join(errors))
    return {"documents": len(documents), "local_links": count, "indexed": len(indexed), "peak_bytes": peak}


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_documentation(args.root)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"Markdown {result['documents']}개, 로컬 링크 {result['local_links']}개, "
        f"색인 {result['indexed']}개, 경로별 지침 최대 {result['peak_bytes']}바이트 확인"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
