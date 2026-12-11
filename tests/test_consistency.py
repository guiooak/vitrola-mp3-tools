"""The repository's sources of truth agree with each other.

- contract.json states the same rules as CONTRACT.md;
- every locale has every key of the English one, and its names match the contract;
- genre names are unique after the app's normalization (decision D57);
- the genre table in references/genres-and-country.md matches contract.json.
"""
from __future__ import annotations

import json
import re

import pytest

from conftest import REPO, SKILL
from mcolib.core import normalize

CONTRACT_MD = (REPO / "contract" / "CONTRACT.md").read_text(encoding="utf-8")
CONTRACT = json.loads((REPO / "contract" / "contract.json").read_text(encoding="utf-8"))
LOCALES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (SKILL / "locales").glob("*.json")}


def md_section(text: str, number: str) -> str:
    m = re.search(rf"^##+ {re.escape(number)} .*?$(.*?)(?=^##+ \d|\Z)", text, re.MULTILINE | re.DOTALL)
    assert m, f"section {number} not found"
    return m.group(1)


def md_table(section: str) -> list[list[str]]:
    rows = [ln.strip() for ln in section.splitlines() if ln.strip().startswith("|")]
    rows = [r for r in rows if not set(r) <= set("|-: ")]
    return [[c.strip() for c in r.strip("|").split("|")] for r in rows[1:]]


# ------------------------------------------------------------------ contract.json = CONTRACT.md

def test_version_and_date():
    assert f"- **Version:** {CONTRACT['version']}" in CONTRACT_MD
    assert f"- **Date:** {CONTRACT['date']}" in CONTRACT_MD


def test_extensions():
    sec = md_section(CONTRACT_MD, "3.1")
    found = re.findall(r"`([a-z0-9]+)`", sec)
    assert found == CONTRACT["extensions"]
    assert len(CONTRACT["extensions"]) == 12


def test_genres_table():
    rows = md_table(md_section(CONTRACT_MD, "6.1"))
    assert len(rows) == CONTRACT["genre_rules"]["count"] == len(CONTRACT["genres"]) == 26
    for row, g in zip(rows, CONTRACT["genres"]):
        _, gid, en, pt, es, definition = row
        assert gid.strip("`") == g["id"]
        assert (en, pt, es) == (g["names"]["en"], g["names"]["pt-BR"], g["names"]["es"])
        assert definition == g["definition"]


def test_fixed_names_table():
    rows = md_table(md_section(CONTRACT_MD, "7.2"))
    assert len(rows) == len(CONTRACT["fixed_names"])
    for key, en, pt, es, use in rows:
        fx = CONTRACT["fixed_names"][key.strip("`")]
        assert (en.strip("`"), pt.strip("`"), es.strip("`")) == (fx["en"], fx["pt-BR"], fx["es"])
        assert use == fx["use"]


def test_checklist():
    sec = md_section(CONTRACT_MD, "10.")
    items = re.findall(r"^(\d+)\. (.+)$", sec, re.MULTILINE)
    assert [int(i) for i, _ in items] == [c["id"] for c in CONTRACT["checklist"]]
    for (_, text), c in zip(items, CONTRACT["checklist"]):
        assert text == c["rule"]


def test_id3_map_and_forbidden_frames():
    sec = md_section(CONTRACT_MD, "4.2")
    for field, frame in CONTRACT["tag_systems"]["id3v23"]["map"].items():
        frame = frame.split(":")[0]
        assert f"`{frame}`" in sec, frame
    for frame in CONTRACT["tag_systems"]["id3v23"]["forbidden_frames"]:
        assert f"`{frame}`" in sec, frame


def test_numbers_in_text():
    assert "at most 500 px" in CONTRACT_MD and CONTRACT["images"]["album_image"]["max_side_px"] == 500
    assert "fewer than 3 songs" in CONTRACT_MD and CONTRACT["genre_rules"]["app_hides_below_songs"] == 3
    assert "at most 150 characters" in CONTRACT_MD
    assert CONTRACT["sanitize"]["steps"][-1]["max_length"] == 150


# ------------------------------------------------------------------ locales

def keys(d, prefix=""):
    out = set()
    for k, v in d.items():
        out.add(prefix + k)
        if isinstance(v, dict):
            out |= keys(v, prefix + k + ".")
    return out


def test_locales_exist():
    assert set(CONTRACT["locales"]) <= set(LOCALES)


@pytest.mark.parametrize("code", sorted(LOCALES))
def test_locale_has_every_english_key(code):
    missing = keys(LOCALES["en"]) - keys(LOCALES[code])
    assert not missing, f"{code} lacks {sorted(missing)}"


@pytest.mark.parametrize("code", sorted(LOCALES))
def test_locale_matches_contract(code):
    loc = LOCALES[code]
    assert loc["contract_version"] == CONTRACT["version"]
    if code in CONTRACT["locales"]:
        for g in CONTRACT["genres"]:
            assert loc["genres"][g["id"]]["name"] == g["names"][code]
        for k, v in CONTRACT["fixed_names"].items():
            assert loc["fixed_names"][k] == v[code]
    assert set(loc["genres"]) == {g["id"] for g in CONTRACT["genres"]}


@pytest.mark.parametrize("code", sorted(LOCALES))
def test_genre_names_unique_after_normalization(code):
    names = [g["name"] for g in LOCALES[code]["genres"].values()]
    normalized = [normalize(n) for n in names]
    assert len(set(normalized)) == len(normalized)
    forbidden = CONTRACT["genre_rules"]["forbidden_chars"]
    for n in names:
        assert not n.startswith("_") and not any(c in n for c in forbidden)


def test_contract_genre_names_unique_per_language():
    for code in CONTRACT["locales"]:
        normalized = [normalize(g["names"][code]) for g in CONTRACT["genres"]]
        assert len(set(normalized)) == 26


def test_report_placeholders_match():
    def fields(s):
        return sorted(set(re.findall(r"{(\w+)}", s)))
    for code, loc in LOCALES.items():
        for k, v in LOCALES["en"]["report"].items():
            if isinstance(v, str):
                assert fields(loc["report"][k]) == fields(v), (code, k)


# ------------------------------------------------------------------ references

def test_reference_genre_table_matches_contract():
    from mcolib.genres import load_reference
    ref = load_reference()
    assert len(ref["closed"]) == 26
    for row, g in zip(ref["closed"], CONTRACT["genres"]):
        assert row["id"] == g["id"]
        assert (row["en"], row["pt-BR"], row["es"]) == (g["names"]["en"], g["names"]["pt-BR"], g["names"]["es"])
        assert row["definition"] == g["definition"]


def test_reference_examples_and_keywords_use_listed_genres():
    from mcolib.genres import load_reference
    ref = load_reference()
    ids = {g["id"] for g in CONTRACT["genres"]}
    assert set(ref["examples"].values()) == ids  # every genre has examples
    for row in ref["keywords"]:
        gids = [row["genre"]] if row["genre"] else list(row["by_era"].values())[:2]
        assert all(g in ids for g in gids)
        assert row["br"] is None or row["br"] in ids
