# Structure and naming

The contract's sections 5 and 7 are the rule. This reference explains how to apply them to messy collections.

## The layout

```
<Library root>/<Genre>/<Album artist>/(<Year>) <Album>/<Artist> - <NN> - <Title>.<ext>
```

- **Genre** first, one of the 26 in the library's language (`genres-and-country.md`).
- **Album artist** folder: the album artist tag after the character rules below.
- **Album** folder: `(<Year>) <Album>`. Without a known year: `<Album>`.
- **File:** track artist, 2-digit track number, title. Multi-disc: `<Artist> - <d>-<NN> - <Title>`.

Fictitious examples (locale `en`):

```
Pop/Sample Singer/(2011) Bright Lights/Sample Singer - 07 - Neon Road.mp3
Pop/Sample Singer/(2011) Bright Lights (Deluxe Edition)/Sample Singer - 14 - Neon Road (Acoustic).mp3
Samba/Demo Duo & Sample Singer/(2005) Live Together/Demo Duo & Sample Singer - 03 - Dawn.flac
Rock Clássico/Example Band/(1975) Long Night/Example Band - 2-04 - Last Call.mp3      (locale pt-BR, disc 2)
Forró/Various Artists/Festival Hits/Demo Duo - 05 - Summer Dance.mp3                  (wrong: mixed languages, see below)
```

The last line is a mistake on purpose: in a `pt-BR` library the compilation folder is `Vários Artistas`, never `Various Artists`. One library, one language.

## Album artist and album

- **Decide the artist and album by the majority of the tags** (album artist, then track artist), not by the folder name. Folder names lie: a folder named after one artist can hold another's album, and a folder called "Album (1)" can be a compilation. Use the folder name only when the files have no tags.
- **Whole-album collaborations:** both names, joined with ` & `, in the order of the release: `Demo Duo & Sample Singer`.
- **Compilations of several artists** go to the localized "Various Artists" folder **inside the compilation's genre**. The track artist goes in each track's artist tag. When the artist tag holds the compilation's name, take the artist from the file name.
- **An album in the wrong artist folder** (an album by a band member filed under the band, a guest's album) moves to its real album artist.
- **Albums hidden in loose folders:** group the files by their album tag inside the folder. The same title with different years is two different albums; match each in MusicBrainz with its year.

## Album folder name

- `(<Year>) <Album>`: the year is the album's **first release** (`identify.md`), and every track in the folder carries it.
- **Editions** are separate albums, with the suffix in the folder and in the album tag: `(Deluxe Edition)`, `(Japan Edition)`, `(2011 Remaster)`. A store or country label in a folder name (`[UK]`, `[US]`) is **not** an edition: drop it, unless the edition really differs (more tracks).
- **The same album twice** (two rips): the better copy keeps the normal name; the other gets the localized copy suffix (` (copy 2)`, ` (cópia 2)`, ` (copia 2)`) in the folder and the album tag. The app groups albums by album artist and title only, so the suffix is what keeps them apart. In a merge, duplicates are handled as in `dedupe-and-merge.md` instead.
- **Bootlegs:** ` (bootleg)` in the folder and the album tag, no year when it is unknown.
- **Loose tracks** go to the localized "Loose Tracks" folder in the artist folder; a home-made compilation keeps its name, or gets the localized "Compilation". **No year** in these folder names: each track may carry its own year (`identify.md`, track mode).
- **A broken album name** found while fixing the year (`01 - Some Title`, `title`, `Band - One`) is fixed together, in the folder and the album tag.

## Multi-disc albums

- **One album folder**, never `CD1/`, `Disc 2/`. Folders such as `CD1`/`CD2`, `Disc 1`/`Disc 2`, `Vol 1`/`Vol 2`, `One`/`Two`, or files numbered `101…`/`201…` are discs of one album.
- The disc number goes in the disc tag (`d/total`) and in the file name (`1-03`, `2-01`). A one-disc album has no disc tag and no disc in the name.

## Track numbers

- **Matched album:** the position and the disc total from the matched release.
- **A track that doesn't belong to the matched release** (a bonus from another edition, a stray file): numbers after the end of the disc (16, 17…), and the track tag **without** total.
- **Two files with the same number in one folder:** the one that matches the release keeps it; the other goes after the end of the disc. An identical copy (same audio hash) keeps the original's number and gets ` (2)` in its name.
- **Loose tracks and compilations:** numbered in the order of the original file names (`002 - …`, `03_-_…`); with no order, alphabetically. Use `n/total`.
- **3 digits** (`001`) when the album folder holds 100 tracks or more; otherwise 2.

## Titles

Clean before numbering:
- a leading number (`03. `, `15 - `, `01) `), and the artist's name stuck to the title (`Band-Title`, `Title - Band`);
- an extension inside the title (`…mp3`), site names, "found via …", "(Official Video)", "(Official Clip)", "lyrics", "translation", "subtitled", "HD";
- HTML entities (`&amp;` → `&`) and mojibake (`Ã£` → `ã`, see `pitfalls.md`);
- edition words that belong to the album: `(2011 Remaster)`, `(Explicit)` leave the title and the file name and stay only in the album tag;
- a track that can't be identified is titled with the localized "Unidentified"; its number keeps it apart.

## Characters in names

Folder and file names, in order (contract 5.4):
1. `/` and `\` → `-`
2. `: ` → ` - `, then any other `:` → `-`
3. remove `?`, `"`, `*`, `<`, `>`, `|`
4. `’` → `'`, `…` → `...`
5. remove control characters, collapse spaces
6. remove trailing dots and spaces
7. at most 150 characters before the extension, cut at a word boundary

Tags keep the original text: the album `Young Lust: The Anthology` has the folder `Young Lust - The Anthology` and keeps the colon in its tag.

## What goes into music folders

Only audio, its lyrics files, `cover.jpg`, `folder.jpg` and the booklet folder. Not copied, and listed in the report: playlists (`.m3u`, `.pla`), `.nfo`, `.url`, `.ini`, `Thumbs.db`, `.bak`, other `.txt` files that aren't lyrics of a song, ringtones, videos, archives.

## Formats

- **Formats the app accepts but whose tags can't be written** (MKA, AMR, 3GP, raw AAC): the file gets the standard folder and name; tags stay untouched; the report lists it. Conversion to MP3 only with `--convert` and the person's "yes".
- **Formats the app doesn't accept** (WMA, AIFF, APE, WavPack…): convert to MP3 (VBR, LAME quality 2) only with the person's "yes", copying the tags and checking the duration; then treat it as any track. Converting **before** planning lets each track join its album through the normal flow.
- **DRM files:** never converted, never changed; listed in the report and left where they are.
