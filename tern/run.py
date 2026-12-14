"""Run one command under the rules: no shell, in the repository, without credentials."""

import os
import subprocess
from pathlib import Path
from typing import Callable, NamedTuple

from tern.rules import APPROVE, BLOCK, SECRETS, classify

# An allow-list, so a credential under an unexpected name cannot get through.
# ponytail: tests needing other variables fail; make the list configurable when one does.
SAFE_ENV = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE",
            "TERM", "TMPDIR", "VIRTUAL_ENV")


# No open web access (NFR-2). Stops direct use only: scripts and tests can still connect.
# ponytail: here and not in rules.py because of T03's scope; move there when a task covers both.
NETWORK = {"curl", "wget", "ssh", "scp", "sftp", "rsync", "nc", "ncat", "netcat", "ftp",
           "telnet", "gh"}
GIT_NETWORK = {"fetch", "clone", "ls-remote"}
GIT_PRINTS_FILES = {"diff", "log", "show", "grep"}


class Result(NamedTuple):
    status: str  # "ran", "blocked", "refused" or "failed" (could not start)
    code: int | None = None
    stdout: str = ""
    stderr: str = ""


def environment() -> dict[str, str]:
    env = {name: os.environ[name] for name in SAFE_ENV if name in os.environ}
    # A relative PATH entry would let a file in the repository stand in for git or pytest.
    paths = [p for p in env.get("PATH", "").split(os.pathsep) if os.path.isabs(p)]
    env["PATH"] = os.pathsep.join(paths) or os.defpath
    return env


def _git_command(argv: list[str]) -> str | None:
    if Path(argv[0]).name.lower() != "git":
        return None
    # classify has already blocked global options that take a separate value.
    return next((a for a in argv[1:] if not a.startswith("-")), None)


def _uses_network(argv: list[str]) -> bool:
    return Path(argv[0]).name.lower() in NETWORK or _git_command(argv) in GIT_NETWORK


def _names_two_files(argv: list[str], repo: Path) -> bool:
    """True for a diff of two single files, which takes no paths after them."""
    names = [a for a in argv[argv.index("diff") + 1:] if not a.startswith("-")]
    if len(names) != 2:
        return False
    if "--no-index" in argv:
        return all((repo / name).is_file() for name in names)
    # HEAD:src/app.py names a file; HEAD:src is a tree that may hold secrets.
    return all(":" in name and subprocess.run(
        ["git", "cat-file", "-t", name], cwd=repo, env=environment(),
        capture_output=True, text=True,
    ).stdout.strip() == "blob" for name in names)


def _already_one_file(command: str, argv: list[str], repo: Path) -> bool:
    """True when git limits the output to named files and refuses extra paths.

    The rules have already refused a secret name among them.
    """
    if command == "diff":
        return _names_two_files(argv, repo)
    if command != "log":
        return False
    if any(a.startswith("-L") and ":" in "".join(argv[i:i + 2]) for i, a in enumerate(argv)):
        return True
    return ("--follow" in argv and (repo / argv[-1]).is_file()
            and not any((repo / a).is_dir() for a in argv[1:] if not a.startswith("-")))


def _names_a_path(args: list[str], repo: Path) -> bool:
    if "--" in args:
        return args[-1] != "--"
    return any(a.startswith(":") or set("*?[") & set(a) or (repo / a).exists()
               for a in args if not a.startswith("-"))


def _without_secrets(argv: list[str], repo: Path) -> list[str]:
    """Stop git from printing what is in secret files."""
    command = _git_command(argv)
    if command not in GIT_PRINTS_FILES or _already_one_file(command, argv, repo):
        return argv
    excluded = [f":(exclude,icase,glob)**/{pattern}{inside}"
                for pattern in SECRETS for inside in ("", "/**")]
    at = argv.index(command) + 1
    # Keeps commits that only touched a secret file. With a path it would also
    # list commits that never touched that path.
    if command in ("log", "show") and not _names_a_path(argv[at:], repo):
        argv = [*argv[:at], "--full-history", "--sparse", *argv[at:]]
    # Twice, so an option waiting for a value cannot swallow an exclusion.
    return [*argv, excluded[0], *excluded]


def run(argv: list[str], repo: Path, approve: Callable[[list[str]], bool]) -> Result:
    """Run argv if the rules allow it. approve is asked every time approval is needed."""
    argv = list(argv)  # what is approved is what runs
    decision = classify(argv, repo)
    # --literal-pathspecs would turn the exclusions into ordinary file names.
    if decision == BLOCK or _uses_network(argv) or "--literal-pathspecs" in argv:
        return Result("blocked")
    if decision == APPROVE and approve(list(argv)) is not True:
        return Result("refused")
    try:
        done = subprocess.run(
            _without_secrets(argv, repo), cwd=repo, env=environment(), stdin=subprocess.DEVNULL,
            capture_output=True, text=True, errors="replace",
        )
    except OSError as error:
        return Result("failed", stderr=str(error))
    return Result("ran", done.returncode, done.stdout, done.stderr)
