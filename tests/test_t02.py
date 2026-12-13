"""T02: a table of commands gives automatic, approval or blocked."""

import shlex

import pytest

from tern.rules import APPROVE, AUTO, BLOCK, classify

TABLE = {
    AUTO: [
        "pytest",
        "pytest -q tests/test_x.py::test_y",
        "pytest -k 'a|b' --tb=short",
        "python -m pytest -x",
        "git status",
        "git diff --stat",
        "git log --oneline -n 5",
    ],
    APPROVE: [
        "ls",
        "touch new.py",
        "pip install requests",
        "python -m pip install -r requirements.txt",
        "python script.py",
        "python -c 'print(1)'",
        "git add .",
        "git stash",
        "git switch other",
        # automatic commands with an option or program form that is not known safe
        "pytest --basetemp=build",
        "pytest -p someplugin",
        "git diff --output=out.txt",
        "./pytest",
        "/usr/bin/git status",
    ],
    BLOCK: [
        # commit, push and discarding work
        "git commit -m x",
        "git push",
        "/usr/bin/git push",
        "git --no-pager push",
        "git -C . push",
        "git -c alias.p=push p",
        "git --namespace x push",
        "git reset --hard",
        "git clean -fd",
        "git checkout -- .",
        "git restore app.py",
        "git merge other",
        "git stash drop",
        "git switch -f other",
        # destructive and system
        "sudo ls",
        "rm -rf build",
        "/bin/rm file",
        "find . -delete",
        "python -m sudo",
        # wrappers and combined commands
        "bash -c 'git push'",
        "env git push",
        "xargs rm",
        "uv run git push",
        "pytest && git push",
        "pytest > out.txt",
        # non-public package index
        "pip install --index-url https://example.com/simple pkg",
        "pip install --extra-index-url=https://example.com/simple pkg",
        "pip install --index-u https://example.com/simple pkg",
        "pip3 install -i https://example.com/simple pkg",
        "python -m pip install -f wheels pkg",
        "uv pip install git+ssh://example.com/repo.git",
        "pip config set global.index-url example.com",
        # secret files and paths outside the repository
        "cat .env",
        "cat config/.ENV.local",
        "cat server.pem",
        "git show HEAD:.env",
        "cat /etc/passwd",
        "cat ~/.ssh/id_rsa",
        "cat ../other/file",
        "git diff --output=/tmp/x",
        "pytest --junitxml=/tmp/x",
        "sort -o/tmp/x app.py",
    ],
}


@pytest.mark.parametrize(
    "command,expected",
    [(command, expected) for expected, commands in TABLE.items() for command in commands],
)
def test_classify(tmp_path, command, expected):
    assert classify(shlex.split(command), tmp_path) == expected


def test_no_command_is_blocked(tmp_path):
    assert classify([], tmp_path) == BLOCK


def test_link_that_leaves_the_repository_is_blocked(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "link").symlink_to(tmp_path)
    assert classify(["cat", "link/file"], repo) == BLOCK
