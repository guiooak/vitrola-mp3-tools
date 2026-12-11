"""`undo`: revert every logged change, newest first, and check the hashes."""
from __future__ import annotations

import collections
import os
import shutil
import time
from pathlib import Path

from .core import McoError, sha256_file
from .fileops import read_log, restore_backup, restore_from_trash, send_to_trash
from .work import INVENTORY, UNDO_LOG, Work


def run(work: Work, do_apply: bool, out=print) -> dict:
    entries = read_log(work)
    if not entries:
        out("Nothing to undo: the log is empty.")
        return {"undone": 0}
    count = collections.Counter(e["op"] for e in entries)
    out(f"{'Undoing' if do_apply else 'Simulation of undo'}: {len(entries)} logged changes "
        f"({', '.join(f'{k}: {v}' for k, v in sorted(count.items()))})")
    if not do_apply:
        out("Nothing was changed. Run again with --apply to undo.")
        return {"undone": 0, "simulated": len(entries)}
    problems = []
    for e in reversed(entries):
        try:
            _undo(e, work)
        except Exception as ex:
            problems.append({"seq": e["seq"], "op": e["op"], "error": f"{type(ex).__name__}: {ex}"})
    # the log of what was undone is kept, renamed, never deleted
    done = work.path(time.strftime("undo-log.undone-%Y%m%d-%H%M%S.jsonl"))
    os.replace(work.path(UNDO_LOG), done)
    # every source file must be back, byte for byte
    inv = work.load(INVENTORY)
    checked = 0
    if inv:
        root = Path(inv["source"])
        for rec in inv["files"]:
            if rec.get("abs_path"):  # a converted copy in the work folder, not a source file
                continue
            p = root / rec["path"]
            if not p.exists():
                problems.append({"seq": None, "op": "check", "error": f"missing after undo: {rec['path']}"})
            elif sha256_file(p) != rec["sha256"]:
                problems.append({"seq": None, "op": "check", "error": f"differs from the original: {rec['path']}"})
            checked += 1
    out(f"Undone: {len(entries)} changes; source files checked by hash: {checked}. "
        f"Problems: {len(problems)}. Log kept as {done.name}")
    for p in problems[:20]:
        out(f"  {p['op']} #{p['seq']}: {p['error']}")
    return {"undone": len(entries), "problems": problems, "checked": checked}


def _undo(e: dict, work: Work) -> None:
    op = e["op"]
    if op in ("copy", "create"):
        p = Path(e.get("dst") or e["path"])
        if p.exists():
            send_to_trash(p, work)  # a file this skill made: to the trash, never deleted
    elif op == "move":
        src, dst = Path(e["src"]), Path(e["dst"])
        if src.exists():
            raise McoError(f"cannot move back to {src}: something is there")
        src.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst), str(src))
    elif op in ("tags", "rewrite"):
        if e.get("backup"):
            restore_backup(Path(e["path"]), e["backup"])
    elif op == "trash":
        restore_from_trash(e["trash_path"], Path(e["path"]))
    elif op == "mkdir":
        p = Path(e["path"])
        if p.is_dir() and not any(p.iterdir()):
            p.rmdir()
    elif op == "rmdir":
        Path(e["path"]).mkdir(parents=True, exist_ok=True)
    else:
        raise McoError(f"unknown logged operation: {op}")
