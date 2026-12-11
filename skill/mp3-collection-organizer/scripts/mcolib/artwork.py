"""Step 5: covers, artist images and booklet scans, from local images only (references/artwork.md).

This step never downloads, searches for or fetches images.
"""
from __future__ import annotations

import collections
import hashlib
import time
from pathlib import Path, PurePosixPath

from . import images as I
from . import tags as T
from .core import McoError, normalize, write_json
from .fileops import Log, sweep_empty_dirs
from .groups import album_dir_of
from .work import ARTWORK_PLAN, CONTACT_SHEET, INVENTORY, PLAN_JSON, Work

PREDOMINANT_SHARE = 0.6
FEW_DISTINCT = 4
SAME_IMAGE_BITS = 6          # average-hash distance under which two images are the same picture
GENERIC_REPEAT = 3           # the same picture on this many unrelated albums is generic


def parse_image_options(images: list[str] | None) -> dict[str, str]:
    """`--image "<album or artist folder>=<file>"`; the file `none` means "no image for this folder"."""
    out = {}
    for item in images or []:
        if "=" not in item:
            raise McoError(f"--image needs '<folder>=<file>', got: {item}")
        folder, file = item.rsplit("=", 1)
        out[folder.strip().rstrip("/")] = file.strip()
    return out


class Artwork:
    def __init__(self, work: Work, plan: dict, image_opts: dict, images_dir: Path | None, out=print):
        self.work, self.plan, self.out = work, plan, out
        self.library = Path(plan["library"])
        self.source = Path(plan["source"])
        self.inv = work.load(INVENTORY, required="inventory")
        self.files = {r["id"]: r for r in self.inv["files"]}
        self.image_opts = image_opts
        self.images_dir = Path(images_dir) if images_dir else None
        self.booklet = plan["names"]["fixed_names"]["booklet_folder"]
        self.various = plan["names"]["fixed_names"]["various_artists"]
        self._facts: dict[str, dict] = {}

    # ---------------------------------------------------------- sources

    def _explicit(self, keys: list[str]) -> str | None:
        for k in keys:
            for cand in (k, str(self.library / k), str(self.source / k)):
                if cand.rstrip("/") in self.image_opts:
                    return self.image_opts[cand.rstrip("/")]
        return None

    def _images_in(self, rel_dirs: set[str]) -> list[dict]:
        return [r for r in self.inv["files"] if r["kind"] == "image"
                and album_dir_of(r["path"]) in rel_dirs and not (r.get("image") or {}).get("error")]

    def _from_images_dir(self, *names: str) -> Path | None:
        if not self.images_dir or not self.images_dir.is_dir():
            return None
        wanted = {normalize(n) for n in names if n}
        for p in sorted(self.images_dir.rglob("*")):
            if p.suffix.lower()[1:] in ("jpg", "jpeg", "png") and normalize(p.stem) in wanted:
                return p
        return None

    def _facts_of(self, key: str, data_or_path) -> dict:
        if key not in self._facts:
            self._facts[key] = I.facts(data_or_path)
        return self._facts[key]

    def _audio_path(self, e: dict) -> Path:
        dst = self.library / e["dest"]
        return dst if dst.exists() else Path(e["src_abs"])

    def _embedded(self, e: dict) -> bytes | None:
        if e["write"] == "none":
            return None
        p = self._audio_path(e)
        t = T.read(p, e["container"], e["ext"], with_pictures=True)
        pics = t.get("picture_data") or []
        return pics[0] if pics else None

    # ---------------------------------------------------------- albums

    def plan_albums(self) -> dict:
        by_album = collections.defaultdict(list)
        for e in self.plan["entries"]:
            if e["action"] != "skip" and e.get("album_dir"):
                by_album[e["album_dir"]].append(e)
        albums = {}
        for adir, es in sorted(by_album.items()):
            src_dirs = {album_dir_of(e["src"]) for e in es}
            kind = es[0]["kind"]
            album = {"album_dir": adir, "kind": kind, "album_artist": es[0]["tags"]["album_artist"],
                     "album": es[0]["tags"]["album"], "year": es[0]["tags"].get("year"), "source": None,
                     "rejected": [], "booklet": [], "leftover_images": [], "tracks": [e["id"] for e in es]}
            imgs = self._images_in(src_dirs)
            for im in imgs:
                cls = I.classify_name(PurePosixPath(im["path"]).stem)
                if cls == "booklet":
                    album["booklet"].append(im["path"])
            explicit = self._explicit([adir] + sorted(src_dirs))
            embedded = {}
            for e in es:
                data = self._embedded(e)
                if data:
                    sha = hashlib.sha256(data).hexdigest()
                    embedded.setdefault(sha, {"data": data, "tracks": []})["tracks"].append(e["id"])
            album["_embedded"] = embedded
            if explicit == "none":
                album["source"] = {"kind": "none_by_request"}
            elif explicit:
                self._try(album, {"kind": "supplied", "path": explicit})
            if not album["source"] and kind in ("compilation", "loose"):
                self._compilation_cover(album, imgs, embedded, len(es))
            if not album["source"]:
                covers = sorted((im for im in imgs if I.classify_name(PurePosixPath(im["path"]).stem) == "cover"),
                                key=lambda im: -(im["image"].get("width", 0) * im["image"].get("height", 0)))
                others = [im for im in imgs if I.classify_name(PurePosixPath(im["path"]).stem) == "other"]
                if not covers and len(others) == 1:
                    covers = others  # the only large image of the folder
                for im in covers:
                    if self._try(album, {"kind": "folder", "path": str(self.source / im["path"]), "rel": im["path"]}):
                        break
            if not album["source"] and embedded:
                best = max(embedded.values(), key=lambda v: len(v["tracks"]))
                self._try(album, {"kind": "embedded", "data": best["data"]})
            if not album["source"]:
                found = self._from_images_dir(f"{album['album_artist']} - {album['album']}", album["album"],
                                              f"({album['year']}) {album['album']}" if album["year"] else None)
                if found:
                    self._try(album, {"kind": "images_dir", "path": str(found)})
            album["leftover_images"] = [im["path"] for im in imgs if im["path"] not in album["booklet"]
                                        and im["path"] != f"{adir}/cover.jpg"]
            albums[adir] = album
        self._reject_repeated(albums)
        return albums

    def _compilation_cover(self, album: dict, imgs: list, embedded: dict, ntracks: int) -> None:
        folder_covers = [im for im in imgs if I.classify_name(PurePosixPath(im["path"]).stem) == "cover"]
        for im in folder_covers:
            if self._try(album, {"kind": "folder", "path": str(self.source / im["path"]), "rel": im["path"]}):
                return
        good = {sha: v for sha, v in embedded.items()
                if not I.generic_reason(self._facts_of(sha, v["data"]))}
        if not good:
            return
        ranked = sorted(good.values(), key=lambda v: -len(v["tracks"]))
        top = ranked[0]
        if len(top["tracks"]) / ntracks >= PREDOMINANT_SHARE or len(ranked) < FEW_DISTINCT:
            self._try(album, {"kind": "embedded", "data": top["data"]})
        else:
            album["source"] = {"kind": "mosaic", "parts": [v["data"] for v in ranked[:4]]}

    def _try(self, album: dict, source: dict) -> bool:
        data = source.get("data") or source.get("path")
        key = source.get("path") or hashlib.sha256(source["data"]).hexdigest()
        if source.get("path") and not Path(source["path"]).exists():
            album["rejected"].append({"source": source.get("path"), "reason": "file not found"})
            return False
        f = self._facts_of(key, data)
        reason = I.generic_reason(f)
        if reason:
            album["rejected"].append({"source": source.get("rel") or source.get("path") or source["kind"],
                                      "reason": reason})
            return False
        source["ahash"] = f["ahash"]
        album["source"] = source
        return True

    def _reject_repeated(self, albums: dict) -> None:
        """The same image on many unrelated albums is generic (a site's logo, a placeholder)."""
        chosen = [(a, a["source"]["ahash"]) for a in albums.values()
                  if a["source"] and a["source"].get("ahash")]
        for a, h in chosen:
            same = [b for b, h2 in chosen if I.hamming(h, h2) <= SAME_IMAGE_BITS]
            artists = {normalize(b["album_artist"]) for b in same}
            if len(same) >= GENERIC_REPEAT and len(artists) >= GENERIC_REPEAT:
                a["rejected"].append({"source": a["source"].get("rel") or a["source"]["kind"],
                                      "reason": f"the same image is on {len(same)} unrelated albums"})
                a["source"] = None

    # ---------------------------------------------------------- artists

    def plan_artists(self, albums: dict) -> dict:
        by_artist = collections.defaultdict(list)
        for a in albums.values():
            by_artist[str(PurePosixPath(a["album_dir"]).parent)].append(a)
        artists = {}
        for adir, albs in sorted(by_artist.items()):
            name = albs[0]["album_artist"]
            art = {"artist_dir": adir, "artist": name, "source": None, "rejected": []}
            explicit = self._explicit([adir])
            if explicit == "none":
                art["source"] = {"kind": "none_by_request"}
            elif explicit:
                self._try(art, {"kind": "supplied", "path": explicit})
            if not art["source"] and normalize(name) != normalize(self.various):
                found = self._from_images_dir(name)
                if found:
                    self._try(art, {"kind": "images_dir", "path": str(found)})
            if not art["source"] and normalize(name) != normalize(self.various):
                parents = set()
                for a in albs:
                    for e in self.plan["entries"]:
                        if e.get("album_dir") == a["album_dir"]:
                            parents.add(str(PurePosixPath(album_dir_of(e["src"])).parent))
                for im in self._images_in(parents):
                    if I.is_artist_image_name(PurePosixPath(im["path"]).stem) and \
                            album_dir_of(im["path"]) in parents:
                        if self._try(art, {"kind": "folder", "path": str(self.source / im["path"]), "rel": im["path"]}):
                            break
            with_cover = [a for a in albs if a["source"] and a["source"]["kind"] != "none_by_request"]
            if not art["source"] and with_cover:
                if len(with_cover) == 1 and with_cover[0]["source"]["kind"] != "mosaic":
                    art["source"] = {"kind": "album_cover", "album_dir": with_cover[0]["album_dir"]}
                else:
                    recent = sorted(with_cover, key=lambda a: a.get("year") or "0000", reverse=True)[:4]
                    art["source"] = {"kind": "mosaic_of_albums", "albums": [a["album_dir"] for a in recent]}
            artists[adir] = art
        return artists

    # ---------------------------------------------------------- building

    def album_jpeg(self, album: dict) -> bytes | None:
        s = album.get("source")
        if not s or s["kind"] == "none_by_request":
            return None
        if s["kind"] == "mosaic":
            return I.mosaic(s["parts"])
        return I.to_jpeg(s.get("data") or s["path"])

    def artist_jpeg(self, art: dict, covers: dict[str, bytes]) -> bytes | None:
        s = art.get("source")
        if not s or s["kind"] == "none_by_request":
            return None
        if s["kind"] == "album_cover":
            return covers.get(s["album_dir"])
        if s["kind"] == "mosaic_of_albums":
            parts = [covers[a] for a in s["albums"] if covers.get(a)]
            return I.mosaic(parts) if parts else None
        return I.to_jpeg(s["path"])


def _describe(s: dict | None) -> str:
    if not s:
        return "none"
    return s["kind"] + (f": {s.get('rel') or s.get('path')}" if s.get("rel") or s.get("path") else "")


def run(work: Work, do_apply: bool, image_opts: dict, images_dir: Path | None, out=print) -> dict:
    plan = work.load(PLAN_JSON, required="plan")
    art = Artwork(work, plan, image_opts, images_dir, out)
    albums = art.plan_albums()
    artists = art.plan_artists(albums)
    covers = {adir: art.album_jpeg(a) for adir, a in albums.items()}
    photos = {adir: art.artist_jpeg(a, covers) for adir, a in artists.items()}
    sheet = [(f"{a['album_artist']} - {a['album']}", covers[d]) for d, a in albums.items() if covers[d]]
    sheet += [(f"[{a['artist']}]", photos[d]) for d, a in artists.items() if photos[d]]
    I.contact_sheet(sheet, work.path(CONTACT_SHEET))
    missing_albums = [d for d in albums if not covers[d]]
    missing_artists = [d for d in artists if not photos[d]]
    summary = {
        "albums": {d: {"source": _describe(a["source"]), "rejected": a["rejected"], "booklet": a["booklet"],
                       "kind": a["kind"]} for d, a in albums.items()},
        "artists": {d: {"source": _describe(a["source"]), "rejected": a["rejected"]} for d, a in artists.items()},
        "missing_album_covers": missing_albums, "missing_artist_images": missing_artists,
        "rejected": [{"folder": d, **r} for d, a in list(albums.items()) + list(artists.items()) for r in a["rejected"]],
    }
    out(f"Covers: {len(albums) - len(missing_albums)} of {len(albums)} albums; artist images: "
        f"{len(artists) - len(missing_artists)} of {len(artists)}; generic or unusable images rejected: "
        f"{len(summary['rejected'])}; booklet scans: {sum(len(a['booklet']) for a in albums.values())}")
    out(f"Contact sheet: {work.path(CONTACT_SHEET)} (check it before applying)")
    if not do_apply:
        write_json(work.path(ARTWORK_PLAN), summary)
        out("Nothing was changed. Run again with --apply after the person checks the contact sheet.")
        return summary
    log = Log(work, time.strftime("artwork-%Y%m%d-%H%M%S"))
    entries = {e["id"]: e for e in plan["entries"]}
    failures = []
    for d, a in albums.items():
        try:
            _apply_album(art, a, covers[d], entries, log, plan.get("in_place"))
        except Exception as ex:
            failures.append({"folder": d, "error": f"{type(ex).__name__}: {ex}"})
    for d, a in artists.items():
        if photos[d]:
            try:
                _write_image(art.library / d / "folder.jpg", photos[d], log)
            except Exception as ex:
                failures.append({"folder": d, "error": f"{type(ex).__name__}: {ex}"})
    if plan.get("in_place"):
        sweep_empty_dirs(art.library, log)
    summary["failures"] = failures
    summary["applied"] = True
    write_json(work.path(ARTWORK_PLAN), summary)
    out(f"Written. Failures: {len(failures)}")
    return summary


def _write_image(path: Path, data: bytes, log: Log) -> None:
    if path.exists():
        if path.read_bytes() == data:
            return
        backup = log.backup(path)
        path.write_bytes(data)
        log.changed(path, backup, what="rewrite")
    else:
        log.create(path, data)


def _apply_album(art: Artwork, album: dict, cover: bytes | None, entries: dict, log: Log, in_place: bool) -> None:
    adir = art.library / album["album_dir"]
    # booklet scans to the localized booklet folder; a repeated name gets " (2)"
    for rel in album["booklet"]:
        src = art.source / rel
        if not src.exists():
            continue
        dest_dir = adir / art.booklet
        name = PurePosixPath(rel).name
        target = dest_dir / name
        n = 2
        while target.exists():
            if target.read_bytes() == src.read_bytes():
                break
            target = dest_dir / f"{PurePosixPath(name).stem} ({n}){PurePosixPath(name).suffix}"
            n += 1
        if target.exists():
            continue
        if in_place:
            log.move(src, target)
        else:
            log.mkdirs(dest_dir)
            log.copy(src, target)
    if in_place:  # the album folder keeps one image: the rest leave for the work folder, never deleted
        for rel in album["leftover_images"]:
            src = art.source / rel
            if src.exists():
                log.move(src, art.work.path("left-out") / rel)
    if cover:
        _write_image(adir / "cover.jpg", cover, log)
    # embed: albums get their cover in every track; compilations keep each track's own cover
    for fid in album["tracks"]:
        e = entries[fid]
        if e["write"] == "none" or e["action"] in ("skip", "replace"):
            continue
        p = art.library / e["dest"]
        if not p.exists():
            continue
        data = cover
        if album["kind"] in ("compilation", "loose"):
            own = art._embedded(e)
            if own and not I.generic_reason(I.facts(own)):
                data = I.to_jpeg(own)
        if not data:
            continue
        current = T.read(p, e["container"], e["ext"], with_pictures=True).get("picture_data") or []
        if len(current) == 1 and current[0] == data:
            continue
        backup = log.backup(p) if in_place else None
        T.write(p, e["container"], e["ext"], e["tags"], cover=data)
        log.changed(p, backup)
