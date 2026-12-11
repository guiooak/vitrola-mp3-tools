"""Reading and writing tags, per format (contract section 4, references/tags-by-format.md)."""
from __future__ import annotations

import base64
import hashlib
import io
import os
import re
import stat
import struct
from pathlib import Path

from mutagen.flac import FLAC as MFLAC
from mutagen.flac import Picture
from mutagen.id3 import APIC, ID3, TALB, TCON, TIT2, TPE1, TPE2, TPOS, TRCK, TXXX, TYER, Encoding, ID3NoHeaderError
from mutagen.mp3 import MP3 as MMP3
from mutagen.mp4 import MP4 as MMP4
from mutagen.mp4 import MP4Cover, MP4FreeForm
from mutagen.oggflac import OggFLAC
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis
from mutagen.wave import WAVE

from . import formats as F
from .core import contract
from .text import is_garbled

KEEP = object()          # keep the embedded pictures as they are

FIELDS = ["title", "artist", "album_artist", "album", "year", "track", "track_total", "disc",
          "disc_total", "genre", "country"]

_TEXT_ID3 = {"title": "TIT2", "artist": "TPE1", "album_artist": "TPE2", "album": "TALB", "genre": "TCON"}
_VORBIS = {"title": "TITLE", "artist": "ARTIST", "album_artist": "ALBUMARTIST", "album": "ALBUM",
           "genre": "GENRE", "country": "ARTISTCOUNTRY"}
_MP4 = {"title": "\xa9nam", "artist": "\xa9ART", "album_artist": "aART", "album": "\xa9alb", "genre": "\xa9gen"}
_MP4_COUNTRY = "----:com.apple.iTunes:ARTISTCOUNTRY"


def format_of(ext: str, container: str) -> str | None:
    """Contract format id (contract.json `formats`) for an accepted extension and its real container."""
    ext = ext.lower()
    if container == F.MP3:
        return "mp3"
    if container == F.FLAC:
        return "flac"
    if container == F.OGG:
        return "opus" if ext == "opus" else "ogg"
    if container == F.MP4:
        return "3gp" if ext == "3gp" else "mp4"
    if container == F.WAV:
        return "wav"
    if container == F.MATROSKA:
        return "mka"
    if container == F.AMR:
        return "amr"
    if container == F.ADTS:
        return "aac_adts"
    return None


def write_mode(fmt: str | None) -> str:
    for f in contract()["formats"]:
        if f["id"] == fmt:
            return f["write"]
    return "none"


def _year(value) -> str | None:
    m = re.search(r"\b(\d{4})\b", str(value or ""))
    return m.group(1) if m else None


def _split_num(value) -> tuple[int | None, int | None]:
    s = str(value or "").strip()
    m = re.match(r"^\s*(\d+)\s*(?:/\s*(\d+))?", s)
    if not m:
        return None, None
    n = int(m.group(1))
    t = int(m.group(2)) if m.group(2) else None
    return (n or None), (t or None)


def _first(v):
    if isinstance(v, (list, tuple)):
        return v[0] if v else None
    return v


def _picture_info(data: bytes) -> dict:
    from PIL import Image
    info = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    try:
        with Image.open(io.BytesIO(data)) as im:
            info["width"], info["height"] = im.size
    except Exception:
        info["width"] = info["height"] = 0
    return info


# ------------------------------------------------------------------ reading

def read(path: Path, container: str, ext: str, with_pictures: bool = False) -> dict:
    """Logical fields, plus facts about the tags: version, Latin-1, lyrics, pictures."""
    fmt = format_of(ext, container)
    out: dict = {k: None for k in FIELDS}
    out.update({"lyrics": False, "lyrics_sha": None, "pictures": [], "latin1": False, "garbled": False,
                "id3_version": None, "id3v1": False, "v24_frames": [], "frames": [], "numeric_genre": False})
    pics: list[bytes] = []
    try:
        if fmt in ("mp3", "wav"):
            _read_id3(path, fmt, out, pics)
            if fmt == "wav":
                _read_wav_info(path, out)
        elif fmt == "flac":
            f = MFLAC(path)
            _read_vorbis(f.tags or {}, out)
            pics += [p.data for p in f.pictures]
        elif fmt in ("ogg", "opus"):
            cls = {"Vorbis": OggVorbis, "Opus": OggOpus, "FLAC": OggFLAC}.get(F.ogg_codec(path) or "", None)
            if cls:
                f = cls(path)
                _read_vorbis(f.tags or {}, out)
                for b64 in (f.tags or {}).get("METADATA_BLOCK_PICTURE", []):
                    try:
                        pics.append(Picture(base64.b64decode(b64)).data)
                    except Exception:
                        pass
        elif fmt in ("mp4", "3gp"):
            f = MMP4(path)
            _read_mp4(f.tags or {}, out, pics)
    except Exception as e:  # broken header: reported by the inventory
        out["error"] = f"{type(e).__name__}: {e}"
    out["pictures"] = [_picture_info(p) for p in pics]
    if with_pictures:
        out["picture_data"] = pics
    out["garbled"] = any(is_garbled(out.get(k)) for k in ("title", "artist", "album_artist", "album", "genre"))
    return out


def _read_id3(path: Path, fmt: str, out: dict, pics: list) -> None:
    if fmt == "mp3":
        with open(path, "rb") as fh:
            fh.seek(-128, os.SEEK_END) if Path(path).stat().st_size >= 128 else None
            out["id3v1"] = fh.read(3) == b"TAG"
        try:
            tags = ID3(path, translate=False)
            if tags.version < (2, 3, 0):
                tags = ID3(path)
        except ID3NoHeaderError:
            return
    else:
        w = WAVE(path)
        tags = w.tags
        if tags is None:
            return
    out["id3_version"] = f"2.{tags.version[1]}"
    ids = [f.FrameID for f in tags.values()]
    out["frames"] = sorted(set(ids))
    forbidden = set(contract()["tag_systems"]["id3v23"]["forbidden_frames"])
    out["v24_frames"] = sorted(set(ids) & forbidden)
    for fr in tags.values():
        if hasattr(fr, "encoding") and hasattr(fr, "text") and fr.encoding == Encoding.LATIN1:
            texts = fr.text if isinstance(fr.text, list) else [fr.text]
            if any(any(ord(c) > 127 for c in str(t)) for t in texts):
                out["latin1"] = True
            out.setdefault("latin1_frames", []).append(fr.FrameID)
    for k, fid in _TEXT_ID3.items():
        if fid in tags:
            out[k] = str(_first(tags[fid].text) or "") or None
    if out["genre"] and re.fullmatch(r"\(?\d+\)?", out["genre"].strip()):
        out["numeric_genre"] = True
    for fid in ("TYER", "TDRC", "TORY", "TDOR"):
        if fid in tags and _year(_first(tags[fid].text)):
            out["year"] = _year(_first(tags[fid].text))
            break
    if "TRCK" in tags:
        out["track"], out["track_total"] = _split_num(_first(tags["TRCK"].text))
    if "TPOS" in tags:
        out["disc"], out["disc_total"] = _split_num(_first(tags["TPOS"].text))
    for fr in tags.getall("TXXX"):
        if fr.desc.upper() == "ARTISTCOUNTRY":
            out["country"] = str(_first(fr.text) or "") or None
    uslt = tags.getall("USLT")
    if uslt:
        out["lyrics"] = True
        out["lyrics_sha"] = hashlib.sha256("\n".join(u.text for u in uslt).encode()).hexdigest()
    pics += [p.data for p in tags.getall("APIC")]


def _read_wav_info(path: Path, out: dict) -> None:
    info = wav_info(path)
    keys = {"INAM": "title", "IART": "artist", "IPRD": "album", "IGNR": "genre"}
    for cid, k in keys.items():
        if not out.get(k) and info.get(cid):
            out[k] = info[cid]
    if not out.get("year") and info.get("ICRD"):
        out["year"] = _year(info["ICRD"])
    if not out.get("track") and info.get("ITRK"):
        out["track"], _ = _split_num(info["ITRK"])


def _read_vorbis(tags, out: dict) -> None:
    def get(key):
        v = tags.get(key) if hasattr(tags, "get") else None
        return _first(v) if v else None

    for k, key in _VORBIS.items():
        v = get(key)
        out[k] = str(v) if v else None
    out["year"] = _year(get("DATE") or get("ORIGINALDATE") or get("YEAR"))
    n, t = _split_num(get("TRACKNUMBER"))
    out["track"] = n
    out["track_total"] = t or _split_num(get("TRACKTOTAL") or get("TOTALTRACKS"))[0]
    d, dt = _split_num(get("DISCNUMBER"))
    out["disc"] = d
    out["disc_total"] = dt or _split_num(get("DISCTOTAL") or get("TOTALDISCS"))[0]
    lyr = [str(x) for key in ("LYRICS", "UNSYNCEDLYRICS") for x in (tags.get(key) or [])]
    if lyr:
        out["lyrics"] = True
        out["lyrics_sha"] = hashlib.sha256("\n".join(lyr).encode()).hexdigest()


def _read_mp4(tags, out: dict, pics: list) -> None:
    for k, atom in _MP4.items():
        v = _first(tags.get(atom))
        out[k] = str(v) if v else None
    out["year"] = _year(_first(tags.get("\xa9day")))
    trkn = _first(tags.get("trkn"))
    if trkn:
        out["track"], out["track_total"] = (trkn[0] or None), (trkn[1] or None)
    disk = _first(tags.get("disk"))
    if disk:
        out["disc"], out["disc_total"] = (disk[0] or None), (disk[1] or None)
    if not out["genre"] and tags.get("gnre"):
        out["numeric_genre"] = True
    out["frames"] = sorted(tags.keys())
    c = _first(tags.get(_MP4_COUNTRY))
    if c:
        out["country"] = bytes(c).decode("utf-8", "replace")
    lyr = _first(tags.get("\xa9lyr"))
    if lyr:
        out["lyrics"] = True
        out["lyrics_sha"] = hashlib.sha256(str(lyr).encode()).hexdigest()
    pics += [bytes(c) for c in tags.get("covr", [])]


# ------------------------------------------------------------------ writing

def make_writable(path: Path) -> None:
    mode = os.stat(path).st_mode
    if not mode & stat.S_IWUSR:
        os.chmod(path, mode | stat.S_IWUSR)


def write(path: Path, container: str, ext: str, values: dict, cover=KEEP) -> str:
    """Rewrite the tags of one file from scratch. Returns the write mode used ("full", "best_effort" or "none").

    `values` holds the logical fields; `cover` is JPEG bytes, None (remove) or KEEP.
    Lyrics and the other kept fields of each format are preserved.
    """
    fmt = format_of(ext, container)
    mode = write_mode(fmt)
    if mode == "none":
        return "none"
    make_writable(path)
    if fmt == "mp3":
        _write_mp3(path, values, cover)
    elif fmt == "wav":
        _write_wav(path, values, cover)
    elif fmt == "flac":
        _write_flac(path, values, cover)
    elif fmt in ("ogg", "opus"):
        _write_ogg(path, values, cover)
    elif fmt == "mp4":
        _write_mp4(path, values, cover)
    return mode


def _track_text(n, total) -> str | None:
    if not n:
        return None
    return f"{n}/{total}" if total else str(n)


def _id3_frames(values: dict) -> list:
    enc = Encoding.UTF16
    frames = []
    cls = {"title": TIT2, "artist": TPE1, "album_artist": TPE2, "album": TALB, "genre": TCON}
    for k, c in cls.items():
        if values.get(k):
            frames.append(c(encoding=enc, text=[str(values[k])]))
    if values.get("year"):
        frames.append(TYER(encoding=enc, text=[str(values["year"])]))
    t = _track_text(values.get("track"), values.get("track_total"))
    if t:
        frames.append(TRCK(encoding=enc, text=[t]))
    if values.get("disc") and values.get("disc_total") and values["disc_total"] > 1:
        frames.append(TPOS(encoding=enc, text=[f"{values['disc']}/{values['disc_total']}"]))
    if values.get("country"):
        frames.append(TXXX(encoding=enc, desc="ARTISTCOUNTRY", text=[values["country"]]))
    return frames


def _apply_id3(tags: ID3, values: dict, cover) -> None:
    keep = tags.getall("USLT")
    old_pics = tags.getall("APIC")
    tags.clear()
    for fr in keep:
        tags.add(fr)
    for fr in _id3_frames(values):
        tags.add(fr)
    if cover is KEEP:
        for p in old_pics:
            tags.add(p)
    elif cover:
        tags.add(APIC(encoding=Encoding.UTF16, mime="image/jpeg", type=3, desc="", data=cover))
    tags.update_to_v23()
    for fr in tags.values():
        if hasattr(fr, "encoding") and fr.FrameID != "USLT":
            fr.encoding = Encoding.UTF16


def _write_mp3(path: Path, values: dict, cover) -> None:
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    _apply_id3(tags, values, cover)
    tags.save(path, v2_version=3, v1=0)
    _strip_id3v1_and_ape(path)


def _strip_id3v1_and_ape(path: Path) -> None:
    """No ID3v1 and no APEv2 at the end (contract 4.2). Tag bytes only, never audio."""
    size = Path(path).stat().st_size
    end = F._mp3_end(path)
    if end < size:
        with open(path, "r+b") as fh:
            fh.truncate(end)


def _write_wav(path: Path, values: dict, cover) -> None:
    w = WAVE(path)
    if w.tags is None:
        w.add_tags()
    _apply_id3(w.tags, values, cover)
    w.tags.save(path, v2_version=3)
    info = {"INAM": values.get("title"), "IART": values.get("artist"), "IPRD": values.get("album"),
            "ICRD": values.get("year"), "IGNR": values.get("genre"),
            "ITRK": str(values["track"]) if values.get("track") else None}
    write_wav_info(path, {k: v for k, v in info.items() if v})


def _vorbis_values(values: dict) -> dict:
    v = {}
    for k, key in _VORBIS.items():
        if values.get(k):
            v[key] = str(values[k])
    if values.get("year"):
        v["DATE"] = str(values["year"])
    if values.get("track"):
        v["TRACKNUMBER"] = str(values["track"])
        if values.get("track_total"):
            v["TRACKTOTAL"] = str(values["track_total"])
    if values.get("disc") and values.get("disc_total") and values["disc_total"] > 1:
        v["DISCNUMBER"] = str(values["disc"])
        v["DISCTOTAL"] = str(values["disc_total"])
    return v


def _new_picture(data: bytes) -> Picture:
    from PIL import Image
    pic = Picture()
    pic.type = 3
    pic.mime = "image/jpeg"
    pic.desc = ""
    with Image.open(io.BytesIO(data)) as im:
        pic.width, pic.height = im.size
        pic.depth = 24
    pic.data = data
    return pic


def _write_flac(path: Path, values: dict, cover) -> None:
    f = MFLAC(path)
    preserve = contract()["tag_systems"]["vorbis_flac"]["preserve"]
    kept = {k: f.tags[k] for k in preserve if f.tags and k in f.tags}
    if f.tags is None:
        f.add_tags()
    f.tags.clear()
    for k, vals in kept.items():
        f.tags[k] = vals
    for k, v in _vorbis_values(values).items():
        f.tags[k] = [v]
    if cover is not KEEP:
        f.clear_pictures()
        if cover:
            f.add_picture(_new_picture(cover))
    f.save(deleteid3=False)


def _write_ogg(path: Path, values: dict, cover) -> None:
    cls = {"Vorbis": OggVorbis, "Opus": OggOpus, "FLAC": OggFLAC}[F.ogg_codec(path)]
    f = cls(path)
    preserve = contract()["tag_systems"]["vorbis_ogg"]["preserve"]
    kept = {k: f.tags[k] for k in preserve if k in f.tags}
    pics = f.tags.get("METADATA_BLOCK_PICTURE", [])
    f.tags.clear()
    for k, vals in kept.items():
        f.tags[k] = vals
    for k, v in _vorbis_values(values).items():
        f.tags[k] = [v]
    if cover is KEEP:
        if pics:
            f.tags["METADATA_BLOCK_PICTURE"] = pics
    elif cover:
        f.tags["METADATA_BLOCK_PICTURE"] = [base64.b64encode(_new_picture(cover).write()).decode("ascii")]
    f.save()


def _write_mp4(path: Path, values: dict, cover) -> None:
    f = MMP4(path)
    if f.tags is None:
        f.add_tags()
    lyr = f.tags.get("\xa9lyr")
    covr = f.tags.get("covr")
    for k in list(f.tags.keys()):
        del f.tags[k]
    if lyr:
        f.tags["\xa9lyr"] = lyr
    for k, atom in _MP4.items():
        if values.get(k):
            f.tags[atom] = [str(values[k])]
    if values.get("year"):
        f.tags["\xa9day"] = [str(values["year"])]
    if values.get("track"):
        f.tags["trkn"] = [(int(values["track"]), int(values.get("track_total") or 0))]
    if values.get("disc") and values.get("disc_total") and values["disc_total"] > 1:
        f.tags["disk"] = [(int(values["disc"]), int(values["disc_total"]))]
    if values.get("country"):
        f.tags[_MP4_COUNTRY] = [MP4FreeForm(values["country"].encode("utf-8"))]
    if cover is KEEP:
        if covr:
            f.tags["covr"] = covr
    elif cover:
        f.tags["covr"] = [MP4Cover(cover, imageformat=MP4Cover.FORMAT_JPEG)]
    f.save()


# ------------------------------------------------------------------ WAV LIST/INFO

def wav_info(path: Path) -> dict:
    out = {}
    for cid, off, ln in F._riff_chunks(path):
        if cid == b"LIST":
            with open(path, "rb") as fh:
                fh.seek(off)
                body = fh.read(ln)
            if body[:4] != b"INFO":
                continue
            p = 4
            while p + 8 <= len(body):
                sid, sl = body[p:p + 4].decode("latin-1"), struct.unpack("<I", body[p + 4:p + 8])[0]
                raw = body[p + 8:p + 8 + sl].rstrip(b"\x00")
                try:
                    out[sid] = raw.decode("utf-8")
                except UnicodeDecodeError:
                    out[sid] = raw.decode("cp1252", "replace")
                p += 8 + sl + (sl & 1)
    return out


def write_wav_info(path: Path, info: dict) -> None:
    """Replace the LIST/INFO chunk; every other chunk is copied byte for byte."""
    data = Path(path).read_bytes()
    chunks = []
    for cid, off, ln in F._riff_chunks(path):
        raw = data[off:off + ln]
        if cid == b"LIST" and raw[:4] == b"INFO":
            continue
        chunks.append((cid, raw))
    body = b"INFO"
    for sid, val in info.items():
        b = val.encode("utf-8") + b"\x00"
        body += sid.encode("ascii") + struct.pack("<I", len(b)) + b + (b"\x00" if len(b) & 1 else b"")
    if info:
        chunks.append((b"LIST", body))
    out = io.BytesIO()
    out.write(b"RIFF\x00\x00\x00\x00WAVE")
    for cid, raw in chunks:
        out.write(cid + struct.pack("<I", len(raw)) + raw + (b"\x00" if len(raw) & 1 else b""))
    buf = bytearray(out.getvalue())
    buf[4:8] = struct.pack("<I", len(buf) - 8)
    tmp = Path(str(path) + ".mco-tmp")
    tmp.write_bytes(bytes(buf))
    os.replace(tmp, path)


def raw_id3_header(path: Path) -> tuple[int | None, list[str]]:
    """(major version, frame ids) read from the raw tag, as stored (mutagen translates on load)."""
    with open(path, "rb") as fh:
        h = fh.read(10)
        if h[:3] != b"ID3":
            return None, []
        ver = h[3]
        size = 0
        for b in h[6:10]:
            size = (size << 7) | (b & 0x7F)
        body = fh.read(size)
    ids, i = [], 0
    while i + 10 <= len(body) and body[i:i + 4].strip(b"\x00"):
        ids.append(body[i:i + 4].decode("latin-1"))
        ln = int.from_bytes(body[i + 4:i + 8], "big")
        if ver == 4:
            ln = sum((b & 0x7F) << (7 * (3 - k)) for k, b in enumerate(body[i + 4:i + 8]))
        i += 10 + ln
    return ver, ids


def stream_info(path: Path, container: str) -> dict:
    """Duration, bitrate, sample rate, bit depth, codec, quality class."""
    info = {"duration": None, "bitrate": None, "sample_rate": None, "bits": None, "codec": None}
    try:
        if container == F.MP3:
            m = MMP3(path)
            info.update(duration=m.info.length, bitrate=m.info.bitrate, sample_rate=m.info.sample_rate, codec="MP3")
        elif container == F.FLAC:
            m = MFLAC(path)
            info.update(duration=m.info.length, bitrate=m.info.bitrate, sample_rate=m.info.sample_rate,
                        bits=m.info.bits_per_sample, codec="FLAC")
        elif container == F.OGG:
            codec = F.ogg_codec(path)
            cls = {"Vorbis": OggVorbis, "Opus": OggOpus, "FLAC": OggFLAC}.get(codec or "")
            if cls:
                m = cls(path)
                info.update(duration=m.info.length, bitrate=getattr(m.info, "bitrate", None),
                            sample_rate=getattr(m.info, "sample_rate", None), codec=codec)
                if codec == "FLAC":
                    info["bits"] = getattr(m.info, "bits_per_sample", None)
        elif container == F.MP4:
            m = MMP4(path)
            codec = (m.info.codec or "").lower()
            info.update(duration=m.info.length, bitrate=m.info.bitrate, sample_rate=m.info.sample_rate,
                        bits=getattr(m.info, "bits_per_sample", None) or None,
                        codec="ALAC" if codec.startswith("alac") else "AAC")
        elif container == F.WAV:
            m = WAVE(path)
            tag = F.wav_format_tag(path)
            info.update(duration=m.info.length, bitrate=m.info.bitrate, sample_rate=m.info.sample_rate,
                        bits=m.info.bits_per_sample, codec="WAV" if tag in (1, 3) else "WAV (lossy)")
        elif container == F.ADTS:
            from mutagen.aac import AAC
            m = AAC(path)
            info.update(duration=m.info.length, bitrate=m.info.bitrate, sample_rate=m.info.sample_rate, codec="AAC")
    except Exception as e:
        info["error"] = f"{type(e).__name__}: {e}"
    info["quality"] = quality_class(info)
    return info


def quality_class(info: dict) -> str | None:
    codec = info.get("codec")
    if not codec:
        return None
    lossless = codec in contract()["codecs"]["lossless"]
    if not lossless:
        return "compressed"
    if (info.get("bits") or 0) > 16 or (info.get("sample_rate") or 0) > 48000:
        return "hi_res"
    return "lossless"
