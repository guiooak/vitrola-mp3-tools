"""The whole flow on a small synthetic collection: inventory -> identify -> plan -> apply -> artwork ->
lyrics -> verify -> report, then undo, in copy mode and in place."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from conftest import FakeMusicBrainz, make_audio, make_image, write_tags
from mcolib import apply as A
from mcolib import artwork, identify, inventory, lyrics, plan, report, undo, verify
from mcolib.core import McoError, sha256_file
from mcolib.work import Work

NOSLEEP = lambda s: None  # noqa: E731  (the fake MusicBrainz has no rate limit)
COVER = make_image((20, 90, 160), (640, 640))


def build_source(root: Path) -> Path:
    """Messy, fictitious: one album, loose files, lyrics, junk, a fake MP3, an empty file."""
    alb = root / "Example Band - First Album (1998)"
    make_audio(alb / "01 - opening song.mp3", "mp3", 2.0, 440)
    write_tags(alb / "01 - opening song.mp3", title="opening song", artist="example band", album="First Album",
               year="2004", track="1", genre="Rock", lyrics="invented first line\ninvented second line", cover=COVER)
    make_audio(alb / "02 Second Song.flac", "flac", 3.0, 550)
    write_tags(alb / "02 Second Song.flac", title="Second Song", artist="Example Band", album="First Album", track="2")
    make_audio(alb / "03 - Third Song.ogg", "ogg", 2.0, 660)
    write_tags(alb / "03 - Third Song.ogg", title="Third Song", artist="Example Band", album="First Album", track="3")
    (alb / "01 - opening song.lrc").write_bytes("[00:01.00]invented words ção\n".encode("cp1252"))
    (alb / "folder.jpg").write_bytes(COVER)
    (alb / "back.jpg").write_bytes(make_image((90, 160, 20), (500, 500)))
    (alb / "Thumbs.db").write_bytes(b"\x00junk")
    misc = root / "Misc"
    make_audio(misc / "Sample Singer - Neon Road.m4a", "m4a", 2.0, 330)
    write_tags(misc / "Sample Singer - Neon Road.m4a", title="Neon Road (Official Video)", artist="Sample Singer")
    make_audio(misc / "Demo Duo - Dawn.opus", "opus", 2.0, 770)
    write_tags(misc / "Demo Duo - Dawn.opus", title="Dawn", artist="Demo Duo")
    (misc / "Demo Duo - Dawn.txt").write_bytes("﻿invented dawn words\r\nsecond line\r\n".encode("utf-8"))
    make_audio(misc / "Demo Duo - Night Walk.mka", "mka", 2.0, 880)
    (misc / "notes.nfo").write_text("invented notes", encoding="utf-8")
    (misc / "fake.mp3").write_bytes(b"PK\x03\x04" + b"invented archive" * 20)
    (misc / "empty.mp3").write_bytes(b"\x00" * 4096)
    (root / "Other").mkdir()
    (root / "Other" / "song.wma").write_bytes(b"\x30\x26\xb2\x75" + b"\x00" * 200)
    return root


def run_all(work: Work, source: Path, library: Path | None, in_place=False, out=lambda *a: None):
    inventory.run(work, source, out=out)
    identify.run(work, "tester@example.org", out=out, transport=FakeMusicBrainz(), sleep=NOSLEEP)
    p = plan.run(work, library, None, None, in_place, out=out)
    A.run(work, True, out=out)
    artwork.run(work, True, {}, None, out=out)
    lyrics.run(work, None, True, out=out)
    v = verify.run(work, None, out=out)
    report.run(work, out=out)
    return p, v


@pytest.fixture
def setup(tmp_path, need_ffmpeg):
    src = build_source(tmp_path / "source")
    work = Work(tmp_path / "work")
    return src, work, tmp_path / "library"


def snapshot(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): sha256_file(p) for p in sorted(root.rglob("*")) if p.is_file()}


def test_inventory_flags_problems(setup):
    src, work, _ = setup
    data = inventory.run(work, src, out=lambda *a: None)
    by = {r["path"]: r for r in data["files"]}
    assert "archive" in by["Misc/fake.mp3"]["problems"]
    assert "empty" in by["Misc/empty.mp3"]["problems"]
    assert by["Other/song.wma"]["kind"] == "unsupported_audio"
    assert by["Misc/Demo Duo - Night Walk.mka"]["write"] == "none"
    assert by["Example Band - First Album (1998)/01 - opening song.mp3"]["tags"]["lyrics"]


def test_simulation_writes_nothing(setup):
    src, work, lib = setup
    before = snapshot(src)
    inventory.run(work, src, out=lambda *a: None)
    identify.run(work, "tester@example.org", out=lambda *a: None, transport=FakeMusicBrainz(), sleep=NOSLEEP)
    plan.run(work, lib, None, None, False, out=lambda *a: None)
    A.run(work, False, out=lambda *a: None)
    artwork.run(work, False, {}, None, out=lambda *a: None)
    assert not lib.exists()
    assert snapshot(src) == before


def test_full_flow_copy_mode_and_undo(setup):
    src, work, lib = setup
    before = snapshot(src)
    p, v = run_all(work, src, lib)
    dests = {e["dest"] for e in p["entries"]}
    assert "Classic Rock/Example Band/(1998) First Album/Example Band - 01 - Opening Song.mp3" in dests
    assert "Classic Rock/Example Band/(1998) First Album/Example Band - 02 - Second Song.flac" in dests
    assert "Pop/Sample Singer/Loose Tracks/Sample Singer - 01 - Neon Road.m4a" in dests
    assert "Samba/Demo Duo/Loose Tracks/Demo Duo - 01 - Dawn.opus" in dests
    assert "Samba/Demo Duo/Loose Tracks/Demo Duo - 02 - Night Walk.mka" in dests
    assert v["failures"] == 0, json.dumps({k: i for k, i in v["items"].items() if i["status"] == "fail"}, indent=1)
    album = lib / "Classic Rock/Example Band/(1998) First Album"
    assert (album / "cover.jpg").exists() and (album / "Booklet" / "back.jpg").exists()
    assert (lib / "Classic Rock/Example Band/folder.jpg").exists()
    lrc = album / "Example Band - 01 - Opening Song.lrc"
    assert lrc.read_bytes().decode("utf-8") == "[00:01.00]invented words ção\n"
    txt = lib / "Samba/Demo Duo/Loose Tracks/Demo Duo - 01 - Dawn.txt"
    assert txt.read_bytes() == "invented dawn words\nsecond line\n".encode()
    assert not list(lib.rglob("Thumbs.db")) and not list(lib.rglob("*.nfo"))
    state = json.loads((lib / ".vitrola-organizer.json").read_text())
    assert state["locale"] == "en" and state["contract_version"] == "1.0.0"
    rep = (work.path("report.md")).read_text()
    assert "MusicBrainz" in rep and "CC BY-NC-SA 3.0" in rep
    assert (work.path("file-map.csv")).read_bytes().startswith(b"\xef\xbb\xbf")
    # the source was never touched
    assert snapshot(src) == before
    # undo: the library goes away (to the trash), the source is still intact
    r = undo.run(work, True, out=lambda *a: None)
    assert not r["problems"]
    assert not [p for p in lib.rglob("*") if p.is_file()]
    assert snapshot(src) == before


def test_in_place_and_undo_restores_every_byte(setup, tmp_path):
    src, work, _ = setup
    before = snapshot(src)
    p, v = run_all(work, src, None, in_place=True)
    assert v["failures"] == 0, json.dumps({k: i for k, i in v["items"].items() if i["status"] == "fail"}, indent=1)
    assert (src / "Classic Rock/Example Band/(1998) First Album/Example Band - 01 - Opening Song.mp3").exists()
    assert not (src / "Misc").exists()
    assert (work.path("left-out") / "Misc" / "notes.nfo").exists()
    r = undo.run(work, True, out=lambda *a: None)
    assert not r["problems"], r["problems"]
    assert snapshot(src) == before


def test_second_plan_on_organized_library_changes_nothing(setup, tmp_path):
    src, work, lib = setup
    run_all(work, src, lib)
    work2 = Work(tmp_path / "work2")
    inventory.run(work2, lib, out=lambda *a: None)
    identify.run(work2, "tester@example.org", out=lambda *a: None, transport=FakeMusicBrainz(), sleep=NOSLEEP)
    p2 = plan.run(work2, None, None, None, True, out=lambda *a: None)
    changed = [(e["action"], e["src"], e["dest"]) for e in p2["entries"] if e["action"] not in ("none", "keep")]
    assert not changed
    assert all(e["action"] == "none" for e in p2["entries"] if e["write"] != "none"), \
        [e["src"] for e in p2["entries"] if e["action"] != "none"]


def test_apply_refuses_open_genre_decisions(setup):
    src, work, lib = setup
    inventory.run(work, src, out=lambda *a: None)
    # no identify: nothing is known about the artists, so genres stay open
    plan.run(work, lib, None, None, False, out=lambda *a: None)
    with pytest.raises(McoError, match="genre decisions"):
        A.run(work, True, out=lambda *a: None)
    table = work.dir.parent / "genres.csv"
    table.write_text("artist;genre\nExample Band;classic-rock\nSample Singer;Pop\nDemo Duo;Samba\n", encoding="utf-8")
    p = plan.run(work, lib, None, table, False, out=lambda *a: None)
    assert p["undecided_genres"] == 0


def test_work_folder_inside_library_is_refused(setup, tmp_path):
    src, _, lib = setup
    lib.mkdir()
    work = Work(lib / ".work")
    inventory.run(work, src, out=lambda *a: None)
    with pytest.raises(McoError, match="must not contain"):
        plan.run(work, lib, None, None, False, out=lambda *a: None)


def test_pt_br_names(setup):
    src, work, lib = setup
    inventory.run(work, src, out=lambda *a: None)
    identify.run(work, "tester@example.org", out=lambda *a: None, transport=FakeMusicBrainz(), sleep=NOSLEEP)
    p = plan.run(work, lib, "pt-BR", None, False, out=lambda *a: None)
    dests = {e["dest"] for e in p["entries"]}
    assert "Rock Clássico/Example Band/(1998) First Album/Example Band - 01 - Opening Song.mp3" in dests
    assert "Samba/Demo Duo/Avulsas/Demo Duo - 01 - Dawn.opus" in dests


def test_unknown_locale_writes_a_template(setup):
    src, work, lib = setup
    inventory.run(work, src, out=lambda *a: None)
    with pytest.raises(McoError, match="template"):
        plan.run(work, lib, "fr", None, False, out=lambda *a: None)
    tpl = work.path("names.fr.json")
    data = json.loads(tpl.read_text())
    data["fixed_names"]["loose_tracks"] = "Titres isolés"
    tpl.write_text(json.dumps(data), encoding="utf-8")
    shutil.rmtree(lib, ignore_errors=True)
    p = plan.run(work, lib, "fr", None, False, out=lambda *a: None)
    assert p["locale"] == "fr" and p["names"]["fixed_names"]["loose_tracks"] == "Titres isolés"
