"""Single steps in detail: artwork, lyrics, verify, the CLI and its config file."""
from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import SKILL, FakeMusicBrainz, make_audio, make_image, write_tags
from mcolib import apply as A
from mcolib import artwork, identify, inventory, lyrics, plan, verify
from mcolib import images as I
from mcolib import tags as T
from mcolib.config import load_config
from mcolib.core import McoError
from mcolib.work import Work

QUIET = {"out": lambda *a: None}


def _album(root: Path, n=3, cover=None, kind="mp3"):
    d = root / "Example Band" / "First Album"
    for i in range(1, n + 1):
        p = make_audio(d / f"0{i} - Song {i}.{kind}", kind, 2.0, 300 + 50 * i)
        write_tags(p, title=f"Song {i}", artist="Example Band", album="First Album", track=str(i), year="1998",
                   cover=cover)
    return d


def _organize(src, tmp_path, **art):
    work = Work(tmp_path / "work")
    inventory.run(work, src, **QUIET)
    identify.run(work, "tester@example.org", transport=FakeMusicBrainz(), sleep=lambda s: None, **QUIET)
    table = tmp_path / "g.csv"
    table.write_text("artist;genre\nExample Band;Hard Rock\nSample Singer;Pop\nDemo Duo;Samba\n", encoding="utf-8")
    plan.run(work, tmp_path / "lib", None, table, False, **QUIET)
    A.run(work, True, **QUIET)
    return work, tmp_path / "lib"


# ------------------------------------------------------------------ images

def test_generic_images_are_rejected():
    assert I.generic_reason(I.facts(make_image((0, 0, 0), (600, 600), pattern=False))) == "single color"
    assert I.generic_reason(I.facts(make_image(size=(120, 120)))) == "too small"
    assert I.generic_reason(I.facts(make_image())) is None


def test_to_jpeg_and_mosaic():
    from PIL import Image
    png = make_image((10, 200, 10), (1200, 800), fmt="PNG")
    out = Image.open(io.BytesIO(I.to_jpeg(png)))
    assert out.format == "JPEG" and max(out.size) == 500 and out.size == (500, 333)
    small = Image.open(io.BytesIO(I.to_jpeg(make_image(size=(300, 300)))))
    assert small.size == (300, 300)  # never upscaled
    m = Image.open(io.BytesIO(I.mosaic([make_image((i * 60, 10, 10)) for i in range(3)])))
    assert m.size == (500, 500)


def test_classify_names():
    assert I.classify_name("folder") == "cover" and I.classify_name("Cover") == "cover"
    assert I.classify_name("AlbumArtSmall") == "small" and I.classify_name("front_small") == "small"
    assert I.classify_name("back") == "booklet" and I.classify_name("03") == "booklet"


def test_artwork_from_embedded_cover_and_supplied_image(tmp_path, need_ffmpeg):
    src = tmp_path / "src"
    _album(src, cover=make_image((150, 40, 40), (800, 800)))
    work, lib = _organize(src, tmp_path)
    r = artwork.run(work, False, {}, None, **QUIET)
    album_dir = next(iter(r["albums"]))
    assert r["albums"][album_dir]["source"] == "embedded"
    assert work.path("contact-sheet.jpg").exists()
    mine = tmp_path / "mine.png"
    mine.write_bytes(make_image((40, 40, 150), (900, 900), fmt="PNG"))
    r = artwork.run(work, True, {album_dir: str(mine)}, None, **QUIET)
    assert r["albums"][album_dir]["source"].startswith("supplied")
    cover = lib / album_dir / "cover.jpg"
    assert I.facts(cover)["width"] == 500
    for p in (lib / album_dir).glob("*.mp3"):
        pics = T.read(p, "mp3", "mp3", with_pictures=True)["picture_data"]
        assert pics == [cover.read_bytes()]
    assert (lib / Path(album_dir).parent / "folder.jpg").exists()


def test_artwork_never_uses_a_generic_image(tmp_path, need_ffmpeg):
    src = tmp_path / "src"
    d = _album(src)
    (d / "folder.jpg").write_bytes(make_image((0, 0, 0), (600, 600), pattern=False))
    work, lib = _organize(src, tmp_path)
    r = artwork.run(work, True, {}, None, **QUIET)
    assert r["missing_album_covers"] and r["rejected"]
    assert not list(lib.rglob("cover.jpg"))


def test_compilation_cover_is_a_mosaic_when_covers_differ(tmp_path, need_ffmpeg):
    src = tmp_path / "src" / "Summer Hits"
    for i in range(4):
        p = make_audio(src / f"0{i + 1} - Track.mp3", "mp3", 2.0, 300 + 40 * i)
        write_tags(p, title=f"Hit {i}", artist=["Sample Singer", "Demo Duo", "Example Band", "Other One"][i],
                   album_artist="Various Artists", album="Summer Hits", track=str(i + 1),
                   cover=make_image((60 * i, 100, 200 - 40 * i)))
    work, lib = _organize(tmp_path / "src", tmp_path)
    r = artwork.run(work, True, {}, None, **QUIET)
    comp = [d for d, a in r["albums"].items() if a["kind"] == "compilation"]
    assert comp and r["albums"][comp[0]]["source"] == "mosaic"
    assert "/Various Artists/Summer Hits" in "/" + comp[0]


# ------------------------------------------------------------------ lyrics

def test_lyrics_rename_convert_conflict_and_orphan(tmp_path, need_ffmpeg):
    lib = tmp_path / "lib"
    d = lib / "Pop" / "Sample Singer" / "(2012) Bright"
    make_audio(d / "Sample Singer - 01 - Neon Road.mp3", "mp3")
    (d / "01 - neon road.LRC").write_bytes("invented ção\r\n".encode("cp1252"))
    (d / "Sample Singer - 01 - Neon Road.lrc").write_text("other invented words\n", encoding="utf-8")
    (d / "Lost Song.txt").write_text("invented orphan\nline\n", encoding="utf-8")
    work = Work(tmp_path / "work")
    r = lyrics.run(work, lib, True, **QUIET)
    acts = {Path(a["path"]).name: a for a in r["actions"]}
    assert acts["01 - neon road.LRC"]["action"] == "rename" and acts["01 - neon road.LRC"]["conflict"]
    assert (d / "Sample Singer - 01 - Neon Road (lyrics 2).lrc").read_bytes() == "invented ção\n".encode()
    assert not (d / "Lost Song.txt").exists()
    assert (work.path("orphan-lyrics") / "Pop/Sample Singer/(2012) Bright/Lost Song.txt").exists()


# ------------------------------------------------------------------ verify

def test_verify_finds_problems(tmp_path, need_ffmpeg):
    lib = tmp_path / "lib"
    d = lib / "Hard Rock" / "Example Band" / "(1998) First Album"
    good = make_audio(d / "Example Band - 01 - Song.mp3", "mp3")
    T.write(good, "mp3", "mp3", {"title": "Song", "artist": "Example Band", "album_artist": "Example Band",
                                 "album": "First Album", "year": "1998", "track": 1, "track_total": 2,
                                 "genre": "Hard Rock"})
    bad = make_audio(d / "Example Band - 02 - Other.mp3", "mp3")
    write_tags(bad, title="Other", artist="Example Band", album_artist="Example Band", album="First Album",
               year="1997", track="2", genre="Rock")  # v2.4 with TDRC, wrong year, genre != folder
    (d / "folder.jpg").write_bytes(make_image())
    (d / "cover.jpg").write_bytes(make_image())
    (d / "orphan.lrc").write_text("x\n", encoding="utf-8")
    (lib / "hard rock").mkdir()
    r = verify.Checker(lib).run()
    fails = {int(k) for k, v in r["items"].items() if v["status"] == "fail"}
    assert {7, 10, 13, 15, 17, 21} <= fails
    assert r["items"]["16"]["status"] == "report"


# ------------------------------------------------------------------ CLI and config

def test_cli_help_and_simulation(tmp_path):
    mco = SKILL / "scripts" / "mco.py"
    out = subprocess.run([sys.executable, str(mco), "--help"], capture_output=True, text=True)
    assert out.returncode == 0 and "inventory" in out.stdout and "--apply" in out.stdout
    r = subprocess.run([sys.executable, str(mco), "apply", "--work", str(tmp_path / "w")], capture_output=True,
                       text=True)
    assert r.returncode == 2 and "run `plan` first" in r.stderr


def test_config_file(tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text('source: "/music"  # mine\nin_place: true\nimage:\n  - "A/B=c.jpg"\nlocale: pt-BR\n', encoding="utf-8")
    assert load_config(cfg) == {"source": "/music", "in_place": True, "image": ["A/B=c.jpg"], "locale": "pt-BR"}
    cfg.write_text("unknown_option: 1\n", encoding="utf-8")
    with pytest.raises(McoError):
        load_config(cfg)
    example = load_config(SKILL / "config.example.yaml")
    assert example["locale"] == "en" and example["in_place"] is False


def test_requirements_file():
    req = (SKILL / "scripts" / "requirements.txt").read_text().split()
    assert any(r.startswith("mutagen") for r in req) and any(r.startswith("Pillow") for r in req)


def test_artwork_plan_is_json(tmp_path, need_ffmpeg):
    src = tmp_path / "src"
    _album(src)
    work, _ = _organize(src, tmp_path)
    artwork.run(work, False, {}, None, **QUIET)
    data = json.loads(work.path("artwork-plan.json").read_text())
    assert "missing_album_covers" in data


def test_cli_whole_flow_offline(tmp_path, need_ffmpeg):
    """The real command line, every command, with MusicBrainz offline (cache only): no network at all."""
    import os
    src = tmp_path / "src"
    _album(src)
    table = tmp_path / "g.csv"
    table.write_text("artist;genre\nExample Band;Hard Rock\n", encoding="utf-8")
    env = dict(os.environ, MCO_OFFLINE="1", MCO_TRASH_DIR=str(tmp_path / "trash"))
    mco = [sys.executable, str(SKILL / "scripts" / "mco.py")]
    work = ["--work", str(tmp_path / "work")]

    def run(*args):
        return subprocess.run(mco + list(args) + work, capture_output=True, text=True, env=env)
    steps = [("inventory", "--source", str(src)), ("identify", "--contact", "tester@example.org"),
             ("plan", "--library", str(tmp_path / "lib"), "--genre-table", str(table), "--locale", "es"),
             ("apply", "--apply"), ("artwork", "--apply"), ("lyrics", "--apply"), ("verify",), ("report",)]
    for s in steps:
        r = run(*s)
        assert r.returncode == 0, (s, r.stdout, r.stderr)
    assert (tmp_path / "lib" / "Hard Rock" / "Example Band" / "(1998) First Album").is_dir()
    rep = (tmp_path / "work" / "report.md").read_text(encoding="utf-8")
    assert "Informe de la biblioteca" in rep
    r = run("undo", "--apply")
    assert r.returncode == 0, r.stdout + r.stderr
    assert not [p for p in (tmp_path / "lib").rglob("*") if p.is_file()]


def test_verify_accepts_localized_various_artists_without_state(tmp_path, need_ffmpeg):
    """A library organized before the skill has no state file; its "Vários Artistas" may sit in several genres."""
    from mcolib.verify import Checker
    lib = tmp_path / "lib"
    for genre in ("Samba", "Pop"):
        f = make_audio(lib / genre / "Vários Artistas" / "Summer Hits" / "Demo Duo - 01 - Dawn.mp3", "mp3")
        write_tags(f, title="Dawn", artist="Demo Duo", album_artist="Vários Artistas", album="Summer Hits",
                   track="1", genre=genre)
    checker = Checker(lib)
    checker.run()
    assert checker.items[14]["problems"] == []
