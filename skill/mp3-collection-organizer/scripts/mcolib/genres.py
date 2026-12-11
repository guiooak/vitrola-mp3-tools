"""Choosing an artist's genre (references/genres-and-country.md).

The example table and the keyword table are read from that reference, so the text the agent reads
and the data the scripts use can't drift apart.
"""
from __future__ import annotations

import re
from pathlib import Path

from .core import REFERENCES_DIR, McoError, Names, contract, normalize, read_csv

REFERENCE = REFERENCES_DIR / "genres-and-country.md"


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if not m:
        raise McoError(f"section '{heading}' not found in {REFERENCE.name}")
    return m.group(1)


def _table_rows(section: str) -> list[list[str]]:
    rows = []
    for line in section.splitlines():
        line = line.strip()
        if not line.startswith("|") or set(line) <= {"|", "-", " ", ":"}:
            continue
        rows.append([c.strip() for c in line.strip("|").split("|")])
    return rows[1:]  # without the header


def _en_to_id() -> dict[str, str]:
    return {normalize(g["names"]["en"]): g["id"] for g in contract()["genres"]}


def _split_names(cell: str) -> list[str]:
    """`The Beatles (and the four members' solo careers), Queen` -> names, ignoring notes in brackets."""
    cell = re.sub(r"\([^)]*\)", "", cell)
    return [n.strip() for n in cell.split(",") if n.strip()]


def load_reference(path: Path = REFERENCE) -> dict:
    text = path.read_text(encoding="utf-8")
    en = _en_to_id()
    closed = [{"id": r[0].strip("`"), "en": r[1], "pt-BR": r[2], "es": r[3], "definition": r[4]}
              for r in _table_rows(_section(text, "The closed list"))]
    examples = {}
    for genre, names in _table_rows(_section(text, "Example artists")):
        gid = en[normalize(genre)]
        for n in _split_names(names):
            examples[normalize(n)] = gid
    keywords = []
    for row in _table_rows(_section(text, "Keyword table: MusicBrainz genres and tags → the 26")):
        tags_cell, genre_cell, br_cell = (row + ["", ""])[:3]
        words = [normalize(w) for w in tags_cell.split(",") if w.strip()]
        if " or " in genre_cell:  # the plain "rock" row: by era
            m = re.match(r"(.+?) \(by era\) or (.+?) \((\d{4})s on\)", genre_cell)
            gids = [en[normalize(m.group(1))], en[normalize(m.group(2))]]
            keywords.append({"words": words, "genre": None, "by_era": {"before": gids[0], "from": gids[1],
                             "year": int(m.group(3))}, "br": en.get(normalize(br_cell))})
        else:
            keywords.append({"words": words, "genre": en[normalize(genre_cell)], "br": en.get(normalize(br_cell))})
    no_direct = []
    m = re.search(r"\*\*No direct genre: suggest and ask\.\*\*(.*?)(?:\n\n[A-Z]|\Z)", text, re.DOTALL)
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"- (.+?) → (.+?);?$", line.strip())
            if mm:
                no_direct.append({"words": [normalize(w) for w in mm.group(1).split(",")], "advice": mm.group(2)})
    return {"closed": closed, "examples": examples, "keywords": keywords, "no_direct": no_direct}


_REF: dict | None = None


def reference() -> dict:
    global _REF
    if _REF is None:
        _REF = load_reference()
    return _REF


def load_user_table(path: Path, names: Names) -> dict[str, str]:
    """`artist;genre` CSV; genre as an id or a name in any of the contract's languages."""
    table = {}
    all_names = {}
    for g in contract()["genres"]:
        all_names[normalize(g["id"])] = g["id"]
        for n in g["names"].values():
            all_names[normalize(n)] = g["id"]
    for gid, n in names.genres.items():
        all_names[normalize(n)] = gid
    path = Path(path)
    if not path.exists():
        raise McoError(f"genre table not found: {path}")
    rows = read_csv(path)
    for row in rows:
        vals = list(row.values())
        if len(vals) < 2:
            continue
        artist, genre = (vals[0] or "").strip(), (vals[1] or "").strip()
        if not artist or not genre:
            continue
        gid = all_names.get(normalize(genre))
        if gid is None:
            gid = "new:" + genre  # a genre outside the list: only with the person's approval
        table[normalize(artist)] = gid
    return table


def from_keywords(tags: list[dict], country: str | None, year: str | None = None) -> dict | None:
    """MusicBrainz genres and tags -> one of the 26. Tags with more votes weigh more; the first row wins."""
    ref = reference()
    scores: dict[str, float] = {}
    first_row: dict[str, int] = {}
    hits = []
    for t in tags:
        word = normalize(t["name"])
        for i, row in enumerate(ref["keywords"]):
            if word in row["words"]:
                if row["genre"] is None:
                    era = row["by_era"]
                    gid = era["before"] if (year and int(year) < era["year"]) else era["from"]
                else:
                    gid = row["genre"]
                if row.get("br") and (country or "").upper() == "BR":
                    gid = row["br"]
                weight = 1 + max(int(t.get("count", 0)), 0)
                scores[gid] = scores.get(gid, 0) + weight
                first_row[gid] = min(first_row.get(gid, 99), i)
                hits.append(t["name"])
                break
    if not scores:
        for t in tags:
            for nd in ref["no_direct"]:
                if normalize(t["name"]) in nd["words"]:
                    return {"genre": None, "advice": nd["advice"], "tags": [t["name"]]}
        return None
    ranked = sorted(scores, key=lambda g: (-scores[g], first_row[g]))
    total = sum(scores.values())
    top = ranked[0]
    share = scores[top] / total
    confidence = "high" if share >= 0.75 and scores[top] >= 3 else "medium" if share >= 0.5 else "low"
    return {"genre": top, "confidence": confidence, "candidates": ranked[:3], "tags": hits}


def choose(artist: str, mb_artist: dict | None, user_table: dict, year: str | None = None) -> dict:
    """The genre of one album artist, with its source and confidence (genres-and-country.md)."""
    key = normalize(artist)
    if key in user_table:
        return {"genre": user_table[key], "source": "table", "confidence": "high", "candidates": []}
    ex = reference()["examples"]
    if key in ex:
        return {"genre": ex[key], "source": "examples", "confidence": "high", "candidates": []}
    if mb_artist:
        tags = (mb_artist.get("genres") or []) + (mb_artist.get("tags") or [])
        r = from_keywords(tags, mb_artist.get("country"), year)
        if r and r.get("genre"):
            return {"genre": r["genre"], "source": "musicbrainz", "confidence": r["confidence"],
                    "candidates": r["candidates"], "tags": r["tags"]}
        if r and r.get("advice"):
            return {"genre": None, "source": "musicbrainz", "confidence": "low", "candidates": [],
                    "advice": r["advice"], "tags": r["tags"]}
    return {"genre": None, "source": "judgment", "confidence": "low", "candidates": [],
            "advice": "decide from the definitions"}
