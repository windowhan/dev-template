from functools import partial
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ci import check_plans as checker
from ci.plan_items import PLANS


SIGNED = "2026-01-02 개발팀"
RESIGNED = "2026-02-03 개발팀"
REASON = "조회 테스트가 통과했다."
REPLY = "A. 한 번만 다시 보낸다."
ITEM = "0001-storage.md"
POLICY = {"coverage": [
    {"paths": ["docs/plans/**"], "plan": False},
    {"paths": ["docs/product/**"], "plan": True},
    {"paths": ["**/*.md"], "plan": False},
    {"paths": ["**"], "plan": True},
]}
scan = partial(checker.scan, policy=POLICY)
check_plans = partial(checker.check_plans, policy=POLICY)


def work(number="0001", *, approval="", verdict="", checks=(False,), after="", scope=("src/store/**",)):
    lines = [f"# PLAN-{number} 저장소 선택", "", "- 관련: REQ-001"]
    lines += [f"- {key}: {value}" for key, value in (("승인", approval), ("판정", verdict), ("선행", after)) if value]
    lines += ["", "## 목표", "", "오프라인 조회에 쓸 저장소를 고른다.", "", "## 완료 조건", ""]
    lines += [f"- [{'x' if done else ' '}] 조건 {index}" for index, done in enumerate(checks, 1)]
    if scope:
        lines += ["", "## 변경 범위", "", *(f"- `{glob}`" for glob in scope)]
    if verdict:
        lines += ["", "## 최종 판정", "", REASON]
    return "\n".join(lines) + "\n"


def question(number="0001", *, answer="", verdict="", reply=REPLY, after="", reflect=()):
    lines = [f"# PLAN-{number} 재시도 횟수", ""]
    lines += [f"- {key}: {value}" for key, value in (("답변", answer), ("판정", verdict), ("선행", after)) if value]
    lines += ["", "## 질문", "", "실패한 호출을 몇 번 다시 보내는가?", "", "## 선택지", ""]
    lines += ["- A. 한 번: 비용이 적다. (권장)", "- B. 세 번: 성공률이 높다."]
    if answer and reply:
        lines += ["", "## 답", "", reply]
    if reflect:
        lines += ["", "## 반영", "", *(f"- `{glob}`" for glob in reflect)]
    if verdict:
        lines += ["", "## 최종 판정", "", REASON]
    return "\n".join(lines) + "\n"


FUTURE = work()
ACTIVE = work(approval=SIGNED, checks=(True, False))
DONE = work(approval=SIGNED, verdict="완료 2026-01-09", checks=(True, True))
STOPPED = work(verdict="중단 2026-01-09")
ANSWERED = question(answer=SIGNED)


class PlanFixture(unittest.TestCase):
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

    def place(self, stage: str, body: str, name: str = ITEM) -> Path:
        path = PLANS / stage / name
        self.write(str(path), body)
        return path


class RepositoryFixture(PlanFixture):
    def setUp(self):
        super().setUp()
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Template Test")
        self.git("config", "user.email", "template@example.invalid")

    def git(self, *args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")
