#!/usr/bin/env python3
"""Scan the repository for things that must never be in it. Run before every release; CI runs it on every push.

    python tools/check_repo.py

It fails (exit 1) on:
- media or binary files: audio, images, lyrics files, anything with NUL bytes. Tests make their audio and
  images at run time; nothing protected by copyright is ever committed;
- absolute home paths of a real person (`/home/<name>`, `/Users/<name>`, `C:\\Users\\<name>`);
- email addresses, except example domains and GitHub's noreply addresses;
- forbidden words: names of unlicensed sources of music, lyrics or covers, of services the skill must not use,
  advertising words, and private words. They are stored as SHA-256 hashes, so this repository never spells
  them out. A word is checked alone and joined with the next one or two words ("a b c" -> "ab", "abc").
  Dots stay inside a word, so a dotted technical name doesn't match one of its parts.

It warns (exit 0) when a usage guide in docs/ has no contract-version marker or one older than the contract.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

MEDIA_EXTENSIONS = {
    "mp3", "m4a", "m4b", "aac", "flac", "ogg", "oga", "opus", "wav", "mka", "amr", "3gp", "wma", "aiff", "aif",
    "ape", "wv", "mp4", "mkv", "webm", "jpg", "jpeg", "png", "gif", "webp", "bmp", "tif", "tiff", "ico",
    "lrc", "zip", "7z", "rar", "gz", "pdf",
}

FORBIDDEN_HASHES = {
    "4ebd3b8f03bad83eb41d338bbf340ba8042e8963b723d614ad139efac41557c2",
    "294d3accea742eb0fdfa10f3d04cb7aaea2a9ece290c2e092b6670bb7387636d",
    "c0b91b2aa7633b50d605e2948b69318e426b621b1e5150d9e17f5ba1f1067602",
    "8a66dc971c3146f81457c688820c51a9ad4840332c4879822331a09a38d466e3",
    "6eeadc2493163ef6263754a1f6102c46d3638b3b91c0e7534a144402f2bae608",
    "92237228a4ef39b860018c3820b27ae19e615cf849424412f6b5c8f6617daa49",
    "7735ada35eb3b6b38b03283f1ee82c69a4751572c29193f81650fc6cc75e704b",
    "4912380f611e59e896bdc3e0066fb4256ca66a646a1637430ef4ab4fe2f9f5b1",
    "10ff45a88819c4aaa2f0e710cb5bd49816a1729f8c978a34f6b848ed99f8aed3",
    "df98bc7dfaff922cb7dfb3dbbde196c5113c3daf06dcd322447f01bed672e6d5",
    "4f93c72da810b0a1a4700a6d7b252d9ffe1c8f0e86bafdc61b2c53fa58dd699a",
    "cad4058f8c157d4d98682319b31129b4a48d3bd2d7a563149338370c0785c381",
    "fd59d46b47f01e821f3be920aeb299db3ba812446952a98d17716138f4adb5d0",
    "1c1f3f132fcd5d806ec8e150fd425b8c1f86e533c08469844d150d9474f0503c",
    "5b40d1788ef665315141a3555452d27f306518972b6ac9daa830191e4debee94",
    "d079c4e6d5c3d6d6bbc3760413367691c1a840434815bc13f83987db171ab8de",
    "8123182b373a8541f07d3c26af03d3fcc4cbb65096cf9f6e3a3e9de57742fdf6",
    "870dc23d21836b97b58a7753922edc8512764e83c02586f3d8f14c11f760550b",
    "40a8db52d8f58ab148ca0a7aa94cafc7fda33fdfc9ab0e3d4299ff488637a574",
    "090e95e103210b4dcec18ee079df66e7ce4ae8a1075bfd6a8b5d4bb85d5b585b",
    "5ee55df0d1ff39ec2b86fb0e9fdca3d4e82e51e209d455c709ac038613aeed10",
    "1c1bc2e38d7f86ededc24b04370daf926989b7911bf7838611dde6864bb77444",
    "4b5f0461efd2fec9b9dcf3e03e668a73204a7a95dfd85473d82ae093b2242a19",
}

HOME_PATH = re.compile(r"(/home/|/Users/|[A-Za-z]:\\+Users\\+)([A-Za-z0-9._-]+)")
HOME_NAMES_ALLOWED = {"you", "your-name", "yourname", "user", "username", "me", "name", "example", "runner"}
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
EMAIL_DOMAINS_ALLOWED = {"example.com", "example.org", "example.net", "users.noreply.github.com"}
GUIDE_MARKER = re.compile(r"<!--\s*contract-version:\s*(\d+\.\d+\.\d+)\s*-->")


def repo_files() -> list[Path]:
    """Tracked files plus new files not ignored by .gitignore; without git, every file outside caches."""
    try:
        out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                             capture_output=True, check=True).stdout.decode("utf-8")
        return sorted({REPO / p for p in out.split("\0") if p and (REPO / p).is_file()})
    except (OSError, subprocess.CalledProcessError):
        skip = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".venv", "venv"}
        files = []
        for root, dirs, names in os.walk(REPO):
            dirs[:] = [d for d in dirs if d not in skip]
            files += [Path(root) / n for n in names]
        return sorted(files)


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return [t.strip(".") for t in re.split(r"[^a-z0-9.]+", text) if t.strip(".")]


def forbidden_words(text: str) -> int:
    """How many forbidden words (alone or joined with the next one or two) the text has."""
    toks, found = tokens(text), 0
    for i in range(len(toks)):
        for n in (1, 2, 3):
            if i + n <= len(toks):
                if hashlib.sha256("".join(toks[i:i + n]).encode()).hexdigest() in FORBIDDEN_HASHES:
                    found += 1
    return found


def check_file(path: Path) -> list[str]:
    rel = path.relative_to(REPO).as_posix()
    problems = []
    if path.suffix.lower().lstrip(".") in MEDIA_EXTENSIONS:
        return [f"{rel}: media or archive file"]
    data = path.read_bytes()
    if b"\0" in data:
        return [f"{rel}: binary file"]
    text = data.decode("utf-8", errors="replace")
    for n, line in enumerate(text.splitlines(), 1):
        for m in HOME_PATH.finditer(line):
            if m.group(2).lower() not in HOME_NAMES_ALLOWED and not m.group(2).startswith(("<", "{", "$")):
                problems.append(f"{rel}:{n}: absolute home path")
        for m in EMAIL.finditer(line):
            domain = m.group(1).lower()
            if domain not in EMAIL_DOMAINS_ALLOWED:
                problems.append(f"{rel}:{n}: email address")
        if forbidden_words(line):
            problems.append(f"{rel}:{n}: forbidden word")
    return problems


def check_guides() -> list[str]:
    version = json.loads((REPO / "contract" / "contract.json").read_text(encoding="utf-8"))["version"]
    current = tuple(int(x) for x in version.split("."))
    warnings = []
    for guide in sorted((REPO / "docs").glob("USAGE.*.md")):
        m = GUIDE_MARKER.search(guide.read_text(encoding="utf-8"))
        rel = guide.relative_to(REPO).as_posix()
        if not m:
            warnings.append(f"{rel}: no <!-- contract-version: x.y.z --> marker")
        elif tuple(int(x) for x in m.group(1).split(".")) < current:
            warnings.append(f"{rel}: written for contract {m.group(1)}, the contract is now {version}")
    return warnings


def main() -> int:
    problems = [p for f in repo_files() for p in check_file(f)]
    for w in check_guides():
        print(f"::warning::{w}" if os.environ.get("GITHUB_ACTIONS") else f"warning: {w}")
    for p in problems:
        print(f"::error::{p}" if os.environ.get("GITHUB_ACTIONS") else f"error: {p}", file=sys.stderr)
    if problems:
        print(f"{len(problems)} problem(s) found.", file=sys.stderr)
        return 1
    print("Repository scan clean.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
