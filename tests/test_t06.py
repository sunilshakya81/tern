"""T06: no change without approval, undo takes back only the agent's edits."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import tern.edit
from tern.edit import Editor


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    (path / "app.py").write_bytes(b"x = 1\ny = 2\n")
    return path.resolve()


def yes(diff):
    return True


@pytest.mark.parametrize("answer", [False, None, "n"])
def test_refusal_changes_nothing(repo, answer):
    editor = Editor(repo)
    assert editor.edit("app.py", "x = 1", "x = 9", lambda diff: answer) is False
    assert editor.edit("new.py", "", "z\n", lambda diff: answer) is False
    assert (repo / "app.py").read_text() == "x = 1\ny = 2\n"
    assert not (repo / "new.py").exists()


def test_the_diff_is_shown_before_anything_is_written(repo):
    seen = []

    def approve(diff):
        seen.append((diff, (repo / "app.py").read_text()))
        return True

    assert Editor(repo).edit("app.py", "x = 1", "x = 9", approve)
    [(diff, then)] = seen
    assert "-x = 1" in diff and "+x = 9" in diff and "app.py" in diff
    assert then == "x = 1\ny = 2\n"
    assert (repo / "app.py").read_text() == "x = 9\ny = 2\n"


def test_undo_restores_uncommitted_work_and_removes_new_files(repo):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    editor.edit("app.py", "y = 2", "y = 9", yes)
    editor.edit("pkg/new.py", "", "z = 1\n", yes)
    assert editor.undo() == []
    assert (repo / "app.py").read_bytes() == b"x = 1\ny = 2\n"
    assert not (repo / "pkg" / "new.py").exists()


def test_undo_leaves_a_file_the_developer_has_changed(repo):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    editor.edit("new.py", "", "z = 1\n", yes)
    (repo / "app.py").write_text("mine\n")
    (repo / "new.py").write_text("mine too\n")
    assert editor.undo() == ["app.py", "new.py"]
    assert (repo / "app.py").read_text() == "mine\n"
    assert (repo / "new.py").read_text() == "mine too\n"


def test_a_change_between_two_edits_is_not_undone_away(repo):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    (repo / "app.py").write_text("x = 9\ny = 2\nmine\n")
    editor.edit("app.py", "y = 2", "y = 9", yes)
    assert editor.undo() == ["app.py"]
    assert (repo / "app.py").read_text() == "x = 9\ny = 2\nmine\n"


def test_a_change_while_waiting_for_approval_is_kept(repo):
    def approve(diff):
        (repo / "app.py").write_text("mine\n")
        return True

    with pytest.raises(ValueError, match="changed while waiting"):
        Editor(repo).edit("app.py", "x = 1", "x = 9", approve)
    assert (repo / "app.py").read_text() == "mine\n"


@pytest.mark.parametrize("name", [
    "../out.py", ".git/config", ".GIT/hooks/pre-commit", ".env", "key.pem",
    ".venv/bin/pytest", "env/lib/m.py", "lib/site-packages/m.py", "link_git", "link_env",
])
def test_protected_places_are_never_written_or_offered(repo, name):
    for folder in [".venv", "env"]:
        (repo / folder).mkdir()
        (repo / folder / "pyvenv.cfg").write_text("")
    (repo / "link_git").symlink_to(repo / ".git" / "config")
    (repo / "link_env").symlink_to(repo / ".env")
    with pytest.raises(ValueError):
        Editor(repo).edit(name, "", "bad\n", lambda diff: pytest.fail("asked"))


def test_the_agents_configuration_log_and_code_are_protected(repo, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(repo / "cfg"))
    monkeypatch.setenv("XDG_STATE_HOME", str(repo / "state"))
    monkeypatch.setattr(tern.edit, "__file__", str(repo / "agent" / "edit.py"))
    for name in ["cfg/tern/config.toml", "state/tern/log.jsonl", "agent/rules.py"]:
        with pytest.raises(ValueError, match="belongs to the agent"):
            Editor(repo).edit(name, "", "bad\n", yes)


def test_a_hard_link_is_not_written_through(repo, tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("safe\n")
    os.link(outside, repo / "linked.py")
    with pytest.raises(ValueError, match="hard-linked"):
        Editor(repo).edit("linked.py", "safe", "bad", yes)
    assert outside.read_text() == "safe\n"


@pytest.mark.parametrize("name, old, match", [
    ("app.py", "absent", "0 times"), ("app.py", " = ", "2 times"), ("app.py", "", "exists"),
    ("no.py", "x", "does not exist"), ("app.py", "x = 1", "changes nothing"),
    ("data.bin", "a", "cannot be read"), (".", "a", "not a file"),
    ("app.py/sub.py", "", "cannot be read"),
])
def test_an_edit_that_cannot_be_made_says_why(repo, name, old, match):
    (repo / "data.bin").write_bytes(b"\xff\xfe")
    with pytest.raises(ValueError, match=match):
        Editor(repo).edit(name, old, old if match == "changes nothing" else "new", yes)


def test_line_endings_and_file_mode_are_kept(repo):
    script = repo / "run.py"
    script.write_bytes(b"a\r\nb\r\n")
    script.chmod(0o755)
    editor = Editor(repo)
    editor.edit("run.py", "a\nb", "a\nc", yes)
    assert script.read_bytes() == b"a\r\nc\r\n"
    assert script.stat().st_mode & 0o777 == 0o755
    editor.undo()
    assert script.read_bytes() == b"a\r\nb\r\n"


@pytest.mark.parametrize("name", [
    "AGENT/rules.py", ".Config/tern/config.toml", ".conﬁg/tern/config.toml",
    "state/TERN/log.jsonl",
])
def test_the_agents_places_are_protected_under_any_spelling(repo, monkeypatch, name):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(repo / ".config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(repo / "state"))
    monkeypatch.setattr(tern.edit, "__file__", str(repo / "agent" / "edit.py"))
    with pytest.raises(ValueError, match="belongs to the agent"):
        Editor(repo).edit(name, "", "bad\n", yes)


def test_a_configuration_folder_reached_through_a_link_is_protected(repo, tmp_path, monkeypatch):
    (tmp_path / "link").symlink_to(repo / "cfg", target_is_directory=True)
    (repo / "cfg").mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "link"))
    with pytest.raises(ValueError, match="belongs to the agent"):
        Editor(repo).edit("cfg/tern/config.toml", "", "bad\n", yes)


@pytest.mark.parametrize("name", [
    "lib/ſite-packages/m.py", "lib/Dist-Packages/m.py", "lib/diſt-packages/m.py",
    "__pypackages__/3.12/lib/m.py", "conda/lib/os.py", "conda-meta/x.json",
    "pyvenv.cfg", "sub/PyVenv.cfg",
])
def test_every_kind_of_installed_package_is_protected(repo, name):
    (repo / "conda" / "conda-meta").mkdir(parents=True)
    with pytest.raises(ValueError, match="installed package"):
        Editor(repo).edit(name, "", "bad\n", yes)


def test_an_empty_new_file_is_still_named_in_the_diff(repo):
    seen = []
    Editor(repo).edit("a/b/conftest.py", "", "", lambda diff: seen.append(diff) or True)
    assert "/dev/null" in seen[0] and "b/a/b/conftest.py" in seen[0] and "empty" in seen[0]
    assert (repo / "a" / "b" / "conftest.py").read_bytes() == b""


@pytest.mark.parametrize("char", ["\r", "\x1b", "\x0c", " ", "‮", "\xa0", "\ud800"])
def test_new_text_with_a_hidden_character_is_refused(repo, char):
    with pytest.raises(ValueError, match="hidden character"):
        Editor(repo).edit("app.py", "x = 1", f"x = 1  #{char}y = 9", lambda d: pytest.fail("asked"))


@pytest.mark.parametrize("old, new", [("\r", "<U+000D>"), ("\x1b", "\\x1b")])
def test_a_hidden_character_cannot_be_swapped_for_text_that_looks_like_it(repo, old, new):
    (repo / "app.py").write_bytes(f"# note{old}y = 999\n".encode())
    with pytest.raises(ValueError, match="hidden character"):
        Editor(repo).edit("app.py", old, new, lambda diff: pytest.fail("asked"))


def test_tabs_are_shown_as_tabs(repo):
    seen = []
    Editor(repo).edit("app.py", "x = 1", "\tx = 1", seen.append)
    assert "+\tx = 1" in seen[0]


def test_the_diff_names_the_file_that_is_written(repo):
    (repo / "notes.txt").symlink_to(repo / "app.py")
    seen = []
    Editor(repo).edit("notes.txt", "x = 1", "x = 9", seen.append)
    assert "app.py" in seen[0] and "notes" not in seen[0]


@pytest.mark.parametrize("old, new", [("x = 1", "x = 1\nz = 3"), ("x = 1\n", "x = 1\r\nz = 3\n")])
def test_windows_line_endings_stay_consistent(repo, old, new):
    (repo / "app.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    seen = []
    Editor(repo).edit("app.py", old, new, lambda diff: seen.append(diff) or True)
    assert (repo / "app.py").read_bytes() == b"x = 1\r\nz = 3\r\ny = 2\r\n"
    assert "U+000D" not in seen[0]


def test_a_failed_write_leaves_the_file_whole(repo, monkeypatch):
    def full(source, target):
        raise OSError(28, "No space left on device")

    editor = Editor(repo)
    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", full)
        with pytest.raises(ValueError, match="cannot be written"):
            editor.edit("app.py", "x = 1", "x = 9", yes)
    assert (repo / "app.py").read_bytes() == b"x = 1\ny = 2\n"
    assert sorted(p.name for p in repo.iterdir()) == [".git", "app.py"]


def test_a_failed_undo_can_be_tried_again(repo, monkeypatch):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError(28, "full")))
        assert editor.undo() == ["app.py"]
    assert editor.undo() == []
    assert (repo / "app.py").read_bytes() == b"x = 1\ny = 2\n"


def test_undo_leaves_a_file_wholly_alone_once_one_edit_cannot_be_undone(repo):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    editor.edit("app.py", "y = 2", "y = 9", yes)
    (repo / "app.py").write_text("x = 9\ny = 2\n")  # the developer takes the second back
    assert editor.undo() == ["app.py"]
    assert (repo / "app.py").read_text() == "x = 9\ny = 2\n"


def swap(path, target, link):
    path.unlink()
    link(target, path)


def test_a_link_swapped_in_while_waiting_is_not_followed(repo):
    (repo / "other.py").write_text("x = 1\ny = 2\n")

    def approve(diff):
        swap(repo / "app.py", repo / "other.py", os.symlink)
        return True

    with pytest.raises(ValueError, match="changed while waiting"):
        Editor(repo).edit("app.py", "x = 1", "x = 9", approve)
    assert (repo / "other.py").read_text() == "x = 1\ny = 2\n"


def test_undo_does_not_write_through_a_hard_link_made_since(repo, tmp_path):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    os.link(repo / "app.py", tmp_path / "other")
    assert editor.undo() == ["app.py"]
    assert (tmp_path / "other").read_text() == "x = 9\ny = 2\n"


@pytest.mark.parametrize("end", ["\r\r\n", "\r"])
@pytest.mark.parametrize("content", [b"x = 1\ny = 2\n", b"x = 1\r\ny = 2\r\n"])
def test_a_stray_carriage_return_is_refused(repo, content, end):
    (repo / "app.py").write_bytes(content)
    with pytest.raises(ValueError, match="hidden character"):
        Editor(repo).edit("app.py", "x = 1", f"x = 1  # c{end}z", lambda d: pytest.fail("asked"))


def test_removing_a_line_break_leaves_no_stray_carriage_return(repo):
    (repo / "app.py").write_bytes(b"x\r\ny\r\n")
    Editor(repo).edit("app.py", "\ny", "y", yes)
    assert (repo / "app.py").read_bytes() == b"xy\r\n"


def test_mixed_line_endings_are_shown(repo):
    (repo / "app.py").write_bytes(b"a = 1\r\nb = 2\n")
    seen = []
    Editor(repo).edit("app.py", "b = 2", "b = 3", seen.append)
    assert "a = 1<U+000D>" in seen[0]


def test_two_spellings_of_a_file_are_undone_as_one(repo):
    if not (repo / "APP.py").exists():
        pytest.skip("the file system tells the spellings apart")
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    editor.edit("APP.py", "y = 2", "y = 9", yes)
    (repo / "app.py").write_text("x = 9\ny = 2\n")
    assert editor.undo() == ["APP.py", "app.py"]
    assert (repo / "app.py").read_text() == "x = 9\ny = 2\n"


def test_an_interrupted_undo_can_be_finished(repo, monkeypatch):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    editor.edit("app.py", "y = 2", "y = 9", yes)
    real, calls = os.replace, []

    def interrupted(source, target):
        calls.append(target)
        if len(calls) == 2:
            raise KeyboardInterrupt
        real(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", interrupted)
        with pytest.raises(KeyboardInterrupt):
            editor.undo()
    assert editor.undo() == []
    assert (repo / "app.py").read_bytes() == b"x = 1\ny = 2\n"


def test_an_undone_edit_is_not_undone_again(repo):
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    editor.undo()
    (repo / "app.py").write_text("x = 9\ny = 2\n")  # the developer makes the same change
    assert editor.undo() == []
    assert (repo / "app.py").read_text() == "x = 9\ny = 2\n"


@pytest.mark.parametrize("name", [".config/tern/config.toml", ".local/state/tern/log.jsonl"])
def test_the_usual_configuration_and_log_folders_are_protected(repo, monkeypatch, name):
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    monkeypatch.setenv("HOME", str(repo))  # a repository of dot files
    with pytest.raises(ValueError, match="belongs to the agent"):
        Editor(repo).edit(name, "", "bad\n", yes)


def test_a_differently_composed_accent_is_the_same_folder(repo, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(repo / "caf\u00e9"))
    with pytest.raises(ValueError, match="belongs to the agent"):
        Editor(repo).edit("cafe\u0301/tern/config.toml", "", "bad\n", yes)


@pytest.mark.parametrize("error", [OSError(63, "File name too long"), RuntimeError("Symlink loop")])
def test_older_python_errors_become_value_errors(repo, monkeypatch, error):
    def fail(*args):
        raise error

    monkeypatch.setattr(tern.edit, "_allowed", fail)
    with pytest.raises(ValueError, match="cannot be used"):
        Editor(repo).edit("app.py", "x = 1", "x = 9", yes)


def test_a_read_only_file_is_not_replaced(repo):
    (repo / "app.py").chmod(0o444)
    with pytest.raises(ValueError, match="read-only"):
        Editor(repo).edit("app.py", "x = 1", "x = 9", lambda diff: pytest.fail("asked"))


@pytest.mark.skipif(sys.platform != "darwin", reason="uses the macOS xattr and chflags tools")
def test_extended_attributes_are_kept_and_locked_files_refused(repo):
    app = repo / "app.py"
    subprocess.run(["xattr", "-w", "user.note", "mine", app], check=True)
    editor = Editor(repo)
    editor.edit("app.py", "x = 1", "x = 9", yes)
    editor.undo()
    read = subprocess.run(["xattr", "-p", "user.note", app], capture_output=True, text=True)
    assert read.stdout == "mine\n"
    subprocess.run(["chflags", "uchg", app], check=True)
    try:
        with pytest.raises(ValueError, match="read-only"):
            editor.edit("app.py", "x = 1", "x = 9", yes)
    finally:
        subprocess.run(["chflags", "nouchg", app], check=True)
    assert sorted(p.name for p in repo.iterdir()) == [".git", "app.py"]


@pytest.mark.parametrize("char", ["͏", "ᅟ", "⠀", "ㅤ", "️", "ﾠ",
                                  "\U000e0100"])
def test_a_character_that_shows_nothing_is_refused(repo, char):
    assert char.isprintable()  # so only the list of invisible characters stops it
    with pytest.raises(ValueError, match="hidden character"):
        Editor(repo).edit("app.py", "x = 1", f"x = 1{char}", lambda diff: pytest.fail("asked"))


@pytest.mark.skipif(sys.platform != "darwin", reason="uses a macOS access rule")
def test_a_delete_rule_leaves_no_draft_behind(repo):
    app = repo / "app.py"
    subprocess.run(["chmod", "+a", "everyone deny delete", app], check=True)
    try:
        with pytest.raises(ValueError, match="cannot be written"):
            Editor(repo).edit("app.py", "x = 1", "x = 9", yes)
        assert sorted(p.name for p in repo.iterdir()) == [".git", "app.py"]
        assert app.read_bytes() == b"x = 1\ny = 2\n"
    finally:
        for file in [app, *repo.glob(".tern-*")]:
            subprocess.run(["chmod", "-N", file], check=True)


@pytest.mark.parametrize("change", [lambda app: app.chmod(0o200),
                                    lambda app: app.write_bytes(b"\xff")])
def test_a_file_that_cannot_be_read_again_is_not_written(repo, change):
    def approve(diff):
        change(repo / "app.py")
        return True

    with pytest.raises(ValueError, match="changed while waiting"):
        Editor(repo).edit("app.py", "x = 1", "x = 9", approve)


@pytest.mark.skipif(sys.platform != "darwin", reason="only macOS copies with /bin/cp")
def test_a_failed_copy_writes_nothing(repo, monkeypatch):
    monkeypatch.setattr(tern.edit.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1))
    with pytest.raises(ValueError, match="cannot be written"):
        Editor(repo).edit("app.py", "x = 1", "x = 9", yes)
    assert (repo / "app.py").read_bytes() == b"x = 1\ny = 2\n"
