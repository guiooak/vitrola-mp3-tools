"""File operations that can always be undone: an append-only log, tag backups, and the system trash.

Nothing is ever deleted for good: a removed file goes to the trash (INSTRUCTIONS.md section 1).
"""
from __future__ import annotations

import datetime
import json
import os
import shutil
import sys
import time
import urllib.parse
from pathlib import Path

from . import formats as F
from .core import McoError, sha256_file
from .work import UNDO_LOG, Work

# ------------------------------------------------------------------ trash

def trash_dir() -> Path | None:
    env = os.environ.get("MCO_TRASH_DIR")
    if env:
        return Path(env)
    if sys.platform == "darwin":
        return Path.home() / ".Trash"
    if os.name == "posix":
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        return Path(base) / "Trash"
    return None


def _unique(folder: Path, name: str) -> Path:
    cand = folder / name
    n = 2
    stem, suffix = os.path.splitext(name)
    while cand.exists() or cand.is_symlink():
        cand = folder / f"{stem}.{n}{suffix}"
        n += 1
    return cand


def send_to_trash(path: Path, work: Work) -> str:
    """Move a file or folder to the system trash. Returns where it went (kept in the log for undo)."""
    path = Path(path)
    base = trash_dir()
    if base is None:  # no system trash reachable without extra packages: a trash folder in the work folder
        base = work.path("trash")
    xdg = os.environ.get("MCO_TRASH_DIR") is None and sys.platform != "darwin" and os.name == "posix"
    files = base / "files" if xdg else base
    files.mkdir(parents=True, exist_ok=True)
    target = _unique(files, path.name)
    if xdg:
        info = base / "info"
        info.mkdir(parents=True, exist_ok=True)
        (info / (target.name + ".trashinfo")).write_text(
            "[Trash Info]\nPath=" + urllib.parse.quote(str(path.resolve())) + "\nDeletionDate="
            + datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S") + "\n", encoding="utf-8")
    shutil.move(str(path), str(target))
    return str(target)


def restore_from_trash(trash_path: str, original: Path) -> None:
    original.parent.mkdir(parents=True, exist_ok=True)
    if original.exists():
        raise McoError(f"cannot restore {original}: a file already has that name")
    shutil.move(trash_path, str(original))
    info = Path(trash_path).parent.parent / "info" / (Path(trash_path).name + ".trashinfo")
    if info.exists():
        info.unlink()  # the trash's own index entry, not data


# ------------------------------------------------------------------ the log

class Log:
    def __init__(self, work: Work, run: str):
        self.work = work
        self.path = work.path(UNDO_LOG)
        self.run = run
        self.backup_dir = work.path("backup")
        self._seq = 0
        if self.path.exists():
            with open(self.path, encoding="utf-8") as fh:
                self._seq = sum(1 for _ in fh)

    def write(self, op: str, **fields) -> dict:
        self._seq += 1
        entry = {"seq": self._seq, "run": self.run, "op": op, "time": time.time(), **fields}
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        return entry

    # -------------------------------------------------------------- operations

    def mkdirs(self, folder: Path) -> None:
        missing = []
        p = Path(folder)
        while not p.exists():
            missing.append(p)
            p = p.parent
        for d in reversed(missing):
            d.mkdir()
            self.write("mkdir", path=str(d))

    def copy(self, src: Path, dst: Path) -> None:
        if dst.exists():
            raise McoError(f"destination exists, not overwritten: {dst}")
        self.mkdirs(dst.parent)
        shutil.copy2(src, dst)
        self.write("copy", src=str(src), dst=str(dst), sha256=sha256_file(dst))

    def move(self, src: Path, dst: Path) -> None:
        if Path(src).resolve() == Path(dst).resolve():
            return
        if dst.exists() and not _same_file_other_case(src, dst):
            raise McoError(f"destination exists, not overwritten: {dst}")
        self.mkdirs(dst.parent)
        if _same_file_other_case(src, dst):
            tmp = dst.with_name(dst.name + ".mco-rename")
            os.rename(src, tmp)
            os.rename(tmp, dst)
        else:
            shutil.move(str(src), str(dst))
        self.write("move", src=str(src), dst=str(dst))

    def create(self, path: Path, data: bytes) -> None:
        """Write a new file (a cover, a converted lyrics file). Never over an existing one."""
        if path.exists():
            raise McoError(f"destination exists, not overwritten: {path}")
        self.mkdirs(path.parent)
        with open(path, "xb") as fh:
            fh.write(data)
        self.write("create", path=str(path), sha256=sha256_file(path))

    def backup(self, path: Path) -> dict:
        """Before changing a file in place: keep what is needed to put back every byte."""
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        sha = sha256_file(path)
        container = F.sniff(path)
        rng = F.audio_range_for_splice(path, container)
        name = f"{self._seq + 1:07d}"
        if rng:
            start, end = rng
            size = Path(path).stat().st_size
            with open(path, "rb") as fh:
                prefix = fh.read(start)
                fh.seek(end)
                suffix = fh.read(size - end)
            bfile = self.backup_dir / (name + ".splice")
            bfile.write_bytes(prefix + suffix)
            return {"kind": "splice", "file": str(bfile), "prefix": len(prefix), "sha256": sha, "container": container}
        bfile = self.backup_dir / (name + ".full")
        shutil.copy2(path, bfile)
        return {"kind": "full", "file": str(bfile), "sha256": sha}

    def changed(self, path: Path, backup: dict | None, what: str = "tags") -> None:
        self.write(what, path=str(path), backup=backup, sha256_after=sha256_file(path))

    def trash(self, path: Path) -> str:
        where = send_to_trash(path, self.work)
        self.write("trash", path=str(path), trash_path=where)
        return where

    def rmdir_if_empty(self, folder: Path, stop: Path) -> None:
        folder = Path(folder)
        while folder != stop and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
            self.write("rmdir", path=str(folder))
            folder = folder.parent


def sweep_empty_dirs(root: Path, log: Log) -> None:
    """Folders left without files inside the library are removed (an empty folder holds no data)."""
    root = Path(root)
    for d in sorted((p for p in root.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
        if d.is_dir() and not any(d.iterdir()):
            log.rmdir_if_empty(d, root)


def _same_file_other_case(a: Path, b: Path) -> bool:
    try:
        return Path(a).exists() and Path(b).exists() and os.path.samefile(a, b)
    except OSError:
        return False


def restore_backup(path: Path, backup: dict) -> None:
    if backup["kind"] == "full":
        tmp = Path(str(path) + ".mco-restore")
        shutil.copy2(backup["file"], tmp)
        os.replace(tmp, path)
    else:
        rng = F.audio_range_for_splice(path, backup["container"])
        if not rng:
            raise McoError(f"cannot find the audio of {path} to restore its tags")
        data = Path(backup["file"]).read_bytes()
        prefix, suffix = data[:backup["prefix"]], data[backup["prefix"]:]
        with open(path, "rb") as fh:
            fh.seek(rng[0])
            audio = fh.read(rng[1] - rng[0])
        tmp = Path(str(path) + ".mco-restore")
        tmp.write_bytes(prefix + audio + suffix)
        os.replace(tmp, path)
    if sha256_file(path) != backup["sha256"]:
        raise McoError(f"restored {path}, but its hash differs from the original")


def read_log(work: Work) -> list[dict]:
    p = work.path(UNDO_LOG)
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
