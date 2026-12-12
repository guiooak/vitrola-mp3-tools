"""End to end, through the command line, on a synthetic collection with all 12 accepted formats.

The collection is messy on purpose: Latin-1 and ID3v2.4 tags, a numeric genre, a video suffix in a title, lyrics in
three encodings, an identical duplicate, a better-bitrate duplicate, a fake MP3 (a zip), an empty file, junk and a
format the app doesn't play. MusicBrainz answers come from a cache recorded from the fake MusicBrainz; the command
line runs with MCO_OFFLINE=1, so it never reaches the network.

    inventory -> identify -> plan -> apply -> artwork -> lyrics -> verify -> report -> undo
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO, SKILL, FakeMusicBrainz, make_audio, make_image, write_tags
from mcolib import identify, inventory
from mcolib.core import sha256_file
from mcolib.work import Work

sys.path.insert(0, str(REPO / "tools"))
import check_repo  # noqa: E402

MCO = SKILL / "scripts" / "mco.py"
CONTACT = "tester@example.org"
ALBUM_SRC = "Example Band - First Album (1998)"
ALBUM_DEST = "Classic Rock/Example Band/(1998) First Album"
LOOSE_DUO = "Samba/Demo Duo/Loose Tracks"
LOOSE_SINGER = "Pop/Sample Singer/Loose Tracks"


def build_collection(root: Path) -> Path:
    cover = make_image((30, 120, 60), (700, 700))
    alb = root / ALBUM_SRC
    # MP3: ID3v2.4, a TDRC year, a Latin-1 title, an embedded cover and embedded lyrics
    make_audio(alb / "01 - opening song.mp3", "mp3", 2.0, 440)
    write_tags(alb / "01 - opening song.mp3", title="opening song", artist="example band", album="First Album",
               year="2004", track="1", genre="(17)", encoding=0, lyrics="invented line one\ninvented line two",
               cover=cover)
    make_audio(alb / "02 Second Song.flac", "flac", 3.0, 550)
    write_tags(alb / "02 Second Song.flac", title="Second Song", artist="Example Band", album="First Album", track="2")
    make_audio(alb / "03 Third Song.m4a", "m4a", 2.0, 660)
    write_tags(alb / "03 Third Song.m4a", title="Third Song", artist="Example Band", album="First Album", track="3")
    make_audio(alb / "04 Closing Song.ogg", "ogg", 2.0, 770)
    write_tags(alb / "04 Closing Song.ogg", title="Closing Song", artist="Example Band", album="First Album",
               track="4", genre="Rock; Pop")
    (alb / "01 - opening song.lrc").write_bytes("[00:01.00]invented words ação\n".encode("cp1252"))
    (alb / "front.jpg").write_bytes(cover)
    (alb / "inside.jpg").write_bytes(make_image((160, 40, 40), (500, 500)))
    (alb / "desktop.ini").write_text("[invented]\n", encoding="utf-8")

    misc = root / "Misc"
    make_audio(misc / "Sample Singer - Neon Road.m4b", "m4b", 2.0, 330)
    write_tags(misc / "Sample Singer - Neon Road.m4b", title="Neon Road (Official Video)", artist="Sample Singer")
    make_audio(misc / "Sample Singer - Sky Line.aac", "aac", 2.0, 350)            # raw ADTS: report-only
    make_audio(misc / "Demo Duo - Dawn.opus", "opus", 2.0, 880)
    write_tags(misc / "Demo Duo - Dawn.opus", title="Dawn", artist="Demo Duo")
    (misc / "Demo Duo - Dawn.txt").write_bytes("﻿invented dawn words\r\nsecond line\r\n".encode("utf-8"))
    make_audio(misc / "Demo Duo - River Song.oga", "oga", 2.0, 390)
    write_tags(misc / "Demo Duo - River Song.oga", title="River Song", artist="Demo Duo")
    (misc / "Demo Duo - River Song.lrc").write_bytes("[00:00.50]invented river words\n".encode("utf-16"))
    make_audio(misc / "Demo Duo - Rain Song.wav", "wav", 1.0, 410)
    make_audio(misc / "Demo Duo - Night Walk.mka", "mka", 2.0, 430)               # report-only
    make_audio(misc / "Demo Duo - Hill Song.amr", "amr", 2.0)                     # report-only
    make_audio(misc / "Demo Duo - Bridge Song.3gp", "3gp", 2.0, 450)              # report-only
    # duplicates: an identical copy and a better-bitrate copy of the same song
    make_audio(root / "Backup" / "02 Second Song.flac", "flac", 3.0, 550)
    write_tags(root / "Backup" / "02 Second Song.flac", title="Second Song", artist="Example Band",
               album="First Album", track="2")
    make_audio(misc / "Example Band - Opening Song.mp3", "mp3_320", 2.0, 440)
    write_tags(misc / "Example Band - Opening Song.mp3", title="Opening Song", artist="Example Band")
    # problems
    (misc / "fake.mp3").write_bytes(b"PK\x03\x04" + b"invented archive" * 20)
    (misc / "empty.mp3").write_bytes(b"\x00" * 4096)
    (misc / "playlist.m3u").write_text("invented.mp3\n", encoding="utf-8")
    (root / "Other").mkdir()
    (root / "Other" / "old.wma").write_bytes(b"\x30\x26\xb2\x75" + b"\x00" * 200)
    return root


def snapshot(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): sha256_file(p) for p in sorted(root.rglob("*")) if p.is_file()}


def record_cache(source: Path, work_dir: Path) -> Path:
    """Identify once with the fake MusicBrainz, in this process; the command line then reads only the cache."""
    rec = Work(work_dir)
    inventory.run(rec, source, out=lambda *a: None)
    identify.run(rec, CONTACT, out=lambda *a: None, transport=FakeMusicBrainz(), sleep=lambda s: None)
    return rec.path("musicbrainz-cache.json")


def cli(*args: str, env: dict, ok=(0,)) -> subprocess.CompletedProcess:
    r = subprocess.run([sys.executable, str(MCO), *args], env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode in ok, f"{args[0]} returned {r.returncode}\n{r.stdout}\n{r.stderr}"
    return r


@pytest.fixture
def env(tmp_path):
    e = dict(os.environ, MCO_OFFLINE="1", MCO_TRASH_DIR=str(tmp_path / "trash"), LANG="en_US.UTF-8")
    e.pop("LC_ALL", None)
    return e


@pytest.mark.parametrize("in_place", [False, True], ids=["copy", "in-place"])
def test_end_to_end_all_formats(tmp_path, env, need_ffmpeg, in_place):
    source = build_collection(tmp_path / "source")
    before = snapshot(source)
    cache = record_cache(source, tmp_path / "recording")
    work = tmp_path / "work"
    work.mkdir()
    shutil.copy(cache, work / "musicbrainz-cache.json")
    library = source if in_place else tmp_path / "library"
    w = ["--work", str(work)]

    cli("inventory", *w, "--source", str(source), env=env)
    inv = json.loads((work / "inventory.json").read_text(encoding="utf-8"))
    exts = {Path(f["path"]).suffix[1:].lower() for f in inv["files"] if f.get("kind") == "audio"}
    assert {"mp3", "m4a", "m4b", "aac", "flac", "ogg", "oga", "opus", "wav", "mka", "amr", "3gp"} <= exts

    cli("identify", *w, "--contact", CONTACT, env=env)
    cli("plan", *w, *(["--in-place"] if in_place else ["--library", str(library)]), env=env)
    plan = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    dests = {e["dest"] for e in plan["entries"] if e.get("dest")}
    for name in [f"{ALBUM_DEST}/Example Band - 01 - Opening Song.mp3",
                 f"{ALBUM_DEST}/Example Band - 02 - Second Song.flac",
                 f"{ALBUM_DEST}/Example Band - 03 - Third Song.m4a",
                 f"{ALBUM_DEST}/Example Band - 04 - Closing Song.ogg",
                 f"{LOOSE_SINGER}/Sample Singer - 01 - Neon Road.m4b"]:
        assert name in dests, sorted(dests)
    assert any(d.startswith(LOOSE_DUO + "/") and d.endswith(".wav") for d in dests)
    for ext in ("opus", "oga", "mka", "amr", "3gp"):
        assert any(d.startswith(LOOSE_DUO + "/") and d.endswith("." + ext) for d in dests), ext
    assert any(d.startswith(LOOSE_SINGER + "/") and d.endswith(".aac") for d in dests)
    types = {d["type"] for d in plan["duplicates"]}
    assert "identical copy" in types

    # nothing written yet: every step so far only simulated
    if not in_place:
        assert not library.exists()
    assert snapshot(source) == before
    cli("apply", *w, env=env)
    assert snapshot(source) == before and (in_place or not library.exists())

    cli("apply", *w, *(["--in-place"] if in_place else []), "--apply", env=env)
    cli("artwork", *w, env=env)
    assert (work / "contact-sheet.jpg").exists()
    cli("artwork", *w, "--apply", env=env)
    cli("lyrics", *w, "--apply", env=env)
    cli("verify", *w, env=env)
    v = json.loads((work / "verify.json").read_text(encoding="utf-8"))
    assert v["failures"] == 0, json.dumps({k: i for k, i in v["items"].items() if i["status"] == "fail"}, indent=1)
    cli("report", *w, env=env)

    album = library / ALBUM_DEST
    assert (album / "cover.jpg").exists() and (library / "Classic Rock/Example Band/folder.jpg").exists()
    assert (album / "Booklet" / "inside.jpg").exists()
    images = [p.name for p in album.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    assert images == ["cover.jpg"]
    assert (album / "Example Band - 01 - Opening Song.lrc").read_text(encoding="utf-8") == \
        "[00:01.00]invented words ação\n"
    river = [p for p in (library / LOOSE_DUO).glob("*River Song.lrc")]
    assert river and river[0].read_bytes().decode("utf-8").startswith("[00:00.50]invented river words")
    assert not list(library.rglob("desktop.ini")) and not list(library.rglob("*.m3u"))

    from mutagen.id3 import ID3
    tags = ID3(album / "Example Band - 01 - Opening Song.mp3", translate=False)  # keep v2.3 frames as written
    assert tags.version[:2] == (2, 3)
    assert str(tags["TCON"]) == "Classic Rock" and str(tags["TYER"]) == "1998" and "TDRC" not in tags
    assert str(tags["TIT2"]) == "Opening Song" and tags.getall("USLT")[0].text.startswith("invented line one")

    rep = (work / "report.md").read_text(encoding="utf-8")
    assert "MusicBrainz" in rep and "CC BY-NC-SA 3.0" in rep
    assert not check_repo.forbidden_words(rep)  # no advertising, no forbidden source in the report
    with open(work / "left-out.csv", encoding="utf-8-sig", newline="") as fh:
        left = "\n".join(";".join(r) for r in csv.reader(fh, delimiter=";"))
    assert "fake.mp3" in left and "empty.mp3" in left and "old.wma" in left
    assert (work / "duplicates.csv").read_bytes().startswith(b"\xef\xbb\xbf")

    # a second plan on the organized library proposes nothing
    # (identified again with the fake MusicBrainz: the artist batches differ from the first run, so the
    # recorded cache alone would not answer them)
    work2 = tmp_path / "work2"
    record_cache(library, work2)
    cli("plan", "--work", str(work2), "--in-place", env=env)
    plan2 = json.loads((work2 / "plan.json").read_text(encoding="utf-8"))
    assert not [e["src"] for e in plan2["entries"] if e["action"] not in ("none", "keep", "skip")]

    # undo restores the source, byte for byte; in copy mode the new library goes to the trash
    cli("undo", *w, env=env)
    cli("undo", *w, "--apply", env=env)
    assert snapshot(source) == before
    if not in_place:
        assert not [p for p in library.rglob("*") if p.is_file() and p.name != ".vitrola-organizer.json"]


def test_utf16_lyrics_are_recognized(tmp_path):
    """Found by the end-to-end run: time tags of a UTF-16 .lrc are not visible in the raw bytes."""
    lrc = tmp_path / "a.lrc"
    lrc.write_bytes("[00:00.50]invented words\n".encode("utf-16"))
    facts = inventory.lyrics_facts(lrc)
    assert facts["encoding"] == "utf-16" and facts["synced"] and facts["looks_like_lyrics"]
