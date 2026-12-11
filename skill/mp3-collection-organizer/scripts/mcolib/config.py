"""A reader for the small YAML subset of config.example.yaml (no extra package needed).

Supported: `key: value` pairs, comments, quoted or plain strings, true/false/null, and lists written
as `- item` lines under a key.
"""
from __future__ import annotations

from pathlib import Path

from .core import McoError

KNOWN = {"source", "library", "contact", "locale", "in_place", "convert", "image", "images_dir", "genre_table"}


def _scalar(text: str):
    t = text.strip()
    if not t:
        return None
    if t[0] in "\"'" and t[-1] == t[0] and len(t) >= 2:
        return t[1:-1]
    low = t.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "~"):
        return None
    return t


def _strip_comment(line: str) -> str:
    out, quote = [], None
    for ch in line:
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            break
        out.append(ch)
    return "".join(out).rstrip()


def load_config(path: Path) -> dict:
    if not Path(path).exists():
        raise McoError(f"config file not found: {path}")
    data: dict = {}
    key = None
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        line = _strip_comment(raw)
        if not line.strip():
            continue
        if line.lstrip().startswith("- "):
            if key is None:
                raise McoError(f"{path}:{n}: a list item without a key")
            if not isinstance(data.get(key), list):
                data[key] = []
            data[key].append(_scalar(line.lstrip()[2:]))
            continue
        if ":" not in line:
            raise McoError(f"{path}:{n}: expected 'key: value'")
        k, v = line.split(":", 1)
        key = k.strip().replace("-", "_")
        if key not in KNOWN:
            raise McoError(f"{path}:{n}: unknown option '{k.strip()}'")
        data[key] = _scalar(v)
    return {k: v for k, v in data.items() if v is not None and v != []}
