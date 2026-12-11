"""OMP 프로젝트 설정의 필수 역할과 안전한 모델 설정을 검증한다."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci.check_omp import MODEL_ROLES, REQUIRED_ROLES, check_omp


class OmpConfigTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        omp = self.root / ".omp"
        (omp / "agents").mkdir(parents=True)
        (omp / "README.md").write_text("# OMP\n", encoding="utf-8")
        (omp / "RULES.md").write_text("# Rules\n", encoding="utf-8")
        config = "modelRoles:\n" + "".join(
            f"  {role}: provider/model:high\n" for role in sorted(MODEL_ROLES)
        )
        (omp / "config.yml").write_text(config, encoding="utf-8")
        for role in REQUIRED_ROLES:
            (omp / "agents" / f"{role}.md").write_text(
                f"---\nname: {role}\ndescription: role\ntools: read, grep, glob\n---\n\nDo work.\n",
                encoding="utf-8",
            )

    def test_accepts_complete_project_configuration(self):
        self.assertEqual(check_omp(self.root), {"agents": 8, "model_roles": 7})

    def test_rejects_missing_role_and_mismatched_agent_name(self):
        (self.root / ".omp/agents/verifier.md").unlink()
        architect = self.root / ".omp/agents/architect.md"
        architect.write_text(
            architect.read_text(encoding="utf-8").replace("name: architect", "name: wrong"),
            encoding="utf-8",
        )
        with self.assertRaises(ValueError) as caught:
            check_omp(self.root)
        self.assertIn("verifier", str(caught.exception))
        self.assertIn("name은 'architect'", str(caught.exception))

    def test_rejects_credentials_or_environment_expansion_in_model_config(self):
        config = self.root / ".omp/config.yml"
        config.write_text(
            config.read_text(encoding="utf-8").replace(
                "provider/model:high", "${OPENROUTER_API_KEY}", 1
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "자격 증명"):
            check_omp(self.root)


if __name__ == "__main__":
    unittest.main()
