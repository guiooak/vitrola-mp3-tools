"""A small MusicBrainz web-service client: 1 request per second, a User-Agent with a contact, a local cache.

MusicBrainz (https://musicbrainz.org) is the only metadata source of this skill. The cache stays in
the person's work folder and is never shared.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .core import SKILL_NAME, SKILL_VERSION, read_json, write_json

API = "https://musicbrainz.org/ws/2/"
GENERIC_CONTACT = "https://github.com/guiooak/vitrola-mp3-tools"


class OfflineMiss(Exception):
    """A request that isn't in the cache while working offline."""


def lucene(value: str) -> str:
    """A quoted Lucene term without characters that would break the query."""
    return '"' + re.sub(r'["\\]', " ", value).strip() + '"'


class MusicBrainz:
    def __init__(self, cache_path: Path, contact: str | None = None, transport=None, sleep=time.sleep,
                 clock=time.monotonic, offline: bool | None = None, delay: float | None = None):
        self.cache_path = Path(cache_path)
        self.cache: dict = read_json(self.cache_path, {}) or {}
        self.contact = contact or GENERIC_CONTACT
        # without a contact of the person's own, go slower than the limit (INSTRUCTIONS.md section 3)
        self.delay = delay if delay is not None else (1.1 if contact else 2.0)
        self.transport = transport or self._http
        self.sleep = sleep
        self.clock = clock
        self.offline = offline if offline is not None else os.environ.get("MCO_OFFLINE") == "1"
        self._last = None
        self.requests = 0
        self.misses: list[str] = []
        self._dirty = 0

    @property
    def user_agent(self) -> str:
        return f"{SKILL_NAME}/{SKILL_VERSION} ( {self.contact} )"

    # -------------------------------------------------------------- transport

    def _http(self, url: str, headers: dict) -> tuple[int, bytes]:
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""

    def get(self, path: str, params: dict) -> dict | None:
        params = dict(params)
        params["fmt"] = "json"
        key = path + "?" + urllib.parse.urlencode(sorted(params.items()))
        if key in self.cache:
            return self.cache[key]
        if self.offline:
            self.misses.append(key)
            return None
        url = API + key
        headers = {"User-Agent": self.user_agent, "Accept": "application/json"}
        for attempt in range(5):
            if self._last is not None:
                wait = self.delay - (self.clock() - self._last)
                if wait > 0:
                    self.sleep(wait)
            self._last = self.clock()
            self.requests += 1
            try:
                status, body = self.transport(url, headers)
            except OSError:
                status, body = 0, b""
            if status == 200:
                data = json.loads(body.decode("utf-8"))
                self._store(key, data)
                return data
            if status == 404:
                self._store(key, None)
                return None
            # 503 (rate limited), 429, network errors: wait longer and retry
            self.sleep(2 + attempt * 3)
        self.misses.append(key)
        return None

    def _store(self, key: str, data) -> None:
        self.cache[key] = data
        self._dirty += 1
        if self._dirty >= 10:
            self.save()

    def save(self) -> None:
        if self._dirty:
            write_json(self.cache_path, self.cache)
            self._dirty = 0

    # -------------------------------------------------------------- queries

    def search_artists(self, names: list[str]) -> list[dict]:
        """Up to 10 names per query: `artist:"a" OR artist:"b" ...` (identify.md)."""
        q = " OR ".join(f"artist:{lucene(n)}" for n in names)
        data = self.get("artist", {"query": q, "limit": 100}) or {}
        return data.get("artists", [])

    def artist(self, mbid: str) -> dict | None:
        return self.get(f"artist/{mbid}", {"inc": "aliases+genres+tags"})

    def area(self, mbid: str) -> dict | None:
        return self.get(f"area/{mbid}", {"inc": "area-rels"})

    def search_releases(self, arid: str, title: str) -> list[dict]:
        data = self.get("release", {"query": f"release:{lucene(title)} AND arid:{arid}", "limit": 25}) or {}
        return data.get("releases", [])

    def release(self, mbid: str) -> dict | None:
        return self.get(f"release/{mbid}", {"inc": "recordings+release-groups+artist-credits"})

    def search_recordings(self, title: str, arid: str, before_year: int | None = None) -> list[dict]:
        q = f"recording:{lucene(title)} AND arid:{arid}"
        if before_year:
            q += f" AND firstreleasedate:[* TO {before_year - 1}]"
        data = self.get("recording", {"query": q, "limit": 100}) or {}
        return data.get("recordings", [])
