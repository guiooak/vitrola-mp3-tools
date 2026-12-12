"""Step 1: list every file of the source, with format by content, tags, stream facts and audio hash."""
from __future__ import annotations

import collections
import os
import re
from pathlib import Path

from . import formats as F
from . import images as I
from . import tags as T
from .core import McoError, audio_extensions, image_extensions, sha256_file
from .work import INVENTORY, Work

LYRICS_EXT = {"lrc", "txt"}
JUNK_NAMES = {"thumbs.db", "desktop.ini", ".ds_store", "folder.ini"}


def detect_text_encoding(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1252"


def decode_text(raw: bytes) -> str:
    enc = detect_text_encoding(raw)
    try:
        text = raw.decode(enc)
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    return text.replace("\r\n", "\n").replace("\r", "\n")


_LRC_TIME = re.compile(r"\[\d{1,3}:\d{2}(?:[.:]\d{1,3})?\]")


def lyrics_facts(path: Path) -> dict:
    raw = Path(path).read_bytes()
    enc = detect_text_encoding(raw)
    # decode first: in UTF-16 the time tags are not visible in the raw bytes
    text = decode_text(raw)[:20000]
    return {"encoding": enc, "utf8_no_bom": enc == "utf-8", "synced": bool(_LRC_TIME.search(text)),
            "looks_like_lyrics": _looks_like_lyrics(text)}


def _looks_like_lyrics(text: str) -> bool:
    lines = [ln for ln in text.split("\n") if ln.strip()]
    return len(lines) >= 2 or bool(_LRC_TIME.search(text))


def describe_audio(path: Path, ext: str) -> dict:
    rec: dict = {"problems": []}
    container = F.sniff(path)
    rec["container"] = container
    if container == F.EMPTY:
        rec["problems"].append("empty")
        return rec
    if container == F.ARCHIVE:
        rec["problems"].append("archive")
        return rec
    if not F.matches_extension(ext, container):
        if container in F.CONTAINER_EXT:
            rec["problems"].append("wrong_extension")
            rec["real_ext"] = F.CONTAINER_EXT[container]
        else:
            rec["problems"].append("not_audio" if container == F.UNKNOWN else "unsupported_format")
            return rec
    real_ext = rec.get("real_ext", ext)
    fmt = T.format_of(real_ext, container)
    rec["format"] = fmt
    rec["write"] = T.write_mode(fmt)
    if container == F.MP4 and F.mp4_has_drm(path):
        rec["problems"].append("drm")
        rec["drm"] = True
    rec["stream"] = T.stream_info(path, container)
    rec["audio_hash"] = F.audio_hash(path, container)
    if rec["audio_hash"] is None:
        rec["problems"].append("no_audio_data")
    if container == F.FLAC:
        rec["flac_md5"] = F.flac_streaminfo_md5(path)
    if rec["write"] != "none":
        tags = T.read(path, container, real_ext)
        if tags.get("error"):
            rec["problems"].append("broken_tags")
        if tags.get("latin1"):
            rec["problems"].append("latin1")
        if tags.get("garbled"):
            rec["problems"].append("garbled_text")
        rec["tags"] = tags
    else:
        rec["tags"] = {}
    if rec["stream"].get("error") and "no_audio_data" not in rec["problems"]:
        rec["problems"].append("broken_header")
    return rec


def scan(root: Path, progress=print) -> list[dict]:
    root = Path(root)
    if not root.is_dir():
        raise McoError(f"source folder not found: {root}")
    exts = set(audio_extensions())
    imgs = set(image_extensions()) | {"gif", "bmp", "webp", "tif", "tiff"}
    records = []
    n = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.is_symlink() or not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            ext = p.suffix[1:].lower() if p.suffix else ""
            st = p.stat()
            rec = {"id": len(records), "path": rel, "ext": ext, "size": st.st_size, "mtime": st.st_mtime,
                   "sha256": sha256_file(p)}
            if ext in exts:
                rec["kind"] = "audio"
                rec.update(describe_audio(p, ext))
            elif ext in F.UNSUPPORTED_AUDIO_EXT:
                rec["kind"] = "unsupported_audio"
                rec["container"] = F.sniff(p)
                rec["problems"] = ["drm"] if ext == "m4p" or (rec["container"] == F.MP4 and F.mp4_has_drm(p)) else []
            elif ext in imgs:
                rec["kind"] = "image"
                rec["image"] = I.facts(p)
            elif ext in LYRICS_EXT:
                rec["kind"] = "lyrics"
                rec["lyrics"] = lyrics_facts(p)
            else:
                rec["kind"] = "other"
                if name.lower() in JUNK_NAMES:
                    rec["junk"] = True
            records.append(rec)
            n += 1
            if progress and n % 500 == 0:
                progress(f"  ... {n} files")
    return records


def summary(records: list[dict]) -> dict:
    kinds = collections.Counter(r["kind"] for r in records)
    fmts = collections.Counter(r.get("format") or r["ext"] for r in records if r["kind"] == "audio")
    problems = collections.Counter(p for r in records for p in r.get("problems", []))
    quality = collections.Counter((r.get("stream") or {}).get("quality") for r in records
                                  if r["kind"] == "audio" and (r.get("stream") or {}).get("quality"))
    return {"files": len(records), "kinds": dict(kinds), "formats": dict(fmts), "problems": dict(problems),
            "quality": dict(quality)}


def run(work: Work, source: Path, convert_formats: bool = False, out=print) -> dict:
    out(f"Inventory of {source}")
    records = scan(source, progress=out)
    data = {"source": str(Path(source).resolve()), "files": records, "summary": summary(records)}
    if convert_formats:
        convert(work, data, out)
    work.save(INVENTORY, data)
    s = data["summary"]
    out(f"Files: {s['files']}  ({', '.join(f'{k}: {v}' for k, v in sorted(s['kinds'].items()))})")
    if s["formats"]:
        out("Audio formats: " + ", ".join(f"{k}: {v}" for k, v in sorted(s["formats"].items())))
    if s["problems"]:
        out("Problems: " + ", ".join(f"{k}: {v}" for k, v in sorted(s["problems"].items())))
    out(f"Written: {work.path(INVENTORY)}")
    return data


# ------------------------------------------------------------------ optional conversion (--convert)

def convert(work: Work, data: dict, out=print) -> int:
    """Convert formats the app doesn't accept, and report-only formats, to MP3 (VBR, LAME quality 2).

    Only with --convert, which is the person's explicit choice. The originals are never changed: the
    MP3 copies go to the work folder and join their albums through the normal flow. DRM is never touched.
    """
    import shutil
    import subprocess

    import mutagen

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise McoError("--convert needs ffmpeg, which was not found; nothing was converted")
    root = Path(data["source"])
    dest_root = work.path("converted")
    added = []
    for rec in data["files"]:
        convertible = (rec["kind"] == "unsupported_audio" and "drm" not in rec.get("problems", [])
                       and rec.get("container") not in (F.EMPTY, F.ARCHIVE)) or \
                      (rec["kind"] == "audio" and rec.get("write") == "none" and not rec.get("problems"))
        if not convertible:
            continue
        src = root / rec["path"]
        rel = str(Path(rec["path"]).with_suffix(".mp3").as_posix())
        dst = dest_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        cmd = [ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-i", str(src), "-map", "0:a:0", "-map_metadata", "0",
               "-codec:a", "libmp3lame", "-q:a", "2", "-id3v2_version", "3", str(dst)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not dst.exists():
            rec.setdefault("problems", []).append("conversion_failed")
            continue
        try:
            before = getattr(getattr(mutagen.File(src), "info", None), "length", None)
        except Exception:
            before = None
        after = T.stream_info(dst, F.MP3).get("duration")
        if before and after and abs(before - after) > 1.0:
            rec.setdefault("problems", []).append("conversion_duration_differs")
            dst.unlink()  # our own temporary output in the work folder, never the person's file
            continue
        new = {"id": len(data["files"]) + len(added), "path": rel, "abs_path": str(dst), "ext": "mp3",
               "size": dst.stat().st_size, "mtime": dst.stat().st_mtime, "sha256": sha256_file(dst),
               "kind": "audio", "converted_from": rec["path"]}
        new.update(describe_audio(dst, "mp3"))
        added.append(new)
        rec.setdefault("problems", []).append("converted")
        rec["converted_to"] = rel
    data["files"].extend(added)
    data["summary"] = summary(data["files"])
    out(f"Converted to MP3: {len(added)} files (copies in {dest_root}; originals unchanged)")
    return len(added)
