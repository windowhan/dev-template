"""문서 검사에 필요한 기준 커밋, 작업 트리 변경과 경로별 면제 근거를 읽는다."""

from __future__ import annotations

from collections.abc import Iterator
import os
from pathlib import Path
import re
import subprocess


def _git(root: Path, *args: str, optional: bool = False) -> bytes:
    try:
        result = subprocess.run(
            ["git", "--literal-pathspecs", *args], cwd=root, capture_output=True,
        )
    except OSError as error:
        raise ValueError(f"Git 실행 실패: {error}") from error
    if optional and result.returncode == 1:
        return b""
    if result.returncode:
        detail = result.stderr.decode(errors="replace").strip()
        raise ValueError(f"git {args[0]} 실패: {detail}")
    return result.stdout


def _independent(root: Path) -> bool:
    if not (root / ".git").exists():
        return False
    top = _git(root, "rev-parse", "--show-toplevel").removesuffix(b"\n")
    return Path(os.fsdecode(top)).resolve() == root


def _commit(root: Path, ref: str) -> str | None:
    revision = _git(
        root, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}",
        optional=True,
    ).strip()
    if not revision:
        return None
    if not re.fullmatch(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?", revision):
        raise ValueError(f"기준 커밋이 아닙니다: {ref}")
    return revision.decode()


def first_push_base(root: Path, default_branch: str) -> str | None:
    """새 브랜치는 분기점부터, 최초 푸시는 첫 부모 이력의 첫 커밋 다음부터 검사한다."""
    root = root.resolve()
    if not _independent(root) or not (head := _commit(root, "HEAD")):
        return None
    upstream = _commit(root, f"refs/remotes/origin/{default_branch}") if default_branch else None
    if upstream and upstream != head:
        common = _git(root, "merge-base", upstream, head, optional=True).decode().strip()
        if common and common != head:
            return common
    first = _git(root, "rev-list", "--first-parent", "--max-parents=0", head).decode().strip()
    return first if first != head else None


class ChangeSet:
    def __init__(self, root: Path, base: str | None = None):
        self.root = root.resolve()
        self.base: str | None = None
        self._head: str | None = None
        self.paths: set[Path] = set()
        self.structural: set[Path] = set()
        self.dirty: set[Path] = set()
        if not _independent(self.root):
            if base is not None:
                raise ValueError(f"독립 Git 저장소가 아닙니다: {self.root}")
            return

        self._head = _commit(self.root, "HEAD")
        self.base = self._head if base is None else _commit(self.root, base)
        if base is not None and self.base is None:
            raise ValueError(f"기준 커밋을 찾을 수 없습니다: {base}")

        if self.base is None:
            return

        untracked = self._names("ls-files", "--others", "--exclude-standard", "-z")
        if self._head and self.base != self._head:
            self.dirty = self._names("diff", "--no-renames", "--name-only", "-z", self._head, "--")
            self.dirty.update(untracked)

        # 이름 변경은 삭제와 추가로 분리해 이전 경계와 새 경계를 모두 검사한다.
        records = _git(self.root, "diff", "--no-renames", "--name-status", "-z", self.base, "--")
        fields = iter(records.split(b"\0"))
        self.paths = untracked.copy()
        self.structural = untracked
        for status, name in zip(fields, fields):
            path = Path(os.fsdecode(name))
            self.paths.add(path)
            if status in (b"A", b"D"):
                self.structural.add(path)
        if not self._head or self.base == self._head:
            self.dirty = self.paths

    def _names(self, *args: str) -> set[Path]:
        return {Path(os.fsdecode(name)) for name in _git(self.root, *args).split(b"\0") if name}

    def _blobs(self, path: Path) -> Iterator[tuple[Path, str]]:
        if self.base is None:
            return
        entries = _git(self.root, "ls-tree", "-rz", self.base, "--", path.as_posix())
        for entry in entries.split(b"\0"):
            if entry:
                header, name = entry.split(b"\t", 1)
                _, kind, oid = header.split()
                if kind == b"blob":
                    yield Path(os.fsdecode(name)), oid.decode()

    def old_text(self, path: Path, errors: str = "strict") -> str | None:
        for name, oid in self._blobs(path):
            if name == path:
                return _git(self.root, "cat-file", "blob", oid).decode(errors=errors)
        return None

    def previous_adrs(self) -> dict[Path, str]:
        directory = Path("docs/decisions")
        return {
            path: _git(self.root, "cat-file", "blob", oid).decode()
            for path, oid in self._blobs(directory)
            if path.suffix == ".md" and path != directory / "README.md"
        }

    def diff(self, path: Path) -> str:
        """기준부터 작업 트리까지 한 파일의 통합 diff. 추적 전인 새 파일은 빈 문자열이다."""
        if self.base is None:
            return ""
        # --text: 변경에 포함된 .gitattributes가 diff를 숨기지 못한다.
        return _git(
            self.root, "diff", "--no-renames", "--no-color", "--no-ext-diff", "--no-textconv",
            "--text", "--no-prefix", self.base, "--", path.as_posix(),
        ).decode(errors="replace")

    def trailers(self, path: Path) -> list[str]:
        if not self.base or not self._head or self.base == self._head or path in self.dirty:
            return []
        # 병합 커밋(PR의 merge ref 포함)은 작성자의 면제 근거가 아니므로 건너뛴다.
        values = _git(
            self.root, "log", "-1", "--no-merges",
            "--format=format:%(trailers:key=Docs-Exempt,valueonly,unfold)",
            f"{self.base}..{self._head}", "--", path.as_posix(),
        )
        return values.decode().splitlines()
