"""The work folder: session settings, file names, and the rule that it stays outside the library."""
from __future__ import annotations

import time
from pathlib import Path

from .core import McoError, is_inside, read_json, write_json

SESSION = "session.json"
INVENTORY = "inventory.json"
IDENTIFY = "identify.json"
MB_CACHE = "musicbrainz-cache.json"
PLAN_JSON = "plan.json"
PLAN_CSV = "plan.csv"
GENRE_DECISIONS = "genre-decisions.csv"
UNDO_LOG = "undo-log.jsonl"
ARTWORK_PLAN = "artwork-plan.json"
CONTACT_SHEET = "contact-sheet.jpg"
LYRICS_RESULT = "lyrics.json"
VERIFY = "verify.json"
STATE_FILE = ".vitrola-organizer.json"


class Work:
    def __init__(self, folder: str | Path):
        self.dir = Path(folder).expanduser().resolve()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.session = read_json(self.dir / SESSION, {}) or {}

    def path(self, name: str) -> Path:
        return self.dir / name

    def load(self, name: str, required: str | None = None):
        data = read_json(self.path(name))
        if data is None and required:
            raise McoError(f"{name} not found in the work folder: run `{required}` first")
        return data

    def save(self, name: str, data) -> None:
        write_json(self.path(name), data)

    def remember(self, **values) -> None:
        """Options given once are reused by later commands."""
        changed = False
        for k, v in values.items():
            if v is not None and self.session.get(k) != v:
                self.session[k] = v
                changed = True
        self.session.setdefault("started", time.time())
        if changed or not (self.dir / SESSION).exists():
            write_json(self.dir / SESSION, self.session)

    def get(self, key: str, default=None):
        return self.session.get(key, default)

    def check_outside(self, library: Path | None) -> None:
        """The app scans every subfolder: work files must never sit inside the library (contract 5.2)."""
        if library and (is_inside(self.dir, library) or is_inside(library, self.dir)):
            raise McoError(
                f"the work folder ({self.dir}) and the library ({library}) must not contain each other: "
                "the app scans every subfolder of the library, hidden ones included")

    def source(self) -> Path:
        s = self.get("source")
        if not s:
            raise McoError("no source folder: give --source")
        return Path(s)

    def library(self) -> Path:
        s = self.get("library")
        if not s:
            raise McoError("no library folder: give --library")
        return Path(s)
