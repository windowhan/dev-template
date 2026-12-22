import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ci.check_plans import PLANS, board, check_plans


APPROVED = "2026-01-02 개발팀"
REASON = "조회 테스트가 통과했다."


def item(number="0001", *, approval="", verdict="", checks=(False,)):
    lines = [f"# PLAN-{number} 저장소 선택", "", "- 관련: REQ-001"]
    if approval:
        lines.append(f"- 승인: {approval}")
    if verdict:
        lines.append(f"- 판정: {verdict}")
    lines += ["", "## 목표", "", "오프라인 조회에 쓸 저장소를 고른다.", "", "## 완료 조건", ""]
    lines += [f"- [{'x' if done else ' '}] 조건 {index}" for index, done in enumerate(checks, 1)]
    if verdict:
        lines += ["", "## 최종 판정", "", REASON]
    return "\n".join(lines) + "\n"


FUTURE = item()
ACTIVE = item(approval=APPROVED, checks=(True, False))
DONE = item(approval=APPROVED, verdict="완료 2026-01-09", checks=(True, True))
STOPPED = item(verdict="중단 2026-01-09")


class PlansTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch("ci.check_markdown_links.walk_excludes", return_value=frozenset({".git"})))
        self.write("docs/plans/AGENTS.md", "- Move items between folders.\n")
        for stage in ("future", "active", "completed"):
            self.write(f"docs/plans/{stage}/README.md", f"# {stage}\n")

    def write(self, name: str, body: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def place(self, stage: str, body: str, name: str = "0001-storage.md") -> Path:
        path = PLANS / stage / name
        self.write(str(path), body)
        return path

    def test_each_folder_accepts_only_items_that_meet_its_conditions(self):
        cases = (
            ("future", FUTURE, None),
            ("future", item(checks=()), None),
            ("future", item(approval=APPROVED), "승인을 적은 항목은 active/로"),
            ("future", STOPPED, "판정을 적은 항목은 completed/로"),
            ("active", ACTIVE, None),
            ("active", FUTURE, "active/에는 '- 승인"),
            ("active", item(approval=APPROVED, checks=()), "조건'을 하나 이상"),
            ("active", item(approval=APPROVED, checks=(True, True)), "모두 충족했습니다"),
            ("active", DONE, "판정을 적은 항목은 completed/로"),
            ("completed", DONE, None),
            ("completed", STOPPED, None),
            ("completed", item(approval=APPROVED, verdict="중단 2026-01-09", checks=(True, False)), None),
            ("completed", ACTIVE, "completed/에는 '- 판정"),
            ("completed", item(approval=APPROVED, verdict="완료 2026-01-09", checks=(True, False)), "모두 체크"),
            ("completed", item(approval=APPROVED, verdict="완료 2026-01-09", checks=()), "모두 체크"),
            ("completed", item(verdict="완료 2026-01-09", checks=(True,)), "승인 줄이 필요"),
            ("completed", DONE.replace(REASON, ""), "'## 최종 판정'에"),
        )
        for stage, body, expected in cases:
            with self.subTest(stage=stage, expected=expected):
                path = self.place(stage, body)
                if expected is None:
                    self.assertEqual([plan.stage for plan in check_plans(self.root)], [stage])
                else:
                    with self.assertRaisesRegex(ValueError, f"{path}: .*{expected}"):
                        check_plans(self.root)
                (self.root / path).unlink()

    def test_item_is_one_titled_document_whose_state_is_only_its_folder(self):
        title = "# PLAN-0001 저장소 선택"
        cases = (
            (title, "# PLAN-0002 저장소 선택", "첫 줄은 '# PLAN-0001 제목'"),
            (title, "# PLAN-0001", "첫 줄은"),
            (title, "머리말\n\n" + title, "첫 줄은"),
            ("## 완료 조건", "# PLAN-0002 다른 일\n\n## 완료 조건", "항목 하나만"),
            ("- 관련: REQ-001", "- 상태: 진행 중", "상태는 폴더가"),
            ("## 완료 조건", "## 완료 조건\n\n- 상태: 승인 대기", "상태는 폴더가"),
            (f"- 승인: {APPROVED}", f"- 승인: {APPROVED}\n- 승인: {APPROVED}", "'- 승인:' 줄은 제목 아래에 한 번만"),
            ("## 완료 조건", "## 완료 조건\n\n- 판정: 완료 2026-01-09", "'- 판정:' 줄은 제목 아래에 한 번만"),
            (APPROVED, "2026-01-02", "승인은"),
            (APPROVED, "2026-02-30 개발팀", "승인은"),
            (APPROVED, "개발팀 2026-01-02", "승인은"),
            ("오프라인 조회에 쓸 저장소를 고른다.", "", "'## 목표'에"),
            ("## 목표", "## 배경", "'## 목표'에"),
            ("## 완료 조건", "## 목표\n\n다른 목표.\n\n## 완료 조건", "'## 목표' 절이 중복"),
        )
        for original, changed, expected in cases:
            with self.subTest(changed=changed):
                path = self.place("active", ACTIVE.replace(original, changed))
                with self.assertRaisesRegex(ValueError, f"{path}: .*{expected}"):
                    check_plans(self.root)
        (self.root / path).unlink()
        for changed in ("성공 2026-01-09", "완료", "완료 2026-13-01", "2026-01-09 완료"):
            with self.subTest(changed=changed):
                path = self.place("completed", DONE.replace("완료 2026-01-09", changed))
                with self.assertRaisesRegex(ValueError, f"{path}: 판정은"):
                    check_plans(self.root)
        (self.root / path).unlink()
        example = "\n## 메모\n\n```markdown\n# PLAN-0009 예시\n- 상태: 진행 중\n- 판정: 완료 2026-01-09\n```\n"
        self.place("active", ACTIVE + example)
        self.assertEqual(len(check_plans(self.root)), 1)

    def test_only_stage_guides_and_numbered_items_live_under_plans(self):
        self.place("future", FUTURE)
        for name in (
            "TODO.md", "README.md", "backlog/0002-cache.md", "future/notes.md", "future/sub/0002-cache.md",
            "active/0000-zero.md", "active/002-cache.md", "active/0002-Cache.md", "active/0002-a--b.md",
            "active/2026-12-22-cache.md", "completed/result.json",
        ):
            with self.subTest(name=name):
                path = PLANS / name
                self.write(str(path), item("0002", approval=APPROVED))
                with self.assertRaisesRegex(ValueError, f"{path}: docs/plans/에는"):
                    check_plans(self.root)
                (self.root / path).unlink()
        (self.root / PLANS / "future/README.md").unlink()
        with self.assertRaisesRegex(ValueError, "필수 문서 누락: docs/plans/future/README.md"):
            check_plans(self.root)

    def test_number_follows_one_item_across_folders_and_history(self):
        future, active, completed = (PLANS / stage / "0001-storage.md" for stage in ("future", "active", "completed"))
        legacy = {PLANS / "TODO.md", PLANS / "future/q-01-storage.md", PLANS / "future/README.md"}
        moves = (
            (future, "active", ACTIVE, "0001-storage.md"),
            (active, "future", FUTURE, "0001-storage.md"),
            (active, "completed", DONE, "0001-storage.md"),
            (future, "completed", STOPPED, "0001-storage.md"),
            (completed, "completed", DONE, "0001-storage.md"),
            (future, "future", FUTURE, "0001-store-choice.md"),
        )
        for old, stage, body, name in moves:
            with self.subTest(old=old, stage=stage, name=name):
                path = self.place(stage, body, name)
                self.assertEqual(len(check_plans(self.root, {old, *legacy})), 1)
                (self.root / path).unlink()

        self.place("active", ACTIVE)
        copied = self.place("future", FUTURE)
        with self.assertRaisesRegex(ValueError, f"{copied}: PLAN-0001 번호가 {active}와 겹칩니다"):
            check_plans(self.root, {future})
        (self.root / copied).unlink()
        with self.assertRaisesRegex(ValueError, f"{active}: completed/에 있던 항목은 꺼낼 수 없습니다"):
            check_plans(self.root, {completed})
        (self.root / active).unlink()
        self.place("active", item("0002", approval=APPROVED), "0002-storage-scaffold.md")
        with self.assertRaisesRegex(ValueError, f"{future}: PLAN-0001 항목이 사라졌습니다"):
            check_plans(self.root, {future})

    def test_mentions_must_name_existing_items(self):
        self.place("future", FUTURE)
        note = "docs/product/REQUIREMENTS.md"
        self.write(note, "선행 결정은 PLAN-0001을 따른다. 형식은 PLAN-NNNN이다.\n```\nPLAN-0007\n```\n")
        self.assertEqual(len(check_plans(self.root)), 1)
        self.write(note, "PLAN-0002와 `PLAN-0003`에 달려 있다. XPLAN-0004와 PLAN-00051은 번호가 아니다.\n")
        with self.assertRaises(ValueError) as caught:
            check_plans(self.root)
        message = str(caught.exception)
        for number in ("0002", "0003"):
            self.assertIn(f"{note}: PLAN-{number} 항목이 없습니다", message)
        for number in ("0004", "0005"):
            self.assertNotIn(f"PLAN-{number}", message)

    def test_git_repository_listing_skips_ignored_files_but_not_untracked_ones(self):
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.write(".gitignore", ".DS_Store\n")
        self.write("docs/plans/future/.DS_Store", "local")
        self.place("future", FUTURE)
        self.assertEqual(len(check_plans(self.root)), 1)
        self.write("docs/plans/future/notes.txt", "local")
        with self.assertRaisesRegex(ValueError, "docs/plans/future/notes.txt: docs/plans/에는"):
            check_plans(self.root)

    def test_board_orders_by_folder_and_reports_progress_and_next_number(self):
        self.place("completed", item("0003", verdict="중단 2026-01-09"), "0003-cache.md")
        self.place("active", ACTIVE)
        self.place("future", item("0012", checks=()), "0012-export.md")
        self.assertEqual(board(check_plans(self.root)), [
            "future    PLAN-0012 저장소 선택",
            "active    PLAN-0001 저장소 선택 (조건 1/2)",
            "completed PLAN-0003 저장소 선택 (중단)",
            "다음 번호: 0013",
        ])
        self.assertEqual(board([]), ["다음 번호: 0001"])


if __name__ == "__main__":
    unittest.main()
