"""ADR 양식, 대체 사슬과 기준 시점 이후의 원문 보호를 검증한다."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci.check_adr import approved_before, check_adr


DIRECTORY = Path("docs/decisions")
FIRST = DIRECTORY / "0001-old.md"
SECOND = DIRECTORY / "0002-new.md"
THIRD = DIRECTORY / "0003-next-choice.md"


def adr(path=FIRST, status="승인", *, replaces=None, successor=None):
    body = f"## ADR-{path.name[:4]} 저장소 선택\n\n- 상태: {status}\n- 날짜: 2024-02-29\n- 결정자: 개발팀\n"
    for key, target in (("대체 대상", replaces), ("후속 결정", successor)):
        if target:
            body += f"- {key}: [ADR-{target.name[:4]}]({target.name})\n"
    return body + """
### 맥락
오프라인 접근이 필요하다.
### 비교한 대안
파일과 SQLite를 비교했다.
### 결정
SQLite를 사용한다.
### 결과
[운영 절차](../guide.md)를 따른다.
"""


class AdrTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, path, body):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(body, encoding="utf-8")

    def test_filename_location_and_unique_positive_number(self):
        self.write(FIRST, adr())
        for name in ("0000-zero.md", "001-old.md", "0002-A.md", "0002-a--b.md", "sub/0002-a.md", "0001-copy.md"):
            with self.subTest(name=name):
                path = DIRECTORY / name
                self.write(path, adr(path))
                with self.assertRaises(ValueError) as caught:
                    check_adr(self.root)
                self.assertIn(str(path), str(caught.exception))
                (self.root / path).unlink()

    def test_invalid_or_missing_fields_and_sections(self):
        for original, invalid, reason in (
            ("ADR-0001", "ADR-0002", "제목"),
            ("저장소 선택", "", "제목"),
            ("- 상태: 승인", "- 상태: 취소", "상태"),
            ("- 상태: 승인", "- 상태: 승인\n- 상태: 제안", "상태"),
            ("- 상태: 승인", "```\n- 상태: 승인\n```", "상태"),
            ("2024-02-29", "2023-02-29", "날짜"),
            ("2024-02-29", "20240229", "날짜"),
            ("개발팀", "   ", "결정자"),
            ("### 맥락", "### 배경", "맥락"),
            ("파일과 SQLite를 비교했다.", "   ", "비교한 대안"),
            ("SQLite를 사용한다.", "", "### 결정"),
            ("### 결과", "### 결과\n### 결과", "결과"),
        ):
            with self.subTest(invalid=invalid):
                self.write(FIRST, adr().replace(original, invalid))
                with self.assertRaisesRegex(ValueError, reason):
                    check_adr(self.root)

    def test_proposal_can_be_edited_and_approved(self):
        self.write(DIRECTORY / "README.md", "## ADR-NNNN 양식")
        proposal = adr(status="제안")
        edited = proposal.replace("개발팀", "플랫폼팀")
        self.write(FIRST, edited)
        self.assertEqual(check_adr(self.root, {FIRST: proposal}), set())
        self.write(FIRST, adr())
        self.assertEqual(check_adr(self.root, {FIRST: edited}), {FIRST})
        self.assertFalse(approved_before(edited + "```\n- 상태: 승인\n```"))
        self.assertTrue(approved_before(adr()))

    def test_approved_records_can_be_superseded_in_a_chain(self):
        old = adr(status="대체됨", successor=SECOND)
        self.write(FIRST, old)
        self.write(SECOND, adr(SECOND, replaces=FIRST))
        self.assertEqual(check_adr(self.root, {FIRST: adr()}), {SECOND})
        self.write(SECOND, adr(SECOND, "대체됨", replaces=FIRST, successor=THIRD))
        self.write(THIRD, adr(THIRD, replaces=SECOND))
        previous = {FIRST: old, SECOND: adr(SECOND, replaces=FIRST)}
        self.assertEqual(check_adr(self.root, previous), {THIRD})

    def test_requires_reciprocal_links_with_matching_numbers_and_status(self):
        old = adr(status="대체됨", successor=SECOND)
        new = adr(SECOND, replaces=FIRST)
        for first, second, reason in (
            (adr(status="대체됨"), new, "후속 결정"),
            (adr(successor=SECOND), new, "후속 결정"),
            (old, adr(SECOND), "대체 대상"),
            (adr(), new, "후속 결정"),
            (old, new.replace("[ADR-0001]", "[ADR-0003]"), "대체 대상"),
            (old, new.replace("0001-old.md", "0001-missing.md"), "대체 대상"),
            (old, adr(SECOND, "제안", replaces=FIRST), "제안"),
        ):
            with self.subTest(first=first, second=second):
                self.write(FIRST, first)
                self.write(SECOND, second)
                with self.assertRaisesRegex(ValueError, reason):
                    check_adr(self.root)

    def test_rejects_self_reference_and_reciprocal_cycles(self):
        self.write(FIRST, adr(FIRST, "대체됨", replaces=FIRST, successor=FIRST))
        with self.assertRaisesRegex(ValueError, "순환"):
            check_adr(self.root)
        self.write(FIRST, adr(FIRST, "대체됨", replaces=SECOND, successor=SECOND))
        self.write(SECOND, adr(SECOND, "대체됨", replaces=FIRST, successor=FIRST))
        with self.assertRaisesRegex(ValueError, "순환"):
            check_adr(self.root)

    def test_cannot_remove_or_rename_even_a_proposal(self):
        previous = {FIRST: adr(status="제안")}
        with self.assertRaisesRegex(ValueError, "0001-old"):
            check_adr(self.root, previous)
        self.write(DIRECTORY / "0001-renamed.md", previous[FIRST])
        with self.assertRaisesRegex(ValueError, "0001-old"):
            check_adr(self.root, previous)

    def test_cannot_regress_or_rewrite_a_decision_during_or_after_replacement(self):
        self.write(FIRST, adr(status="제안"))
        with self.assertRaisesRegex(ValueError, "상태"):
            check_adr(self.root, {FIRST: adr()})
        old = adr(status="대체됨", successor=SECOND)
        new = adr(SECOND, replaces=FIRST)
        self.write(SECOND, new)
        self.write(FIRST, old.replace("SQLite", "JSON"))
        with self.assertRaisesRegex(ValueError, "원문"):
            check_adr(self.root, {FIRST: adr()})
        previous = {FIRST: old, SECOND: new}
        with self.assertRaisesRegex(ValueError, "원문"):
            check_adr(self.root, previous)
        self.write(FIRST, adr())
        with self.assertRaisesRegex(ValueError, "상태"):
            check_adr(self.root, previous)

    def test_local_link_repair_preserves_label_and_literal_code(self):
        body = adr() + "\n```md\n[예시](old.md)\n```\n"
        previous = {FIRST: body}
        repaired = body.replace("../guide.md", "../manual.md")
        self.write(FIRST, repaired)
        self.assertEqual(check_adr(self.root, previous), {FIRST})
        for changed in (repaired.replace("운영 절차", "새 규칙"), repaired.replace("old.md", "new.md")):
            self.write(FIRST, changed)
            with self.assertRaisesRegex(ValueError, "원문"):
                check_adr(self.root, previous)


if __name__ == "__main__":
    unittest.main()
