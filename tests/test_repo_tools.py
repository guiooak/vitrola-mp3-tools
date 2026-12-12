"""The repository tools: the PROMPT.md generator and the repository scan."""
from __future__ import annotations

import hashlib
import sys

from conftest import REPO

sys.path.insert(0, str(REPO / "tools"))

import build_prompt  # noqa: E402
import check_repo  # noqa: E402


def test_prompt_is_up_to_date():
    assert build_prompt.main(["--check"]) == 0


def test_prompt_has_every_source_once():
    text = build_prompt.build()
    for name, _ in build_prompt.SOURCES:
        assert text.count(f"\nFILE: {name}\n") == 1
    assert "section 9" in text and "never download" in text.lower()


def test_demote_skips_code_fences():
    src = "# Title\n## Sub\n```\n# not a heading\n```\ntext #notheading"
    assert build_prompt.demote(src) == "## Title\n### Sub\n```\n# not a heading\n```\ntext #notheading"


def test_usage_guides_have_current_marker():
    assert check_repo.check_guides() == []
    for code in ("en", "pt-BR", "es"):
        assert (REPO / "docs" / f"USAGE.{code}.md").exists()


def test_scan_finds_problems(tmp_path, monkeypatch):
    fake = "zzfakesourcezz"
    monkeypatch.setattr(check_repo, "FORBIDDEN_HASHES", {hashlib.sha256(fake.encode()).hexdigest()})
    monkeypatch.setattr(check_repo, "REPO", tmp_path)
    f = tmp_path / "doc.md"
    at, home = "@", "/" + "home/"  # split, so this file passes the scan itself
    f.write_text(
        "use zzfake source zz here\n"                                # joined words
        f"write to someone{at}mail-provider.net\n"                    # a real-looking email
        f"ok: you{at}example.com and the atom com.zzfakesourcezz.x\n"  # allowed email, dotted name
        f"path {home}somebody/music and {home}you/music\n",
        encoding="utf-8",
    )
    problems = check_repo.check_file(f)
    assert problems == ["doc.md:1: forbidden word", "doc.md:2: email address", "doc.md:4: absolute home path"]
    (tmp_path / "song.mp3").write_bytes(b"ID3")
    assert check_repo.check_file(tmp_path / "song.mp3") == ["song.mp3: media or archive file"]
    (tmp_path / "blob.dat").write_bytes(b"a\0b")
    assert check_repo.check_file(tmp_path / "blob.dat") == ["blob.dat: binary file"]


def test_repository_is_clean():
    problems = [p for f in check_repo.repo_files() for p in check_repo.check_file(f)]
    assert problems == []
