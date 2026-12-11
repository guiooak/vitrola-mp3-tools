"""MusicBrainz client rules, matching, and genre choice. Fictitious data only, no network."""
from __future__ import annotations

import json

from conftest import FakeMusicBrainz
from mcolib.genres import choose, from_keywords, load_user_table
from mcolib.identify import Identifier, match_tracks
from mcolib.mb import MusicBrainz


class Clock:
    def __init__(self):
        self.t = 100.0
        self.sleeps = []

    def time(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def client(tmp_path, transport, contact="tester@example.org", **kw):
    c = Clock()
    return MusicBrainz(tmp_path / "cache.json", contact=contact, transport=transport, sleep=c.sleep,
                       clock=c.time, **kw), c


def test_rate_limit_user_agent_and_cache(tmp_path):
    fake = FakeMusicBrainz()
    mb, clock = client(tmp_path, fake)
    assert mb.user_agent.startswith("Mp3CollectionOrganizer/") and "( tester@example.org )" in mb.user_agent
    mb.search_artists(["Example Band"])
    mb.search_artists(["Demo Duo"])
    assert clock.sleeps and all(s <= 1.1 for s in clock.sleeps) and sum(clock.sleeps) >= 1.0
    n = len(fake.urls)
    mb.search_artists(["Example Band"])        # cached: no new request
    assert len(fake.urls) == n
    mb.save()
    cache = json.loads((tmp_path / "cache.json").read_text())
    assert any(k.startswith("artist?") for k in cache)


def test_without_contact_goes_slower(tmp_path):
    mb = MusicBrainz(tmp_path / "c.json", contact=None, transport=lambda u, h: (404, b""))
    assert mb.delay >= 2.0 and "github.com" in mb.user_agent


def test_batch_query_and_retry_on_503(tmp_path):
    calls = []

    def flaky(url, headers):
        calls.append(url)
        if len(calls) < 3:
            return 503, b""
        return 200, b'{"artists": []}'
    mb, clock = client(tmp_path, flaky)
    mb.search_artists(["A", "B \"quoted\""])
    assert len(calls) == 3
    assert "artist%3A%22A%22+OR+artist%3A%22B++quoted%22" in calls[0].replace("%20", "+")


def test_offline_uses_only_the_cache(tmp_path):
    mb, _ = client(tmp_path, lambda u, h: (_ for _ in ()).throw(AssertionError("network")), offline=True)
    assert mb.search_artists(["Example Band"]) == []
    assert mb.misses


def test_artist_country_from_area_and_details(tmp_path):
    mb, _ = client(tmp_path, FakeMusicBrainz())
    ident = Identifier(mb, out=lambda *a: None)
    ident.resolve_artists(["sample singer", "Example Band", "Nobody Known"])
    a = ident.artist("Sample Singer")
    assert a["name"] == "Sample Singer" and a["country"] == "BR"      # city -> country by "part of"
    assert ident.artist("example band")["country"] == "GB"
    assert ident.artist("Nobody Known") is None
    assert any(u["type"] == "artist_not_found" for u in ident.uncertain)


def test_loose_track_year_is_refined_to_first_release(tmp_path):
    mb, _ = client(tmp_path, FakeMusicBrainz())
    ident = Identifier(mb, out=lambda *a: None)
    ident.resolve_artists(["Sample Singer"])
    r = ident.match_recording("neon road", "Sample Singer")
    assert r["year"] == "2012" and r["title"] == "Neon Road"
    assert ident.match_recording("Neon Road", "Unknown Person") is None   # never by title alone


def _local(titles_durations):
    return [{"id": i, "title": t, "duration": d, "unnamed": t.lower().startswith("track"), "track": i + 1}
            for i, (t, d) in enumerate(titles_durations)]


RELEASE = {"media": [{"position": 1, "tracks": [
    {"position": i + 1, "title": t, "length": d * 1000} for i, (t, d) in
    enumerate([("Opening Song", 200), ("Second Song", 180), ("Third Song", 240), ("Closing Song", 300)])]}]}


def test_album_match_needs_70_percent():
    good = match_tracks(_local([("opening song", 201), ("Second Song", 182), ("Third Song", 239)]), RELEASE)
    assert good["share"] == 1.0
    bad = match_tracks(_local([("opening song", 201), ("Other", 100), ("Another", 120)]), RELEASE)
    assert bad["share"] < 0.7
    far = match_tracks(_local([("opening song", 230)]), RELEASE)  # duration 30 s off
    assert far["share"] == 0


def test_unnamed_tracks_match_by_duration_in_sequence():
    m = match_tracks(_local([("Track 01", 200), ("Track 02", 181), ("Track 03", 241)]), RELEASE)
    assert m["share"] == 1.0 and all(t["source"] == "musicbrainz-duration" for t in m["tracks"].values())
    two = match_tracks(_local([("Track 01", 200), ("Track 02", 181)]), RELEASE)
    assert two["share"] == 0  # fewer than 3 in a row: not enough


def test_genre_choice_order(tmp_path):
    from mcolib.core import Names
    table_file = tmp_path / "genres.csv"
    table_file.write_text("artist;genre\nExample Band;Rock Progressivo\nDemo Duo;samba\n", encoding="utf-8")
    table = load_user_table(table_file, Names.from_locale("en"))
    assert choose("Example Band", None, table)["genre"] == "progressive-rock"           # the person's table wins
    assert choose("The Beatles", None, {})["source"] == "examples"
    mb_artist = {"country": "BR", "genres": [{"name": "hard rock", "count": 5}], "tags": []}
    r = choose("Unknown Band", mb_artist, {})
    assert r["genre"] == "brazilian-rock" and r["source"] == "musicbrainz"             # BR rule
    assert choose("Nobody", None, {})["genre"] is None


def test_keyword_details():
    assert from_keywords([{"name": "rock", "count": 1}], "US", "1972")["genre"] == "classic-rock"
    assert from_keywords([{"name": "rock", "count": 1}], "US", "1994")["genre"] == "alternative-rock"
    assert from_keywords([{"name": "Forró", "count": 2}], "BR")["genre"] == "forro"
    assert from_keywords([{"name": "reggaeton", "count": 2}], "PR")["genre"] == "world-music"
    jazz = from_keywords([{"name": "jazz", "count": 2}], "US")
    assert jazz["genre"] is None and "ask" in jazz["advice"]
