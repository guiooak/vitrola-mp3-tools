#!/usr/bin/env python3
"""Mp3 Collection Organizer: organize your own music files to the Vitrola Mp3 Library Contract.

    python scripts/mco.py <command> --work <work folder> [options]

Commands, in order: inventory, identify, plan, apply, artwork, lyrics, verify, report; and undo.
Commands that change files only simulate unless --apply is given. See INSTRUCTIONS.md section 4.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("Python 3.10 or newer is needed.")

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import mutagen  # noqa: F401
    import PIL  # noqa: F401
except ImportError:
    sys.exit("Missing packages. Install them with:  python -m pip install -r scripts/requirements.txt")

from mcolib.config import load_config  # noqa: E402
from mcolib.core import McoError  # noqa: E402
from mcolib.work import Work  # noqa: E402

COMMANDS = ["inventory", "identify", "plan", "apply", "artwork", "lyrics", "verify", "report", "undo"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mco.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=COMMANDS)
    p.add_argument("--work", required=True, help="work folder (plan, cache, logs); must be outside the library")
    p.add_argument("--source", help="folder with the music to organize")
    p.add_argument("--library", help="destination library folder (the folder chosen in the app)")
    p.add_argument("--contact", help="your email or web page, sent only in the MusicBrainz User-Agent")
    p.add_argument("--locale", help="language of fixed names and the report: en, pt-BR, es, or another code")
    p.add_argument("--in-place", action="store_true", default=None,
                   help="organize the source folder itself instead of writing a new library")
    p.add_argument("--convert", action="store_true", default=None,
                   help="convert formats the app doesn't accept, and report-only formats, to MP3 (needs ffmpeg)")
    p.add_argument("--image", action="append", metavar="FOLDER=FILE",
                   help="an image of yours for one album or artist folder; FILE 'none' means no image")
    p.add_argument("--images-dir", help="a folder of your images, matched by artist and album name")
    p.add_argument("--genre-table", help="CSV 'artist;genre' with your own genre choices")
    p.add_argument("--config", help="a YAML file with these options (see config.example.yaml)")
    p.add_argument("--tokens", help="report: the tokens used, when the environment shows them")
    p.add_argument("--apply", action="store_true", help="really write (without it, commands only simulate)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.config:
            for k, v in load_config(Path(args.config)).items():
                k = k.replace("-", "_")
                if getattr(args, k, None) in (None, [], False):
                    setattr(args, k, v)
        work = Work(args.work)
        work.remember(source=str(Path(args.source).resolve()) if args.source else None,
                      contact=args.contact, locale=args.locale)
        c = args.command
        if c == "inventory":
            from mcolib import inventory
            inventory.run(work, work.source(), convert_formats=bool(args.convert or work.get("convert")))
        elif c == "identify":
            from mcolib import identify
            identify.run(work, args.contact or work.get("contact"))
        elif c == "plan":
            from mcolib import plan
            in_place = bool(args.in_place if args.in_place is not None else work.get("in_place"))
            library = args.library or work.get("library")
            if not library and not in_place:
                raise McoError("give --library <destination folder>, or --in-place")
            table = args.genre_table or work.get("genre_table")
            work.remember(genre_table=str(Path(table).resolve()) if table else None)
            plan.run(work, Path(library) if library else None, args.locale or work.get("locale"),
                     Path(table) if table else None, in_place)
        elif c == "apply":
            from mcolib import apply
            apply.run(work, args.apply)
        elif c == "artwork":
            from mcolib import artwork
            images_dir = args.images_dir or work.get("images_dir")
            work.remember(images_dir=str(Path(images_dir).resolve()) if images_dir else None)
            artwork.run(work, args.apply, artwork.parse_image_options(args.image),
                        Path(images_dir) if images_dir else None)
        elif c == "lyrics":
            from mcolib import lyrics
            lyrics.run(work, Path(args.library) if args.library else None, args.apply)
        elif c == "verify":
            from mcolib import verify
            r = verify.run(work, Path(args.library) if args.library else None)
            return 1 if r["failures"] else 0
        elif c == "report":
            from mcolib import report
            report.run(work, args.tokens)
        elif c == "undo":
            from mcolib import undo
            r = undo.run(work, args.apply)
            return 1 if r.get("problems") else 0
    except McoError as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
