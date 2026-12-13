"""T01: start in a local git repository, take the task, log outside the repository."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run(cwd, tmp_path, text="tests/test_x.py::test_y\n", state=None):
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT),
        "XDG_STATE_HOME": str(state or tmp_path / "state"),
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
    }
    return subprocess.run(
        [sys.executable, "-m", "tern.cli"],
        cwd=cwd, env=env, input=text, capture_output=True, text=True,
    )


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    (path / "sub").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path.resolve()


def logs(tmp_path):
    return list(tmp_path.glob("state/tern/*.jsonl"))


def test_folder_that_is_not_a_repository_is_refused(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    result = run(plain, tmp_path)
    assert result.returncode == 1
    assert "local git repository" in result.stderr
    assert not logs(tmp_path)


def test_launch_directory_sets_the_repository_and_shows_it(repo, tmp_path):
    result = run(repo / "sub", tmp_path)
    assert result.returncode == 0, result.stderr
    assert f"Repository: {repo}\n" in result.stdout


def test_task_is_logged_outside_the_repository(repo, tmp_path):
    run(repo, tmp_path)
    [log] = logs(tmp_path)
    assert not log.resolve().is_relative_to(repo)
    entry = json.loads(log.read_text().splitlines()[0])
    assert entry["event"] == "task_started"
    assert entry["task"] == "tests/test_x.py::test_y"
    assert entry["repo"] == str(repo)


def test_no_task_does_nothing(repo, tmp_path):
    result = run(repo, tmp_path, text="\n")
    assert result.returncode == 1
    assert not logs(tmp_path)


def test_log_directory_inside_the_repository_is_refused(repo, tmp_path):
    result = run(repo, tmp_path, state=repo / "state")
    assert result.returncode == 1
    assert "inside the repository" in result.stderr
    assert not (repo / "state").exists()
