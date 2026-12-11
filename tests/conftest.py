"""Test helpers: synthetic audio made at test time, covers made by code, a fake MusicBrainz.

Nothing here is a real recording, image, lyric or MusicBrainz answer: tones and silence, solid
colors, invented words, fictitious artists. No test touches the network.
"""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skill" / "mp3-collection-organizer"
sys.path.insert(0, str(SKILL / "scripts"))

FFMPEG = shutil.which("ffmpeg")

# extension -> ffmpeg output arguments
ENCODERS = {
    "mp3": ["-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3"],
    "mp3_320": ["-c:a", "libmp3lame", "-b:a", "320k", "-f", "mp3"],
    "flac": ["-c:a", "flac", "-f", "flac"],
    "flac_hires": ["-c:a", "flac", "-sample_fmt", "s32", "-ar", "96000", "-f", "flac"],
    "ogg": ["-c:a", "libvorbis", "-q:a", "2", "-f", "ogg"],
    "oga": ["-c:a", "flac", "-f", "ogg"],
    "opus": ["-c:a", "libopus", "-b:a", "48k", "-f", "opus"],
    "m4a": ["-c:a", "aac", "-b:a", "96k", "-f", "mp4"],
    "m4b": ["-c:a", "aac", "-b:a", "64k", "-f", "mp4"],
    "aac_mp4": ["-c:a", "aac", "-b:a", "96k", "-f", "mp4"],
    "aac": ["-c:a", "aac", "-b:a", "96k", "-f", "adts"],
    "wav": ["-c:a", "pcm_s16le", "-f", "wav"],
    "mka": ["-c:a", "libvorbis", "-f", "matroska"],
    "3gp": ["-c:a", "aac", "-ar", "16000", "-ac", "1", "-b:a", "32k", "-f", "3gp"],
}
_CACHE: dict[tuple, bytes] = {}


def _amr(seconds: float) -> bytes:
    """An AMR-NB file made of NO_DATA frames: valid header, no sound, no encoder needed."""
    return b"#!AMR\n" + b"\x7c" * int(seconds * 50)


def make_audio(path: Path, kind: str, seconds: float = 2.0, freq: int = 440) -> Path:
    """A synthetic file: a sine tone (or silence with freq=0) in the given format."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    key = (kind, seconds, freq)
    if key not in _CACHE:
        if kind == "amr":
            _CACHE[key] = _amr(seconds)
        else:
            if not FFMPEG:
                pytest.skip("ffmpeg is needed to make synthetic audio")
            src = f"sine=frequency={freq}:sample_rate=44100:duration={seconds}" if freq else \
                f"anullsrc=r=44100:cl=mono:d={seconds}"
            tmp = Path(str(path) + ".tmp")
            cmd = [FFMPEG, "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i", src, "-t", str(seconds),
                   "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact"] + ENCODERS[kind] + [str(tmp)]
            subprocess.run(cmd, check=True)
            _CACHE[key] = tmp.read_bytes()
            tmp.unlink()
    path.write_bytes(_CACHE[key])
    return path


def make_image(color=(200, 30, 30), size=(600, 600), fmt="JPEG", pattern=True) -> bytes:
    """A cover made by code: a solid color, with a simple pattern so it isn't 'single color'."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", size, color)
    if pattern:
        d = ImageDraw.Draw(im)
        w, h = size
        for i in range(0, w, max(w // 8, 1)):
            d.rectangle([i, 0, i + w // 16, h], fill=(255 - color[0], 255 - color[1], 255 - color[2]))
        d.ellipse([w // 4, h // 4, 3 * w // 4, 3 * h // 4], fill=(color[1], color[2], color[0]))
    out = io.BytesIO()
    im.save(out, fmt)
    return out.getvalue()


def write_tags(path: Path, **values) -> None:
    """Messy source tags, written the way a careless tagger would."""
    from mutagen.id3 import ID3, TALB, TCON, TDRC, TIT2, TPE1, TPE2, TRCK, USLT
    p = Path(path)
    ext = p.suffix[1:].lower()
    if ext == "mp3":
        enc = values.pop("encoding", 3)
        t = ID3()
        m = {"title": TIT2, "artist": TPE1, "album_artist": TPE2, "album": TALB, "genre": TCON, "year": TDRC,
             "track": TRCK}
        for k, cls in m.items():
            if values.get(k) is not None:
                t.add(cls(encoding=enc, text=[str(values[k])]))
        if values.get("lyrics"):
            t.add(USLT(encoding=3, lang="eng", desc="", text=values["lyrics"]))
        if values.get("cover"):
            from mutagen.id3 import APIC
            t.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="", data=values["cover"]))
        t.save(p, v2_version=4)
        return
    import mutagen
    f = mutagen.File(p)
    if f.tags is None:
        f.add_tags()
    if ext in ("m4a", "m4b") or (ext == "aac" and p.read_bytes()[4:8] == b"ftyp"):
        m = {"title": "\xa9nam", "artist": "\xa9ART", "album_artist": "aART", "album": "\xa9alb", "genre": "\xa9gen",
             "year": "\xa9day", "lyrics": "\xa9lyr"}
        for k, atom in m.items():
            if values.get(k) is not None:
                f.tags[atom] = [str(values[k])]
        if values.get("track"):
            f.tags["trkn"] = [(int(values["track"]), 0)]
    else:
        m = {"title": "TITLE", "artist": "ARTIST", "album_artist": "ALBUMARTIST", "album": "ALBUM", "genre": "GENRE",
             "year": "DATE", "track": "TRACKNUMBER", "lyrics": "LYRICS"}
        for k, key in m.items():
            if values.get(k) is not None:
                f.tags[key] = [str(values[k])]
    f.save()


# ------------------------------------------------------------------ a fake MusicBrainz

ARTISTS = {
    "example band": {"id": "a0000000-0000-4000-8000-000000000001", "name": "Example Band", "country": "GB",
                     "life-span": {"begin": "1990"},
                     "genres": [{"name": "rock", "count": 3}, {"name": "classic rock", "count": 5}], "tags": []},
    "sample singer": {"id": "a0000000-0000-4000-8000-000000000002", "name": "Sample Singer",
                      "area": {"id": "b0000000-0000-4000-8000-000000000001"}, "life-span": {"begin": "2001"},
                      "genres": [], "tags": [{"name": "pop", "count": 4}, {"name": "dance-pop", "count": 1}]},
    "demo duo": {"id": "a0000000-0000-4000-8000-000000000003", "name": "Demo Duo", "country": "BR",
                 "life-span": {"begin": "1995"}, "genres": [{"name": "samba", "count": 2}], "tags": []},
}
AREAS = {
    "b0000000-0000-4000-8000-000000000001": {"id": "b0000000-0000-4000-8000-000000000001", "name": "Example City",
                                             "relations": [{"type": "part of", "direction": "backward",
                                                            "area": {"id": "b0000000-0000-4000-8000-000000000002"}}]},
    "b0000000-0000-4000-8000-000000000002": {"id": "b0000000-0000-4000-8000-000000000002", "name": "Exampleland",
                                             "iso-3166-1-codes": ["BR"]},
}
RELEASES = {
    "c0000000-0000-4000-8000-000000000001": {
        "id": "c0000000-0000-4000-8000-000000000001", "title": "First Album", "date": "2004-05-01",
        "release-group": {"id": "d0000000-0000-4000-8000-000000000001", "first-release-date": "1998-03-02"},
        "media": [{"position": 1, "tracks": [
            {"position": 1, "title": "Opening Song", "length": 2000},
            {"position": 2, "title": "Second Song", "length": 3000},
            {"position": 3, "title": "Third Song", "length": 2000},
            {"position": 4, "title": "Closing Song", "length": 2000},
        ]}],
    },
}
ARTIST_RELEASES = {"a0000000-0000-4000-8000-000000000001": [
    {"id": "c0000000-0000-4000-8000-000000000001", "title": "First Album", "track-count": 4, "date": "2004-05-01"}]}
RECORDINGS = {  # (artist id, normalized title) -> [(title, first release date)]
    ("a0000000-0000-4000-8000-000000000002", "neon road"): [("Neon Road", "2015-01-01"), ("Neon Road", "2012-06-01")],
    ("a0000000-0000-4000-8000-000000000003", "dawn"): [("Dawn", "2007-01-01")],
}


class FakeMusicBrainz:
    """Answers like the MusicBrainz web service, with fictitious data. Records every request."""

    def __init__(self, contact="tester@example.org"):
        self.contact = contact
        self.urls: list[str] = []

    def __call__(self, url: str, headers: dict):
        assert url.startswith("https://musicbrainz.org/ws/2/")
        assert "Mp3CollectionOrganizer/" in headers["User-Agent"]
        assert self.contact in headers["User-Agent"]
        self.urls.append(url)
        u = urllib.parse.urlparse(url)
        path = u.path.split("/ws/2/")[1]
        q = dict(urllib.parse.parse_qsl(u.query))
        body = self.answer(path, q)
        if body is None:
            return 404, b""
        return 200, json.dumps(body).encode()

    def answer(self, path: str, q: dict):
        from mcolib.core import match_key, normalize
        if path == "artist":
            names = [n.strip().strip('"') for n in q["query"].replace("artist:", "").split(" OR ")]
            found = [dict(ARTISTS[normalize(n)], score=100) for n in names if normalize(n) in ARTISTS]
            return {"artists": [{k: v for k, v in a.items() if k not in ("genres", "tags")} for a in found]}
        if path.startswith("artist/"):
            mbid = path.split("/")[1]
            return next((a for a in ARTISTS.values() if a["id"] == mbid), None)
        if path.startswith("area/"):
            return AREAS.get(path.split("/")[1])
        if path == "release":
            arid = q["query"].split("arid:")[1].split()[0]
            return {"releases": ARTIST_RELEASES.get(arid, [])}
        if path.startswith("release/"):
            return RELEASES.get(path.split("/")[1])
        if path == "recording":
            query = q["query"]
            title = query.split('recording:"')[1].split('"')[0]
            arid = query.split("arid:")[1].split()[0]
            before = None
            if "firstreleasedate:[* TO " in query:
                before = int(query.split("firstreleasedate:[* TO ")[1].split("]")[0])
            recs = []
            for t, date in RECORDINGS.get((arid, match_key(title)), []):
                if before is None or int(date[:4]) <= before:
                    recs.append({"id": "e0000000-0000-4000-8000-" + date[:4].zfill(12), "title": t,
                                 "first-release-date": date})
            return {"recordings": recs[:1] if before is None else recs}
        return None


@pytest.fixture
def fake_mb():
    return FakeMusicBrainz()


@pytest.fixture(autouse=True)
def no_network(monkeypatch, tmp_path):
    """No test may reach the network; removed files go to a trash folder inside the test's folder."""
    import urllib.request

    def refuse(*a, **k):
        raise AssertionError("a test tried to reach the network")
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    monkeypatch.setenv("MCO_TRASH_DIR", str(tmp_path / "trash"))
    monkeypatch.delenv("MCO_OFFLINE", raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.delenv("LC_MESSAGES", raising=False)


@pytest.fixture
def need_ffmpeg():
    if not FFMPEG:
        pytest.skip("ffmpeg is needed to make synthetic audio")
