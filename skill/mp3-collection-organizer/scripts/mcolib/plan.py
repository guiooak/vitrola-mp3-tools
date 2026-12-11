"""Step 3: decide the destination, tags, genre, numbering, duplicates and lyrics of every file.

Writes plan.json (for the next steps) and plan.csv, genre-decisions.csv (for the person to review).
Nothing outside the work folder is written.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path, PurePosixPath

from . import formats as F
from . import genres as GEN
from . import groups as G
from .core import (
    McoError,
    Names,
    available_locales,
    contract,
    load_locale,
    match_key,
    normalize,
    read_json,
    sanitize,
    similarity,
    write_csv,
)
from .identify import first_name
from .text import base_title, clean_title, main_artist, parse_file_name
from .work import GENRE_DECISIONS, IDENTIFY, INVENTORY, PLAN_CSV, PLAN_JSON, STATE_FILE, Work

COUNTRY_EXTRA = set(contract()["artist_country"]["extra"])
NAMES_TEMPLATE = "names.{code}.json"


# ------------------------------------------------------------------ names and state

def resolve_names(work: Work, library: Path, locale: str | None) -> Names:
    """The library's language: its state file wins, then --locale, then the system language."""
    from .core import detect_locale
    state = read_json(library / STATE_FILE) if library else None
    if state:
        if locale and locale != state.get("locale"):
            raise McoError(
                f"this library uses the locale '{state.get('locale')}'. Changing a library's language is an "
                "explicit rename of its genre and 'Various Artists' folders; it is not done implicitly")
        names = state.get("names") or {}
        base = Names.from_locale(state["locale"]) if state["locale"] in available_locales() else Names.from_locale("en")
        return Names(state["locale"], names.get("genres") or base.genres, names.get("fixed_names") or base.fixed,
                     base.report)
    code = detect_locale(locale)
    if code in available_locales():
        return Names.from_locale(code)
    # another language: the agent translates the names, the person approves them in the plan
    custom = work.path(NAMES_TEMPLATE.format(code=code))
    if custom.exists():
        data = json.loads(custom.read_text(encoding="utf-8"))
        en = Names.from_locale("en")
        report = dict(en.report)
        report.update(data.get("report", {}))
        return Names(code, {k: v["name"] for k, v in data["genres"].items()}, data["fixed_names"], report)
    template = load_locale("en")
    template["locale"] = code
    template["language"] = ""
    template["community"] = True
    custom.write_text(json.dumps(template, ensure_ascii=False, indent=1), encoding="utf-8")
    raise McoError(
        f"there are no names for the locale '{code}'. A template was written to {custom}: translate the genre "
        "names, the fixed names and the report texts from English, show them to the person, then run plan again")


def check_names(names: Names) -> list[str]:
    """Contract 6.2 rules 3 and 4 for the names in use."""
    problems = []
    seen = {}
    forbidden = contract()["genre_rules"]["forbidden_chars"]
    for gid, n in names.genres.items():
        if any(c in n for c in forbidden) or n.startswith("_") or not n.strip():
            problems.append(f"genre name '{n}' breaks contract 6.2")
        k = normalize(n)
        if k in seen:
            problems.append(f"genre names '{seen[k]}' and '{n}' are equal after normalization")
        seen[k] = n
    return problems


# ------------------------------------------------------------------ library facts

def library_artists(library: Path) -> dict[str, str]:
    """normalized artist folder -> genre folder, for an existing library (merge rule)."""
    out = {}
    if not library or not library.is_dir():
        return out
    for g in sorted(library.iterdir()):
        if not g.is_dir() or g.name.startswith("."):
            continue
        for a in g.iterdir():
            if a.is_dir():
                out.setdefault(normalize(a.name), g.name)
    return out


# ------------------------------------------------------------------ planning

class Planner:
    def __init__(self, work: Work, library: Path, names: Names, genre_table: dict, in_place: bool, out=print):
        self.work = work
        self.library = library
        self.names = names
        self.user_table = genre_table
        self.in_place = in_place
        self.out = out
        self.inv = work.load(INVENTORY, required="inventory")
        self.source = Path(self.inv["source"])
        self.files = {r["id"]: r for r in self.inv["files"]}
        ident = work.load(IDENTIFY)
        if ident is None:
            out("identify.json not found: planning from the tags only (run identify for MusicBrainz data)")
            built = G.build(self.inv["files"])
            ident = {"groups": built["groups"], "hints": {str(k): v for k, v in built["hints"].items()},
                     "artists": {}, "tracks": {}, "uncertain": []}
            for g in ident["groups"].values():
                g["mode"] = "album" if g["kind"] == "album" else "track"
                g["year"] = g.get("tag_year") if g["kind"] == "album" else None
                g["year_source"] = "tag"
        self.ident = ident
        self.groups = ident["groups"]
        self.hints = {int(k): v for k, v in ident["hints"].items()}
        self.mbtracks = ident.get("tracks", {})
        self.artists = ident.get("artists", {})
        self.uncertain = list(ident.get("uncertain", []))
        self.left_out: list[dict] = []
        self.lib_artists = library_artists(library) if not in_place else {}

    # ---------------------------------------------------------- helpers

    def mb_artist(self, name: str | None) -> dict | None:
        return self.artists.get(normalize(name)) if name else None

    def canonical(self, name: str | None) -> str | None:
        a = self.mb_artist(name)
        return a["name"] if a else name

    def country(self, artist: str | None, tag_value: str | None) -> str | None:
        a = self.mb_artist(artist) or self.mb_artist(first_name(artist or ""))
        if a and a.get("country"):
            return a["country"]
        v = (tag_value or "").strip().upper()
        if re.fullmatch(r"[A-Z]{2}", v):
            return v
        return None

    def src_abs(self, rec: dict) -> Path:
        return Path(rec["abs_path"]) if rec.get("abs_path") else self.source / rec["path"]

    # ---------------------------------------------------------- tracks

    def plan_tracks(self) -> list[dict]:
        entries = []
        for gid, g in sorted(self.groups.items()):
            entries.extend(self._plan_group(g))
        return entries

    def _plan_group(self, g: dict) -> list[dict]:
        fx = self.names.fixed
        kind, mode = g["kind"], g.get("mode", "track")
        match = g.get("match")
        rows = []
        for fid in g["files"]:
            rec = self.files[fid]
            h = self.hints[fid]
            mbt = self.mbtracks.get(str(fid), {})
            artist = self.canonical(h.get("artist")) or self.canonical(g.get("album_artist"))
            title = mbt.get("title") or h.get("title")
            if G.is_unnamed(title):
                title = fx["unidentified"]
            row = {"id": fid, "group": gid_of(g), "kind": kind, "artist": artist, "title": title,
                   "title_source": "musicbrainz" if mbt.get("title") else h.get("title_source"),
                   "track": mbt.get("track") or h.get("track"), "track_total": mbt.get("track_total"),
                   "disc": mbt.get("disc") or h.get("disc"), "matched": bool(mbt.get("track")),
                   "year": None, "notes": []}
            if kind == "album":
                row["album_artist"] = self.canonical(g["album_artist"])
                row["album"] = self._album_title(g)
                if mode == "album":
                    row["year"] = g.get("year")
                else:
                    row["year"] = mbt.get("year") or h.get("year")
            elif kind == "compilation":
                row["album_artist"] = fx["various_artists"]
                row["album"] = g.get("album") or fx["compilation"]
                row["year"] = mbt.get("year") or h.get("year")
            else:  # loose
                row["album_artist"] = artist
                row["album"] = fx["loose_tracks"]
                row["year"] = mbt.get("year") or h.get("year")
            if not row["album_artist"] or not row["artist"]:
                self.left_out.append({"id": fid, "path": rec["path"], "reason": "no_artist"})
                continue
            row["country"] = self.country(row["artist"], h.get("country"))
            rows.append(row)
        if not rows:
            return []
        if kind == "album":
            self._number_album(rows, match)
        return rows

    def _album_title(self, g: dict) -> str:
        local = g.get("album") or ""
        match = g.get("match")
        if match and match.get("title"):
            mbt = match["title"]
            if "(" in local and normalize(re.sub(r"\s*\(.*?\)", "", local)) == normalize(mbt) and "(" not in mbt:
                return local  # keep an edition suffix the release title doesn't carry
            return mbt
        return local

    def _number_album(self, rows: list[dict], match: dict | None) -> None:
        discs = {r.get("disc") or 1 for r in rows}
        disc_total = (match or {}).get("disc_total") or (max(discs) if discs else 1)
        for r in rows:
            r["disc"] = r.get("disc") or 1
            r["disc_total"] = disc_total
        by_disc = collections.defaultdict(list)
        for r in rows:
            by_disc[r["disc"]].append(r)
        for d, rs in by_disc.items():
            total = None
            if match:
                total = int((match.get("track_totals") or {}).get(str(d), 0)) or None
            numbers = [r["track"] for r in rs if r.get("track")]
            if not match and (len(numbers) != len(rs) or len(set(numbers)) != len(numbers)):
                # no usable numbers: order of the original file names
                for i, r in enumerate(sorted(rs, key=lambda r: self.files[r["id"]]["path"]), start=1):
                    r["track"] = i
            if total is None:
                total = max(len(rs), max((r["track"] or 0) for r in rs))
            for r in rs:
                r["track_total"] = total
            # a track that doesn't belong to the release: after the end of the disc, no total
            end = total
            taken = collections.Counter()
            for r in sorted(rs, key=lambda r: (not r["matched"], r["track"] or 999, self.files[r["id"]]["path"])):
                if match and not r["matched"]:
                    end += 1
                    r["track"], r["track_total"] = end, None
                    r["notes"].append("after the end of the disc")
                taken[r["track"]] += 1

    def number_loose(self, rows: list[dict]) -> None:
        """Loose tracks and compilations: the order of the original file names, `n/total`."""
        by_folder = collections.defaultdict(list)
        for r in rows:
            if r["kind"] in ("loose", "compilation"):
                by_folder[(r["genre"], normalize(r["album_artist"]), normalize(r["album"]))].append(r)
        for rs in by_folder.values():
            def order(r):
                stem = PurePosixPath(self.files[r["id"]]["path"]).stem
                n = parse_file_name(stem).get("track")
                return (n is None, n or 0, self.files[r["id"]]["path"].lower())
            rs.sort(key=order)
            for i, r in enumerate(rs, start=1):
                r["track"], r["track_total"], r["disc"], r["disc_total"] = i, len(rs), None, None

    # ---------------------------------------------------------- genres

    def decide_genres(self, rows: list[dict]) -> list[dict]:
        decisions = {}
        album_years = collections.defaultdict(list)
        for r in rows:
            if r.get("year"):
                album_years[normalize(r["album_artist"])].append(r["year"])
        artists_needed = {}
        album_artists = {normalize(r["album_artist"]) for r in rows if r["kind"] != "compilation"}
        for r in rows:
            for name in ([r["album_artist"]] if r["kind"] != "compilation" else []) + [r["artist"]]:
                artists_needed.setdefault(normalize(name), name)
        for key, name in sorted(artists_needed.items()):
            if normalize(name) == normalize(self.names.fixed["various_artists"]):
                continue
            existing = self.lib_artists.get(normalize(sanitize(name)))
            if existing:
                gid = self.names.genre_id(existing)
                decisions[key] = {"artist": name, "genre": gid or "new:" + existing, "source": "library",
                                  "confidence": "high", "candidates": [], "needed": key in album_artists}
                continue
            years = sorted(album_years.get(key, []))
            d = GEN.choose(name, self.mb_artist(name), self.user_table, years[0] if years else None)
            d["artist"] = name
            d["needed"] = key in album_artists  # a compilation's track artist only votes
            decisions[key] = d
        # apply: the genre belongs to the album artist; compilations take their tracks' majority
        for r in rows:
            if r["kind"] != "compilation":
                r["genre_id"] = decisions[normalize(r["album_artist"])]["genre"]
        comp = collections.defaultdict(list)
        for r in rows:
            if r["kind"] == "compilation":
                comp[r["group"]].append(r)
        for gid, rs in comp.items():
            votes = collections.Counter(decisions[normalize(r["artist"])]["genre"] for r in rs
                                        if decisions.get(normalize(r["artist"]), {}).get("genre"))
            genre = votes.most_common(1)[0][0] if votes else None
            for r in rs:
                r["genre_id"] = genre
            if genre is None:
                decisions["compilation:" + gid] = {"artist": f"{self.names.fixed['various_artists']}: {rs[0]['album']}",
                                                   "genre": None, "source": "judgment", "confidence": "low",
                                                   "candidates": [], "advice": "the genre most of its tracks have",
                                                   "needed": True}
        for r in rows:
            gidv = r.get("genre_id")
            if gidv and gidv.startswith("new:"):
                r["genre"] = gidv[4:]
            else:
                r["genre"] = self.names.genre_name(gidv) if gidv else None
        return list(decisions.values())

    # ---------------------------------------------------------- paths

    def place(self, rows: list[dict]) -> None:
        # album identity: one album artist can't have two albums with the same normalized title
        albums = collections.defaultdict(list)
        for r in rows:
            if r["kind"] == "album":
                albums[(normalize(r["album_artist"]), normalize(r["album"]))].append(r)
        groups_by_key = collections.defaultdict(list)
        for key, rs in albums.items():
            gids = sorted({r["group"] for r in rs})
            if len(gids) > 1:
                groups_by_key[key] = gids
        for key, gids in groups_by_key.items():
            # identical albums (every audio hash equal) are copied once; other copies get the copy suffix
            sets = {}
            for gid in gids:
                sets[gid] = sorted(self.files[r["id"]].get("audio_hash") or "" for r in rows if r["group"] == gid)
            keep = max(gids, key=lambda g: (self._avg_bitrate(rows, g), -gids.index(g)))
            n = 2
            for gid in gids:
                if gid == keep:
                    continue
                if sets[gid] == sets[keep]:
                    for r in rows:
                        if r["group"] == gid:
                            r["action"] = "skip"
                            r["notes"].append("identical album already planned")
                    continue
                suffix = self.names.suffix("copy_suffix", n)
                n += 1
                for r in rows:
                    if r["group"] == gid:
                        r["album"] = r["album"] + suffix
        for r in rows:
            r.setdefault("action", "move" if self.in_place else "copy")
            year = r.get("year") if r["kind"] == "album" and self.groups[r["group"]].get("mode") == "album" else None
            folder = f"({year}) {r['album']}" if year else r["album"]
            r["album_dir"] = "/".join([sanitize(r["genre"] or "_undecided"), sanitize(r["album_artist"]),
                                       sanitize(folder)])
        by_dir = collections.defaultdict(list)
        for r in rows:
            if r["action"] != "skip":
                by_dir[r["album_dir"]].append(r)
        for adir, rs in by_dir.items():
            self._resolve_numbers(rs)
            layout = contract()["layout"]
            digits = layout["track_digits_when_folder_has_at_least_100"] if len(rs) >= 100 else layout["track_digits"]
            used = set()
            for r in sorted(rs, key=lambda r: (r.get("disc") or 1, r.get("track") or 0, r["id"])):
                rec = self.files[r["id"]]
                ext = (rec.get("real_ext") or rec["ext"]).lower()
                num = f"{r['track'] or 0:0{digits}d}"
                if (r.get("disc_total") or 1) > 1:
                    num = f"{r['disc']}-{num}"
                stem = sanitize(f"{r['artist']} - {num} - {r['title']}")
                name, n = stem, 2
                while normalize(name + "." + ext) in used:
                    name = sanitize(stem, max_length=150 - 5) + f" ({n})"
                    n += 1
                used.add(normalize(name + "." + ext))
                r["dest"] = f"{adir}/{name}.{ext}"

    def _avg_bitrate(self, rows, gid) -> float:
        b = [(self.files[r["id"]].get("stream") or {}).get("bitrate") or 0 for r in rows if r["group"] == gid]
        return sum(b) / len(b) if b else 0

    def _resolve_numbers(self, rs: list[dict]) -> None:
        """Two files with one disc+track: an identical copy keeps it (and gets ` (2)`); another moves after the end."""
        by_disc = collections.defaultdict(list)
        for r in rs:
            by_disc[r.get("disc") or 1].append(r)
        for d, items in by_disc.items():
            seen = {}
            end = max([r.get("track_total") or 0 for r in items] + [r.get("track") or 0 for r in items])
            for r in sorted(items, key=lambda r: (not r.get("matched"), r["id"])):
                n = r.get("track")
                if n in seen:
                    first = seen[n]
                    same = self.files[first["id"]].get("audio_hash") == self.files[r["id"]].get("audio_hash")
                    if not same:
                        end += 1
                        r["track"], r["track_total"] = end, None
                        r["notes"].append("number taken: after the end of the disc")
                        seen[end] = r
                    else:
                        r["notes"].append("identical copy")
                else:
                    seen[n] = r

    # ---------------------------------------------------------- lyrics

    def plan_lyrics(self, rows: list[dict]) -> list[dict]:
        lyr_by_dir = collections.defaultdict(list)
        for rec in self.files.values():
            if rec["kind"] == "lyrics" and rec["lyrics"].get("looks_like_lyrics", True):
                lyr_by_dir[str(PurePosixPath(rec["path"]).parent)].append(rec)
        audio_by_dir = collections.defaultdict(list)
        for r in rows:
            audio_by_dir[str(PurePosixPath(self.files[r["id"]]["path"]).parent)].append(r)
        matched_ids = set()
        for d, lyrs in lyr_by_dir.items():
            audios = audio_by_dir.get(d, [])
            for lrec in lyrs:
                lstem = PurePosixPath(lrec["path"]).stem
                target, rule = None, None
                for r in audios:  # rule 1: same base name
                    if PurePosixPath(self.files[r["id"]]["path"]).stem.lower() == lstem.lower():
                        target, rule = r, 1
                        break
                if not target:  # rule 2: same name after cleaning
                    lk = match_key(clean_title(lstem))
                    for r in audios:
                        stem = PurePosixPath(self.files[r["id"]]["path"]).stem
                        if lk and lk == match_key(clean_title(stem)):
                            target, rule = r, 2
                            break
                if not target:  # rule 3: same number, similar title
                    ln = parse_file_name(lstem)
                    for r in audios:
                        if ln.get("track") and ln["track"] == self.hints[r["id"]].get("track") and \
                                similarity(ln.get("title", lstem), r["title"]) >= 0.8:
                            target, rule = r, 3
                            break
                if target:
                    matched_ids.add(lrec["id"])
                    target.setdefault("lyrics", []).append({"id": lrec["id"], "src": lrec["path"], "rule": rule,
                                                            "ext": lrec["ext"].lower(), "sha256": lrec["sha256"]})
                    if rule > 1:
                        target["notes"].append(f"lyrics matched by rule {rule}: review")
        # destination names; a different lyrics file for the same name gets the localized suffix
        for r in rows:
            if not r.get("dest"):
                continue
            stem = PurePosixPath(r["dest"]).stem
            parent = PurePosixPath(r["dest"]).parent
            used: dict[str, dict] = collections.defaultdict(dict)   # ext -> {name: sha256}
            for lyr in sorted(r.get("lyrics", []), key=lambda x: (x["rule"], x["src"])):
                taken = used[lyr["ext"]]
                if lyr["sha256"] in taken.values():
                    lyr["dest"] = None
                    lyr["note"] = "identical to another lyrics file of this song"
                    continue
                name, n = stem, 1
                while name in taken:
                    n += 1
                    name = stem + self.names.suffix("lyrics_conflict_suffix", n)
                if n > 1:
                    lyr["note"] = "conflict"
                    r["notes"].append("lyrics conflict: " + name)
                taken[name] = lyr["sha256"]
                lyr["dest"] = f"{parent}/{name}.{lyr['ext']}"
        orphans = []
        for rec in self.files.values():
            if rec["kind"] == "lyrics" and rec["id"] not in matched_ids:
                reason = "orphan_lyrics" if rec["lyrics"].get("looks_like_lyrics", True) else "not_lyrics"
                orphans.append({"id": rec["id"], "path": rec["path"], "reason": reason})
        return orphans

    # ---------------------------------------------------------- existing files

    def resolve_existing(self, rows: list[dict]) -> list[dict]:
        """A destination that exists is never overwritten (INSTRUCTIONS.md section 6)."""
        dups = []
        for r in rows:
            if r["action"] == "skip" or not r.get("dest"):
                continue
            dest = self.library / r["dest"]
            src = self.src_abs(self.files[r["id"]])
            if self.in_place and dest.resolve() == src.resolve():
                r["action"] = "keep"
                continue
            if self.in_place and dest.exists() and dest.resolve() == src.resolve():
                continue
            if not dest.exists():
                continue
            rec = self.files[r["id"]]
            old_hash = F.audio_hash(dest)
            if old_hash and old_hash == rec.get("audio_hash"):
                r["action"] = "skip"
                r["notes"].append("already in the library")
                dups.append({"type": "identical copy", "a": rec["path"], "b": r["dest"]})
                continue
            from .tags import stream_info
            old = stream_info(dest, F.sniff(dest))
            new_br = (rec.get("stream") or {}).get("bitrate") or 0
            old_br = old.get("bitrate") or 0
            new_d = (rec.get("stream") or {}).get("duration") or 0
            old_d = old.get("duration") or 0
            if new_br - old_br >= 48000 and abs(new_d - old_d) <= 6:
                r["action"] = "replace"
                r["notes"].append(f"replaces a lower-bitrate copy ({old_br // 1000} kbps)")
                dups.append({"type": "replaced by a better copy", "a": rec["path"], "b": r["dest"]})
            else:
                r["action"] = "skip"
                r["notes"].append("the library already has this song; its copy stays")
                dups.append({"type": "probably the same recording", "a": rec["path"], "b": r["dest"]})
        return dups

    def find_duplicates(self, rows: list[dict]) -> list[dict]:
        """The same song (main artist + base title) in more than one place (dedupe-and-merge.md)."""
        by_song = collections.defaultdict(list)
        for r in rows:
            by_song[(main_artist(r["artist"]), base_title(r["title"]))].append(r)
        out = []
        for (ma, bt), rs in by_song.items():
            if len(rs) < 2 or not bt or rs[0]["title"] == self.names.fixed["unidentified"]:
                continue
            for a, b in zip(rs, rs[1:]):
                fa, fb = self.files[a["id"]], self.files[b["id"]]
                if fa.get("audio_hash") and fa.get("audio_hash") == fb.get("audio_hash"):
                    t = "identical copy"
                else:
                    da = (fa.get("stream") or {}).get("duration") or 0
                    db = (fb.get("stream") or {}).get("duration") or 0
                    t = "probably the same recording" if abs(da - db) <= 2 else "another version"
                out.append({"type": t, "a": a.get("dest") or fa["path"], "b": b.get("dest") or fb["path"]})
        return out


def tags_in_standard(rec: dict, desired: dict) -> bool:
    """The file already has exactly the planned tags, written the standard way."""
    cur = rec.get("tags") or {}
    if rec.get("write") == "none":
        return True
    if cur.get("latin1") or cur.get("garbled") or cur.get("numeric_genre"):
        return False
    if rec.get("format") == "mp3" and (cur.get("id3_version") != "2.3" or cur.get("v24_frames") or cur.get("id3v1")
                                       or cur.get("latin1_frames")):
        return False
    def s(v):
        return "" if v in (None, "", 0) else str(v)
    return all(s(cur.get(k)) == s(desired.get(k)) for k in desired)


def gid_of(g: dict) -> str:
    return g["id"]


def _left_out_from_inventory(files: list[dict]) -> list[dict]:
    out = []
    for r in files:
        if r["kind"] == "audio":
            probs = set(r.get("problems", [])) & G.PLANNABLE_BLOCKERS
            if probs:
                out.append({"id": r["id"], "path": r["path"], "reason": sorted(probs)[0]})
        elif r["kind"] == "unsupported_audio":
            probs = r.get("problems", [])
            reason = "drm" if "drm" in probs else "converted" if "converted" in probs else "unsupported_format"
            out.append({"id": r["id"], "path": r["path"], "reason": reason})
        elif r["kind"] == "other":
            out.append({"id": r["id"], "path": r["path"], "reason": "not_music"})
    return out


def run(work: Work, library: Path, locale: str | None, genre_table: Path | None, in_place: bool,
        out=print) -> dict:
    if in_place:
        library = Path(work.load(INVENTORY, required="inventory")["source"])
    library = Path(library).resolve()
    work.check_outside(library)
    names = resolve_names(work, library, locale)
    problems = check_names(names)
    if problems:
        raise McoError("; ".join(problems))
    table = GEN.load_user_table(genre_table, names) if genre_table else {}
    p = Planner(work, library, names, table, in_place, out)
    rows = p.plan_tracks()
    decisions = p.decide_genres(rows)
    p.number_loose(rows)
    p.place(rows)
    orphans = p.plan_lyrics(rows)
    existing_dups = p.resolve_existing(rows)
    dups = p.find_duplicates([r for r in rows if r["action"] != "skip"]) + existing_dups
    left_out = _left_out_from_inventory(p.inv["files"]) + p.left_out + orphans

    entries = []
    for r in sorted(rows, key=lambda r: r.get("dest") or ""):
        rec = p.files[r["id"]]
        tags = {"title": r["title"], "artist": r["artist"], "album_artist": r["album_artist"], "album": r["album"],
                "year": r.get("year"), "track": r.get("track"), "track_total": r.get("track_total"),
                "disc": r.get("disc") if (r.get("disc_total") or 1) > 1 else None,
                "disc_total": r.get("disc_total") if (r.get("disc_total") or 1) > 1 else None,
                "genre": r.get("genre"), "country": r.get("country")}
        action = r["action"]
        if action == "keep" and tags_in_standard(rec, tags) and all(not lyr.get("dest") or
                                                                   lyr["dest"] == PurePosixPath(lyr["src"]).as_posix()
                                                                   for lyr in r.get("lyrics", [])):
            action = "none"
        r["action"] = action
        entries.append({
            "id": r["id"], "src": rec["path"], "src_abs": str(p.src_abs(rec)), "dest": r.get("dest"),
            "action": r["action"], "format": rec.get("format"), "container": rec.get("container"),
            "ext": (rec.get("real_ext") or rec["ext"]).lower(), "write": rec.get("write"), "kind": r["kind"],
            "group": r["group"], "album_dir": r.get("album_dir"), "tags": tags, "genre_id": r.get("genre_id"),
            "title_source": r.get("title_source"), "lyrics": r.get("lyrics", []), "notes": r["notes"],
            "audio_hash": rec.get("audio_hash"), "sha256": rec["sha256"], "flac_md5": rec.get("flac_md5"),
            "embedded_lyrics": (rec.get("tags") or {}).get("lyrics_sha"),
            "embedded_pictures": (rec.get("tags") or {}).get("pictures", []),
            "bitrate": (rec.get("stream") or {}).get("bitrate"), "quality": (rec.get("stream") or {}).get("quality"),
        })
        if rec.get("problems") and "wrong_extension" in rec["problems"]:
            entries[-1]["notes"].append(f"real format: .{rec['real_ext']}")
            p.uncertain.append({"type": "wrong_extension", "item": rec["path"],
                                "detail": f"the content is .{rec['real_ext']}; the new name uses it"})

    undecided = [d for d in decisions if not d.get("genre") and d.get("needed", True)]
    for d in decisions:
        if d.get("genre") and d.get("confidence") != "high":
            p.uncertain.append({"type": "genre_to_check", "item": d["artist"],
                                "detail": f"{d['source']}, {d['confidence']} confidence"})
    plan = {
        "contract_version": contract()["version"], "library": str(library), "source": str(p.source),
        "in_place": in_place, "locale": names.locale, "names": names.to_state(),
        "entries": entries, "left_out": left_out, "duplicates": dups, "uncertain": p.uncertain,
        "genre_decisions": decisions, "undecided_genres": len(undecided),
        "groups": {gid: {k: g.get(k) for k in ("kind", "mode", "album", "album_artist", "year", "year_source",
                                                "source_dir")} for gid, g in p.groups.items()},
    }
    work.remember(library=str(library), locale=names.locale, in_place=in_place)
    work.save(PLAN_JSON, plan)
    _write_csvs(work, plan, names)
    _print_summary(plan, out, work)
    return plan


def _write_csvs(work: Work, plan: dict, names: Names) -> None:
    rows = []
    for e in plan["entries"]:
        t = e["tags"]
        rows.append([e["action"], e["src"], e["dest"], t["title"], t["artist"], t["album_artist"], t["album"],
                     t["year"], f"{t['track']}/{t['track_total']}" if t.get("track_total") else t.get("track"),
                     f"{t['disc']}/{t['disc_total']}" if t.get("disc") else "", t["genre"], t["country"],
                     e["title_source"], " | ".join(e["notes"])])
    for lo in plan["left_out"]:
        rows.append(["left_out", lo["path"], "", "", "", "", "", "", "", "", "", "", "", lo["reason"]])
    write_csv(work.path(PLAN_CSV), ["action", "source", "destination", "title", "artist", "album artist", "album",
                                    "year", "track", "disc", "genre", "country", "title source", "notes"], rows)
    drows = []
    for d in sorted(plan["genre_decisions"], key=lambda d: (d.get("genre") is not None, d["artist"])):
        g = d.get("genre")
        gname = (g[4:] if g and g.startswith("new:") else names.genre_name(g)) if g else ""
        status = ("decide" if d.get("needed", True) else "optional") if not g else \
            ("ok" if d.get("confidence") == "high" else "check")
        drows.append([d["artist"], gname, d.get("source"), d.get("confidence"),
                      ", ".join(names.genre_name(c) for c in d.get("candidates", [])),
                      ", ".join(d.get("tags", []) or []), d.get("advice", ""), status])
    write_csv(work.path(GENRE_DECISIONS), ["artist", "genre", "source", "confidence", "candidates",
                                           "musicbrainz tags", "advice", "status"], drows)


def _print_summary(plan: dict, out, work: Work) -> None:
    acts = collections.Counter(e["action"] for e in plan["entries"])
    albums = {e["album_dir"] for e in plan["entries"] if e["action"] != "skip"}
    artists = {e["tags"]["album_artist"] for e in plan["entries"]}
    genres = collections.Counter(e["tags"]["genre"] for e in plan["entries"] if e["action"] != "skip")
    out(f"Plan: {len(plan['entries'])} tracks ({', '.join(f'{k}: {v}' for k, v in sorted(acts.items()))}), "
        f"{len(albums)} album folders, {len(artists)} album artists, {len(genres)} genres")
    out("Genres: " + ", ".join(f"{g or '(undecided)'}: {n}" for g, n in genres.most_common()))
    if plan["undecided_genres"]:
        out(f"Genres to decide before applying: {plan['undecided_genres']} (see {work.path(GENRE_DECISIONS)}; "
            "answer with --genre-table <csv artist;genre> and run plan again)")
    out(f"Left out: {len(plan['left_out'])}; duplicates: {len(plan['duplicates'])}; "
        f"uncertain points: {len(plan['uncertain'])}")
    out(f"Written: {work.path(PLAN_CSV)}, {work.path(GENRE_DECISIONS)}, {work.path(PLAN_JSON)}")
