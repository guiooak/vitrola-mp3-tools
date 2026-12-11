"""Format detection by content, the audio-only hash, and stream facts.

The audio hash covers the audio data only, never the tags, so it proves that organizing
a file changed nothing in its sound (INSTRUCTIONS.md section 6).
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

from .core import sha256_file

# container ids returned by sniff()
MP3, ADTS, FLAC, OGG, MP4, WAV, MATROSKA, AMR = "mp3", "adts", "flac", "ogg", "mp4", "wav", "matroska", "amr"
ARCHIVE, ASF, AIFF, APE, WAVPACK, EMPTY, UNKNOWN = "archive", "asf", "aiff", "ape", "wavpack", "empty", "unknown"

UNSUPPORTED_AUDIO_EXT = {"wma", "aiff", "aif", "aifc", "ape", "wv", "m4p", "mpc", "ac3", "dts", "dsf", "dff",
                         "ra", "rm", "au", "snd", "mp2", "mid", "midi", "tta", "shn", "spx", "caf", "webm", "weba"}

# which containers each accepted extension may hold
EXT_CONTAINERS = {
    "mp3": {MP3},
    "m4a": {MP4}, "m4b": {MP4},
    "aac": {MP4, ADTS},
    "flac": {FLAC},
    "ogg": {OGG}, "oga": {OGG}, "opus": {OGG},
    "wav": {WAV},
    "mka": {MATROSKA},
    "amr": {AMR},
    "3gp": {MP4},
}

# extension to give a file whose content doesn't match its name
CONTAINER_EXT = {MP3: "mp3", ADTS: "aac", FLAC: "flac", OGG: "ogg", MP4: "m4a", WAV: "wav",
                 MATROSKA: "mka", AMR: "amr"}


def _skip_id3(data: bytes) -> int:
    if len(data) >= 10 and data[:3] == b"ID3":
        size = 0
        for b in data[6:10]:
            size = (size << 7) | (b & 0x7F)
        footer = 10 if data[5] & 0x10 else 0
        return 10 + size + footer
    return 0


def sniff(path: Path) -> str:
    """The container, from the first bytes (never from the name)."""
    path = Path(path)
    size = path.stat().st_size
    if size == 0:
        return EMPTY
    with open(path, "rb") as fh:
        head = fh.read(65536)
    if not head.strip(b"\x00"):
        if _all_zero(path):
            return EMPTY
    off = _skip_id3(head)
    if off and off + 4 <= len(head):
        rest = head[off:]
    elif off:
        with open(path, "rb") as fh:
            fh.seek(off)
            rest = fh.read(4096)
    else:
        rest = head
    if rest[:4] == b"fLaC":
        return FLAC
    if head[:4] == b"OggS":
        return OGG
    if head[4:8] == b"ftyp":
        return MP4
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return WAV
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return MATROSKA
    if head[:5] == b"#!AMR":
        return AMR
    if head[:4] in (b"PK\x03\x04", b"Rar!") or head[:6] == b"7z\xbc\xaf\x27\x1c":
        return ARCHIVE
    if head[:4] == b"\x30\x26\xb2\x75":
        return ASF
    if head[:4] == b"FORM" and head[8:11] == b"AIF":
        return AIFF
    if head[:4] == b"MAC ":
        return APE
    if head[:4] == b"wvpk":
        return WAVPACK
    # MPEG sync: find the first frame after the ID3 tag (allowing some junk)
    first = _first_mpeg_frame(path, off)
    if first is not None:
        return first[1]
    if off and rest[:2] and rest[0] == 0xFF and (rest[1] & 0xF6) == 0xF0:
        return ADTS
    return UNKNOWN


def _all_zero(path: Path) -> bool:
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            if chunk.strip(b"\x00"):
                return False
    return True


def is_empty(path: Path) -> bool:
    return sniff(path) == EMPTY


def matches_extension(ext: str, container: str) -> bool:
    return container in EXT_CONTAINERS.get(ext.lower(), set())


# ------------------------------------------------------------------ MPEG frames

_BITRATES = {
    # (version_is_1, layer) -> table
    (True, 1): [0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448],
    (True, 2): [0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384],
    (True, 3): [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    (False, 1): [0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256],
    (False, 2): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
    (False, 3): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}
_RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def _mpeg_frame_len(h: bytes) -> int | None:
    if len(h) < 4 or h[0] != 0xFF or (h[1] & 0xE0) != 0xE0:
        return None
    ver = (h[1] >> 3) & 3
    layer_bits = (h[1] >> 1) & 3
    if ver == 1 or layer_bits == 0:
        return None
    layer = 4 - layer_bits
    br_idx = h[2] >> 4
    sr_idx = (h[2] >> 2) & 3
    if br_idx in (0, 15) or sr_idx == 3:
        return None
    pad = (h[2] >> 1) & 1
    bitrate = _BITRATES[(ver == 3, layer)][br_idx] * 1000
    rate = _RATES[ver][sr_idx]
    if layer == 1:
        return (12 * bitrate // rate + pad) * 4
    if layer == 3 and ver != 3:
        return 72 * bitrate // rate + pad
    return 144 * bitrate // rate + pad


def _is_adts(h: bytes) -> bool:
    return len(h) >= 7 and h[0] == 0xFF and (h[1] & 0xF6) == 0xF0


def _adts_len(h: bytes) -> int | None:
    if not _is_adts(h):
        return None
    n = ((h[3] & 0x03) << 11) | (h[4] << 3) | (h[5] >> 5)
    return n if n >= 7 else None


def _first_mpeg_frame(path: Path, start: int, limit: int = 1 << 20) -> tuple[int, str] | None:
    """Offset of the first valid frame followed by two more valid frames (pitfalls.md)."""
    with open(path, "rb") as fh:
        fh.seek(start)
        data = fh.read(limit + 8192)
    i = 0
    n = len(data)
    while i < min(n - 4, limit):
        j = data.find(b"\xff", i)
        if j < 0 or j >= n - 4:
            return None
        for kind, lenf in ((MP3, _mpeg_frame_len), (ADTS, _adts_len)):
            ln = lenf(data[j:j + 7])
            if ln:
                k, ok = j, True
                for _ in range(2):
                    k += ln
                    if k + 4 > n:
                        ok = k == n  # file ends exactly after the frame
                        break
                    ln = lenf(data[k:k + 7])
                    if not ln:
                        ok = False
                        break
                if ok:
                    return start + j, kind
        i = j + 1
    return None


def _mp3_end(path: Path) -> int:
    size = Path(path).stat().st_size
    end = size
    with open(path, "rb") as fh:
        while True:
            changed = False
            if end >= 128:
                fh.seek(end - 128)
                if fh.read(3) == b"TAG":
                    end -= 128
                    changed = True
            if end >= 32:
                fh.seek(end - 32)
                foot = fh.read(32)
                if foot[:8] == b"APETAGEX":
                    tag_size = struct.unpack("<I", foot[12:16])[0]
                    flags = struct.unpack("<I", foot[20:24])[0]
                    end -= tag_size + (32 if flags & 0x80000000 else 0)
                    changed = True
            if not changed:
                return max(end, 0)


# ------------------------------------------------------------------ audio regions

def mp3_audio_range(path: Path) -> tuple[int, int] | None:
    with open(path, "rb") as fh:
        head = fh.read(10)
    off = _skip_id3(head)
    first = _first_mpeg_frame(path, off)
    if first is None:
        return None
    return first[0], _mp3_end(path)


def flac_audio_range(path: Path) -> tuple[int, int] | None:
    with open(path, "rb") as fh:
        head = fh.read(10)
        off = _skip_id3(head)
        fh.seek(off)
        if fh.read(4) != b"fLaC":
            return None
        pos = off + 4
        while True:
            fh.seek(pos)
            h = fh.read(4)
            if len(h) < 4:
                return None
            last = h[0] & 0x80
            length = int.from_bytes(h[1:4], "big")
            pos += 4 + length
            if last:
                break
    end = Path(path).stat().st_size
    with open(path, "rb") as fh:
        if end - 128 >= pos:
            fh.seek(end - 128)
            if fh.read(3) == b"TAG":
                end -= 128
    return pos, end


def flac_streaminfo_md5(path: Path) -> str | None:
    with open(path, "rb") as fh:
        head = fh.read(10)
        off = _skip_id3(head)
        fh.seek(off)
        if fh.read(4) != b"fLaC":
            return None
        h = fh.read(4)
        if (h[0] & 0x7F) != 0:
            return None
        info = fh.read(34)
        return info[18:34].hex()


def _riff_chunks(path: Path):
    with open(path, "rb") as fh:
        head = fh.read(12)
        if head[:4] != b"RIFF":
            return
        pos = 12
        size = Path(path).stat().st_size
        while pos + 8 <= size:
            fh.seek(pos)
            h = fh.read(8)
            cid, ln = h[:4], struct.unpack("<I", h[4:8])[0]
            yield cid, pos + 8, ln
            pos += 8 + ln + (ln & 1)


def wav_format_tag(path: Path) -> int | None:
    for cid, off, ln in _riff_chunks(path):
        if cid == b"fmt ":
            with open(path, "rb") as fh:
                fh.seek(off)
                fmt = fh.read(min(ln, 40))
            tag = struct.unpack("<H", fmt[:2])[0]
            if tag == 0xFFFE and len(fmt) >= 26:
                tag = struct.unpack("<H", fmt[24:26])[0]
            return tag
    return None


def _mp4_boxes(fh, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        fh.seek(pos)
        h = fh.read(8)
        size = struct.unpack(">I", h[:4])[0]
        kind = h[4:8]
        hdr = 8
        if size == 1:
            size = struct.unpack(">Q", fh.read(8))[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr:
            return
        yield kind, pos + hdr, pos + size
        pos += size


def mp4_has_drm(path: Path) -> bool:
    with open(path, "rb") as fh:
        end = Path(path).stat().st_size
        for kind, s, e in _mp4_boxes(fh, 0, end):
            if kind == b"moov":
                fh.seek(s)
                body = fh.read(min(e - s, 32 << 20))
                return any(m in body for m in (b"drms", b"sinf", b"enca", b"p608"))
    return False


def _hash_ranges(path: Path, ranges) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for s, e in ranges:
            fh.seek(s)
            left = e - s
            while left > 0:
                chunk = fh.read(min(left, 1 << 20))
                if not chunk:
                    break
                h.update(chunk)
                left -= len(chunk)
    return h.hexdigest()


def _ogg_packets(path: Path):
    """Packets of the first logical stream (page layout ignored, so a rewritten comment doesn't matter)."""
    serial = None
    packet = b""
    with open(path, "rb") as fh:
        data = fh.read()
    pos = 0
    while pos + 27 <= len(data):
        if data[pos:pos + 4] != b"OggS":
            nxt = data.find(b"OggS", pos + 1)
            if nxt < 0:
                break
            pos = nxt
            continue
        nseg = data[pos + 26]
        lacing = data[pos + 27:pos + 27 + nseg]
        ser = data[pos + 14:pos + 18]
        body = pos + 27 + nseg
        if serial is None:
            serial = ser
        if ser == serial:
            p = body
            for lv in lacing:
                packet += data[p:p + lv]
                p += lv
                if lv < 255:
                    yield packet
                    packet = b""
        pos = body + sum(lacing)
    if packet:
        yield packet


def ogg_codec(path: Path) -> str | None:
    for pkt in _ogg_packets(path):
        if pkt[:7] == b"\x01vorbis":
            return "Vorbis"
        if pkt[:8] == b"OpusHead":
            return "Opus"
        if pkt[:5] == b"\x7fFLAC":
            return "FLAC"
        return None
    return None


def _ogg_audio_hash(path: Path) -> str | None:
    h = hashlib.sha256()
    headers = None
    for i, pkt in enumerate(_ogg_packets(path)):
        if headers is None:
            if pkt[:7] == b"\x01vorbis":
                headers = 3
            elif pkt[:8] == b"OpusHead":
                headers = 2
            elif pkt[:5] == b"\x7fFLAC":
                headers = 1 + struct.unpack(">H", pkt[7:9])[0]
            else:
                return None
        if i >= headers:
            h.update(pkt)
    return h.hexdigest() if headers else None


def audio_hash(path: Path, container: str | None = None) -> str | None:
    """sha256 of the audio data only. None when no audio data is found."""
    path = Path(path)
    container = container or sniff(path)
    if container == EMPTY:
        return None
    if container == MP3:
        r = mp3_audio_range(path)
        return _hash_ranges(path, [r]) if r else None
    if container == FLAC:
        r = flac_audio_range(path)
        return _hash_ranges(path, [r]) if r else None
    if container == OGG:
        return _ogg_audio_hash(path)
    if container == MP4:
        with open(path, "rb") as fh:
            ranges = [(s, e) for k, s, e in _mp4_boxes(fh, 0, path.stat().st_size) if k == b"mdat"]
        return _hash_ranges(path, ranges) if ranges else None
    if container == WAV:
        ranges = [(o, o + n) for c, o, n in _riff_chunks(path) if c in (b"fmt ", b"data")]
        return _hash_ranges(path, ranges) if ranges else None
    if container == ADTS:
        with open(path, "rb") as fh:
            off = _skip_id3(fh.read(10))
        first = _first_mpeg_frame(path, off)
        if first is None:
            return None
        return _hash_ranges(path, [(first[0], _mp3_end(path))])
    return sha256_file(path)


def audio_range_for_splice(path: Path, container: str) -> tuple[int, int] | None:
    """For formats whose tags sit only before/after one contiguous audio region (MP3, FLAC, raw AAC)."""
    if container == MP3:
        return mp3_audio_range(path)
    if container == FLAC:
        return flac_audio_range(path)
    return None
