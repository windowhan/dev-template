"""실제 Git diff에서 담당 원문과 승인·면제 근거의 유효 범위를 확인한다."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ci.change_set import ChangeSet
from ci.check_doc_impact import check_impact


PROPOSAL = """## ADR-0001 로컬 저장소

- 상태: 제안
- 날짜: 2026-01-02
- 결정자: 플랫폼 팀

### 맥락
오프라인 조회가 필요하다.
### 비교한 대안
원격 호출은 연결이 필요하고 파일은 동시 쓰기가 어렵다.
### 결정
로컬 SQLite를 사용한다.
### 결과
백업 과정에서 WAL도 보존해야 한다.
"""


class DocImpactTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.git("init", "-q")
        self.git("config", "user.name", "Template Test")
        self.git("config", "user.email", "template@example.invalid")
        self.write("app.py", "value = 1\n")
        self.write("ARCHITECTURE.md", "Single process.\n")
        self.write("docs/product/REQUIREMENTS.md", "Return one.\n")
        self.write("docs/decisions/README.md", "# Decisions\n")
        self.write("docs/decisions/0001-store.md", PROPOSAL)
        self.commit("baseline")
        self.git("tag", "baseline")

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, name: str, body: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def check(self, *exempt: str) -> dict[str, int]:
        return check_impact(self.root, ChangeSet(self.root, "baseline"), list(exempt))

    def test_only_the_changed_owner_counts_not_logs_comments_or_deletions(self):
        self.write("app.py", "value = 2\n")
        self.write("docs/plans/active/work.md", "Now returns two.\n")
        self.write("docs/product/REQUIREMENTS.md", "Return   one.\n<!-- now two -->\n")
        with self.assertRaisesRegex(ValueError, "app.py: docs/product/REQUIREMENTS.md"):
            self.check()
        (self.root / "docs/product/REQUIREMENTS.md").unlink()
        with self.assertRaisesRegex(ValueError, "product"):
            self.check()
        self.write("docs/product/REQUIREMENTS.md", "Return two.\n")
        self.assertEqual(self.check()["waived"], 0)

    def test_new_code_needs_structure_and_new_decision_or_scoped_reasons(self):
        self.write("storage.py", "import sqlite3\n")
        with self.assertRaisesRegex(ValueError, "architecture"):
            self.check("product=기존 캐시를 디스크로 이전")
        self.write("ARCHITECTURE.md", "Read from SQLite.\n")
        with self.assertRaisesRegex(ValueError, "새 ADR 승인"):
            self.check("product=기존 캐시를 디스크로 이전")
        self.assertEqual(self.check("product=계약 유지", "adr=기존 결정의 경로 정정")["waived"], 2)
        self.write("docs/decisions/0001-store.md", PROPOSAL.replace("상태: 제안", "상태: 승인"))
        result = self.check("product=사용자 응답은 기존과 동일")
        self.assertEqual(result["approved"], 1)
        self.assertEqual(result["waived"], 1)

    def test_unrelated_scope_or_empty_reason_cannot_waive(self):
        self.write("app.py", "value = 1 + 0\n")
        for exemption in ("ci=테스트 정리", "product=  ", "product=TODO", "product"):
            with self.subTest(exemption=exemption), self.assertRaisesRegex(ValueError, "면제"):
                self.check(exemption)

    def test_last_commit_evidence_does_not_follow_later_edits(self):
        self.write("app.py", "value = int('1')\n")
        self.commit("refactor\n\nDocs-Exempt: product=동일한 정수 반환")
        self.assertEqual(self.check()["waived"], 1)
        self.write("app.py", "value = 3\n")
        with self.assertRaisesRegex(ValueError, "app.py"):
            self.check()
        self.commit("change output")
        with self.assertRaisesRegex(ValueError, "app.py"):
            self.check("product=로컬 사유는 커밋에 적용할 수 없음")

    def test_multiple_areas_require_their_own_documentation(self):
        for path in ("ci/check.py", "ops/release.sh", "tests/test_api.py", ".omp/agents/custom.md",
                     ".omp/RULES.md", "examples/tool/src/app.py"):
            self.write(path, "new content\n")
        self.write("examples/other/README.md", "Other CLI.\n")
        with self.assertRaises(ValueError) as caught:
            self.check()
        for owner in ("ci/README.md", "docs/operations/RUNBOOK.md", "docs/engineering/TESTING.md",
                      ".omp/README.md", "docs/engineering/OMP.md", "examples/tool/README.md"):
            self.assertIn(owner, str(caught.exception))
            self.write(owner, "Changed contract.\n")
        self.assertEqual(self.check()["scopes"], 6)

    def test_documentation_only_needs_no_exemption_but_adr_history_is_protected(self):
        self.write("docs/product/REQUIREMENTS.md", "Clarify the expected result.\n")
        self.assertEqual(self.check()["scopes"], 0)
        (self.root / "docs/decisions/0001-store.md").unlink()
        with self.assertRaisesRegex(ValueError, "0001-store"):
            self.check()


if __name__ == "__main__":
    unittest.main()
