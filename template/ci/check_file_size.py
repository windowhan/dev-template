from __future__ import annotations

import argparse
from pathlib import Path

if __package__:
    from .check_comments import code_files
    from .policy import load_policy
else:
    from check_comments import code_files
    from policy import load_policy


DESCRIPTION = "코드 파일의 줄 수가 상한과 파일별로 등록한 예외 상한을 넘지 않는지 검사한다."
SHAPE = {"max_lines": int, "caps": {str: int}}


def check_file_size(root: Path, policy: dict | None = None) -> dict[str, int]:
    root = root.resolve()
    if policy is None:
        policy = load_policy("file_size", SHAPE)
    limit, caps = policy["max_lines"], policy["caps"]
    sizes = {}
    for path, _ in code_files(root, {}):
        with (root / path).open("rb") as stream:
            sizes[path.as_posix()] = sum(1 for line in stream)
    errors = []
    for name, lines in sizes.items():
        cap = caps.get(name)
        if cap is None:
            if lines > limit:
                errors.append(f"{name}: {lines}줄, 상한 {limit}줄 초과")
        elif lines <= limit:
            errors.append(f"{name}: {lines}줄로 상한 {limit}줄 이내입니다. 예외를 지우세요")
        elif lines > cap:
            errors.append(f"{name}: {lines}줄, 예외 상한 {cap}줄 초과")
    errors += [f"{name}: 예외로 등록한 코드 파일이 없습니다" for name in sorted(caps.keys() - sizes.keys())]
    if errors:
        raise ValueError("파일 크기 검증 실패\n" + "\n".join(errors) + "\n기준: ci/README.md#파일-크기-검사")
    return {"files": len(sizes), "largest": max(sizes.values(), default=0), "capped": len(caps)}


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = check_file_size(args.root)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"코드 파일 {result['files']}개가 줄 수 상한과 예외 상한 이내 "
        f"(가장 큰 파일 {result['largest']}줄, 예외 {result['capped']}개)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
