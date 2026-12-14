"""The only way code is changed: show the diff, wait for approval, keep the original."""

import difflib
import os
import shutil
import stat
import subprocess
import sys
import unicodedata
import uuid
from pathlib import Path
from typing import Callable

from tern.files import _allowed

PACKAGES = {"site-packages", "dist-packages", "__pypackages__"}
ENVIRONMENT_MARKS = ("pyvenv.cfg", "conda-meta")
# Printable according to Python, but nothing appears on screen.
INVISIBLE = [(0x034F, 0x034F), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F),
             (0x2800, 0x2800), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFFA0, 0xFFA0),
             (0xE0100, 0xE01EF)]


def _hidden(char: str) -> bool:
    """True if the developer could not see this character in a diff."""
    if char in "\t\n":
        return False
    return not char.isprintable() or any(low <= ord(char) <= high for low, high in INVISIBLE)


def _fold(path: Path) -> list[str]:
    """Path parts as macOS compares them: case and Unicode form do not matter."""
    return [unicodedata.normalize("NFD", part).casefold() for part in path.parts]


def _own_places() -> list[Path]:
    """The agent's code, configuration and logs: its permissions and its record."""
    home = Path.home()
    places = [Path(__file__).parent, home / ".config" / "tern", home / ".local" / "state" / "tern"]
    places += [Path(os.environ[name]) / "tern"
               for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME") if os.environ.get(name)]
    return [place.resolve() for place in places]


def _writable(repo: Path, name: str) -> Path:
    """Return the real file for name, or raise ValueError saying why it cannot be written."""
    try:
        return _check(repo, name)
    except (OSError, RuntimeError) as error:  # older Pythons: long names, link loops
        raise ValueError(f"{name} cannot be used: {error}") from None


def _check(repo: Path, name: str) -> Path:
    path = _allowed(repo, name)  # outside the repository, .git and secret files
    inside = _fold(path.relative_to(repo))
    if PACKAGES.intersection(inside) or set(ENVIRONMENT_MARKS).intersection(inside) or any(
        (folder / mark).exists() for mark in ENVIRONMENT_MARKS
        for folder in path.parents if folder.is_relative_to(repo)
    ):
        raise ValueError(f"{name} is an installed package or an environment file")
    folded = _fold(path)
    if any(folded[:len(place.parts)] == _fold(place) for place in _own_places()):
        raise ValueError(f"{name} belongs to the agent")
    if path.exists() and not path.is_file():
        raise ValueError(f"{name} is not a file")
    if path.exists() and path.stat().st_nlink > 1:  # the other name could be anywhere
        raise ValueError(f"{name} is hard-linked")
    if path.exists():
        info = path.stat()
        locked = getattr(info, "st_flags", 0) & (stat.UF_IMMUTABLE | stat.UF_APPEND)
        if locked or not info.st_mode & stat.S_IWUSR:
            raise ValueError(f"{name} is read-only")
    return path


def _read(path: Path) -> str | None:
    """The file's exact text, or None if there is no file."""
    try:
        return path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return None


def _write(path: Path, text: str) -> None:
    """Replace the file in one step, so a failed write leaves the old one whole."""
    data = text.encode("utf-8")
    draft = path.with_name(f".tern-{uuid.uuid4().hex}")
    try:
        if path.exists():
            _copy(path, draft)
        with draft.open("wb") as file:
            file.write(data)
        os.replace(draft, path)
    finally:
        _discard(draft)


def _discard(draft: Path) -> None:
    """Remove a draft that was not swapped in."""
    try:
        draft.unlink(missing_ok=True)
    except PermissionError:
        if sys.platform != "darwin":
            raise
        # The copy took over a rule such as "deny delete"; drop its rules first.
        subprocess.run(["/bin/chmod", "-N", draft], capture_output=True)
        draft.unlink()


def _copy(source: Path, target: Path) -> None:
    """Copy a file with its permissions and extended attributes."""
    if sys.platform != "darwin":
        shutil.copy2(source, target)
    elif subprocess.run(["/bin/cp", "-p", source, target], capture_output=True).returncode:
        raise OSError(0, "cannot copy the file's attributes")  # Python cannot on macOS


def _visible(line: str) -> str:
    return "".join(f"<U+{ord(c):04X}>" if _hidden(c) else c for c in line)


def _diff(name: str, before: str | None, after: str) -> str:
    old = before or ""
    if all(text.count("\n") == text.count("\r\n") for text in (old, after)):  # all CRLF
        old, after = old.replace("\r\n", "\n"), after.replace("\r\n", "\n")
    source = "/dev/null" if before is None else f"a/{name}"
    lines = list(difflib.unified_diff(
        old.split("\n"), after.split("\n"), source, f"b/{name}", lineterm="",
    )) or [f"--- {source}", f"+++ b/{name}", "(empty file)"]
    # Control characters are spelled out, so the terminal cannot be made to hide a change.
    return "\n".join(map(_visible, lines))


class Editor:
    """Edits made in one session, so that they, and nothing else, can be undone."""

    def __init__(self, repo: Path):
        self.repo = repo.resolve()
        # ponytail: originals are held in memory; save them to disk when crash recovery is needed.
        self._done: list[tuple[str, Path, str | None, str]] = []

    def edit(self, name: str, old: str, new: str, approve: Callable[[str], bool]) -> bool:
        """Replace the one occurrence of old with new; an empty old creates a file.

        Returns False if the developer refuses. Raises ValueError if the edit cannot be made.
        """
        path = _writable(self.repo, name)
        try:
            before = _read(path)
        except (OSError, UnicodeDecodeError):
            raise ValueError(f"{name} cannot be read as text") from None
        plain_old, plain_new = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
        for text in (plain_old, plain_new):  # the diff could not tell these from typed text
            found = next(filter(_hidden, text), None)
            if found:
                raise ValueError(f"the edit has a hidden character, U+{ord(found):04X}")
        if before is not None:
            old, new = plain_old, plain_new
        if old == "":
            if before is not None:
                raise ValueError(f"{name} exists; give the text to replace")
            after = new
        else:
            if before is None:
                raise ValueError(f"{name} does not exist")
            if "\r\n" in before:  # read_file shows these endings as \n
                new = new.replace("\n", "\r\n")
                if old not in before or before.count("\n") == before.count("\r\n"):
                    old = old.replace("\n", "\r\n")
            if before.count(old) != 1:
                raise ValueError(f"the text to replace occurs {before.count(old)} times in {name}")
            after = before.replace(old, new)
        if after == before:
            raise ValueError("the edit changes nothing")
        if approve(_diff(path.relative_to(self.repo).as_posix(), before, after)) is not True:
            return False
        try:
            unchanged = _writable(self.repo, name) == path and _read(path) == before
        except (OSError, UnicodeDecodeError):  # it can no longer be read
            unchanged = False
        if not unchanged:
            raise ValueError(f"{name} changed while waiting for approval; nothing written")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            _write(path, after)
        except OSError as error:
            raise ValueError(f"{name} cannot be written: {error.strerror}") from None
        self._done.append((name, path, before, after))
        return True

    def undo(self) -> list[str]:
        """Take back the agent's edits, newest first.

        Returns the files left alone because someone else has changed them since.
        """
        left, stuck = set(), set()
        for index in reversed(range(len(self._done))):
            name, path, before, after = self._done[index]
            file = tuple(_fold(path))  # two spellings are one file
            try:
                # An older edit of a file that could not be undone is not tried.
                if file in stuck or _writable(self.repo, name) != path or _read(path) != after:
                    raise ValueError
                if before is None:
                    path.unlink()
                else:
                    _write(path, before)
            except (OSError, ValueError):
                stuck.add(file)
                left.add(name)
            else:
                del self._done[index]  # what is left can be tried again
        return sorted(left)
