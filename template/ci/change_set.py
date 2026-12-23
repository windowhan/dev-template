from __future__ import annotations

from collections.abc import Iterator
import os
from pathlib import Path
import re
import subprocess

EXEMPT_LINE = re.compile(r"^Docs-Exempt:[ \t]*(.*)$", re.IGNORECASE | re.MULTILINE)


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


def push_base(root: Path, before: str, default_branch: str) -> str | None:
    root = root.resolve()
    independent = _independent(root)
    if before.strip("0") and (not independent or _commit(root, before)):
        return before
    if not independent or not (head := _commit(root, "HEAD")):
        return None
    upstream = _commit(root, f"refs/remotes/origin/{default_branch}") if default_branch else None
    branch = _git(root, "symbolic-ref", "--quiet", "--short", "HEAD", optional=True).decode().strip()
    if upstream and branch != default_branch:
        common = _git(root, "merge-base", upstream, head, optional=True).decode().strip()
        if common:
            return common
    return _git(root, "rev-list", "--first-parent", "--max-parents=0", head).decode().strip()


def project_files(root: Path) -> set[Path] | None:
    root = root.resolve()
    if not _independent(root):
        return None
    listed = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return {Path(os.fsdecode(name)) for name in listed.split(b"\0") if name}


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

    def base_documents(self, directory: Path) -> dict[Path, str]:
        return {
            path: _git(self.root, "cat-file", "blob", oid).decode()
            for path, oid in self._blobs(directory) if path.suffix == ".md"
        }

    def previous_adrs(self) -> dict[Path, str]:
        directory = Path("docs/decisions")
        documents = self.base_documents(directory)
        documents.pop(directory / "README.md", None)
        return documents

    def diff(self, path: Path) -> str:
        if self.base is None:
            return ""
        return _git(
            self.root, "diff", "--no-renames", "--no-color", "--no-ext-diff", "--no-textconv",
            "--text", "--no-prefix", self.base, "--", path.as_posix(),
        ).decode(errors="replace")

    def exempt_lines(self, path: Path) -> list[str]:
        if not self.base or not self._head or self.base == self._head or path in self.dirty:
            return []
        message = _git(
            self.root, "log", "-1", "--no-merges", "--format=format:%B",
            f"{self.base}..{self._head}", "--", path.as_posix(),
        ).decode(errors="replace")
        return [value.strip() for value in EXEMPT_LINE.findall(message)]
