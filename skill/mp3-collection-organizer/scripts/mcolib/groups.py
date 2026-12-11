"""From the inventory to albums: which files make one album, its artist, and each track's hints.

Folder names lie, so an album and its artist are decided by the majority of the tags; folder and
file names are used only where tags are missing (structure-and-naming.md).
"""
from __future__ import annotations

import collections
import re
from pathlib import PurePosixPath

from .core import match_key, normalize
from .text import clean_title, disc_from_folder, parse_file_name, parse_folder_name, repair

PLANNABLE_BLOCKERS = {"empty", "archive", "not_audio", "unsupported_format", "drm", "no_audio_data", "converted"}

VARIOUS = {"various artists", "various", "va", "v.a.", "varios artistas", "varios", "varios interpretes",
           "vários artistas", "vários", "diversos", "diversos artistas", "artistas variados",
           "coletanea", "coletânea", "recopilacion", "recopilación"}
GENERIC_FOLDERS = {"", "music", "musica", "música", "musicas", "músicas", "mp3", "mp3s", "downloads", "download",
                   "misc", "miscellaneous", "diversas", "varias", "várias", "new folder", "nova pasta",
                   "nueva carpeta", "unsorted", "singles", "avulsas", "loose", "loose tracks", "canciones sueltas",
                   "sueltas", "outros", "otros", "others", "unknown", "desconhecido", "desconocido", "sem nome",
                   "temp", "tmp", "pendrive", "usb", "celular", "phone", "audio", "áudio", "songs", "canciones"}
UNKNOWN_VALUES = {"unknown", "unknown artist", "unknown album", "desconhecido", "artista desconhecido",
                  "album desconhecido", "álbum desconhecido", "desconocido", "artista desconocido",
                  "<unknown>", "none", "null", "untitled", "sem título", "sin título", "various"}
UNNAMED = re.compile(r"^(?:track|faixa|pista|audiotrack|audio track|unknown|untitled|sem titulo|sin titulo|"
                     r"unidentified|nao identificada|no identificada|piste)\s*\d*$", re.IGNORECASE)


def _fixed(key: str) -> set[str]:
    from .core import contract
    return {normalize(v) for k, v in contract()["fixed_names"][key].items() if k != "use"}


LOOSE_NAMES = _fixed("loose_tracks")


def _value(v):
    v = repair(v) if v else None
    if not v or normalize(v) in UNKNOWN_VALUES:
        return None
    return v.strip()


def is_various(name: str | None) -> bool:
    return normalize(name) in VARIOUS


def is_unnamed(title: str | None) -> bool:
    return not title or bool(UNNAMED.match(normalize(title)))


def _majority(values):
    vals = [v for v in values if v]
    if not vals:
        return None, 0.0
    c = collections.Counter(normalize(v) for v in vals)
    key, n = c.most_common(1)[0]
    spelled = collections.Counter(v for v in vals if normalize(v) == key).most_common(1)[0][0]
    return spelled, n / len(values)


def track_hints(rec: dict) -> dict:
    """What a file says about itself: tags first, then the file name."""
    tags = rec.get("tags") or {}
    p = PurePosixPath(rec["path"])
    fn = parse_file_name(p.stem)
    artist = _value(tags.get("artist")) or _value(fn.get("artist"))
    title_raw = _value(tags.get("title")) or fn.get("title") or p.stem
    title = clean_title(title_raw, artist)
    folder = p.parent.name
    disc = tags.get("disc") or disc_from_folder(folder) or fn.get("disc")
    return {
        "artist": artist,
        "album_artist": _value(tags.get("album_artist")),
        "album": _value(tags.get("album")),
        "title": title,
        "title_source": "tag" if _value(tags.get("title")) else "file name",
        "unnamed": is_unnamed(title),
        "year": tags.get("year"),
        "track": tags.get("track") or fn.get("track"),
        "disc": disc,
        "duration": (rec.get("stream") or {}).get("duration"),
        "country": tags.get("country"),
        "genre": _value(tags.get("genre")),
        "name_artist": fn.get("artist"),
    }


def album_dir_of(path: str) -> str:
    """The album folder of a file: its folder, or the one above a disc folder (`CD1`, `Disc 2`)."""
    p = PurePosixPath(path).parent
    if disc_from_folder(p.name) is not None and p.parent != p:
        return p.parent.as_posix()
    return p.as_posix()


def plannable(rec: dict) -> bool:
    return rec.get("kind") == "audio" and not (set(rec.get("problems", [])) & PLANNABLE_BLOCKERS)


def build(files: list[dict]) -> dict:
    """Group the audio files into albums, loose tracks and compilations."""
    audio = [r for r in files if plannable(r)]
    by_dir: dict[str, list[dict]] = collections.defaultdict(list)
    hints = {}
    for r in audio:
        hints[r["id"]] = track_hints(r)
        by_dir[album_dir_of(r["path"])].append(r)

    groups = {}
    for adir, recs in sorted(by_dir.items()):
        folder = PurePosixPath(adir).name if adir != "." else ""
        fparse = parse_folder_name(folder)
        generic_folder = normalize(folder) in GENERIC_FOLDERS | LOOSE_NAMES or adir == "."
        # split the folder by album tag: albums hidden in loose folders
        by_album: dict[str, list[dict]] = collections.defaultdict(list)
        for r in recs:
            h = hints[r["id"]]
            by_album[match_key(h["album"]) if h["album"] else ""].append(r)
        for akey, members in sorted(by_album.items()):
            hs = [hints[r["id"]] for r in members]
            album, _ = _majority([h["album"] for h in hs])
            if normalize(album) in LOOSE_NAMES:  # a "Loose Tracks" album made by an earlier run
                album = None
            years = {h["year"] for h in hs if h["year"]}
            tag_year = years.pop() if len(years) == 1 and all(h["year"] for h in hs) else None
            aa, aa_share = _majority([h["album_artist"] for h in hs])
            ta, ta_share = _majority([h["artist"] for h in hs])
            distinct_artists = {normalize(h["artist"]) for h in hs if h["artist"]}
            if not album and not generic_folder and fparse.get("album"):
                album = fparse["album"]
                tag_year = tag_year or fparse.get("year")
            compilation = is_various(aa) or (not aa and len(distinct_artists) >= 3 and ta_share < 0.5)
            if album and generic_folder and not akey:
                album = None
            if not album:
                kind = "compilation" if (not generic_folder and len(distinct_artists) >= 2 and ta_share < 0.6) else "loose"
                if kind == "compilation":
                    album = folder
            else:
                kind = "compilation" if compilation else "album"
            album_artist = None
            if kind == "album":
                album_artist = aa if (aa and not is_various(aa)) else (ta or fparse.get("artist")
                                                                        or (PurePosixPath(adir).parent.name or None))
            if kind in ("compilation",) and album_artist is None:
                album_artist = None  # localized "Various Artists"
            gid = f"g{len(groups) + 1:04d}"
            groups[gid] = {
                "id": gid,
                "source_dir": adir,
                "kind": kind,
                "album": album,
                "album_artist": album_artist,
                "tag_year": tag_year,
                "files": [r["id"] for r in sorted(members, key=lambda r: r["path"])],
            }
    return {"groups": groups, "hints": hints}
