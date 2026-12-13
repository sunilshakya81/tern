"""Terminal entry point: find the repository, take the task, log it."""

import subprocess
import sys
from pathlib import Path

from tern.log import open_log


def find_repo(cwd: Path) -> Path | None:
    result = subprocess.run(
        ["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True,
    )
    return Path(result.stdout.strip()).resolve() if result.returncode == 0 else None


def main() -> int:
    repo = find_repo(Path.cwd())
    if repo is None:
        print("tern works only inside a local git repository.", file=sys.stderr)
        return 1
    print(f"Repository: {repo}")
    try:
        task = input("Which test is failing? ").strip()
    except (EOFError, KeyboardInterrupt):
        task = ""
    if not task:
        print("\nNo task given; nothing done.")
        return 1
    try:
        path, write = open_log(repo)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    write("task_started", repo=str(repo), task=task)
    print(f"\nTask recorded in {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
