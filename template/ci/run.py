import os
from pathlib import Path
import subprocess
import sys


def run(command: list[str], cwd: Path, extra_env: dict[str, str] | None = None) -> int:
    print(f"+ {' '.join(command)}", flush=True)
    environment = os.environ.copy()
    environment.update(extra_env or {})
    return subprocess.run(command, cwd=cwd, env=environment, check=False).returncode


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    commands = [
        ([sys.executable, str(root / "ci/check_repository_hygiene.py"), "--root", str(root)], root, None),
        ([sys.executable, str(root / "ci/check_omp.py"), "--root", str(root)], root, None),
        ([sys.executable, str(root / "ci/check_documentation.py"), "--root", str(root)], root, None),
        ([sys.executable, str(root / "ci/check_plans.py"), *sys.argv[1:]], root, None),
        ([sys.executable, str(root / "ci/check_comments.py"), "--root", str(root)], root, None),
        ([sys.executable, str(root / "ci/check_file_size.py"), "--root", str(root)], root, None),
        ([sys.executable, str(root / "ci/check_doc_impact.py"), *sys.argv[1:]], root, None),
        ([sys.executable, str(root / "ci/check_ci_layout.py"), "--root", str(root)], root, None),
        ([sys.executable, "-m", "unittest", "discover", "-s", str(root / "ci/tests"), "-v"], root, None),
    ]
    python_example = root / "examples/python-cli"
    if python_example.is_dir():
        commands.extend((
            ([sys.executable, "-m", "compileall", "-q", "src", "tests"], python_example, None),
            (
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                python_example,
                {"PYTHONPATH": str(python_example / "src")},
            ),
        ))
    rust_example = root / "examples/rust-cli"
    if rust_example.is_dir():
        commands.extend((
            (["cargo", "fmt", "--check"], rust_example, None),
            (["cargo", "clippy", "--all-targets", "--", "-D", "warnings"], rust_example, None),
            (["cargo", "test", "--locked", "--offline"], rust_example, None),
        ))

    for command, cwd, extra_env in commands:
        returncode = run(command, cwd, extra_env)
        if returncode:
            return returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
