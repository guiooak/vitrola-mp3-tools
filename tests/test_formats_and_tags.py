"""Every taggable format: write the standard tags, read them back, and prove the audio didn't change."""
from __future__ import annotations

import pytest

from conftest import make_audio, make_image, write_tags
from mcolib import formats as F
from mcolib import tags as T

VALUES = {"title": "Opening Song", "artist": "Example Band", "album_artist": "Example Band",
          "album": "First Album", "year": "1998", "track": 1, "track_total": 4, "disc": None, "disc_total": None,
          "genre": "Rock Clássico", "country": "GB"}

TAGGABLE = [("mp3", "mp3", "mp3"), ("flac", "flac", "flac"), ("ogg", "ogg", "ogg"), ("oga", "oga", "ogg"),
            ("opus", "opus", "opus"), ("m4a", "m4a", "mp4"), ("m4b", "m4b", "mp4"), ("aac_mp4", "aac", "mp4"),
            ("wav", "wav", "wav")]


@pytest.mark.parametrize("kind, ext, fmt", TAGGABLE)
def test_write_read_and_audio_unchanged(tmp_path, kind, ext, fmt):
    p = make_audio(tmp_path / f"song.{ext}", kind)
    container = F.sniff(p)
    assert T.format_of(ext, container) == fmt
    before = F.audio_hash(p, container)
    assert before
    cover = make_image(size=(400, 400))
    mode = T.write(p, container, ext, VALUES, cover=cover)
    assert mode in ("full", "best_effort")
    got = T.read(p, container, ext, with_pictures=True)
    for k in ("title", "artist", "album_artist", "album", "year", "track", "track_total", "genre"):
        assert str(got[k]) == str(VALUES[k]), (k, got[k])
    assert got["country"] == "GB" or fmt == "wav" and got["country"] == "GB"
    assert got["picture_data"] and got["picture_data"][0] == cover
    assert F.audio_hash(p, container) == before
    # rewriting again keeps everything stable
    T.write(p, container, ext, dict(VALUES, title="Other"), cover=T.KEEP)
    assert T.read(p, container, ext)["title"] == "Other"
    assert F.audio_hash(p, container) == before


def test_mp3_is_id3v23_utf16_tyer_no_v1(tmp_path):
    p = make_audio(tmp_path / "a.mp3", "mp3")
    write_tags(p, title="Old", artist="Old Artist", year="1990", lyrics="invented words, line one\nline two")
    with open(p, "ab") as fh:  # an ID3v1 tag at the end, as old taggers leave
        fh.write(b"TAG" + b"\x00" * 125)
    before = F.audio_hash(p)
    T.write(p, F.MP3, "mp3", VALUES)
    ver, ids = T.raw_id3_header(p)
    assert ver == 3
    assert "TYER" in ids and "TDRC" not in ids
    got = T.read(p, F.MP3, "mp3")
    assert got["lyrics"], "USLT must be kept"
    assert not got["id3v1"] and not got["latin1"]
    from mutagen.id3 import ID3
    for fr in ID3(p, translate=False).values():
        if hasattr(fr, "text") and fr.FrameID != "USLT":
            assert fr.encoding == 1, fr.FrameID
    assert F.audio_hash(p) == before


def test_latin1_is_detected(tmp_path):
    p = make_audio(tmp_path / "a.mp3", "mp3")
    write_tags(p, title="Clássico", encoding=0)
    assert T.read(p, F.MP3, "mp3")["latin1"]


def test_flac_keeps_lyrics_and_streaminfo_md5(tmp_path):
    p = make_audio(tmp_path / "a.flac", "flac")
    write_tags(p, title="x", lyrics="invented lyrics")
    md5 = F.flac_streaminfo_md5(p)
    T.write(p, F.FLAC, "flac", VALUES, cover=make_image())
    assert F.flac_streaminfo_md5(p) == md5
    assert T.read(p, F.FLAC, "flac")["lyrics"]


def test_mp4_removes_numeric_genre_and_keeps_lyrics(tmp_path):
    from mutagen.mp4 import MP4
    p = make_audio(tmp_path / "a.m4a", "m4a")
    write_tags(p, title="x", lyrics="invented lyrics")
    T.write(p, F.MP4, "m4a", dict(VALUES, track_total=None))
    f = MP4(p)
    assert "gnre" not in f.tags and f.tags["\xa9gen"] == ["Rock Clássico"]
    assert f.tags["\xa9lyr"] == ["invented lyrics"]
    assert f.tags["trkn"] == [(1, 0)]


def test_wav_info_chunk(tmp_path):
    p = make_audio(tmp_path / "a.wav", "wav")
    T.write(p, F.WAV, "wav", VALUES)
    info = T.wav_info(p)
    assert info["INAM"] == "Opening Song" and info["IGNR"] == "Rock Clássico" and info["ITRK"] == "1"


@pytest.mark.parametrize("kind, ext", [("mka", "mka"), ("3gp", "3gp"), ("aac", "aac"), ("amr", "amr")])
def test_report_only_formats_are_not_written(tmp_path, kind, ext):
    p = make_audio(tmp_path / f"a.{ext}", kind)
    container = F.sniff(p)
    fmt = T.format_of(ext, container)
    assert T.write_mode(fmt) == "none"
    data = p.read_bytes()
    assert T.write(p, container, ext, VALUES) == "none"
    assert p.read_bytes() == data


def test_sniff_problems(tmp_path):
    zero = tmp_path / "zero.mp3"
    zero.write_bytes(b"\x00" * 50000)
    assert F.sniff(zero) == F.EMPTY
    fake = tmp_path / "fake.mp3"
    fake.write_bytes(b"PK\x03\x04" + b"invented archive" * 10)
    assert F.sniff(fake) == F.ARCHIVE
    flac_named_mp3 = make_audio(tmp_path / "x.mp3", "flac")
    assert F.sniff(flac_named_mp3) == F.FLAC and not F.matches_extension("mp3", F.FLAC)
    assert F.sniff(make_audio(tmp_path / "raw.aac", "aac")) == F.ADTS
    assert F.sniff(make_audio(tmp_path / "box.aac", "aac_mp4")) == F.MP4


def test_mp3_audio_hash_ignores_junk_before_first_frame(tmp_path):
    p = make_audio(tmp_path / "a.mp3", "mp3")
    h = F.audio_hash(p)
    junk = tmp_path / "b.mp3"
    junk.write_bytes(b"\xff" * 300 + p.read_bytes())
    assert F.audio_hash(junk) == h


def test_quality_classes(tmp_path):
    hi = make_audio(tmp_path / "hi.flac", "flac_hires")
    assert T.stream_info(hi, F.FLAC)["quality"] == "hi_res"
    cd = make_audio(tmp_path / "cd.flac", "flac")
    assert T.stream_info(cd, F.FLAC)["quality"] == "lossless"
    mp3 = make_audio(tmp_path / "a.mp3", "mp3")
    assert T.stream_info(mp3, F.MP3)["quality"] == "compressed"
