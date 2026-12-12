"""Shared helpers: paths, the contract, locales, names, JSON and CSV files."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import time
import unicodedata
from pathlib import Path

SKILL_NAME = "Mp3CollectionOrganizer"
SKILL_VERSION = "0.1.0"

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = SCRIPTS_DIR.parent
REPO_DIR = SKILL_DIR.parent.parent
LOCALES_DIR = SKILL_DIR / "locales"
REFERENCES_DIR = SKILL_DIR / "references"


class McoError(Exception):
    """An error the person or the agent can act on. Printed without a traceback."""


# ---------------------------------------------------------------- contract

def contract_path() -> Path:
    env = os.environ.get("MCO_CONTRACT")
    if env:
        return Path(env)
    # a copy next to the skill (installed alone, see INSTALL.md) wins over the repository's
    local = SKILL_DIR / "contract" / "contract.json"
    return local if local.exists() else REPO_DIR / "contract" / "contract.json"


_CONTRACT: dict | None = None


def contract() -> dict:
    global _CONTRACT
    if _CONTRACT is None:
        path = contract_path()
        if not path.exists():
            raise McoError(f"contract.json not found at {path}")
        _CONTRACT = json.loads(path.read_text(encoding="utf-8"))
    return _CONTRACT


def audio_extensions() -> list[str]:
    return list(contract()["extensions"])


def image_extensions() -> list[str]:
    return list(contract()["images"]["image_extensions"])


def genre_ids() -> list[str]:
    return [g["id"] for g in contract()["genres"]]


# ---------------------------------------------------------------- locales

def available_locales() -> list[str]:
    return sorted(p.stem for p in LOCALES_DIR.glob("*.json"))


def load_locale(code: str) -> dict:
    path = LOCALES_DIR / f"{code}.json"
    if not path.exists():
        raise McoError(f"no locale file for '{code}'")
    return json.loads(path.read_text(encoding="utf-8"))


def detect_locale(explicit: str | None = None) -> str:
    """The explicit choice wins; otherwise the system language (LANG)."""
    known = available_locales()
    if explicit:
        return explicit
    lang = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    lang = lang.split(".")[0].replace("_", "-")
    if lang in known:
        return lang
    base = lang.split("-")[0].lower()
    if base == "pt" and "pt-BR" in known:
        return "pt-BR"
    for code in known:
        if code.split("-")[0].lower() == base:
            return code
    return "en"


class Names:
    """Genre names and fixed names of one library, in one language."""

    def __init__(self, locale: str, genres: dict[str, str], fixed: dict[str, str], report: dict | None = None):
        self.locale = locale
        self.genres = dict(genres)          # id -> name
        self.fixed = dict(fixed)            # key -> name
        self.report = report or {}

    @classmethod
    def from_locale(cls, code: str) -> "Names":
        data = load_locale(code)
        en = load_locale("en")
        report = dict(en.get("report", {}))
        report.update(data.get("report", {}))
        return cls(code, {k: v["name"] for k, v in data["genres"].items()}, data["fixed_names"], report)

    def genre_name(self, gid: str) -> str:
        return self.genres.get(gid, gid)

    def genre_id(self, name: str) -> str | None:
        n = normalize(name)
        for gid, gname in self.genres.items():
            if normalize(gname) == n or gid == name:
                return gid
        return None

    def suffix(self, key: str, n: int) -> str:
        """`copy_suffix`/`lyrics_conflict_suffix` with its counter set to n (the tables use 2)."""
        base = self.fixed[key]
        return re.sub(r"2(?=\)?\s*$)", str(n), base)

    def text(self, key: str, **kw) -> str:
        template = self.report.get(key, key)
        try:
            return template.format(**kw)
        except (KeyError, IndexError):
            return template

    def to_state(self) -> dict:
        return {"genres": self.genres, "fixed_names": self.fixed}


# ---------------------------------------------------------------- text

def normalize(text: str | None) -> str:
    """Contract section 2: NFD, no combining marks, lowercase, trimmed, single spaces."""
    if not text:
        return ""
    s = unicodedata.normalize("NFD", str(text))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s.lower()).strip()


def match_key(text: str | None) -> str:
    """A looser key for matching titles: normalized, no brackets' content, no punctuation."""
    s = normalize(text)
    s = s.replace("&", " and ").replace("’", "'")
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    s = re.sub(r"[^\w]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def sanitize(name: str, max_length: int | None = None) -> str:
    """Contract section 5.4, in order, driven by contract.json."""
    s = str(name)
    for step in contract()["sanitize"]["steps"]:
        if "replace" in step:
            s = s.replace(step["replace"], step["with"])
        elif "remove" in step:
            s = "".join(ch for ch in s if ch not in step["remove"])
        elif step.get("remove_control_chars"):
            s = _CONTROL.sub("", s)
        elif step.get("collapse_spaces"):
            s = re.sub(r" {2,}", " ", s.replace("\t", " ")).strip(" ")
        elif "strip_trailing" in step:
            s = s.rstrip(step["strip_trailing"])
        elif "max_length" in step:
            limit = max_length or step["max_length"]
            if len(s) > limit:
                cut = s[:limit]
                if step.get("cut_at_word_boundary") and " " in cut[limit // 2:]:
                    cut = cut[: cut.rfind(" ")]
                s = cut.rstrip(". ")
    return s


def similarity(a: str, b: str) -> float:
    from difflib import SequenceMatcher
    return SequenceMatcher(None, match_key(a), match_key(b)).ratio()


# ---------------------------------------------------------------- files

def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=False), encoding="utf-8")
    os.replace(tmp, path)


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    """`;` separated, UTF-8 with BOM, so spreadsheet programs show accents (verification.md)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(header)
        for r in rows:
            w.writerow(["" if v is None else v for v in r])


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        sample = fh.read(2048)
        fh.seek(0)
        delim = ";" if sample.count(";") >= sample.count(",") else ","
        return list(csv.DictReader(fh, delimiter=delim))


def is_inside(child: Path, parent: Path) -> bool:
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def now() -> float:
    return time.time()


def plural_counts(counter: dict) -> str:
    return ", ".join(f"{k}: {v}" for k, v in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])))
