from __future__ import annotations

from pathlib import Path
import re
import tomllib

POLICY = Path(__file__).with_name("policy.toml")
KINDS = {int: "정수", float: "소수", str: "문자열", bool: "true 또는 false"}


def _mismatch(value: object, shape: object, where: str) -> str | None:
    if isinstance(shape, list):
        if not isinstance(value, list):
            return f"{where}: 배열이 필요합니다"
        items = [(item, shape[0], f"{where}[{index}]") for index, item in enumerate(value)]
    elif isinstance(shape, dict):
        if not isinstance(value, dict):
            return f"{where}: 표가 필요합니다"
        if str in shape:
            items = [(item, shape[str], f"{where}.{key}") for key, item in value.items()]
        else:
            kinds = {key.removesuffix("?"): kind for key, kind in shape.items()}
            required = {key for key in shape if not key.endswith("?")}
            if not required <= value.keys() <= kinds.keys():
                return f"{where}: 키는 {', '.join(sorted(shape))}여야 합니다"
            items = [(item, kinds[key], f"{where}.{key}") for key, item in value.items()]
    elif isinstance(shape, tuple):
        return None if type(value) in shape else f"{where}: {' 또는 '.join(KINDS[kind] for kind in shape)} 값이 필요합니다"
    else:
        return None if type(value) is shape else f"{where}: {KINDS[shape]} 값이 필요합니다"
    return next((found for item in items if (found := _mismatch(*item))), None)


def policy_error(where: str, problem: str) -> ValueError:
    return ValueError(f"{POLICY.name}: {where}: {problem}")


def path_pattern(glob: str) -> re.Pattern[str]:
    def segment(text: str) -> str:
        escaped = re.escape(text).replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
        return re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>[^/]+)", escaped)

    *parents, last = glob.split("/")
    regex = "".join("(?:[^/]+/)*" if part == "**" else segment(part) + "/" for part in parents)
    try:
        return re.compile(regex + (".+" if last == "**" else segment(last)), re.IGNORECASE)
    except re.error as error:
        raise policy_error(repr(glob), f"경로 패턴을 해석할 수 없습니다: {error}") from error


def load_policy(section: str, shape: dict, path: Path = POLICY) -> dict:
    try:
        with path.open("rb") as stream:
            policy = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ValueError(f"{path.name}: 정책을 읽을 수 없습니다: {error}") from error
    problem = _mismatch(policy.get(section), shape, section)
    if problem:
        raise ValueError(f"{path.name}: {problem}")
    return policy[section]
