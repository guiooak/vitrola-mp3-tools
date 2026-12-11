# Tags by format

The contract's section 4 lists the exact keys. This reference adds how to write them safely.

## Common rules

- Tags are **rewritten from scratch**: site names, comments, encoder notes, URLs, ratings and stray frames go away. The kept fields are listed per format below; **embedded lyrics are always kept**.
- Every text value is Unicode. Never write Latin-1.
- One value per field. No repeated keys, no lists in one value.
- **Album artist** is the same on every track of the album and equals the artist folder's name (before the character rules of names).
- **Genre** equals the genre folder's name exactly. Never a numeric code.
- **Year** is 4 digits, the album's first release (or the recording's, in track mode). Never `1904` (the app treats it as "no date").
- **Track** `n/total`; a track after the end of the disc has no total. **Disc** `d/total` only on multi-disc albums.
- **Cover** embedded as the front cover (type 3), JPEG, at most 500 px on its longest side.
- Write tags on the **copy**, never on the original (unless working in place, with a tag backup first).

## MP3 (ID3v2.3)

- Version 2.3, text encoding UTF-16 with BOM (encoding `1`), no ID3v1, no APEv2.
- Year in `TYER`. **Never `TDRC` in a v2.3 tag**: strict v2.3 readers (Android's media store, car stereos) miss it.
- With **mutagen**: it converts `TYER` to `TDRC` when reading, and converts back only if you call `tags.update_to_v23()` before `tags.save(path, v2_version=3, v1=0)`. Every script that writes MP3 tags must do both, or files end up "v2.3 with `TDRC`".
- A file can claim v2.3 in its header and still hold v2.4-only frames. Check the frames, not just the header.
- Keep every `USLT` frame exactly as it was (language, description, text).
- Country: `TXXX` with description `ARTISTCOUNTRY`.
- Cover: `APIC`, type 3, `image/jpeg`, empty description. Remove other pictures.
- **Two ID3v1 tags in a row** at the end of a file: saving removes the second. That is 128 bytes of tag, not audio; the audio hash is unaffected.
- **Broken ID3 header:** rewrite only the audio, from the first valid MPEG frame (one followed by two more valid frames), and check the audio hash.

## FLAC

- Vorbis comments, keys in uppercase, one comment per key.
- Keep `LYRICS`, `UNSYNCEDLYRICS`, `ISRC`, `COMPOSER`, `COPYRIGHT`. Remove the rest and write the standard keys.
- Track: `TRACKNUMBER` = `n`, `TRACKTOTAL` = total. Disc: `DISCNUMBER`, `DISCTOTAL` (multi-disc only).
- Year: `DATE` = `YYYY`.
- Cover: one native `PICTURE` block, type 3. Remove other picture blocks.
- **The audio is never re-encoded.** Check the `STREAMINFO` MD5 before and after: it must be the same. A FLAC file that starts with an ID3 tag is still FLAC; remove that ID3 tag only if the person agrees, and keep its useful values.

## Ogg Vorbis, Ogg FLAC (`.ogg`, `.oga`) and Opus (`.opus`)

- Same keys and rules as FLAC.
- Cover: one `METADATA_BLOCK_PICTURE` comment (base64 of a FLAC picture block, type 3). Remove the old `COVERART` comments.
- Opus files have their comments in `OpusTags`; mutagen handles both.

## MP4 (`.m4a`, `.m4b`, `.aac` in an MP4 container)

- Check the container first: an `.aac` file that is raw ADTS (no `ftyp` box) is **report-only**.
- Atoms: `©nam`, `©ART`, `aART`, `©alb`, `©day` (`YYYY`), `trkn` (number, total), `disk` (number, total, multi-disc only), `©gen` (text), `covr` (JPEG), `----:com.apple.iTunes:ARTISTCOUNTRY` (UTF-8).
- Remove the numeric `gnre` atom: genre must be text in `©gen`.
- Keep `©lyr`.
- A track after the end of the disc: `trkn` total = 0.
- `.m4b` (audiobooks) follow the same rules; their chapters are kept.

## WAV (best effort)

- Write an `id3 ` chunk with the ID3v2.3 frames above, and a `LIST`/`INFO` chunk (`INAM`, `IART`, `IPRD`, `ICRD`, `IGNR`, `ITRK`) in UTF-8.
- The `fmt ` and `data` chunks are copied byte for byte.
- The report says that the app's reading of WAV tags is unverified (contract 3.3).

## Report-only formats (MKA, AMR, 3GP, raw AAC)

- Don't write tags. Put the file in the standard folder with the standard name, and list it in the report.
- Without a title tag, the app shows the file's base name; without an artist tag, "Unknown artist".
- Offer conversion to MP3 (`--convert`) as an option; never convert by default.

## Text problems to fix while retagging

- **Latin-1 text** in ID3 (encoding `0`): rewrite as UTF-16. Some players read Latin-1 as another code page and show nonsense (`Cl疽sico` for `Clássico`).
- **Mojibake** (`Ã£`, `Ã©`, `Ã§`): text that was UTF-8 read as Latin-1. Repair it by re-encoding as Latin-1 and decoding as UTF-8, only when the result is clean text.
- **Byte order marks inside values** (`ÿþ` at the start of an artist name): a broken UTF-16 write. Strip and re-read the value; if it can't be recovered, take the value from MusicBrainz or the file name, and report it.
- **HTML entities** (`&amp;`, `&#39;`): decode.
