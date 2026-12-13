"""Local log of the agent's actions: one JSON Lines file per task."""

import json
import os
import time
import uuid
from pathlib import Path


def open_log(repo: Path):
    """Return (path, write) for a new log file outside the repository."""
    state = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    folder = (Path(state) / "tern").resolve()
    if folder.is_relative_to(repo):
        raise ValueError(f"log directory {folder} is inside the repository")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / f"{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}.jsonl"

    def write(event: str, **data):
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"time": time.time(), "event": event, **data}) + "\n")

    return path, write
