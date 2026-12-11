"""Step 6: organize the lyrics files that already exist in the library (references/lyrics-files.md).

Same base name as the song, lowercase extension, UTF-8 without BOM, conflicts with the localized
suffix, orphans to the work folder. Never fetches lyrics.
"""
from __future__ import annotations

import collections
import time
from pathlib import Path

from .apply import lyrics_bytes
from .core import audio_extensions, match_key, read_json, similarity
from .fileops import Log
from .inventory import LYRICS_EXT, detect_text_encoding
from .text import clean_title, parse_file_name
from .work import LYRICS_RESULT, PLAN_JSON, STATE_FILE, Work


def _suffix(names: dict, n: int) -> str:
    base = names["fixed_names"]["lyrics_conflict_suffix"]
    import re
    return re.sub(r"2(?=\)?\s*$)", str(n), base)


def scan(library: Path, names: dict) -> list[dict]:
    """What to do with every lyrics file of the library."""
    exts = set(audio_extensions())
    actions = []
    for folder in sorted({p.parent for p in library.rglob("*") if p.is_file()}):
        files = [p for p in folder.iterdir() if p.is_file()]
        audio = [p for p in files if p.suffix[1:].lower() in exts]
        lyrics = sorted(p for p in files if p.suffix[1:].lower() in LYRICS_EXT)
        if not lyrics:
            continue
        stems = {p.stem.lower(): p for p in audio}
        taken = {p.name for p in lyrics}
        for lp in lyrics:
            ext = lp.suffix[1:].lower()
            target = stems.get(lp.stem.lower())
            rule = 1 if target else None
            if not target:
                lk = match_key(clean_title(lp.stem))
                target = next((a for a in audio if lk and match_key(clean_title(a.stem)) == lk), None)
                rule = 2 if target else None
            if not target:
                ln = parse_file_name(lp.stem)
                for a in audio:
                    an = parse_file_name(a.stem)
                    if ln.get("track") and ln.get("track") == an.get("track") and \
                            similarity(ln.get("title", ""), an.get("title", "")) >= 0.8:
                        target, rule = a, 3
                        break
            raw = lp.read_bytes()
            act = {"path": str(lp), "rule": rule, "encoding": detect_text_encoding(raw)}
            if not target:
                act["action"] = "orphan"
            else:
                want = f"{target.stem}.{ext}"
                act["action"] = "ok"
                if lp.name != want:
                    name, n = want, 1
                    while name in taken and name != lp.name:
                        other = folder / name
                        if other.exists() and lyrics_bytes(other.read_bytes()) == lyrics_bytes(raw):
                            act["action"] = "duplicate"  # identical content is not a conflict: keep one
                            break
                        n += 1
                        name = f"{target.stem}{_suffix(names, n)}.{ext}"
                    if act["action"] != "duplicate" and name != lp.name:
                        act["action"] = "rename"
                        act["to"] = str(folder / name)
                        act["conflict"] = n > 1
                        taken.discard(lp.name)
                        taken.add(name)
            if act["action"] in ("ok", "rename") and lyrics_bytes(raw) != raw:
                act["convert"] = True
            actions.append(act)
    return actions


def run(work: Work, library: Path | None, do_apply: bool, out=print) -> dict:
    plan = work.load(PLAN_JSON) or {}
    library = Path(library or plan.get("library") or work.library())
    work.check_outside(library)
    names = (read_json(library / STATE_FILE) or {}).get("names") or plan.get("names")
    if not names:
        from .core import Names, detect_locale
        names = Names.from_locale(detect_locale(work.get("locale"))).to_state()
    actions = scan(library, names)
    count = collections.Counter(a["action"] for a in actions)
    conv = sum(1 for a in actions if a.get("convert"))
    out(f"Lyrics files: {len(actions)} ({', '.join(f'{k}: {v}' for k, v in sorted(count.items()))}); "
        f"to convert to UTF-8: {conv}")
    result = {"actions": actions, "applied": False}
    if do_apply:
        log = Log(work, time.strftime("lyrics-%Y%m%d-%H%M%S"))
        for a in actions:
            p = Path(a["path"])
            if a["action"] == "orphan":
                rel = p.relative_to(library)
                log.move(p, work.path("orphan-lyrics") / rel)
            elif a["action"] == "duplicate":
                log.trash(p)
            else:
                if a["action"] == "rename":
                    log.move(p, Path(a["to"]))
                    p = Path(a["to"])
                if a.get("convert"):
                    backup = log.backup(p)
                    p.write_bytes(lyrics_bytes(p.read_bytes()))
                    log.changed(p, backup, what="rewrite")
        result["applied"] = True
        out("Done.")
    else:
        out("Nothing was changed. Run again with --apply.")
    work.save(LYRICS_RESULT, result)
    return result
