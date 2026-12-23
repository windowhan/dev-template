from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from ci import check_plans as checker
from ci.change_set import ChangeSet
from ci.plan_items import PLANS
from ci.tests.plan_fixtures import (
    ACTIVE, ANSWERED, DONE, FUTURE, ITEM, POLICY, REPLY, RESIGNED, SIGNED, STOPPED, PlanFixture,
    RepositoryFixture, check_plans, question, scan, work,
)


class PlanChangesTest(PlanFixture):
    def test_scope_lists_path_patterns_that_cannot_match_everything(self):
        entry = "- `src/store/**`"
        cases = (
            (entry, "- src/store/**", "'## 변경 범위'에는 '- `경로 패턴`' 줄만 적습니다: - src/store/\\*\\*"),
            (entry, "저장소 코드 전체", "'## 변경 범위'에는 '- `경로 패턴`' 줄만"),
            (entry, "- `**`", "`\\*\\*`: 어느 경로에나 맞는 패턴"),
            (entry, "- `*/**`", "어느 경로에나 맞는 패턴"),
            (entry, "- `**/*`", "어느 경로에나 맞는 패턴"),
            (entry, "- `*/*/*`", "어느 경로에나 맞는 패턴"),
            (entry, "- `{a}/{a}`", "경로 패턴을 해석할 수 없습니다"),
            ("## 변경 범위", "## 반영", "작업 항목은 바꿀 경로를 '## 변경 범위'에"),
        )
        for original, changed, expected in cases:
            with self.subTest(changed=changed):
                path = self.place("active", ACTIVE.replace(original, changed))
                with self.assertRaisesRegex(ValueError, f"{path}: .*{expected}"):
                    check_plans(self.root)
        self.place("active", ACTIVE.replace(entry, entry + " 저장소 어댑터\n- `migrations/0003_*.sql`\n- `**/*.sql`"))
        self.assertEqual(check_plans(self.root)[0].scope, ("src/store/**", "migrations/0003_*.sql", "**/*.sql"))
        (self.root / path).unlink()
        path = self.place("future", question() + "\n## 변경 범위\n\n- `docs/product/**`\n")
        with self.assertRaisesRegex(ValueError, f"{path}: 질문 항목은 답을 옮겨 적을 경로를 '## 반영'에"):
            check_plans(self.root)

    def test_changes_outside_an_approved_scope_need_a_reason(self):
        active = self.place("active", ACTIVE)
        inside = {Path("src/store/db.py"), Path("src/store/sql/a.sql"), Path("docs/guide.md"), Path("README.md"), active}
        self.assertEqual(len(check_plans(self.root, {}, inside)), 1)
        outside, spec = Path("src/api/app.py"), Path("docs/product/REQUIREMENTS.md")
        with self.assertRaises(ValueError) as caught:
            check_plans(self.root, {}, inside | {outside, spec})
        for path in (outside, spec):
            self.assertIn(f"{path}: 승인된 작업의 변경 범위에도", str(caught.exception))
        self.assertIn("(면제 범위: plan)", str(caught.exception))
        report = scan(self.root, {}, inside | {outside, spec}, {outside: "오타 수정"}.get)
        self.assertEqual(report.waived, {outside})
        self.assertEqual(len(report.errors), 1)
        self.assertIn((outside, 0, "계획 없이 바꾼 것으로 기록됨: 오타 수정"), report.decisions)
        self.assertEqual(checker.scan(self.root, {}, {outside, spec}, policy={"coverage": []}).errors, [])

    def test_only_work_approved_or_questions_answered_in_this_change_cover_paths(self):
        code, spec = Path("src/store/db.py"), Path("docs/product/REQUIREMENTS.md")
        halted = work(approval=SIGNED, verdict="중단 2026-01-09", checks=(True, False))
        asked = question(reflect=("docs/product/**",))
        replied = question(answer=SIGNED, reflect=("docs/product/**",))
        cases = (
            (code, "future", FUTURE, None, False),
            (code, "active", ACTIVE, None, True),
            (code, "active", ACTIVE, ("active", ACTIVE), True),
            (code, "completed", DONE, ("active", ACTIVE), True),
            (code, "completed", DONE, None, True),
            (code, "completed", DONE, ("completed", DONE), False),
            (code, "completed", halted, ("active", ACTIVE), True),
            (code, "completed", STOPPED, ("future", FUTURE), False),
            (spec, "active", ACTIVE, None, False),
            (spec, "future", asked, None, False),
            (spec, "completed", replied, ("future", asked), True),
            (spec, "completed", replied, None, True),
            (spec, "completed", replied, ("completed", replied), False),
            (spec, "completed", ANSWERED, ("future", question()), False),
        )
        for changed, stage, body, base, covered in cases:
            with self.subTest(changed=changed, stage=stage, base=base and base[0]):
                path = self.place(stage, body)
                previous = {PLANS / base[0] / ITEM: base[1]} if base else {}
                errors = scan(self.root, previous, {changed}).errors
                self.assertEqual(errors == [], covered, errors)
                (self.root / path).unlink()

    def test_approved_and_answered_content_changes_only_with_a_new_decision(self):
        path = PLANS / "active" / ITEM
        linked = work(approval=SIGNED, checks=(True, False), after="PLAN-0002, PLAN-0003")
        base = {path: linked}
        for number in ("0002", "0003", "0004"):
            asked = question(number, answer=SIGNED)
            base[self.place("completed", asked, f"{number}-asked.md")] = asked
        allowed = (
            linked.replace("- [x] 조건 1\n- [ ] 조건 2", "- [ ] 조건 1\n- [x] 조건 2"),
            linked + "\n## 진행 기록\n\n- 저장소 어댑터를 작성했다.\n",
            linked.replace("- 관련: REQ-001", "- 관련: REQ-002"),
            linked.replace("PLAN-0002, PLAN-0003", "PLAN-0003, PLAN-0004, PLAN-0002"),
        )
        for body in allowed:
            with self.subTest(body=body):
                self.place("active", body)
                self.assertEqual(scan(self.root, base).errors, [])
        rejected = (
            (linked.replace("조건 2", "조건 2와 3"), "'## 완료 조건' 절이 승인 뒤에 바뀌었습니다", "'## 완료 조건' 절"),
            (linked.replace("- [ ] 조건 2", "- [ ] 조건 2\n- [ ] 조건 3"), "'## 완료 조건' 절이 승인", "'## 완료 조건' 절"),
            (linked.replace("- [x] 조건 1\n", ""), "'## 완료 조건' 절이 승인", "'## 완료 조건' 절"),
            (linked.replace("오프라인 조회", "온라인 조회"), "'## 목표' 절이 승인 뒤에", "'## 목표' 절"),
            (linked.replace("- `src/store/**`", "- `src/**`"), "'## 변경 범위' 절이 승인 뒤에", "'## 변경 범위' 절"),
            (linked.replace(", PLAN-0003", ""), "선행의 PLAN-0003 항목이 승인 뒤에 빠졌습니다", "선행에서 뺀 PLAN-0003"),
        )
        for body, expected, noted in rejected:
            with self.subTest(expected=expected):
                self.place("active", body)
                with self.assertRaisesRegex(ValueError, f"{path}: {expected}.*'- 승인:' 줄을 새로 적습니다"):
                    check_plans(self.root, base)
                self.place("active", body.replace(SIGNED, RESIGNED))
                report = scan(self.root, base)
                self.assertEqual(report.errors, [])
                note = f"사용자 승인을 다시 받은 것으로 기록됨: {RESIGNED} (이전: {SIGNED}), 바뀐 곳: {noted}"
                self.assertEqual(report.decisions, [(path, 4, note)])
        (self.root / path).unlink()

        path = PLANS / "completed" / ITEM
        replied = question(answer=SIGNED, reflect=("docs/product/**",))
        base = {path: replied} | {old: body for old, body in base.items() if old.parent.name == "completed"}
        for body, section in (
            (replied.replace(REPLY, "B. 세 번 다시 보낸다."), "답"),
            (replied.replace("- B. 세 번: 성공률이 높다.", "- B. 다섯 번"), "선택지"),
            (replied.replace("docs/product/**", "docs/**"), "반영"),
        ):
            with self.subTest(section=section):
                self.place("completed", body)
                expected = f"{path}: '## {section}' 절이 답변 뒤에 바뀌었습니다.*'- 답변:' 줄을 새로 적습니다"
                with self.assertRaisesRegex(ValueError, expected):
                    check_plans(self.root, base)
                self.place("completed", body.replace(SIGNED, RESIGNED))
                report = scan(self.root, base)
                note = f"사용자 답변을 다시 받은 것으로 기록됨: {RESIGNED} (이전: {SIGNED}), 바뀐 곳: '## {section}' 절"
                self.assertEqual((report.errors, report.decisions), ([], [(path, 3, note)]))

    def test_new_decisions_are_reported_at_the_line_that_records_them(self):
        pending = work(approval=SIGNED)
        path = self.place("active", pending)
        approved = [(path, 4, f"사용자 승인으로 기록됨: {SIGNED}")]
        self.assertEqual(scan(self.root, {PLANS / "future" / ITEM: FUTURE}).decisions, approved)
        self.assertEqual(scan(self.root, {}).decisions, approved)
        self.assertEqual(scan(self.root, {path: pending}).decisions, [])
        self.assertEqual(scan(self.root).decisions, [])
        (self.root / path).unlink()
        path = self.place("completed", ANSWERED)
        answered = [(path, 3, f"사용자 답변으로 기록됨: {SIGNED}")]
        self.assertEqual(scan(self.root, {PLANS / "future" / ITEM: question()}).decisions, answered)
        self.assertEqual(scan(self.root, {path: ANSWERED}).decisions, [])

    def test_report_names_covering_items_and_conditions_checked_in_this_change(self):
        path = self.place("active", ACTIVE)
        base = {path: work(approval=SIGNED, checks=(False, False))}
        code, other = Path("src/store/db.py"), Path("src/api/app.py")
        report = scan(self.root, base, {code, other, Path("docs/guide.md")})
        self.assertEqual(report.planned, {code, other})
        self.assertEqual(report.covering, {path: {code}})
        self.assertEqual(report.claims, {path: ("조건 1",)})
        unsupported = (path, 0, "변경 범위 안의 파일을 바꾸지 않고 충족한 것으로 표시한 조건: 조건 1")
        self.assertNotIn(unsupported, report.decisions)
        self.assertIn(unsupported, scan(self.root, base, {other}).decisions)
        self.assertEqual(scan(self.root, {path: ACTIVE}, {other}).claims, {})
        self.assertEqual(scan(self.root, changed={code}).claims, {})

    def test_announced_decisions_stay_inert_in_terminals_and_actions(self):
        decisions = [
            (PLANS / "active" / ITEM, 4, "사용자 승인으로 기록됨: 2026-01-02 개\n::error::발팀 100%"),
            (Path("src/a,b:c%.py"), 0, "계획 없이 바꾼 것으로 기록됨: 오타\x1b[2K 수정"),
        ]
        for actions, expected in (
            ("true", [
                "::notice file=docs/plans/active/0001-storage.md,line=4::사용자 승인으로 기록됨: "
                "2026-01-02 개 ::error::발팀 100%25",
                "::notice file=src/a%2Cb%3Ac%25.py::계획 없이 바꾼 것으로 기록됨: 오타?[2K 수정",
            ]),
            ("", [
                "결정 기록: docs/plans/active/0001-storage.md: 사용자 승인으로 기록됨: 2026-01-02 개 ::error::발팀 100%",
                "결정 기록: src/a,b:c%.py: 계획 없이 바꾼 것으로 기록됨: 오타?[2K 수정",
            ]),
        ):
            output = StringIO()
            with patch.dict(os.environ, {"GITHUB_ACTIONS": actions}), redirect_stdout(output):
                checker.announce(decisions)
            self.assertEqual(output.getvalue().splitlines(), expected)


class PlanChangesInRepositoryTest(RepositoryFixture):
    def survey(self, base: str, *exempt: str) -> checker.Report:
        return checker.survey(self.root, ChangeSet(self.root, base), list(exempt), POLICY)

    def test_reasons_come_from_the_last_commit_or_the_local_argument_and_history_from_the_base(self):
        path = self.place("active", ACTIVE)
        self.write("src/store/db.py", "ROWS = 1\n")
        unborn = checker.survey(self.root, ChangeSet(self.root), [], POLICY)
        self.assertEqual((unborn.errors, unborn.decisions), ([], []))
        base = self.commit("baseline")
        self.assertEqual((self.survey(base).errors, self.survey(base).decisions), ([], []))
        with self.assertRaisesRegex(ValueError, "면제에는 범위와 구체적인 사유"):
            self.survey(base, "plan")

        self.write("src/store/db.py", "ROWS = 2\n")
        self.write("src/api/app.py", "PORT = 1\n")
        self.assertRegex(self.survey(base).errors[0], r"^src/api/app\.py: 승인된 작업의 변경 범위에도")
        report = self.survey(base, "plan=오타 수정", "product=문서 영향 검사가 보는 사유")
        self.assertEqual((report.errors, report.waived), ([], {Path("src/api/app.py")}))

        self.commit("typo\n\nDocs-Exempt: plan=커밋에 남긴 사유")
        report = self.survey(base)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.decisions, [(Path("src/api/app.py"), 0, "계획 없이 바꾼 것으로 기록됨: 커밋에 남긴 사유")])
        self.assertEqual(self.survey(base, "plan=이미 커밋한 변경").errors, ["적용되지 않은 로컬 면제: plan"])

        self.place("active", ACTIVE.replace("- `src/store/**`", "- `src/**`"))
        self.assertRegex(self.survey(base).errors[0], f"^{path}: '## 변경 범위' 절이 승인 뒤에 바뀌었습니다")
        (self.root / path).unlink()
        self.assertIn(f"{path}: PLAN-0001 항목이 사라졌습니다", self.survey(base).errors[0])


if __name__ == "__main__":
    unittest.main()
