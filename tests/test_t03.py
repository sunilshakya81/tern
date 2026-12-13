"""T03: a command runs without a shell or credentials, and only if the rules allow it."""

import subprocess
import sys

import pytest

from tern.run import run


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path.resolve()


class Developer:
    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def __call__(self, argv):
        self.asked.append(argv)
        return self.answer


@pytest.mark.parametrize("answer", [False, None, "n"])
def test_refusal_runs_nothing(repo, answer):
    assert run(["touch", "made"], repo, Developer(answer)).status == "refused"
    assert not (repo / "made").exists()


def test_each_approval_covers_one_run(repo):
    developer = Developer(True)
    for _ in range(2):
        assert run(["touch", "made"], repo, developer).status == "ran"
    assert developer.asked == [["touch", "made"]] * 2
    assert (repo / "made").exists()


def test_blocked_command_is_not_offered_for_approval(repo):
    developer = Developer(True)
    assert run(["rm", "-rf", "."], repo, developer).status == "blocked"
    assert not developer.asked
    assert (repo / ".git").exists()


@pytest.mark.parametrize("command", [
    "curl https://example.com", "/usr/bin/wget https://example.com", "ssh host",
    "scp app.py host:app.py", "gh pr create", "git fetch", "git --no-pager fetch origin",
    "git clone https://example.com/r.git", "git ls-remote origin",
])
def test_network_command_is_not_offered_for_approval(repo, command):
    developer = Developer(True)
    assert run(command.split(), repo, developer).status == "blocked"
    assert not developer.asked


def test_automatic_command_runs_in_the_repository_without_asking(repo):
    (repo / "new.py").write_text("")
    developer = Developer(False)
    result = run(["git", "status", "--short"], repo, developer)
    assert (result.status, result.code) == ("ran", 0)
    assert "new.py" in result.stdout
    assert not developer.asked


def test_there_is_no_shell(repo):
    run(["touch", "$HOME", "*.py;x"], repo, Developer(True))
    assert (repo / "$HOME").exists() and (repo / "*.py;x").exists()


def test_credential_variables_do_not_reach_the_command(repo, monkeypatch):
    names = ["ANTHROPIC_API_KEY", "GITHUB_TOKEN", "DATABASE_URL", "GIT_DIR", "SSH_AUTH_SOCK"]
    for name in names:
        monkeypatch.setenv(name, "secret")
    code = "import os; print(*os.environ)"
    result = run([sys.executable, "-c", code], repo, Developer(True))
    passed = result.stdout.split()
    assert "PATH" in passed
    assert not set(names) & set(passed)


@pytest.mark.parametrize("path", [".", "", ".:/usr/bin:/bin"])
def test_a_file_in_the_repository_cannot_stand_in_for_a_command(repo, monkeypatch, path):
    fake = repo / "git"
    fake.write_text("#!/bin/sh\necho fake\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", path)
    result = run(["git", "status"], repo, Developer(False))
    assert result.status == "ran"
    assert "fake" not in result.stdout


def test_exit_code_and_missing_program_are_reported(repo):
    result = run([sys.executable, "-c", "raise SystemExit(3)"], repo, Developer(True))
    assert (result.status, result.code) == ("ran", 3)
    assert run(["no-such-program"], repo, Developer(True)).status == "failed"
