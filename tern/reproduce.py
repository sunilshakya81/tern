"""Reproduce the target test and record the baseline, before anything is edited."""

import os
import re
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

from tern.run import run

REPRODUCED, PASSING, FLAKY, CANNOT_RUN = "reproduced", "passing", "flaky", "cannot run"
RUNS = 3
PYTEST = ["python", "-m", "pytest", "-q", "-rA", "--tb=short"]


class Report(NamedTuple):
    outcome: str
    reason: str = ""
    phase: str = ""  # where it could not run: "collection", "setup", "teardown" or "not found"
    output: str = ""  # pytest's own output, for "cannot run"
    passed: tuple[str, ...] = ()  # baseline
    failed: tuple[str, ...] = ()  # baseline, errors included


def reproduce(repo: Path, target: str, write) -> Report:
    """Run target 3 times, then the full suite once if it failed every time."""
    report = _reproduce(repo.resolve(), target)
    write("reproduction", target=target, **report._asdict())
    return report


def _reproduce(repo: Path, target: str) -> Report:
    if "::" not in target or target.startswith("-"):
        return Report(CANNOT_RUN, "name one test, as path/to/test_file.py::test_name")
    env = _project_environment(repo)
    if env is None:
        return Report(CANNOT_RUN, "no project Python environment: .venv, venv or an active one")

    with _activated(env):
        seen = set()
        for _ in range(RUNS):
            done = _pytest(repo, target)
            statuses = {status for status, _ in _results(done.stdout)}
            if done.status != "ran" or done.code not in (0, 1) or "ERROR" in statuses:
                return _cannot_run("the target test did not run", done)
            if "FAILED" in statuses:
                seen.add("FAILED")
            elif "PASSED" in statuses:
                seen.add("PASSED")
            else:
                return _cannot_run("the target test was skipped or expected to fail", done)
        if seen == {"PASSED"}:
            return Report(PASSING, f"passed {RUNS} times")
        if len(seen) > 1:
            return Report(FLAKY, f"passed and failed within {RUNS} runs")

        done = _pytest(repo)
        results = _results(done.stdout)
        if done.status != "ran" or done.code not in (0, 1) or not results:
            return _cannot_run("the full suite did not run, so there is no baseline", done)

    return Report(
        REPRODUCED, f"failed {RUNS} times",
        passed=tuple(name for status, name in results if status == "PASSED"),
        failed=tuple(name for status, name in results if status != "PASSED"),
    )


def _project_environment(repo: Path) -> Path | None:
    active = os.environ.get("VIRTUAL_ENV")
    for env in (repo / ".venv", repo / "venv", Path(active) if active else None):
        if env and env.is_absolute() and (env / "bin" / "python").is_file():
            return env
    return None


@contextmanager
def _activated(env: Path):
    """What `source env/bin/activate` does, so the plain `python` the rules allow is this one."""
    before = {name: os.environ.get(name) for name in ("PATH", "VIRTUAL_ENV")}
    os.environ["PATH"] = f"{env / 'bin'}{os.pathsep}{before['PATH'] or os.defpath}"
    os.environ["VIRTUAL_ENV"] = str(env)
    try:
        yield
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _pytest(repo: Path, *target: str):
    # Test commands are automatic; if the rules ever disagree, refuse rather than approve.
    return run([*PYTEST, *target], repo, approve=lambda argv: False)


def _results(output: str) -> list[tuple[str, str]]:
    """(PASSED, FAILED or ERROR; test id) from pytest's short summary."""
    _, _, summary = output.rpartition(" short test summary info ")
    return [(status, rest.split(" - ")[0])
            for status, rest in re.findall(r"^(PASSED|FAILED|ERROR) (.+)$", summary, re.M)]


def _cannot_run(reason: str, done) -> Report:
    if done.status != "ran":
        reason = f"{reason}: command {done.status}"
    output = done.stdout + done.stderr
    stage = re.search(r"ERROR at (setup|teardown) of ", output)
    if stage:
        phase = stage[1]
    elif "ERROR collecting " in output or "while loading conftest" in output:
        phase = "collection"
    elif "ERROR: not found" in output or "file or directory not found" in output:
        phase = "not found"
    else:
        phase = ""
    return Report(CANNOT_RUN, reason, phase, output)
