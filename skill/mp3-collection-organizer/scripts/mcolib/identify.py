"""Step 2: match artists, albums and loose tracks in MusicBrainz (references/identify.md)."""
from __future__ import annotations

import datetime

from . import groups as G
from .core import match_key, normalize, similarity
from .mb import MusicBrainz
from .work import IDENTIFY, INVENTORY, MB_CACHE, Work

ALBUM_MIN_SHARE = 0.70      # identify.md: accept a release only when 70 % of the tracks match
DURATION_TOLERANCE = 3.0    # seconds
UNNAMED_RUN = 3             # consecutive duration-only matches needed for unnamed tracks
REFINE_ROUNDS = 4


def _year(date: str | None) -> str | None:
    return date[:4] if date and len(date) >= 4 and date[:4].isdigit() else None


def _plausible(year: str | None) -> bool:
    if not year:
        return False
    y = int(year)
    return 1000 <= y <= datetime.date.today().year + 1 and y != 1904


class Identifier:
    def __init__(self, mb: MusicBrainz, out=print):
        self.mb = mb
        self.out = out
        self.artists: dict[str, dict | None] = {}
        self.uncertain: list[dict] = []

    # ------------------------------------------------------------ artists

    def resolve_artists(self, names: list[str]) -> None:
        todo = sorted({n for n in names if n and normalize(n) not in self.artists and not G.is_various(n)})
        for i in range(0, len(todo), 10):
            batch = todo[i:i + 10]
            found = self.mb.search_artists(batch)
            for name in batch:
                self.artists[normalize(name)] = self._pick_artist(name, found)
        for key, art in list(self.artists.items()):
            if art and "country" not in art:
                self._artist_details(art)
        for name in todo:
            if self.artists.get(normalize(name)) is None:
                self.uncertain.append({"type": "artist_not_found", "item": name,
                                       "detail": "no MusicBrainz artist with this name"})

    @staticmethod
    def _pick_artist(name: str, found: list[dict]) -> dict | None:
        key = normalize(name)
        best = None
        for a in found:
            names = [a.get("name"), a.get("sort-name")] + [al.get("name") for al in a.get("aliases", []) or []]
            if any(normalize(n) == key for n in names if n):
                if best is None or int(a.get("score", 0)) > int(best.get("score", 0)):
                    best = a
        if not best:
            return None
        return {"mbid": best["id"], "name": best.get("name") or name, "type": best.get("type"),
                "area_id": (best.get("area") or {}).get("id"), "search_country": best.get("country")}

    def _artist_details(self, art: dict) -> None:
        data = self.mb.artist(art["mbid"]) or {}
        art["begin"] = _year((data.get("life-span") or {}).get("begin"))
        genres = [{"name": g["name"], "count": g.get("count", 0)} for g in data.get("genres", []) or []]
        tags = [{"name": t["name"], "count": t.get("count", 0)} for t in data.get("tags", []) or []]
        art["genres"], art["tags"] = genres, tags
        country = data.get("country") or art.get("search_country")
        if not country:
            area = data.get("area") or {}
            country = self._area_country(area.get("id") or art.get("area_id"))
        art["country"] = country.upper() if country else None

    def _area_country(self, area_id: str | None, depth: int = 0) -> str | None:
        if not area_id or depth > 4:
            return None
        area = self.mb.area(area_id) or {}
        codes = area.get("iso-3166-1-codes") or []
        if codes:
            return codes[0]
        for rel in area.get("relations", []) or []:
            if rel.get("type") == "part of" and rel.get("direction") == "backward" and rel.get("area"):
                return self._area_country(rel["area"]["id"], depth + 1)
        return None

    def artist(self, name: str | None) -> dict | None:
        return self.artists.get(normalize(name)) if name else None

    # ------------------------------------------------------------ albums

    def match_album(self, group: dict, hints: dict) -> dict | None:
        art = self.artist(group.get("album_artist"))
        if not art or not group.get("album"):
            return None
        local = [dict(hints[fid], id=fid) for fid in group["files"]]
        candidates = [r for r in self.mb.search_releases(art["mbid"], group["album"])
                      if match_key(r.get("title")) == match_key(group["album"])
                      or similarity(r.get("title", ""), group["album"]) >= 0.85]
        candidates.sort(key=lambda r: (r.get("track-count") != len(local), r.get("date") or "9999"))
        best = None
        for cand in candidates[:5]:
            rel = self.mb.release(cand["id"])
            if not rel:
                continue
            m = match_tracks(local, rel)
            first = _year((rel.get("release-group") or {}).get("first-release-date")) or "9999"
            score = (m["share"], m["same_count"], -int(first))
            if best is None or score > best[0]:
                best = (score, rel, m)
        if not best or best[2]["share"] < ALBUM_MIN_SHARE:
            if best:
                self.uncertain.append({"type": "album_below_70", "item": f"{group['album_artist']} - {group['album']}",
                                       "detail": f"best release matched {best[2]['share']:.0%} of the tracks"})
            return None
        _, rel, m = best
        rg = rel.get("release-group") or {}
        year = _year(rg.get("first-release-date")) or _year(rel.get("date"))
        return {
            "release_id": rel["id"],
            "release_group_id": rg.get("id"),
            "title": rel.get("title"),
            "year": year if _plausible(year) else None,
            "disc_total": len(rel.get("media", [])),
            "track_totals": {str(md.get("position", i + 1)): len(md.get("tracks", []) or [])
                             for i, md in enumerate(rel.get("media", []))},
            "share": round(m["share"], 3),
            "tracks": m["tracks"],
        }

    # ------------------------------------------------------------ loose tracks

    def match_recording(self, title: str, artist_name: str | None) -> dict | None:
        """Search by title filtered by the artist id; never by title alone (identify.md)."""
        art = self.artist(artist_name)
        if not art or G.is_unnamed(title):
            return None
        key = match_key(title)
        found = [r for r in self.mb.search_recordings(title, art["mbid"]) if match_key(r.get("title")) == key]
        years = [_year(r.get("first-release-date")) for r in found]
        years = [y for y in years if _plausible(y)]
        if not found:
            return None
        year = min(years) if years else None
        mb_title = found[0].get("title")
        # the first answer holds 25-100 recordings, often compilations: refine to the first release
        rounds = 0
        while year and rounds < REFINE_ROUNDS:
            rounds += 1
            earlier = [_year(r.get("first-release-date")) for r in
                       self.mb.search_recordings(title, art["mbid"], before_year=int(year))
                       if match_key(r.get("title")) == key]
            earlier = [y for y in earlier if _plausible(y) and y < year]
            if not earlier:
                break
            year = min(earlier)
        return {"title": mb_title, "year": year, "recording_id": found[0].get("id")}

    def check_year(self, year: str | None, artist_name: str | None, item: str) -> str | None:
        if not year:
            return None
        art = self.artist(artist_name)
        if art and art.get("begin") and year < art["begin"]:
            self.uncertain.append({"type": "year_before_career", "item": item,
                                   "detail": f"{year} is before {art['name']} began ({art['begin']}); left empty"})
            return None
        return year


def first_name(name: str) -> str:
    """`A & B`, `A feat. B`, `A, B` -> `A`."""
    import re
    return re.split(r"\s*(?:&|\bfeat\.?|\bft\.?|\bfeaturing\b|,|\s+x\s+)\s*", name, maxsplit=1,
                    flags=re.IGNORECASE)[0].strip() or name


def match_tracks(local: list[dict], release: dict) -> dict:
    """Match a folder's tracks to a release: same normalized title and duration within 3 s, plus
    runs of unnamed tracks matched by duration in sequence."""
    rtracks = []
    for md in release.get("media", []) or []:
        tracks = md.get("tracks", []) or []
        for t in tracks:
            rec = t.get("recording") or {}
            length = t.get("length") or rec.get("length")
            rtracks.append({"title": t.get("title") or rec.get("title"), "disc": md.get("position", 1),
                            "track": t.get("position"), "track_total": len(tracks),
                            "length": length / 1000.0 if length else None})
    used = set()
    result = {}

    def close(a, b, tol=DURATION_TOLERANCE):
        return a is None or b is None or abs(a - b) <= tol

    for lt in local:
        if lt.get("unnamed"):
            continue
        k = match_key(lt["title"])
        for i, rt in enumerate(rtracks):
            if i in used or match_key(rt["title"]) != k or not close(lt.get("duration"), rt["length"]):
                continue
            used.add(i)
            result[lt["id"]] = dict(rt, source="musicbrainz")
            break
    # unnamed tracks: duration-only, in sequence, several in a row
    unnamed = sorted((lt for lt in local if lt.get("unnamed")), key=lambda x: (x.get("disc") or 1, x.get("track") or 0))
    if unnamed:
        for start in range(len(rtracks)):
            run = []
            for j, lt in enumerate(unnamed):
                i = start + j
                if i >= len(rtracks) or i in used or lt.get("duration") is None or rtracks[i]["length"] is None \
                        or not close(lt["duration"], rtracks[i]["length"]):
                    break
                run.append((lt, i))
            if len(run) >= UNNAMED_RUN:
                for lt, i in run:
                    used.add(i)
                    result[lt["id"]] = dict(rtracks[i], source="musicbrainz-duration")
                break
    share = len(result) / len(local) if local else 0.0
    return {"share": share, "tracks": {str(k): v for k, v in result.items()},
            "same_count": len(rtracks) == len(local)}


def run(work: Work, contact: str | None, out=print, transport=None, sleep=None) -> dict:
    inv = work.load(INVENTORY, required="inventory")
    built = G.build(inv["files"])
    groups, hints = built["groups"], built["hints"]
    kw = {"sleep": sleep} if sleep else {}
    mb = MusicBrainz(work.path(MB_CACHE), contact=contact, transport=transport, **kw)
    if not contact:
        out("No contact given: using a generic one and waiting 2 s between requests. "
            "Give --contact <email or web page> to go faster.")
    ident = Identifier(mb, out)

    names = set()
    for g in groups.values():
        if g.get("album_artist"):
            names.add(g["album_artist"])
        for fid in g["files"]:
            if hints[fid].get("artist"):
                names.add(hints[fid]["artist"])
    # collaborations: also the first name, for the country (genres-and-country.md)
    names |= {first_name(n) for n in list(names) if first_name(n) != n}
    out(f"Artists to look up: {len(names)}")
    ident.resolve_artists(sorted(names))
    mb.save()

    tracks: dict[str, dict] = {}
    for gid, g in groups.items():
        g["match"] = None
        if g["kind"] == "album":
            m = ident.match_album(g, hints)
            if m:
                g["match"] = m
                g["mode"] = "album"
                g["year"] = ident.check_year(m["year"], g["album_artist"], g["album"])
                g["year_source"] = "musicbrainz"
                for fid, t in m["tracks"].items():
                    tracks[fid] = {"title": t["title"], "track": t["track"], "disc": t["disc"],
                                   "track_total": t["track_total"], "source": t["source"]}
                    if t["source"] == "musicbrainz-duration":
                        ident.uncertain.append({"type": "duration_only_match", "item": hints[int(fid)]["title"],
                                                "detail": f"matched by duration to '{t['title']}'"})
            elif g.get("tag_year"):
                g["mode"] = "album"
                g["year"] = g["tag_year"]
                g["year_source"] = "tag"
                ident.uncertain.append({"type": "album_not_matched", "item": f"{g['album_artist']} - {g['album']}",
                                        "detail": f"not found in MusicBrainz; year {g['tag_year']} kept from the tags"})
            else:
                g["mode"] = "track"
                ident.uncertain.append({"type": "album_not_matched", "item": f"{g['album_artist']} - {g['album']}",
                                        "detail": "not found in MusicBrainz; tracks keep their tags, no year in the folder"})
        else:
            g["mode"] = "track"
        if g["mode"] == "track":
            for fid in g["files"]:
                h = hints[fid]
                r = ident.match_recording(h["title"], h["artist"])
                if r:
                    y = ident.check_year(r["year"], h["artist"], h["title"])
                    tracks[str(fid)] = {"title": r["title"], "year": y, "source": "musicbrainz"}
                elif h.get("artist") and not h.get("unnamed"):
                    ident.uncertain.append({"type": "track_not_matched", "item": f"{h['artist']} - {h['title']}",
                                            "detail": "no recording with this title for this artist; tags kept"})
        mb.save()
    mb.save()
    data = {"groups": groups, "hints": {str(k): v for k, v in hints.items()}, "artists": ident.artists,
            "tracks": tracks, "uncertain": ident.uncertain, "requests": mb.requests, "cache_misses": mb.misses,
            "user_agent": mb.user_agent}
    work.save(IDENTIFY, data)
    matched = sum(1 for g in groups.values() if g.get("match"))
    out(f"Albums matched: {matched} of {sum(1 for g in groups.values() if g['kind'] == 'album')}; "
        f"artists found: {sum(1 for a in ident.artists.values() if a)} of {len(ident.artists)}; "
        f"MusicBrainz requests: {mb.requests}")
    if mb.misses:
        out(f"Not available (offline or failed): {len(mb.misses)} requests")
    out(f"Written: {work.path(IDENTIFY)}")
    return data
