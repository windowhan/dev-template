"""프로젝트별 OMP 역할 정의와 모델 설정을 검증한다."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ci.check_omp import MODEL_ROLES, check_omp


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
        self.agent = omp / "agents/maintainer.md"
        self.agent.write_text(
            "---\nname: maintainer\ndescription: Check releases\ntools: read\n---\n\nReview the notes.\n",
            encoding="utf-8",
        )

    def test_accepts_project_specific_role_and_tools(self):
        self.assertEqual(check_omp(self.root), {"agents": 1, "model_roles": 7})

    def test_checks_each_custom_role_field(self):
        valid = self.agent.read_text(encoding="utf-8")
        for field, bad_value in (
            ("name: maintainer", "name: wrong"),
            ("description: Check releases", "description:"),
            ("tools: read", "tools: read,,grep"),
        ):
            with self.subTest(field=field):
                self.agent.write_text(valid.replace(field, bad_value), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, rf"maintainer\.md: {field.split(':')[0]}"):
                    check_omp(self.root)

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
