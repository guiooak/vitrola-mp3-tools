"""Image facts and building: size, average hash, generic detection, resizing, mosaics, contact sheet."""
from __future__ import annotations

import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, ImageStat

MAX_SIDE = 500
MIN_COVER_SIDE = 200

_COVER_NAMES = re.compile(r"^(?:folder|cover|front|capa|portada|albumart(?!small)|album ?art(?!.*small)|frente|caratula|car[aá]tula|cd ?cover|artwork)(?:[\s_\-.]*\d*)?$", re.IGNORECASE)  # noqa: E501
_SMALL = re.compile(r"small|thumb|_s$|mini|tiny|albumartsmall", re.IGNORECASE)
_BOOKLET = re.compile(r"back|contra ?capa|trasera|inside|inlay|booklet|encarte|interior|\bcd\b|\bdisc\b|disco|tray|bandeja|page|p[aá]gina|scan|^\d{1,3}$|^\d{1,3}[\s_\-.]", re.IGNORECASE)  # noqa: E501
_ARTIST_NAMES = re.compile(r"^(?:folder|artist|artista|band|banda|photo|foto)(?:[\s_\-.]*\d*)?$", re.IGNORECASE)


def classify_name(stem: str) -> str:
    """cover | small | booklet | other, from a file's base name."""
    s = stem.strip()
    if _SMALL.search(s):
        return "small"
    if _COVER_NAMES.match(s):
        return "cover"
    if _BOOKLET.search(s):
        return "booklet"
    return "other"


def is_artist_image_name(stem: str) -> bool:
    return bool(_ARTIST_NAMES.match(stem.strip()))


def open_image(src) -> Image.Image:
    if isinstance(src, (bytes, bytearray)):
        return Image.open(io.BytesIO(src))
    return Image.open(src)


def facts(src) -> dict:
    """width, height, average hash (16x16) and the gray standard deviation."""
    try:
        with open_image(src) as im:
            im.load()
            w, h = im.size
            g = im.convert("L")
            stddev = ImageStat.Stat(g.resize((64, 64))).stddev[0]
            return {"width": w, "height": h, "ahash": ahash(g), "stddev": round(stddev, 2), "format": im.format}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def ahash(im: Image.Image, size: int = 16) -> str:
    g = im.convert("L").resize((size, size))
    px = list(g.tobytes())
    avg = sum(px) / len(px)
    bits = "".join("1" if p >= avg else "0" for p in px)
    return f"{int(bits, 2):0{size * size // 4}x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def generic_reason(f: dict) -> str | None:
    """Why an image can't be a cover or photo, or None."""
    if f.get("error"):
        return "unreadable"
    if max(f.get("width", 0), f.get("height", 0)) < MIN_COVER_SIDE:
        return "too small"
    if f.get("stddev", 99) < 6:
        return "single color"
    return None


def to_jpeg(src, max_side: int = MAX_SIDE) -> bytes:
    """JPEG, RGB on white, longest side at most max_side (never upscaled), no EXIF."""
    with open_image(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, "JPEG", quality=90, optimize=True)
        return out.getvalue()


def mosaic(sources: list, side: int = MAX_SIDE) -> bytes:
    """2x2 mosaic. With 2 or 3 images they repeat diagonally (artwork.md)."""
    srcs = list(sources)[:4]
    if len(srcs) == 2:
        srcs = [srcs[0], srcs[1], srcs[1], srcs[0]]
    elif len(srcs) == 3:
        srcs = [srcs[0], srcs[1], srcs[2], srcs[0]]
    elif len(srcs) == 1:
        srcs = srcs * 4
    half = side // 2
    canvas = Image.new("RGB", (half * 2, half * 2), (255, 255, 255))
    for i, s in enumerate(srcs):
        with open_image(s) as im:
            im = ImageOps.fit(im.convert("RGB"), (half, half), Image.LANCZOS)
            canvas.paste(im, ((i % 2) * half, (i // 2) * half))
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=90, optimize=True)
    return out.getvalue()


def contact_sheet(items: list[tuple[str, bytes]], path: Path, cell: int = 160, columns: int = 6) -> None:
    """A grid of images with their labels, for the person to check before writing."""
    if not items:
        return
    rows = (len(items) + columns - 1) // columns
    label_h = 34
    sheet = Image.new("RGB", (columns * cell, rows * (cell + label_h)), (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (label, data) in enumerate(items):
        x, y = (i % columns) * cell, (i // columns) * (cell + label_h)
        try:
            with open_image(data) as im:
                im = ImageOps.contain(im.convert("RGB"), (cell - 8, cell - 8))
                sheet.paste(im, (x + (cell - im.width) // 2, y + 4))
        except Exception:
            draw.rectangle([x + 4, y + 4, x + cell - 4, y + cell - 4], outline=(200, 0, 0))
        text = label if len(label) <= 44 else label[:41] + "..."
        draw.text((x + 4, y + cell), text[:22], fill=(0, 0, 0))
        draw.text((x + 4, y + cell + 14), text[22:44], fill=(0, 0, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path, "JPEG", quality=85)
