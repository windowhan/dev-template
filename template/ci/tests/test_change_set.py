"""격리한 Git 이력에서 문서 변경 범위와 면제 근거를 검증한다."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ci.change_set import ChangeSet, push_base


class ChangeSetTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "fixture repo"
        self.root.mkdir()
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")

    def git(self, *args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def write(self, name: str, body: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def test_no_implicit_parent_repository_or_invalid_base(self):
        self.write("nested/file", "one")
        unborn = ChangeSet(self.root)
        self.assertIsNone(unborn.base)
        self.assertEqual(unborn.paths, set())
        with self.assertRaises(ValueError):
            ChangeSet(self.root, "HEAD")
        self.commit("initial")
        nested = self.root / "nested"
        self.assertIsNone(ChangeSet(nested).base)
        with self.assertRaises(ValueError):
            ChangeSet(nested, "HEAD")
        for ref in ("missing", "--all", "^HEAD", "HEAD^{tree}"):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                ChangeSet(self.root, ref)

    def test_worktree_includes_both_sides_of_moves_and_nonignored_files(self):
        self.write(".gitignore", "*.ignored\n")
        for name in ("old", "deleted", "staged", "unstaged", "restored"):
            self.write(name, name)
        head = self.commit("initial")
        self.git("mv", "old", "new name")
        self.write("staged", "changed")
        self.write("restored", "staged change")
        self.git("add", "staged", "restored")
        self.write("restored", "restored")
        self.write("unstaged", "changed")
        (self.root / "deleted").unlink()
        self.write("dir/새 파일\n.txt", "new")
        self.write("skip.ignored", "ignored")
        changes = ChangeSet(self.root)
        structure = {Path(name) for name in ("old", "new name", "deleted", "dir/새 파일\n.txt")}
        self.assertEqual(changes.base, head)
        self.assertEqual(changes.structural, structure)
        self.assertEqual(changes.paths, structure | {Path("staged"), Path("unstaged")})
        self.assertEqual(changes.dirty, changes.paths)
        self.assertRegex(changes.diff(Path("staged")), r"(?s)-staged\n.*\+changed")
        self.assertIn("-deleted", changes.diff(Path("deleted")))
        self.assertEqual(changes.diff(Path("dir/새 파일\n.txt")), "")

    def test_base_documents_are_literal_and_include_deleted_nested_adrs(self):
        first = Path("docs/decisions/[1].md")
        second = Path("docs/decisions/archive/1.md")
        self.write(str(first), "결정\n")
        self.write(str(second), "old\n")
        self.write("docs/decisions/README.md", "index")
        self.write("docs/decisions/archive/extra.txt", "other")
        self.commit("initial")
        (self.root / second).unlink()
        self.write(str(first), "new")
        self.write("docs/decisions/2.md", "added")
        self.commit("update")
        changes = ChangeSet(self.root, "HEAD~1")
        self.assertEqual(changes.previous_adrs(), {first: "결정\n", second: "old\n"})
        self.assertEqual(changes.old_text(first), "결정\n")
        self.assertIsNone(changes.old_text(Path("docs/decisions/2.md")))
        self.assertEqual(changes.structural, {second, Path("docs/decisions/2.md")})
        self.assertEqual(changes.dirty, set())

    def test_only_last_path_commit_in_range_can_exempt_clean_changes(self):
        self.write("outside", "old")
        base = self.commit("initial\n\nDocs-Exempt: product=outside range")
        self.write("[a]", "one")
        self.write("other", "one")
        self.commit("change\n\nDocs-Exempt: product=사유 하나\nOther: skip\nDocs-Exempt: ci=reason")
        self.write("other", "two")
        self.write("a", "two")
        self.commit("again\n\n본문에서 Docs-Exempt: product=줄 머리가 아닌 언급은 선언이 아니다")
        changes = ChangeSet(self.root, base)
        self.assertEqual(changes.exempt_lines(Path("[a]")), ["product=사유 하나", "ci=reason"])
        self.assertEqual(changes.exempt_lines(Path("other")), [])
        self.assertEqual(changes.exempt_lines(Path("outside")), [])
        self.write("[a]", "dirty")
        self.write("extra", "untracked")
        changes = ChangeSet(self.root, base)
        self.assertEqual(changes.dirty, {Path("[a]"), Path("extra")})
        self.assertEqual(changes.exempt_lines(Path("[a]")), [])

    def test_exemptions_survive_the_messages_github_writes_for_squash_merges(self):
        self.write("file", "one")
        base = self.commit("initial")
        self.write("file", "two")
        # 커밋 하나짜리 PR: Co-authored-by 문단이 뒤에 붙어 사유가 Git trailer 블록 밖으로 밀려난다.
        self.commit("정리 (#4)\n\nDocs-Exempt: product=동작 동일\n\nCo-authored-by: Test <test@example.invalid>")
        self.assertEqual(ChangeSet(self.root, base).exempt_lines(Path("file")), ["product=동작 동일"])
        self.write("file", "three")
        # 커밋 여러 개짜리 PR: 커밋 메시지를 목록으로 이어 붙인다.
        self.commit(
            "PR 제목 (#7)\n\n* 첫 변경\n\n설명\n\nDocs-Exempt: product=첫 사유\n\n* 둘째 변경\n\n"
            "Docs-Exempt: ci=둘째 사유\n\n---------\n\nCo-authored-by: Test <test@example.invalid>"
        )
        self.assertEqual(
            ChangeSet(self.root, base).exempt_lines(Path("file")), ["product=첫 사유", "ci=둘째 사유"],
        )

    def test_merge_commit_does_not_hide_the_exemption_of_the_merged_change(self):
        self.write("file", "one\n" + "middle\n" * 8 + "ten\n")
        self.commit("initial")
        self.git("checkout", "-qb", "feature")
        self.write("file", "ONE\n" + "middle\n" * 8 + "ten\n")
        self.commit("feature\n\nDocs-Exempt: product=같은 동작")
        self.git("checkout", "-q", "main")
        self.write("file", "one\n" + "middle\n" * 8 + "TEN\n")
        base = self.commit("base moved")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "feature")
        self.assertEqual(ChangeSet(self.root, base).exempt_lines(Path("file")), ["product=같은 동작"])

    def test_push_without_a_usable_previous_commit_is_compared_from_the_fork_point(self):
        new_ref = "0" * 40
        self.write("file", "one")
        first = self.commit("initial")
        self.assertEqual(push_base(self.root, new_ref, "main"), first)
        self.write("file", "two")
        second = self.commit("default branch tip")
        self.git("update-ref", "refs/remotes/origin/main", second)
        # 기본 브랜치 자체의 최초 푸시는 분기점이 없어 첫 커밋 이후를 검사한다.
        self.assertEqual(push_base(self.root, new_ref, "main"), first)
        # 이미 기본 브랜치에 있는 커밋을 가리키는 태그(분리된 HEAD)와 새 브랜치에는 비교할 변경이 없다.
        self.git("checkout", "-q", "--detach")
        self.assertEqual(push_base(self.root, new_ref, "main"), second)
        self.git("checkout", "-qb", "feature")
        self.assertEqual(push_base(self.root, new_ref, "main"), second)
        self.write("file", "three")
        third = self.commit("feature")
        self.assertEqual(push_base(self.root, new_ref, "main"), second)
        # 직전 커밋이 남아 있으면 그대로 쓰고, 강제 푸시로 사라졌으면 분기점으로 돌아간다.
        self.assertEqual(push_base(self.root, third, "main"), third)
        self.assertEqual(push_base(self.root, "1" * 40, "main"), second)


if __name__ == "__main__":
    unittest.main()
