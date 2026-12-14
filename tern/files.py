"""Read and search files in the repository, never outside it and never secrets."""

import re
import subprocess
from fnmatch import fnmatch
from pathlib import Path

from tern.rules import SECRETS


def _allowed(repo: Path, name: str) -> Path:
    """Return the real file for name, or raise ValueError saying why not."""
    repo = repo.resolve()
    path = (repo / name).resolve()  # follows .. and symlinks
    if not path.is_relative_to(repo):
        raise ValueError(f"{name} is outside the repository")
    real = path.relative_to(repo).parts
    if ".git" in (part.lower() for part in real):
        raise ValueError(f"{name} is inside .git; use git log or git diff")
    parts = [*Path(name).parts, *real]  # the name asked for and the file it leads to
    if any(fnmatch(part.lower(), pattern) for part in parts for pattern in SECRETS):
        raise ValueError(f"{name} is a secret file")
    return path


def read_file(repo: Path, name: str) -> str:
    path = _allowed(repo, name)
    if not path.is_file():  # also keeps a pipe from blocking the read
        raise ValueError(f"{name} is not a file")
    return path.read_text(encoding="utf-8", errors="replace")


def search(repo: Path, pattern: str) -> list[tuple[str, int, str]]:
    """Return (file, line number, line) for each line matching the regular expression.

    Looks at tracked and new files; files git ignores are left out.
    """
    try:
        wanted = re.compile(pattern)
    except re.error as error:
        raise ValueError(f"bad pattern: {error}") from None
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=repo, capture_output=True, text=True, errors="replace", check=True,
    ).stdout
    found = []
    for name in sorted(set(filter(None, listed.split("\0")))):
        try:
            text = read_file(repo, name)
        except (ValueError, OSError):
            continue
        if "\0" in text:  # binary
            continue
        found += [(name, number, line) for number, line in enumerate(text.split("\n"), 1)
                  if wanted.search(line)]
    return found
