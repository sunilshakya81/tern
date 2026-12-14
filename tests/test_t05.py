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
