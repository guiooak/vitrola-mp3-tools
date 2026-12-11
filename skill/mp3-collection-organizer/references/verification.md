# Verification and the report

## The checklist

`verify` checks the whole library against the contract's checklist (contract section 10, 23 items), and the audio hashes against the inventory. Summary:

| Area | Checks |
|---|---|
| Files and names | accepted extension in lowercase; `<Genre>/<Album artist>/<Album folder>/` with no deeper level; file name pattern; number in the name = track tag (and disc = disc tag); no repeated disc+track in a folder except ` (2)` copies; no stray audio in the library root's other folders |
| Tags | required fields present; MP3 is ID3v2.3, UTF-16, no ID3v1, year in `TYER`, no v2.4-only frames; no Latin-1 text; album artist = artist folder (after the name rules) and the same on the whole album; folder `(YYYY)` = every track's year; valid and consistent country; audio hash unchanged (and FLAC `STREAMINFO` MD5) |
| Genres | genre tag = genre folder, one value, no forbidden characters; one genre per album artist (except "Various Artists"); no two genre names equal after normalization, none starting with `_`; genres under 3 tracks reported |
| Images | album folders with a cover have only `cover.jpg` at the top, ≤ 500 px; artist folders with a photo have `folder.jpg`, ≤ 500 px; folders without an image listed; no generic image |
| Lyrics | no orphan `.lrc`/`.txt`; all UTF-8; no embedded lyrics lost |
| Formats | report-only files in the standard place and listed; WAV files listed as unverified |

`verify` must end with **no failures**. Each failure is fixed, or explained in the report as a known exception (for example "no cover exists for this album in the person's files").

Run `verify` also on a library that was organized before, as a health check. A clean library gives a clean result and `plan` proposes no changes.

## Proving the audio didn't change

- Every organized file's audio hash equals its original's.
- For a very large library, a full check can take long: check **every** file whose name or folder changed, plus a random sample of the rest, and say so in the report.

## The report

Written by `report` into the work folder, in the person's language. Fixed file names:

| File | Content |
|---|---|
| `report.md` | The readable report (below) |
| `file-map.csv` | One row per track: source path, destination path, title, artist, album artist, album, year, track, disc, genre, country, and the source of the title (MusicBrainz, tag, file name) |
| `duplicates.csv` | The same song in more than one place, with the type: identical copy, probably the same recording, another version |
| `left-out.csv` | Files not copied and why: not music, unsupported format, DRM, empty, unreadable |
| `uncertain.csv` | Points the person may want to check: low-confidence genres, years fixed by hand, duration-only matches, missing countries |

CSV files use `;` as separator and UTF-8 **with** BOM, so spreadsheet programs open accents correctly.

### Sections of `report.md`

1. **Result:** tracks, albums, artists, genres; what was renamed, moved, retagged; the `verify` result.
2. **Genres:** the count of tracks per genre; genres under 3 tracks; new genres the person approved; the ambiguous decisions and what was chosen.
3. **Audio:** counts by format and by quality class (Hi-Res, Lossless, Compressed), as plain facts.
4. **Covers and photos:** albums without a cover and artists without a photo, so the person can provide them; mosaics made; generic images rejected.
5. **Lyrics:** lyrics files organized and converted; conflicts; orphans.
6. **Years:** tracks without a year; years fixed by hand.
7. **Uncertain points.**
8. **Left out:** files not copied, report-only files, files that need the person's action (DRM, conversion declined).
9. **Duplicates.**
10. **How to undo:** the exact command, and where the log is.
11. **Data source and credits:** "Metadata from MusicBrainz (https://musicbrainz.org), by the MetaBrainz Foundation. Core data is CC0; genres and tags are CC BY-NC-SA 3.0, used here for a personal, non-commercial library. You can support or contribute to MusicBrainz at https://metabrainz.org." (translated to the person's language).
12. **Cost:** time spent, and tokens if the environment shows them.

No advertising, no recommendation of any product.
