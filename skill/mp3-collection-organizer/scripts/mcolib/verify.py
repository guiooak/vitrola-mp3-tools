"""Step 7: the contract checklist (contract section 10) over a whole library, and the audio hashes."""
from __future__ import annotations

import collections
import re
from pathlib import Path, PurePosixPath

from mutagen.id3 import ID3, Encoding, ID3NoHeaderError

from . import formats as F
from . import images as I
from . import tags as T
from .core import audio_extensions, contract, image_extensions, normalize, read_json, sanitize
from .inventory import LYRICS_EXT, detect_text_encoding
from .work import PLAN_JSON, STATE_FILE, VERIFY, Work

REPORT_ITEMS = {16, 19, 23}   # items that list things for the report rather than fail
_NAME = re.compile(r"^(?P<artist>.+?) - (?:(?P<disc>\d+)-)?(?P<num>\d{2,3}) - (?P<title>.+?)(?: \((?P<dup>\d+)\))?$")
_FOLDER_YEAR = re.compile(r"^\((\d{4})\) ")
_COUNTRY = re.compile(r"^[A-Z]{2}$")


class Checker:
    def __init__(self, library: Path, plan: dict | None = None):
        self.library = Path(library)
        self.plan = plan if plan and Path(plan.get("library", "")) == self.library else None
        state = read_json(self.library / STATE_FILE) or {}
        names = state.get("names") or (plan or {}).get("names") or {}
        own = (names.get("fixed_names") or {}).get("various_artists")
        # a library with no state file (organized before, or by hand) may use any locale's name
        self.various = {normalize(own)} if own else \
            {normalize(contract()["fixed_names"]["various_artists"][code]) for code in contract()["locales"]}
        self.items = {c["id"]: {"rule": c["rule"], "problems": []} for c in contract()["checklist"]}
        self.notes: list[str] = []

    def fail(self, item: int, where, detail: str) -> None:
        self.items[item]["problems"].append({"path": str(where), "detail": detail})

    def run(self) -> dict:
        exts = set(audio_extensions())
        lib = self.library
        audio, lyrics, images = [], [], []
        for p in sorted(lib.rglob("*")):
            if not p.is_file() or p.name == STATE_FILE:
                continue
            ext = p.suffix[1:]
            if ext.lower() in exts:
                audio.append(p)
            elif ext.lower() in LYRICS_EXT:
                lyrics.append(p)
            elif ext.lower() in image_extensions():
                images.append(p)
        tracks = [self._track(p) for p in audio]
        tracks = [t for t in tracks if t]
        self._folders(tracks)
        self._genres(tracks)
        self._images(tracks, images)
        self._lyrics(lyrics, tracks)
        self._hashes(tracks)
        result = {"library": str(lib), "tracks": len(tracks), "items": {}, "failures": 0}
        for i, it in self.items.items():
            status = "pass" if not it["problems"] else ("report" if i in REPORT_ITEMS else "fail")
            result["items"][str(i)] = {"rule": it["rule"], "status": status, "count": len(it["problems"]),
                                       "problems": it["problems"]}
            if status == "fail":
                result["failures"] += len(it["problems"])
        result["notes"] = self.notes
        return result

    # ---------------------------------------------------------- per track

    def _track(self, p: Path) -> dict | None:
        rel = p.relative_to(self.library)
        parts = rel.parts
        ext = p.suffix[1:]
        t = {"path": p, "rel": rel.as_posix(), "parts": parts, "ext": ext.lower()}
        if ext != ext.lower():
            self.fail(1, rel, "extension not in lowercase")
        if len(parts) < 4:
            self.fail(5, rel, "audio outside the <Genre>/<Album artist>/<Album> structure")
        elif len(parts) > 4:
            self.fail(2, rel, "audio deeper than the album folder")
        container = F.sniff(p)
        t["container"] = container
        fmt = T.format_of(t["ext"], container)
        t["format"] = fmt
        t["write"] = T.write_mode(fmt)
        if not F.matches_extension(t["ext"], container):
            self.fail(1, rel, f"the content is not .{t['ext']} ({container})")
        t["tags"] = T.read(p, container, t["ext"], with_pictures=True) if t["write"] != "none" else {}
        if t["write"] == "none" or fmt == "wav":
            self.fail(23, rel, "report-only format" if t["write"] == "none" else "WAV: tags unverified in the app")
        if t["write"] != "none":
            self._tags(t)
        return t

    def _tags(self, t: dict) -> None:
        rel, tags = t["rel"], t["tags"]
        missing = [k for k in ("title", "artist", "album_artist", "album", "track", "genre") if not tags.get(k)]
        if missing:
            self.fail(6, rel, "missing: " + ", ".join(missing))
        if tags.get("latin1") or tags.get("garbled"):
            self.fail(8, rel, "text stored as Latin-1 or garbled")
        if t["format"] == "mp3":
            self._mp3(t)
        c = tags.get("country")
        if c and not _COUNTRY.match(c):
            self.fail(11, rel, f"invalid artist country: {c}")
        g = tags.get("genre") or ""
        forbidden = contract()["genre_rules"]["forbidden_chars"]
        if len(t["parts"]) >= 4:
            if g != t["parts"][0]:
                self.fail(13, rel, f"genre tag '{g}' differs from the genre folder '{t['parts'][0]}'")
            if sanitize(tags.get("album_artist") or "") != t["parts"][1]:
                self.fail(9, rel, f"album artist '{tags.get('album_artist')}' differs from the artist folder")
        if any(ch in g for ch in forbidden) or re.fullmatch(r"\(?\d+\)?", g.strip() or "x") or tags.get("numeric_genre"):
            self.fail(13, rel, f"genre '{g}' has more than one value or a numeric code")
        for pic in tags.get("pictures", []):
            if max(pic.get("width", 0), pic.get("height", 0)) > I.MAX_SIDE:
                self.notes.append(f"{rel}: embedded cover larger than {I.MAX_SIDE} px")
        for data in tags.get("picture_data", []):
            reason = I.generic_reason(I.facts(data))
            if reason:
                self.fail(20, rel, f"embedded image is generic ({reason})")

    def _mp3(self, t: dict) -> None:
        rel, p = t["rel"], t["path"]
        ver, ids = T.raw_id3_header(p)
        if ver != 3:
            self.fail(7, rel, f"ID3v2.{ver} instead of ID3v2.3" if ver else "no ID3v2 tag")
        bad = sorted(set(ids) & set(contract()["tag_systems"]["id3v23"]["forbidden_frames"]))
        if bad:
            self.fail(7, rel, "v2.4-only frames: " + ", ".join(bad))
        if t["tags"].get("year") and "TYER" not in ids:
            self.fail(7, rel, "the year is not in TYER")
        if F._mp3_end(p) != p.stat().st_size:
            self.fail(7, rel, "ID3v1 or APEv2 tag at the end")
        try:
            tags = ID3(p, translate=False)
            for fr in tags.values():
                if fr.FrameID != "USLT" and hasattr(fr, "encoding") and hasattr(fr, "text") \
                        and fr.encoding != Encoding.UTF16:
                    self.fail(7, rel, f"{fr.FrameID} is not UTF-16")
                    break
        except ID3NoHeaderError:
            pass

    # ---------------------------------------------------------- folders

    def _folders(self, tracks: list[dict]) -> None:
        by_folder = collections.defaultdict(list)
        for t in tracks:
            if len(t["parts"]) == 4:
                by_folder[t["parts"][:3]].append(t)
        country = collections.defaultdict(set)
        for folder, ts in by_folder.items():
            digits = 3 if len(ts) >= 100 else 2
            m = _FOLDER_YEAR.match(folder[2])
            aas = {normalize(t["tags"].get("album_artist")) for t in ts if t["tags"]}
            if len(aas) > 1:
                self.fail(9, "/".join(folder), "album artist differs between tracks of the album")
            seen = collections.defaultdict(list)
            for t in ts:
                stem = PurePosixPath(t["rel"]).stem
                nm = _NAME.match(stem)
                tags = t["tags"]
                if not nm:
                    self.fail(3, t["rel"], "file name doesn't follow <Artist> - <NN> - <Title>")
                    continue
                if len(nm.group("num")) != digits:
                    self.fail(3, t["rel"], f"track number should have {digits} digits")
                seen[(nm.group("disc"), int(nm.group("num")))].append(t)
                if tags:
                    if tags.get("track") != int(nm.group("num")):
                        self.fail(3, t["rel"], f"number in the name ({nm.group('num')}) differs from the track tag")
                    if nm.group("disc") and str(tags.get("disc")) != nm.group("disc"):
                        self.fail(3, t["rel"], "disc in the name differs from the disc tag")
                    expected = sanitize(f"{tags.get('artist')} - "
                                        + (f"{nm.group('disc')}-" if nm.group("disc") else "")
                                        + f"{nm.group('num')} - {tags.get('title')}")
                    if stem != expected and not re.fullmatch(re.escape(expected) + r" \(\d+\)", stem):
                        self.fail(3, t["rel"], f"expected the name '{expected}'")
                    if m and tags.get("year") != m.group(1):
                        self.fail(10, t["rel"], f"year {tags.get('year')} differs from the folder's {m.group(1)}")
                    if tags.get("country"):
                        country[normalize(tags.get("artist"))].add(tags["country"])
            for key, same in seen.items():
                if len(same) > 1:
                    hashes = {F.audio_hash(t["path"], t["container"]) for t in same}
                    plain = [t for t in same if not _NAME.match(PurePosixPath(t["rel"]).stem).group("dup")]
                    if len(hashes) > 1 or len(plain) > 1:
                        self.fail(4, "/".join(folder), f"two tracks with disc/track {key}")
        for artist, codes in country.items():
            if len(codes) > 1:
                self.fail(11, artist, "different countries: " + ", ".join(sorted(codes)))

    def _genres(self, tracks: list[dict]) -> None:
        genre_dirs = [d for d in self.library.iterdir() if d.is_dir()]
        seen = {}
        for d in genre_dirs:
            k = normalize(d.name)
            if d.name.startswith("_"):
                self.fail(15, d.name, "genre name starts with _")
            if k in seen:
                self.fail(15, d.name, f"equal to '{seen[k]}' after normalization")
            seen[k] = d.name
        artist_genres = collections.defaultdict(set)
        count = collections.Counter()
        for t in tracks:
            if len(t["parts"]) >= 3:
                count[t["parts"][0]] += 1
                if normalize(t["parts"][1]) not in self.various:
                    artist_genres[normalize(t["parts"][1])].add(t["parts"][0])
        for a, gs in artist_genres.items():
            if len(gs) > 1:
                self.fail(14, a, "in more than one genre: " + ", ".join(sorted(gs)))
        hide = contract()["genre_rules"]["app_hides_below_songs"]
        for g, n in count.items():
            if n < hide:
                self.fail(16, g, f"{n} tracks: the app hides genres with fewer than {hide}")

    def _images(self, tracks: list[dict], images: list[Path]) -> None:
        albums = {t["path"].parent for t in tracks if len(t["parts"]) == 4}
        artists = {a.parent for a in albums}
        imgs_by_dir = collections.defaultdict(list)
        for p in images:
            imgs_by_dir[p.parent].append(p)
        for a in sorted(albums):
            rel = a.relative_to(self.library)
            imgs = imgs_by_dir.get(a, [])
            if not imgs:
                self.fail(19, rel, "album without a cover")
                if any(t["tags"].get("pictures") for t in tracks if t["path"].parent == a):
                    self.notes.append(f"{rel}: no cover.jpg, but tracks have embedded covers")
                continue
            if len(imgs) > 1 or imgs[0].name != "cover.jpg":
                self.fail(17, rel, "the album folder must have one image, cover.jpg: found "
                          + ", ".join(sorted(p.name for p in imgs)))
            for p in imgs:
                self._check_image(p, 17)
            for t in tracks:
                if t["path"].parent == a and t["write"] != "none" and not t["tags"].get("pictures"):
                    self.fail(6, t["rel"], "the album has a cover, but this track has none embedded")
        for a in sorted(artists):
            rel = a.relative_to(self.library)
            imgs = imgs_by_dir.get(a, [])
            if not imgs:
                self.fail(19, rel, "artist without an image")
                continue
            if [p.name for p in imgs] != ["folder.jpg"]:
                self.fail(18, rel, "the artist folder must have folder.jpg only: found "
                          + ", ".join(sorted(p.name for p in imgs)))
            for p in imgs:
                self._check_image(p, 18)

    def _check_image(self, p: Path, item: int) -> None:
        f = I.facts(p)
        rel = p.relative_to(self.library)
        if f.get("error"):
            self.fail(item, rel, "unreadable image")
            return
        if max(f["width"], f["height"]) > I.MAX_SIDE:
            self.fail(item, rel, f"{f['width']}x{f['height']}: larger than {I.MAX_SIDE} px")
        if f.get("format") != "JPEG":
            self.fail(item, rel, f"not a JPEG ({f.get('format')})")
        reason = I.generic_reason(f)
        if reason:
            self.fail(20, rel, f"generic image ({reason})")

    def _lyrics(self, lyrics: list[Path], tracks: list[dict]) -> None:
        stems = collections.defaultdict(set)
        for t in tracks:
            stems[t["path"].parent].add(t["path"].stem.lower())
        for p in lyrics:
            rel = p.relative_to(self.library)
            if p.stem.lower() not in stems.get(p.parent, set()):
                self.fail(21, rel, "lyrics file without an audio file of the same name")
            enc = detect_text_encoding(p.read_bytes())
            if enc != "utf-8":
                self.fail(21, rel, f"lyrics file in {enc}, not UTF-8 without BOM")
            if p.suffix != p.suffix.lower():
                self.fail(21, rel, "lyrics extension not in lowercase")

    def _hashes(self, tracks: list[dict]) -> None:
        if not self.plan:
            self.notes.append("no plan for this library: audio hashes were not compared with the originals")
            return
        by_dest = {e["dest"]: e for e in self.plan["entries"] if e["action"] not in ("skip",) and e.get("dest")}
        for t in tracks:
            e = by_dest.get(t["rel"])
            if not e:
                continue
            if e.get("action") == "replace":
                continue
            if e.get("audio_hash") and F.audio_hash(t["path"], t["container"]) != e["audio_hash"]:
                self.fail(12, t["rel"], "the audio hash differs from the original's")
            if e.get("flac_md5") and F.flac_streaminfo_md5(t["path"]) != e["flac_md5"]:
                self.fail(12, t["rel"], "the FLAC STREAMINFO MD5 changed")
            if e.get("embedded_lyrics") and t["tags"].get("lyrics_sha") != e["embedded_lyrics"]:
                self.fail(22, t["rel"], "embedded lyrics were removed or changed")


def run(work: Work, library: Path | None, out=print) -> dict:
    plan = work.load(PLAN_JSON)
    library = Path(library or (plan or {}).get("library") or work.library()).resolve()
    work.check_outside(library)
    result = Checker(library, plan).run()
    work.save(VERIFY, result)
    out(f"Checklist on {result['tracks']} tracks:")
    for i, it in result["items"].items():
        mark = {"pass": "ok", "fail": "FAIL", "report": "listed"}[it["status"]]
        extra = f" ({it['count']})" if it["count"] else ""
        out(f"  {int(i):2d}. {mark}{extra}  {it['rule']}")
    out(f"Failures: {result['failures']}. Written: {work.path(VERIFY)}")
    return result
