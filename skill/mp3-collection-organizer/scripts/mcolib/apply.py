"""Step 4: copy (or move) each file, write its tags, carry its lyrics files. Logged for undo."""
from __future__ import annotations

import collections
import time
from pathlib import Path

from . import formats as F
from . import tags as T
from .core import McoError, contract, is_inside, write_json
from .fileops import Log, sweep_empty_dirs
from .inventory import decode_text
from .work import PLAN_JSON, STATE_FILE, Work

CONVERTED: list[str] = []   # lyrics files converted to UTF-8 during this run


def lyrics_bytes(raw: bytes) -> bytes:
    """UTF-8 without BOM, `\\n` line endings (contract 9.2)."""
    return decode_text(raw).encode("utf-8")


def _check(plan: dict, work: Work) -> Path:
    library = Path(plan["library"])
    work.check_outside(library)
    if plan.get("undecided_genres"):
        raise McoError(f"{plan['undecided_genres']} genre decisions are still open: decide them "
                       "(--genre-table) and run plan again before applying")
    dests = collections.Counter(e["dest"] for e in plan["entries"] if e["action"] not in ("skip",))
    twice = [d for d, n in dests.items() if n > 1]
    if twice:
        raise McoError(f"the plan sends two files to one name: {twice[:3]}; run plan again")
    return library


def run(work: Work, do_apply: bool, out=print) -> dict:
    plan = work.load(PLAN_JSON, required="plan")
    library = _check(plan, work)
    in_place = plan.get("in_place")
    entries = plan["entries"]
    acts = collections.Counter(e["action"] for e in entries)
    writes = sum(1 for e in entries if e["action"] in ("copy", "move", "keep", "replace") and e["write"] != "none")
    lyr = sum(1 for e in entries for x in e.get("lyrics", []) if x.get("dest"))
    out(f"{'Applying' if do_apply else 'Simulation'}: " + ", ".join(f"{k}: {v}" for k, v in sorted(acts.items()))
        + f"; tags written in {writes} files; {lyr} lyrics files")
    if not do_apply:
        for e in [e for e in entries if e["action"] not in ("skip", "none")][:15]:
            out(f"  {e['action']}: {e['src']} -> {e['dest']}")
        out("Nothing was changed. Run again with --apply after the person says yes.")
        return {"applied": False}

    CONVERTED.clear()
    run_id = time.strftime("apply-%Y%m%d-%H%M%S")
    log = Log(work, run_id)
    failures, done = [], collections.Counter()
    for e in entries:
        if e["action"] in ("skip", "none"):
            continue
        try:
            _apply_entry(e, library, log, in_place, Path(plan["source"]))
            done[e["action"]] += 1
        except Exception as ex:  # one file never stops the others; every failure is reported
            failures.append({"src": e["src"], "dest": e["dest"], "error": f"{type(ex).__name__}: {ex}"})
    if in_place:
        _clear_left_out(plan, library, work, log)
    _write_state(plan, library, log)
    result = {"applied": True, "run": run_id, "done": dict(done), "failures": failures,
              "lyrics_converted": len(CONVERTED)}
    write_json(work.path("apply-result.json"), result)
    out("Done: " + ", ".join(f"{k}: {v}" for k, v in sorted(done.items())))
    if failures:
        out(f"Failures: {len(failures)} (see {work.path('apply-result.json')})")
    return result


def _apply_entry(e: dict, library: Path, log: Log, in_place: bool, source: Path) -> None:
    src = Path(e["src_abs"])
    dst = library / e["dest"]
    container, ext = e["container"], e["ext"]
    backup = None
    if e["action"] == "copy":
        log.copy(src, dst)
        T.make_writable(dst)
    elif e["action"] == "move":
        if not in_place:
            raise McoError("move is only used when organizing in place")
        log.move(src, dst)
        backup = log.backup(dst) if e["write"] != "none" else None
    elif e["action"] == "keep":
        backup = log.backup(dst) if e["write"] != "none" else None
    elif e["action"] == "replace":
        old_tags = T.read(dst, F.sniff(dst), dst.suffix[1:])
        log.trash(dst)
        log.copy(src, dst)
        T.make_writable(dst)
        values = {k: old_tags.get(k) for k in T.FIELDS}
        T.write(dst, container, ext, values)
        log.changed(dst, None)
        _check_audio(dst, e)
        _carry_lyrics(e, source, library, log, in_place)
        return
    if e["write"] != "none":
        T.write(dst, container, ext, e["tags"])
        log.changed(dst, backup)
    _check_audio(dst, e)
    _carry_lyrics(e, source, library, log, in_place)


def _check_audio(dst: Path, e: dict) -> None:
    """The audio hash must be the original's; FLAC's STREAMINFO MD5 too (INSTRUCTIONS.md section 6)."""
    if e.get("audio_hash") and F.audio_hash(dst) != e["audio_hash"]:
        raise McoError(f"the audio of {dst} changed while writing tags")
    if e.get("flac_md5") and F.flac_streaminfo_md5(dst) != e["flac_md5"]:
        raise McoError(f"the FLAC STREAMINFO MD5 of {dst} changed")


def _carry_lyrics(e: dict, source: Path, library: Path, log: Log, in_place: bool) -> None:
    """Lyrics follow their audio, always (references/lyrics-files.md)."""
    for lyr in e.get("lyrics", []):
        if not lyr.get("dest"):
            continue
        lsrc = source / lyr["src"]
        ldst = library / lyr["dest"]
        raw = lsrc.read_bytes()
        good = lyrics_bytes(raw)
        if ldst.exists() and ldst.resolve() != lsrc.resolve():
            if ldst.read_bytes() == good:
                continue  # identical: keep one
            raise McoError(f"a different lyrics file already has the name {ldst}")
        if good != raw:
            CONVERTED.append(str(ldst))
        if in_place:
            log.move(lsrc, ldst)
            if good != raw:
                backup = log.backup(ldst)
                ldst.write_bytes(good)
                log.changed(ldst, backup, what="rewrite")
        else:
            log.create(ldst, good)


def _clear_left_out(plan: dict, library: Path, work: Work, log: Log) -> None:
    """In place, files that aren't music leave the library for the work folder (never deleted)."""
    dest_root = work.path("left-out")
    for lo in plan.get("left_out", []):
        p = library / lo["path"]
        if p.exists() and is_inside(p, library):
            log.move(p, dest_root / lo["path"])
    sweep_empty_dirs(library, log)


def _write_state(plan: dict, library: Path, log: Log) -> None:
    """`.vitrola-organizer.json`: the library's contract version, locale and names (contract 7.3)."""
    import json
    path = library / STATE_FILE
    state = {"contract_version": contract()["version"], "locale": plan["locale"], "names": plan["names"],
             "tool": "Mp3 Collection Organizer"}
    data = (json.dumps(state, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    if path.exists():
        if path.read_bytes() == data:
            return
        backup = log.backup(path)
        path.write_bytes(data)
        log.changed(path, backup, what="rewrite")
    else:
        log.create(path, data)
