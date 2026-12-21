from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str], cwd: Path = ROOT) -> None:
    print(f"+ {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def main() -> int:
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
    run([sys.executable, "template/ci/check_comments.py", "--root", str(ROOT)])
    run([sys.executable, "template/ci/check_file_size.py", "--root", str(ROOT)])
    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        default = temporary / "default-project"
        complete = temporary / "complete-project"
        run([sys.executable, "create_project.py", str(default)])
        run([sys.executable, str(default / "ci/run.py")], default)
        run(
            [
                sys.executable,
                "create_project.py",
                str(complete),
                "--starter",
                "python-cli",
                "--starter",
                "rust-cli",
            ]
        )
        run([sys.executable, str(complete / "ci/run.py")], complete)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
