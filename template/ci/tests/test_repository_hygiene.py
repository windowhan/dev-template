from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ci.check_repository_hygiene import check_repository_hygiene


class RepositoryHygieneTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def git(self, *arguments: str) -> None:
        subprocess.run(
            ["git", "-C", str(self.root), *arguments],
            check=True,
            capture_output=True,
            text=True,
        )

    def initialize(self) -> None:
        self.git("init", "-q")
        self.git("config", "user.name", "Template Test")
        self.git("config", "user.email", "template@example.invalid")
        (self.root / "tracked.txt").write_text("base\n", encoding="utf-8")
        self.git("add", "tracked.txt")
        self.git("commit", "-qm", "base")

    def test_skips_directory_that_is_not_an_independent_repository(self):
        self.assertEqual(check_repository_hygiene(self.root)["status"], "skipped")

    def test_rejects_tracked_files_that_match_ignore_rules(self):
        self.initialize()
        (self.root / ".gitignore").write_text(".env\nvar/\n*.log\n", encoding="utf-8")
        (self.root / "var").mkdir()
        for name in (".env", "var/state.json", "debug.log"):
            (self.root / name).write_text("local\n", encoding="utf-8")
        self.git("add", ".gitignore")
        self.assertEqual(check_repository_hygiene(self.root)["status"], "checked")
        self.git("add", "-f", ".env", "var/state.json")
        with self.assertRaises(ValueError) as caught:
            check_repository_hygiene(self.root)
        message = str(caught.exception)
        self.assertIn("무시 규칙에 걸리는 파일을 추적하고 있습니다", message)
        self.assertIn(".env, var/state.json", message)
        self.assertNotIn("debug.log", message)

    def test_accepts_tracked_file_excluded_from_ignore_rule(self):
        self.initialize()
        (self.root / ".gitignore").write_text(".env.*\n!.env.example\nvar/*\n!var/.gitkeep\n", encoding="utf-8")
        (self.root / "var").mkdir()
        for name in (".env.example", "var/.gitkeep"):
            (self.root / name).write_text("", encoding="utf-8")
        self.git("add", "-A")
        self.assertEqual(check_repository_hygiene(self.root)["status"], "checked")

    def test_ignore_rules_outside_the_repository_do_not_change_the_verdict(self):
        self.initialize()
        excludes = self.root.parent / (self.root.name + "-global-ignore")
        excludes.write_text("tracked.txt\n", encoding="utf-8")
        self.addCleanup(excludes.unlink)
        self.git("config", "core.excludesFile", str(excludes))
        (self.root / ".git/info").mkdir(exist_ok=True)
        (self.root / ".git/info/exclude").write_text("tracked.txt\n", encoding="utf-8")
        self.assertEqual(check_repository_hygiene(self.root)["status"], "checked")

    def test_accepts_target_ancestor_and_clean_workspace(self):
        self.initialize()
        self.git("tag", "target")
        result = check_repository_hygiene(self.root, "target", workspace=True)
        self.assertEqual(result["status"], "checked")
        self.assertEqual(result["untracked"], 0)

    def test_rejects_stale_branch_and_untracked_files(self):
        self.initialize()
        self.git("branch", "stale")
        (self.root / "tracked.txt").write_text("target\n", encoding="utf-8")
        self.git("commit", "-qam", "target")
        self.git("tag", "target")
        self.git("checkout", "-q", "stale")
        (self.root / "scratch.txt").write_text("not classified\n", encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            check_repository_hygiene(self.root, "target", workspace=True)
        message = str(caught.exception)
        self.assertIn("포함하지 않습니다", message)
        self.assertIn("scratch.txt", message)

    def test_strict_mode_reports_stale_secondary_worktree(self):
        self.initialize()
        self.git("branch", "stale")
        (self.root / "tracked.txt").write_text("target\n", encoding="utf-8")
        self.git("commit", "-qam", "target")
        self.git("tag", "target")
        worktree = TemporaryDirectory()
        self.addCleanup(worktree.cleanup)
        other = Path(worktree.name) / "stale-worktree"
        self.git("worktree", "add", "-q", str(other), "stale")

        with self.assertRaisesRegex(ValueError, "기준 target을 포함하지 않는 worktree"):
            check_repository_hygiene(
                self.root,
                "target",
                strict_all_worktrees=True,
            )


if __name__ == "__main__":
    unittest.main()
