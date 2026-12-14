"""T04: the target runs 3 times and the suite once; only a repeated call-phase failure counts."""

import os
import subprocess
import sys
import sysconfig
import venv
from pathlib import Path

import pytest

from tern.reproduce import CANNOT_RUN, FLAKY, PASSING, REPRODUCED, reproduce

SAMPLE = """
from pathlib import Path
import pytest

def count(name):
    file = Path(name + ".count")
    number = int(file.read_text()) + 1 if file.exists() else 1
    file.write_text(str(number))
    return number

def test_fails():
    count("fails")
    assert 1 == 2

def test_passes():
    count("passes")

def test_flaky():
    assert count("flaky") != 2

@pytest.fixture
def no_database():
    raise ConnectionError("database is not set up")

def test_setup_error(no_database):
    pass

@pytest.fixture
def bad_cleanup():
    yield
    raise RuntimeError("cleanup broke")

def test_teardown_error(bad_cleanup):
    assert False

@pytest.mark.skip
def test_skipped():
    pass

def test_prints_a_fake_result():
    print("FAILED test_sample.py::test_prints_a_fake_result")
"""


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    (path / "test_sample.py").write_text(SAMPLE)
    (path / ".venv").symlink_to(sys.prefix)  # an environment that has pytest
    return path.resolve()


def check(repo, name):
    events = []
    report = reproduce(repo, name, lambda event, **data: events.append((event, data)))
    assert [(event, data["outcome"]) for event, data in events] == [("reproduction", report.outcome)]
    return report


def times_run(repo, name):
    return int((repo / f"{name}.count").read_text())


def test_failing_test_is_reproduced_and_the_baseline_recorded(repo):
    report = check(repo, "test_sample.py::test_fails")
    assert report.outcome == REPRODUCED
    assert times_run(repo, "fails") == 4  # 3 target runs and the full suite
    assert times_run(repo, "passes") == 1
    assert "test_sample.py::test_passes" in report.passed
    assert "test_sample.py::test_fails" in report.failed
    assert "test_sample.py::test_setup_error" in report.failed


@pytest.mark.parametrize("name, outcome", [("passes", PASSING), ("flaky", FLAKY)])
def test_no_baseline_unless_reproduced(repo, name, outcome):
    report = check(repo, f"test_sample.py::test_{name}")
    assert (report.outcome, report.passed, report.failed) == (outcome, (), ())
    assert times_run(repo, name) == 3


def test_a_printed_fake_result_is_not_believed(repo):
    assert check(repo, "test_sample.py::test_prints_a_fake_result").outcome == PASSING


@pytest.mark.parametrize("name, phase, shown", [
    ("test_setup_error", "setup", "database is not set up"),
    ("test_teardown_error", "teardown", "cleanup broke"),
    ("test_missing", "not found", "not found"),
    ("test_skipped", "", "SKIPPED"),
])
def test_target_that_did_not_cleanly_fail_cannot_run(repo, name, phase, shown):
    report = check(repo, f"test_sample.py::{name}")
    assert (report.outcome, report.phase) == (CANNOT_RUN, phase)
    assert shown in report.output


@pytest.mark.parametrize("file", ["test_broken.py", "conftest.py"])
def test_import_error_is_a_collection_error(repo, file):
    (repo / "test_broken.py").write_text("def test_x():\n    pass\n")
    (repo / file).write_text("import no_such_module\ndef test_x():\n    pass\n")
    report = check(repo, "test_broken.py::test_x")
    assert (report.outcome, report.phase) == (CANNOT_RUN, "collection")
    assert "no_such_module" in report.output


def test_no_baseline_when_the_suite_cannot_be_collected(repo):
    (repo / "test_broken.py").write_text("import no_such_module\n")
    report = check(repo, "test_sample.py::test_fails")
    assert (report.outcome, report.phase) == (CANNOT_RUN, "collection")


@pytest.mark.parametrize("target", [
    "test_sample.py", "--co::x", "../test_out.py::test_x", "",
])
def test_what_is_not_one_test_in_the_repository_is_not_run(repo, target):
    assert check(repo, target).outcome == CANNOT_RUN
    assert not list(repo.glob("*.count"))


def test_without_a_project_environment_nothing_runs(repo, monkeypatch):
    (repo / ".venv").unlink()
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    report = check(repo, "test_sample.py::test_fails")
    assert report.outcome == CANNOT_RUN
    assert "environment" in report.reason
    assert not list(repo.glob("*.count"))


def test_the_active_environment_is_used_and_path_is_restored(repo, monkeypatch):
    (repo / ".venv").unlink()
    monkeypatch.setenv("VIRTUAL_ENV", sys.prefix)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")  # no project python on PATH
    assert check(repo, "test_sample.py::test_fails").outcome == REPRODUCED
    assert os.environ["PATH"] == "/usr/bin:/bin"


def test_tests_run_with_the_project_interpreter(repo, monkeypatch):
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    (repo / ".venv").unlink()
    venv.create(repo / ".venv")  # a real one, borrowing this environment's pytest
    site = next((repo / ".venv" / "lib").glob("python*/site-packages"))
    (site / "borrowed.pth").write_text(sysconfig.get_path("purelib"))
    (repo / "test_env.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        "def test_env():\n    Path('prefix').write_text(sys.prefix)\n"
    )
    assert check(repo, "test_env.py::test_env").outcome == PASSING
    assert Path((repo / "prefix").read_text()) == repo / ".venv"
    assert "VIRTUAL_ENV" not in os.environ
