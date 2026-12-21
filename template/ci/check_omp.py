from __future__ import annotations

import argparse
from pathlib import Path
import re


DESCRIPTION = "프로젝트 OMP 설정, 고정 규칙과 역할 파일의 최소 계약을 검사한다."
MODEL_ROLES = {
    "default",
    "task",
    "scout",
    "reviewer",
    "security-reviewer",
    "sonic",
    "smol",
}
MODEL_LINE = re.compile(r"^  (?P<role>[a-z-]+):\s+(?P<model>\S+)\s*$", re.MULTILINE)


def _front_matter(path: Path) -> dict[str, str]:
    body = path.read_text(encoding="utf-8")
    lines = body.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError(f"{path}: YAML front matter가 없습니다")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise ValueError(f"{path}: YAML front matter가 닫히지 않았습니다") from error
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(":")
        if separator:
            fields[key.strip()] = value.strip()
    if not "\n".join(lines[end + 1:]).strip():
        raise ValueError(f"{path}: 역할 지침 본문이 비어 있습니다")
    return fields


def check_omp(root: Path) -> dict[str, int]:
    root = root.resolve()
    omp = root / ".omp"
    errors: list[str] = []
    for relative in ("README.md", "RULES.md", "config.yml"):
        if not (omp / relative).is_file():
            errors.append(f".omp/{relative} 누락")

    config = omp / "config.yml"
    models: dict[str, str] = {}
    if config.is_file():
        body = config.read_text(encoding="utf-8")
        if not body.startswith("modelRoles:\n"):
            errors.append(".omp/config.yml은 modelRoles mapping으로 시작해야 합니다")
        models = {match.group("role"): match.group("model") for match in MODEL_LINE.finditer(body)}
        missing_models = sorted(MODEL_ROLES - set(models))
        if missing_models:
            errors.append("OMP 모델 역할 누락: " + ", ".join(missing_models))
        secret_pattern = re.compile(r"(?i)(sk-[a-z0-9]|api[_-]?key|token=|secret=)")
        if any("${" in model or secret_pattern.search(model) for model in models.values()):
            errors.append("OMP 모델 설정에는 환경 변수나 자격 증명을 넣지 않습니다")

    agents = omp / "agents"
    if not agents.is_dir():
        errors.append(".omp/agents/ 누락")
    role_files = sorted(path for path in agents.glob("*.md") if path.is_file())
    for path in role_files:
        try:
            fields = _front_matter(path)
        except ValueError as error:
            errors.append(str(error))
            continue
        if fields.get("name") != path.stem:
            errors.append(f"{path.relative_to(root)}: name은 {path.stem!r}이어야 합니다")
        if not fields.get("description"):
            errors.append(f"{path.relative_to(root)}: description이 필요합니다")
        if not re.fullmatch(r"[\w.:-]+(?:\s*,\s*[\w.:-]+)*", fields.get("tools", "")):
            errors.append(f"{path.relative_to(root)}: tools에 사용할 도구 이름을 쉼표로 구분해 적으세요")

    if errors:
        raise ValueError("OMP 프로젝트 설정 검증 실패\n" + "\n".join(errors))
    return {"agents": len(role_files), "model_roles": len(models)}


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_omp(args.root)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"OMP 역할 {result['agents']}개와 모델 역할 {result['model_roles']}개 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
