"""Text repair, title cleaning and file-name parsing (structure-and-naming.md, "Titles")."""
from __future__ import annotations

import html
import re
import unicodedata

_MOJIBAKE = re.compile(r"Ã[\u0080-¿¡-ÿ]|Â[\u0080-¿ ]|â€")
_CJK = re.compile(r"[぀-ヿ一-鿿＀-￯]")
_LATIN = re.compile(r"[A-Za-z]")
_BOMS = ("﻿", "￾", "ÿþ", "þÿ", "ï»¿")


def is_garbled(text: str | None) -> bool:
    """Mojibake, a stray byte order mark, or CJK characters stuck inside Latin words."""
    if not text:
        return False
    if _MOJIBAKE.search(text) or any(b in text for b in _BOMS) or "�" in text:
        return True
    for word in text.split():
        if _CJK.search(word) and _LATIN.search(word):
            return True
    return False


def _clean(s: str) -> bool:
    return not is_garbled(s) and all(unicodedata.category(c)[0] != "C" or c in "\t\n" for c in s)


def repair(text: str | None) -> str | None:
    """Repair mojibake, Shift-JIS-read Latin-1, BOMs and HTML entities, only when the result is clean."""
    if text is None:
        return None
    s = str(text)
    for b in _BOMS:
        s = s.replace(b, "")
    s = html.unescape(s)
    if _MOJIBAKE.search(s):
        for enc in ("cp1252", "latin-1"):
            try:
                cand = s.encode(enc).decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
            if _clean(cand):
                s = cand
                break
    if any(_CJK.search(w) and _LATIN.search(w) for w in s.split()):
        try:
            cand = s.encode("shift_jis").decode("cp1252")
            if _clean(cand) and not _CJK.search(cand):
                s = cand
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return s.strip()


# ------------------------------------------------------------------ titles

_JUNK_PATTERNS = [
    r"\((?:official\s+)?(?:music\s+)?(?:video|clip|audio|lyric(?:s)?(?:\s+video)?|visualizer)\)",
    r"\[(?:official\s+)?(?:music\s+)?(?:video|clip|audio|lyric(?:s)?(?:\s+video)?|visualizer)\]",
    r"\((?:hd|hq|4k|1080p|720p)\)|\[(?:hd|hq|4k|1080p|720p)\]",
    r"\((?:legendad[oa]|tradu[cç][aã]o|subtitulad[oa]|traducci[oó]n|translation|subtitled|with lyrics|com letra|letra)\)",
    r"\[(?:legendad[oa]|tradu[cç][aã]o|subtitulad[oa]|traducci[oó]n|translation|subtitled|with lyrics|com letra|letra)\]",
    r"\s-\s(?:legendad[oa]|tradu[cç][aã]o|translation|subtitled|lyrics|letra)\s*$",
    r"\s(?:official\s+(?:music\s+)?video|official\s+audio|videoclipe\s+oficial|clipe\s+oficial)\s*$",
    r"\((?:found|downloaded)\s+(?:via|at|from)\s+[^)]*\)",
    r"\s*\b(?:www\.)?[a-z0-9-]+\.(?:com|net|org|info|biz)(?:\.[a-z]{2})?\b",
    r"\.(?:mp3|m4a|flac|ogg|opus|wav|wma)\s*$",
]
_JUNK = [re.compile(p, re.IGNORECASE) for p in _JUNK_PATTERNS]
_EDITION = re.compile(r"\s*[\(\[](?:\d{4}\s+)?(?:remaster(?:ed)?(?:\s+\d{4})?|\d{4}\s+remaster(?:ed)?|explicit|clean)[\)\]]", re.IGNORECASE)  # noqa: E501
_LEADING_NUMBER = re.compile(r"^\s*(?:\d{1,3}(?:[-.]\d{1,3})?)\s*(?:[.)\-_:]\s*|\s+-\s+|\s+(?=\D))")


def strip_leading_number(title: str) -> str:
    m = _LEADING_NUMBER.match(title)
    if m and title[m.end():].strip():
        return title[m.end():]
    return title


def clean_title(title: str | None, artist: str | None = None) -> str:
    """Clean a title: leading number, the artist's name stuck to it, site names, video words, editions."""
    if not title:
        return ""
    s = repair(title) or ""
    s = s.replace("_", " ") if s.count("_") >= 2 and " " not in s else s
    for rx in _JUNK:
        s = rx.sub("", s)
    s = _EDITION.sub("", s)
    s = strip_leading_number(s)
    if artist:
        a = re.escape(artist.strip())
        s2 = re.sub(rf"^\s*{a}\s*[-–—:]\s*", "", s, flags=re.IGNORECASE)
        s2 = re.sub(rf"\s*[-–—]\s*{a}\s*$", "", s2, flags=re.IGNORECASE)
        if s2.strip():
            s = s2
    s = re.sub(r"\s{2,}", " ", s).strip(" -–—_.")
    return s


# ------------------------------------------------------------------ file names

_NAME_PATTERNS = [
    # Artist - 1-03 - Title / Artist - 03 - Title
    re.compile(r"^(?P<artist>.+?) - (?:(?P<disc>\d{1,2})-)?(?P<track>\d{1,3}) - (?P<title>.+)$"),
    # 03 - Artist - Title
    re.compile(r"^(?P<track>\d{1,3})\s*[-.]\s*(?P<artist>[^-]+?) - (?P<title>.+)$"),
    # 103 Title (disc 1 track 03), 03. Title, 03 - Title, 03_Title
    re.compile(r"^(?P<track>\d{1,3})\s*(?:[-._)]\s*|\s+)(?P<title>.+)$"),
    # Artist - Title
    re.compile(r"^(?P<artist>[^-]+?) - (?P<title>.+)$"),
]


def parse_file_name(stem: str) -> dict:
    """Best-effort fields from a file's base name. Values are hints, never facts."""
    s = repair(stem) or ""
    if s.count("_") >= 2 and " " not in s:
        s = s.replace("_", " ")
        s = re.sub(r"\s-\s|(?<=\w)-(?=\w)", " - ", s, count=0) if " - " not in s else s
    for rx in _NAME_PATTERNS:
        m = rx.match(s)
        if m:
            d = {k: v.strip() for k, v in m.groupdict().items() if v}
            if "track" in d:
                n = int(d["track"])
                if "disc" not in d and n >= 101 and len(d["track"]) == 3 and n % 100:
                    d["disc"], n = str(n // 100), n % 100
                d["track"] = n
            if "disc" in d:
                d["disc"] = int(d["disc"])
            return d
    return {"title": s.strip()}


_FOLDER_YEAR = re.compile(r"^\((?P<year>\d{4})\)\s+(?P<album>.+)$|^(?P<album2>.+?)\s+[\(\[](?P<year2>\d{4})[\)\]]$")


def parse_folder_name(name: str) -> dict:
    """`(1998) Album`, `Album (1998)`, `Artist - Album`, `Artist - 1998 - Album`."""
    s = repair(name) or ""
    out: dict = {}
    m = _FOLDER_YEAR.match(s)
    if m:
        out["year"] = m.group("year") or m.group("year2")
        s = m.group("album") or m.group("album2")
    m = re.match(r"^(?P<artist>.+?) - (?:(?P<year>\d{4}) - )?(?P<album>.+)$", s)
    if m:
        out["artist"] = m.group("artist").strip()
        if m.group("year"):
            out["year"] = m.group("year")
        s = m.group("album")
    out["album"] = s.strip()
    return out


_DISC_FOLDER = re.compile(r"^(?:cd|disc|disco|disk|vol(?:ume)?\.?|dvd|lado|side|part[e]?)\s*[-_.]?\s*(\d{1,2}|one|two|three|four|um|dois|tr[eê]s|uno|dos)$", re.IGNORECASE)  # noqa: E501
_WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "um": 1, "dois": 2, "tres": 3, "três": 3, "uno": 1, "dos": 2}


def disc_from_folder(name: str) -> int | None:
    m = _DISC_FOLDER.match(name.strip())
    if not m:
        return None
    v = m.group(1).lower()
    return int(v) if v.isdigit() else _WORD_NUM.get(v)


def main_artist(name: str | None) -> str:
    """The first name before &, feat., ft., `,`, ` e `, ` y `, ` and `, without a leading article."""
    if not name:
        return ""
    s = re.split(r"\s*(?:&|\bfeat\.?|\bft\.?|\bfeaturing\b|,|\s+e\s+|\s+y\s+|\s+and\s+|\s+x\s+)\s*", name, maxsplit=1, flags=re.IGNORECASE)[0]  # noqa: E501
    s = re.sub(r"^(?:the|os|as|o|a|los|las|el|la|les|le)\s+", "", s.strip(), flags=re.IGNORECASE)
    from .core import normalize
    return normalize(s)


def base_title(title: str | None) -> str:
    """Title without parentheses and without a ` - …` tail."""
    from .core import match_key
    s = re.sub(r"\s+-\s+.*$", "", title or "")
    return match_key(s)
