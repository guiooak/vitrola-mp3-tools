from __future__ import annotations

import pytest

from mcolib.core import Names, detect_locale, normalize, sanitize
from mcolib.text import (
    base_title,
    clean_title,
    disc_from_folder,
    is_garbled,
    main_artist,
    parse_file_name,
    parse_folder_name,
    repair,
)


@pytest.mark.parametrize("raw, expected", [
    ("Young Lust: The Anthology", "Young Lust - The Anthology"),
    ("AC/DC", "AC-DC"),
    ("What? Why*", "What Why"),
    ("Time:Space", "Time-Space"),
    ("Don’t Stop… Now", "Don't Stop... Now"),
    ("Don’t Stop…", "Don't Stop"),
    ("Ends with dots...", "Ends with dots"),
    ("Two  spaces", "Two spaces"),
    ("Bell\x07here", "Bellhere"),
    ('Say "Hi" <now> |', "Say Hi now"),
])
def test_sanitize(raw, expected):
    assert sanitize(raw) == expected


def test_sanitize_cuts_at_a_word_boundary():
    name = "word " * 40
    out = sanitize(name)
    assert len(out) <= 150 and not out.endswith(" ") and out.endswith("word")


def test_normalize():
    assert normalize("  Águas  de Março ") == "aguas de marco"
    assert normalize("Forró") == normalize("FORRO")


@pytest.mark.parametrize("raw, artist, expected", [
    ("03. Opening Song", None, "Opening Song"),
    ("15 - Opening Song", None, "Opening Song"),
    ("Example Band - Opening Song", "Example Band", "Opening Song"),
    ("Opening Song - Example Band", "Example Band", "Opening Song"),
    ("Opening Song (Official Video)", None, "Opening Song"),
    ("Opening Song [HD]", None, "Opening Song"),
    ("Opening Song (2011 Remaster)", None, "Opening Song"),
    ("Opening Song.mp3", None, "Opening Song"),
    ("Rock &amp; Roll Night", None, "Rock & Roll Night"),
    ("Can&#39;t Wait", None, "Can't Wait"),
    ("1999", None, "1999"),
])
def test_clean_title(raw, artist, expected):
    assert clean_title(raw, artist) == expected


def test_repair_mojibake_and_shift_jis():
    assert repair("CoraÃ§Ã£o") == "Coração"
    assert repair("Cl疽sico") == "Clássico"
    assert repair("﻿Name") == "Name"
    assert is_garbled("CoraÃ§Ã£o") and is_garbled("Rock Cl疽sico")
    assert not is_garbled("Coração") and not is_garbled("東京")


@pytest.mark.parametrize("stem, expected", [
    ("Example Band - 03 - Third Song", {"artist": "Example Band", "track": 3, "title": "Third Song"}),
    ("Example Band - 2-04 - Last Call", {"artist": "Example Band", "disc": 2, "track": 4, "title": "Last Call"}),
    ("07 - Neon Road", {"track": 7, "title": "Neon Road"}),
    ("103 Side Three", {"disc": 1, "track": 3, "title": "Side Three"}),
    ("Sample Singer - Neon Road", {"artist": "Sample Singer", "title": "Neon Road"}),
])
def test_parse_file_name(stem, expected):
    got = parse_file_name(stem)
    for k, v in expected.items():
        assert got.get(k) == v, (k, got)


def test_parse_folder_name():
    assert parse_folder_name("(1998) First Album") == {"year": "1998", "album": "First Album"}
    assert parse_folder_name("First Album (1998)") == {"year": "1998", "album": "First Album"}
    assert parse_folder_name("Example Band - 1998 - First Album") == {"year": "1998", "artist": "Example Band",
                                                                       "album": "First Album"}
    assert disc_from_folder("CD2") == 2 and disc_from_folder("Disc 1") == 1 and disc_from_folder("Bonus") is None


def test_main_artist_and_base_title():
    assert main_artist("The Example Band feat. Sample Singer") == "example band"
    assert main_artist("Demo Duo & Sample Singer") == "demo duo"
    assert base_title("Neon Road (Acoustic) - Live") == "neon road"


def test_names_suffix_and_lookup():
    n = Names.from_locale("pt-BR")
    assert n.suffix("copy_suffix", 3) == " (cópia 3)"
    assert n.suffix("lyrics_conflict_suffix", 2) == " (letra 2)"
    assert n.genre_id("rock classico") == "classic-rock"
    assert n.fixed["various_artists"] == "Vários Artistas"


def test_detect_locale(monkeypatch):
    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    assert detect_locale() == "pt-BR"
    monkeypatch.setenv("LANG", "es_AR.UTF-8")
    assert detect_locale() == "es"
    monkeypatch.setenv("LANG", "de_DE.UTF-8")
    assert detect_locale() == "en"
    assert detect_locale("fr") == "fr"
