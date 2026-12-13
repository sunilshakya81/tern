"""Command rules: the only place autonomy is decided. Fixed in code on purpose."""

from fnmatch import fnmatch
from pathlib import Path

AUTO, APPROVE, BLOCK = "auto", "approve", "block"

SYSTEM = {
    "sudo", "su", "doas", "rm", "rmdir", "unlink", "shred", "truncate", "dd",
    "shutdown", "reboot", "halt", "kill", "killall", "pkill", "chmod", "chown",
    "mount", "umount", "diskutil", "launchctl", "systemctl",
}
WRAPPERS = {
    "sh", "bash", "zsh", "dash", "ksh", "fish", "csh", "tcsh", "env", "xargs",
    "nohup", "nice", "timeout", "time", "command", "exec", "eval",
}
OPERATORS = {"&&", "||", ";", "|", "&", ">", ">>", "<"}
SECRETS = (".env*", "*.pem", "*.key")

GIT_BLOCKED = {
    "commit", "commit-tree", "push", "pull", "merge", "rebase", "cherry-pick",
    "revert", "am", "reset", "clean", "rm", "checkout", "restore", "update-ref",
}
GIT_BLOCKED_OPTIONS = ("-c", "-C", "--git-dir", "--work-tree", "--config-env", "--exec-path",
                       "--namespace", "--attr-source", "--super-prefix")

INSTALLERS = {"pip", "pipx", "uv", "poetry", "pipenv"}
INDEX_OPTIONS = ("--index", "--index-url", "--extra-index-url", "--default-index",
                 "--find-links", "--trusted-host")

# Automatic only with these options; any other option needs approval.
SAFE_OPTIONS = {
    "pytest": {"-q", "-v", "-vv", "-x", "-s", "-k", "-m", "-rA", "--lf", "--tb",
               "--maxfail", "--collect-only", "--no-header"},
    "git": {"--", "--stat", "--cached", "--staged", "--name-only", "--name-status",
            "--oneline", "-p", "-n", "--short", "--porcelain", "--branch", "-s",
            "-b", "--no-color"},
}


def classify(argv: list[str], repo: Path) -> str:
    """Return AUTO, APPROVE or BLOCK for a command run without a shell in repo."""
    if not argv or OPERATORS.intersection(argv) or _reads_or_writes_elsewhere(argv[1:], repo):
        return BLOCK
    program = Path(argv[0]).name.lower().rstrip("0123456789.")  # pip3.12 -> pip
    args = argv[1:]
    if program == "python":
        for i, arg in enumerate(args):
            if arg.startswith("-m"):
                rest = args[i + 1:]
                module = arg[2:] or (rest.pop(0) if rest else "")
                program, args = module, rest
                break
    if _is_blocked(program, args):
        return BLOCK
    return AUTO if _is_auto(argv) else APPROVE


def _is_blocked(program: str, args: list[str]) -> bool:
    if program in SYSTEM or program in WRAPPERS or program.startswith("mkfs"):
        return True
    if program == "find":
        return bool({"-delete", "-exec", "-execdir", "-ok", "-okdir"}.intersection(args))
    if program == "git":
        if any(a.startswith(GIT_BLOCKED_OPTIONS) for a in _global_options(args)):
            return True
        command, *rest = args[len(_global_options(args)):] or [""]
        if command == "stash":
            return bool({"drop", "clear"}.intersection(rest))
        if command == "switch":
            return bool({"-f", "--force", "--discard-changes"}.intersection(rest))
        return command in GIT_BLOCKED
    if program in INSTALLERS:
        if program in {"uv", "poetry", "pipenv"} and "run" in args:
            return True
        return any(_names_other_index(a) for a in args)
    return False


def _global_options(args: list[str]) -> list[str]:
    """Options before the git subcommand."""
    count = 0
    while count < len(args) and args[count].startswith("-"):
        count += 1
    return args[:count]


def _names_other_index(arg: str) -> bool:
    if "://" in arg or arg.startswith("git+") or "index-url" in arg:
        return True
    if arg.startswith("--"):
        name = arg.split("=")[0]  # pip accepts shortened option names
        return len(name) > 4 and any(option.startswith(name) for option in INDEX_OPTIONS)
    return arg.startswith(("-i", "-f"))


def _reads_or_writes_elsewhere(args: list[str], repo: Path) -> bool:
    """True if an argument names a secret file or a path outside the repository."""
    repo = repo.resolve()
    for arg in args:
        values = [arg, arg.partition("=")[2], arg.rpartition(":")[2]]
        if arg.startswith("-") and not arg.startswith("--"):
            values.append(arg[2:])  # -o/tmp/x
        for value in filter(None, values):
            if "://" in value:
                continue
            path = (repo / Path(value).expanduser()).resolve()
            if not path.is_relative_to(repo):
                return True
            names = [*Path(value).parts, *path.relative_to(repo).parts]
            if any(fnmatch(name.lower(), pattern) for name in names for pattern in SECRETS):
                return True
    return False


def _is_auto(argv: list[str]) -> bool:
    # A bare name only: ./pytest or /tmp/git could be anything.
    if argv[0] == "pytest":
        kind, args = "pytest", argv[1:]
    elif argv[0] in ("python", "python3") and argv[1:3] == ["-m", "pytest"]:
        kind, args = "pytest", argv[3:]
    elif argv[0] == "git" and argv[1:2] and argv[1] in ("status", "diff", "log"):
        kind, args = "git", argv[2:]
    else:
        return False
    return all(a.split("=")[0] in SAFE_OPTIONS[kind] for a in args if a.startswith("-"))
