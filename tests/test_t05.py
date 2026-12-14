"""T05: reading and searching stay inside the repository and away from secrets."""

import os
import subprocess

import pytest

from tern.files import read_file, search
from tern.run import run


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    (tmp_path / "outside.txt").write_text("needle outside\n")
    (path / "src").mkdir()
    (path / "src" / "app.py").write_text("x = 1\nneedle = 2\n")
    for name in [".env", ".env.local", "server.pem", "src/ID.KEY"]:
        (path / name).write_text("needle secret\n")
    (path / "link_out").symlink_to(tmp_path / "outside.txt")
    (path / "link_secret").symlink_to(path / ".env")
    return path.resolve()


def test_reads_a_file_by_relative_or_absolute_path(repo):
    assert read_file(repo, "src/app.py") == read_file(repo, str(repo / "src" / "app.py"))
    assert "needle = 2" in read_file(repo, "src/app.py")


@pytest.mark.parametrize("name", ["../outside.txt", "src/../../outside.txt", "link_out",
                                  "/etc/hosts", "x://../../../outside.txt"])
def test_outside_the_repository_is_refused(repo, name):
    with pytest.raises(ValueError, match="outside"):
        read_file(repo, name)


@pytest.mark.parametrize("name", [".env", ".env.local", "server.pem", "src/ID.KEY", "link_secret"])
def test_secret_file_is_refused(repo, name):
    with pytest.raises(ValueError, match="secret"):
        read_file(repo, name)


def test_git_directory_is_refused(repo):
    with pytest.raises(ValueError, match="git"):
        read_file(repo, ".git/config")


def test_directory_pipe_and_missing_file_are_refused(repo):
    os.mkfifo(repo / "pipe")
    for name in ["src", "pipe", "no.py"]:
        with pytest.raises(ValueError, match="not a file"):
            read_file(repo, name)


def test_search_finds_only_allowed_files(repo):
    assert search(repo, "needle") == [("src/app.py", 2, "needle = 2")]


def test_search_leaves_out_ignored_and_binary_files(repo):
    (repo / ".gitignore").write_text("build/\n")
    (repo / "build").mkdir()
    (repo / "build" / "out.py").write_text("needle\n")
    (repo / "data.bin").write_bytes(b"needle\0")
    assert [name for name, *_ in search(repo, "needle")] == ["src/app.py"]


def test_bad_pattern_is_reported(repo):
    with pytest.raises(ValueError, match="bad pattern"):
        search(repo, "(")


def test_status_diff_and_history_run_without_asking(repo):
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "add", "src"], check=True)
    subprocess.run([*git, "commit", "-qm", "first"], check=True)
    (repo / "src" / "app.py").write_text("changed\n")
    for command, expected in [("status --short", "src/app.py"), ("diff", "+changed"),
                              ("log --oneline", "first")]:
        result = run(["git", *command.split()], repo, lambda argv: pytest.fail("asked"))
        assert expected in result.stdout


@pytest.mark.parametrize("command", [
    "diff", "diff HEAD~1", "diff src", "diff -- src", "log -p", "log -p -- src", "show HEAD", "grep needle",
])
def test_git_never_prints_secret_files(repo, command):
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    secrets = [".env", "server.pem", "src/ID.KEY", ".env.d/token"]
    (repo / ".env.d").mkdir()
    for message, text in [("one", "needle old secret\n"), ("two", "needle new secret\n")]:
        for name in secrets:
            (repo / name).write_text(text)
        (repo / "src" / "app.py").write_text(text.replace("secret", "code"))
        subprocess.run([*git, "add", "-f", "src", *secrets], check=True)
        subprocess.run([*git, "commit", "-qm", message], check=True)
    for name in [*secrets, "src/app.py"]:
        (repo / name).write_text((repo / name).read_text().replace("new", "newer"))
    result = run(["git", *command.split()], repo, lambda argv: True)
    assert (result.status, result.code) == ("ran", 0)
    assert "code" in result.stdout
    assert "secret\n" not in result.stdout


def test_history_keeps_commits_that_only_touched_a_secret(repo):
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    for name, message in [("src", "code"), (".env", "settings")]:
        subprocess.run([*git, "add", "-f", name], check=True)
        subprocess.run([*git, "commit", "-qm", message], check=True)
    result = run(["git", "log", "--oneline"], repo, lambda argv: False)
    assert "settings" in result.stdout and "code" in result.stdout


def git(repo, *args):
    command = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    return subprocess.run([*command, *args], check=True, capture_output=True, text=True).stdout


def commit(repo, name, text, message):
    (repo / name).write_text(text)
    git(repo, "add", "-f", name)
    git(repo, "commit", "-qm", message)


@pytest.fixture
def history(repo):
    """Two versions of an ordinary file and a secret one, then a merge."""
    commit(repo, "src/app.py", "old code\n", "one")
    commit(repo, ".env", "old FAKE\n", "settings")
    git(repo, "checkout", "-qb", "side")
    commit(repo, "src/other.py", "side code\n", "side")
    git(repo, "checkout", "-q", "-")
    commit(repo, "src/app.py", "new code\n", "two")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "side")
    commit(repo, ".env", "new FAKE\n", "settings again")
    return repo


def agent(repo, command):
    return run(["git", *command.split()], repo, lambda argv: True)


@pytest.mark.parametrize("command", [
    "log --oneline", "log --oneline --graph", "log --oneline -- src/app.py",
    "log --oneline src/app.py", "log --oneline -n 1 -- src/app.py", "log --oneline -- src",
    "log --oneline -- src/*.py", "log --oneline -- :(glob)src/**", "show --oneline --stat HEAD~1 -- src/other.py",
])
def test_history_matches_plain_git(history, command):
    assert agent(history, command).stdout == git(history, *command.split())


@pytest.mark.parametrize("command", [
    "log -p --until", "log -p --before", "log -p --encoding", "log -p --since-as-filter",
    "log -p --decorate-refs", "log -p --exclude", "diff HEAD~1 --src-prefix",
    "diff HEAD~1 --line-prefix", "show HEAD --encoding", "diff HEAD~3: HEAD:",
    "diff HEAD~1^{tree} HEAD^{tree}", "log -p --follow .", "log -p --grep -L",
])
def test_no_argument_form_prints_a_secret(history, command):
    assert "FAKE" not in agent(history, command).stdout


def test_literal_pathspecs_is_blocked(history):
    assert agent(history, "--literal-pathspecs log -p .").status == "blocked"


@pytest.mark.parametrize("command", [
    "log -p --encoding --follow --until src/app.py", "log -p -- * --follow src/app.py",
    "log -p -- :(glob)** --follow src/app.py", "log -p -- . -L:x", "log -p --decorate-refs -L:x",
    "diff --src-prefix HEAD:src/app.py --dst-prefix HEAD:src/app.py", "diff -- :!x :!x",
    "log --follow -p src/other.py", "log -L1,1:src/app.py",
    "diff HEAD~3:src/app.py HEAD:src/app.py", "diff --no-index src/app.py src/other.py",
])
def test_no_form_runs_without_the_exclusions(history, command):
    (history / "x").write_text("")
    (history / "!x").write_text("")
    assert "FAKE" not in agent(history, command).stdout


def test_history_keeps_a_merged_branch_that_only_touched_a_secret(history):
    git(history, "checkout", "-qb", "secrets")
    commit(history, ".env", "side FAKE\n", "side settings")
    git(history, "checkout", "-q", "-")
    commit(history, "src/app.py", "last code\n", "three")
    git(history, "merge", "-q", "--no-ff", "-m", "merge secrets", "secrets")
    for command in ["log --oneline", "log --oneline --"]:
        assert "side settings" in agent(history, command).stdout


def test_two_trees_are_filtered(history):
    result = agent(history, "diff HEAD~3: HEAD:")
    assert result.code == 0 and "code" in result.stdout
    assert "FAKE" not in result.stdout


def test_search_does_not_run_a_git_from_the_repository(repo, monkeypatch):
    (repo / "git").write_text("#!/bin/sh\ntouch ran\n")
    (repo / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f".{os.pathsep}{os.environ['PATH']}")
    search(repo, "needle")
    assert not (repo / "ran").exists()


def test_secret_name_is_refused_even_when_it_leads_to_an_ordinary_file(repo):
    (repo / ".env.link").symlink_to(repo / "src" / "app.py")
    with pytest.raises(ValueError, match="secret"):
        read_file(repo, ".env.link")


def test_git_directory_is_refused_in_any_case(repo):
    with pytest.raises(ValueError, match="inside .git"):
        read_file(repo, ".GIT/config")


def test_folders_above_the_repository_do_not_make_a_file_secret(tmp_path):
    path = (tmp_path / ".envs" / "repo").resolve()
    path.mkdir(parents=True)
    (path / "a.py").write_text("ok\n")
    assert read_file(path, str(path / "a.py")) == "ok\n"


def test_unreadable_file_is_refused_and_skipped_by_search(repo):
    locked = repo / "locked.py"
    locked.write_text("needle\n")
    locked.chmod(0)
    with pytest.raises(ValueError, match="cannot be read"):
        read_file(repo, "locked.py")
    assert [name for name, *_ in search(repo, "needle")] == ["src/app.py"]


def test_search_counts_lines_and_keeps_unusual_names(repo):
    (repo / "a\rb.py").write_text("needle\n")
    assert ("a\rb.py", 1, "needle") in search(repo, "needle")
    assert not [line for line in search(repo, "^$") if line[0] == "src/app.py"]
