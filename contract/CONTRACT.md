# Vitrola Mp3 Library Contract

- **Version:** 1.0.0
- **Date:** 2026-12-11
- **Machine-readable copy:** [`contract.json`](contract.json). Both files state the same rules; when they differ, it is a bug.
- **Audience:** the Mp3 Collection Organizer skill, its tests, and the Vitrola Mp3 app. People who want to know how their library ends up looking should read the usage guide in their language (`docs/USAGE.<language>.md`).

This contract says exactly what a music library must look like for the Vitrola Mp3 Android app to read all of it: genres, artists, albums, years, track order, the artist's country, covers, artist photos and lyrics. The skill writes libraries that follow it, and checks them against it.

The library standard is also a good standard on its own: it works with any player that reads folders and standard tags. Nothing in it requires the app.

The key words **must**, **must not**, **should** and **may** are used as in RFC 2119.

---

## 1. Versioning

The version follows Semantic Versioning:

| Change | Version |
|---|---|
| A library that passed the contract would fail, or the app would read it differently (a renamed tag, a new required field, a new folder rule) | **MAJOR** |
| Something is added that older libraries don't need (a new optional tag, a new accepted format, a new locale) | **MINOR** |
| Wording, examples or clarifications, with no change to what passes | **PATCH** |

Every release of this repository pins one contract version. A change to what the app reads updates this contract and its version first (app decision D67).

### 1.1 Provenance

The rules come from the app's decisions and code, and from the library standard this skill was built from:

| Area | App source |
|---|---|
| Accepted extensions | `AudioFiles` (decision D5) |
| Codecs and audio quality | `AudioStreams`, decisions D45 and D58 |
| Tags read | `MetadataReader`, `TagParser`, `ScanMerge`, `EmbeddedLyrics` |
| Genres | decision D57, `GenreResolver` |
| Artist's country | decision D58, `ArtistCountry` |
| Folder images | decisions D12 and D19, `FolderImages` |
| Lyrics | decision D21, `LyricsFiles` |
| Text repair | `GarbledText` |

Each rule below is marked with where the app reads it:
- **[Android]**: read by Android's `MediaMetadataRetriever`, so the tag name per format is Android's;
- **[App]**: read by the app's own header parser or rules;
- **[Standard]**: not needed by the app, but part of the library standard (consistency, other players, the skill's checks).

---

## 2. Terms

| Term | Meaning |
|---|---|
| **Library root** | The folder the user chooses in the app. Genre folders sit directly inside it. |
| **Genre folder** | A folder directly inside the library root, named after one genre (section 6). |
| **Artist folder** | A folder directly inside a genre folder, named after one album artist. |
| **Album folder** | A folder directly inside an artist folder that contains audio files. |
| **Album artist** | The artist an album belongs to. For a compilation of several artists, the localized "Various Artists". |
| **Track artist** | The artist of one track. It may differ from the album artist (duets, compilations). |
| **Normalized form** | Unicode NFD, combining marks removed, lowercase, trimmed, runs of whitespace collapsed to one space. `"  Águas  de Março "` → `"aguas de marco"`. The app groups and compares names in this form [App]. |
| **Locale** | The language of the fixed names (section 7): `en`, `pt-BR` or `es`, or another language added as in section 7.3. |

---

## 3. Formats

### 3.1 Accepted extensions [App]

The app treats a file as audio **only** when its extension, in any letter case, is one of these 12:

`mp3`, `m4a`, `m4b`, `aac`, `flac`, `ogg`, `oga`, `opus`, `wav`, `mka`, `amr`, `3gp`

Any other file is not a song, even when Android labels it as audio. The skill writes extensions in **lowercase**.

### 3.2 Codecs and audio quality [App]

The app reads the stream header (never the audio) and names the codec: FLAC, ALAC, WAV, MP3, AAC, Vorbis, Opus. The format comes from the file's first bytes, not its name.

| Quality class | Rule |
|---|---|
| **Hi-Res** | Lossless (FLAC, ALAC, PCM WAV) and more than 16-bit **or** more than 48 kHz |
| **Lossless** | Any other lossless file, including one whose bit depth and rate can't be read |
| **Compressed** | Lossy: MP3, AAC, Vorbis, Opus, and a WAV holding a lossy codec |

The skill's report may count albums by class. It never changes the audio to change the class.

### 3.3 Tag support by format

| Format | Extensions | Tag system | Skill writes tags | App reading |
|---|---|---|---|---|
| MP3 | `mp3` | ID3v2.3 (section 4.2) | **Yes** | Verified |
| FLAC | `flac` | FLAC Vorbis comments + `PICTURE` block (section 4.3) | **Yes** | Verified |
| Ogg Vorbis, Ogg FLAC | `ogg`, `oga` | Vorbis comments + `METADATA_BLOCK_PICTURE` (section 4.3) | **Yes** | Verified |
| Opus | `opus` | Opus tags (Vorbis comment syntax) + `METADATA_BLOCK_PICTURE` (section 4.3) | **Yes** | Verified |
| MP4 audio (AAC, ALAC) | `m4a`, `m4b`, and `aac` when the file is an MP4 container | MP4 `ilst` atoms (section 4.4) | **Yes** | Verified |
| WAV | `wav` | ID3v2.3 in an `id3 ` chunk, plus `LIST`/`INFO` (section 4.5) | **Best effort** | **Unverified** in 1.0.0 |
| Matroska audio | `mka` | none written | **No: report only** | n/a |
| AMR | `amr` | none written | **No: report only** | n/a |
| 3GP | `3gp` | none written | **No: report only** | n/a |
| Raw AAC (ADTS) | `aac` when the file is not an MP4 container | none written | **No: report only** | n/a |

**Report-only formats.** Their tags are left untouched. The file still gets the standard folder and file name (section 5), and the report lists it. When the app finds no title tag it shows the file's base name, and without an artist tag the song is under "Unknown artist" and gets no genre from the folder (section 6.4). Converting such a file to MP3 is offered only as an explicit option that the user confirms (`--convert`), never by default.

**WAV.** Android's support for tags in WAV files is not confirmed for this version. The skill writes them as described, keeps the folder and file name in the standard, and says in the report that the app may not show these tags. A later MINOR version will mark WAV as verified, or move it to report-only, after an on-device test.

**Formats the app does not accept** (`.wma`, `.aiff`, `.ape`, `.wv` and others) are outside the library. The skill may convert them to MP3 (VBR, LAME quality 2) and check the duration, **only** after the user confirms. A file with DRM is never converted or changed; it stays where it is and goes to the report.

---

## 4. Tags

### 4.1 Logical fields

Every song in a taggable format (section 3.3) carries these fields. The per-format names follow in 4.2–4.5.

| Field | Content | Required | Read by |
|---|---|---|---|
| **title** | The track title, without a leading track number, without the artist's name, without a site name or a "(Official Video)" style suffix. An unidentified track is titled with the localized "Unidentified" (section 7). | Yes | [Android]; when missing, the app shows the file's base name |
| **artist** | The track artist. | Yes | [Android] |
| **album artist** | The album artist. It is the same for every track of the album, and the artist folder's name is this value after section 5.4. | Yes | [Android] |
| **album** | The album title **without** the year. An edition keeps its suffix: `(Deluxe Edition)`, `(Japan Edition)`, `(bootleg)`, or the localized copy suffix (section 7). | Yes | [Android] |
| **year** | 4 digits: the year of the album's **first release** (not a reissue's). In a folder without a year in its name (loose tracks, home-made compilations), each track may carry the year of its recording's first release. Absent when unknown. | When known | [App] + [Android], see 4.6 |
| **track** | The track number and the total of the disc, `n/total`. A track that doesn't belong to the album's release gets a number after the end of the disc and **no** total. | Yes | [Android] |
| **disc** | `d/total`, **only** on albums with more than one disc. | Multi-disc only | [Android] |
| **genre** | Exactly the genre folder's name (section 6). One value, as text. | Yes | [Android] + [App] |
| **artist country** | The track artist's country (section 4.7). | When known | [App] |
| **cover** | The album cover, embedded as a front-cover picture: JPEG, longest side at most 500 px. Never a generic image (section 8.4). | Yes, when the album has a cover | [Android] |
| **lyrics** | Unsynchronized lyrics embedded in the file. **Never removed** when tags are rewritten. Never added from outside the user's files. | Optional, preserved | [App] |

**Text encoding.** Every text value is Unicode. A value must not be stored as Latin-1 (ISO-8859-1): Android can read Latin-1 ID3 text as Shift-JIS and show `Cl疽sico` for `Clássico` [App, `GarbledText`].

**One value per field.** Each field appears once, with one value. No field is repeated, and no value holds a list.

### 4.2 MP3: ID3v2.3

- **Version:** ID3v2.3 only (header byte 3 = `3`). **No ID3v1** tag, and no APEv2 tag.
- **Encoding:** every text frame uses encoding `1` (UTF-16 with BOM).
- **No ID3v2.4-only frames** in the v2.3 tag: `TDRC`, `TDOR`, `TDRL`, `TDEN`, `TDTG`, `TIPL`, `TMCL`, `TSOA`, `TSOP`, `TSOT`, `TSST`, `TMOO`, `TPRO`. Some readers that follow v2.3 strictly (Android's media store, car stereos) miss the year when it is in `TDRC`. With mutagen, call `update_to_v23()` before `save(v2_version=3)`.
- **Rewritten from scratch:** comments, URLs, encoder notes, ratings and any other frame are removed. **Exception:** every `USLT` frame is kept as it was.

| Field | Frame |
|---|---|
| title | `TIT2` |
| artist | `TPE1` |
| album artist | `TPE2` |
| album | `TALB` |
| year | `TYER` (4 digits) |
| track | `TRCK` (`n/total`, or `n` after the end of the disc) |
| disc | `TPOS` (`d/total`) |
| genre | `TCON` (text, never a numeric code such as `(17)`) |
| artist country | `TXXX` with description `ARTISTCOUNTRY` |
| cover | `APIC`, picture type `3` (front cover), MIME `image/jpeg`, empty description |
| lyrics | `USLT` (kept, never written from outside sources) |

### 4.3 FLAC, Ogg and Opus: Vorbis comments

- One comment per key; keys in uppercase.
- **FLAC:** the audio stream is never re-encoded. The `MD5` in `STREAMINFO` must be the same before and after.
- **Kept as they were:** `LYRICS`, `UNSYNCEDLYRICS`, `ISRC`, `COMPOSER`, `COPYRIGHT`. Other comments are removed.
- **Cover:** in FLAC, a native `PICTURE` metadata block of type 3; in Ogg and Opus, one `METADATA_BLOCK_PICTURE` comment (base64 of a FLAC picture block, type 3).

| Field | Key |
|---|---|
| title | `TITLE` |
| artist | `ARTIST` |
| album artist | `ALBUMARTIST` |
| album | `ALBUM` |
| year | `DATE` (4 digits) |
| track | `TRACKNUMBER` (`n`) and `TRACKTOTAL` (`total`; absent for a track after the end of the disc) |
| disc | `DISCNUMBER` and `DISCTOTAL` (multi-disc only) |
| genre | `GENRE` |
| artist country | `ARTISTCOUNTRY` |
| lyrics | `LYRICS` or `UNSYNCEDLYRICS` (kept) |

### 4.4 M4A, M4B and AAC in MP4: MP4 atoms

- Text atoms are UTF-8.
- **Kept as they were:** `©lyr`. Other items are removed.

| Field | Atom |
|---|---|
| title | `©nam` |
| artist | `©ART` |
| album artist | `aART` |
| album | `©alb` |
| year | `©day` (4 digits) |
| track | `trkn` (number, total; total `0` for a track after the end of the disc) |
| disc | `disk` (number, total; multi-disc only) |
| genre | `©gen` (text). The numeric `gnre` atom must not be present. |
| artist country | freeform `----:com.apple.iTunes:ARTISTCOUNTRY` |
| cover | `covr`, JPEG |
| lyrics | `©lyr` (kept) |

### 4.5 WAV (best effort)

- An `id3 ` chunk with the same ID3v2.3 frames as section 4.2.
- A `LIST`/`INFO` chunk with `INAM` (title), `IART` (artist), `IPRD` (album), `ICRD` (year), `IGNR` (genre) and `ITRK` (track number), all UTF-8.
- The `fmt ` and `data` chunks are copied byte for byte.
- See section 3.3: the app's reading of these tags is unverified in 1.0.0.

### 4.6 How the app reads the year [App]

The app takes the first **plausible** year of, in this order:
1. the year in the tag headers, read by the app itself: ID3v2 `TDRC`, `TYER`, `TORY`, then `TDOR` (in v2.2: `TYE`, then `TOR`); Vorbis `DATE`, `ORIGINALDATE`, then `YEAR`;
2. Android's year tag;
3. Android's date tag;
4. the album folder's name: a leading `(YYYY) ` or a trailing ` (YYYY)`.

A plausible year is between 1000 and next year, and is not **1904** (the date some MP4 files return when they have none). So the standard never writes 1904 as a year.

The app reads `TDRC` even in an ID3v2.3 tag, but other readers don't. That is why the standard writes `TYER` (section 4.2).

### 4.7 Artist country [App]

- **Value:** an ISO 3166-1 alpha-2 code in uppercase (`BR`, `US`, `GB`…), or `XW` (worldwide) or `XE` (Europe). Anything else counts as no tag.
- **Source:** the artist's country or area in MusicBrainz. Never guessed. When it can't be found, the field is absent and the artist goes to the report.
- **Consistency:** every track of one artist carries the same code. In a compilation, each track carries the code of its track artist.
- The app shows an artist's country as the code found on most of their songs, and lets the user filter by it.

---

## 5. Folders and file names

### 5.1 Layout [Standard + App]

```
<Library root>/
  <Genre>/
    <Album artist>/
      folder.jpg
      (<Year>) <Album>/
        cover.jpg
        <Artist> - <NN> - <Title>.<ext>
        <Artist> - <NN> - <Title>.lrc        (optional)
        Booklet/                              (optional; localized name, section 7)
```

Example (locale `en`, fictitious names):

```
Classic Rock/
  Example Band/
    folder.jpg
    (1998) First Album/
      cover.jpg
      Example Band - 01 - Opening Song.mp3
      Example Band - 01 - Opening Song.lrc
      Example Band - 02 - Second Song.mp3
    (2003) Double Album/
      cover.jpg
      Example Band - 1-01 - Side One.flac
      Example Band - 2-01 - Side Three.flac
  Various Artists/
    folder.jpg
    Summer Hits/
      cover.jpg
      Sample Singer - 01 - Hot Day.mp3
      Demo Duo - 02 - Cold Night.mp3
```

Rules:
1. **The genre is the first level**, directly inside the library root. There is no level above it (no "National"/"International", no "Music"). The artist's origin is in the artist country tag.
2. **One artist folder per album artist**, and an artist folder appears under **one genre only**. The exception is the localized "Various Artists", which may exist in several genres; compilations are never merged across genres.
3. **A whole-album collaboration** uses both names as the album artist: `Example Band & Sample Singer`.
4. **Album folder:** `(<Year>) <Album>`, where `<Year>` is the year tag of **every** track in it. Without a known year, the folder is `<Album>` and its tracks have no year tag.
5. **Loose tracks and home-made compilations** use the localized "Loose Tracks" or "Compilation", or the name the collection already had, **without** a year.
6. **A multi-disc album is one album folder.** There are no disc subfolders (`CD1`, `Disc 2`): discs are in the disc tag and the file name. A disc subfolder would make the app treat the album folder as an artist folder (section 8.1).
7. **Booklet scans** (back cover, inside, disc, booklet pages) go to the localized "Booklet" subfolder of the album folder, so the album folder keeps one image (section 8.2).
8. **Music folders contain only music:** audio files, their lyrics files, `cover.jpg`, `folder.jpg` and the booklet folder. Playlists, `.nfo`, `.url`, `.ini`, `Thumbs.db`, `.bak` and similar files are not copied; the report lists them.

### 5.2 What the app derives from folders [App]

- An **album folder** is a folder that contains audio files. An **artist folder** is the folder right above an album folder. Images are picked by this rule (section 8).
- The **genre folder** is used only when a song has no usable genre tag (section 6.4).
- The app scans **every** subfolder of the library root, hidden ones and ones starting with `_` included. So working copies, backups, undo data and anything else holding audio must be **outside** the library root, or the app shows the songs twice.

### 5.3 File name

```
<Artist> - <NN> - <Title>.<ext>              one-disc album
<Artist> - <d>-<NN> - <Title>.<ext>          multi-disc album
```

| Part | Rule |
|---|---|
| `<Artist>` | The track artist, after section 5.4 (`Sample Singer & Demo Duo - 03 - …`). |
| `<NN>` | The track number with 2 digits (`01`). With 3 digits (`001`) when the album folder has 100 tracks or more. |
| `<d>` | The disc number, without padding (`1-03`, `2-01`). Multi-disc albums only. |
| `<Title>` | The title, after section 5.4. |
| `<ext>` | The extension in lowercase. |
| Same name twice | A second file that would get the same name in the same folder gets ` (2)`, then ` (3)`…, at the end of the base name. This includes an identical copy, which keeps the original's track number. |

The number in the name is the track tag's number, and on a multi-disc album the disc is the disc tag's.

### 5.4 Characters in folder and file names [Standard]

Tags keep the original text. Folder and file names apply, in order:

1. `/` and `\` become `-`;
2. `: ` becomes ` - `; any remaining `:` becomes `-`;
3. `?`, `"`, `*`, `<`, `>` and `|` are removed;
4. `’` becomes `'` and `…` becomes `...`;
5. control characters are removed and runs of spaces become one;
6. trailing dots and spaces are removed;
7. the name is cut to at most 150 characters (before the extension), at a word boundary when possible.

So the album title `Young Lust: The Anthology` gives the folder `(1994) Young Lust - The Anthology`, while the album tag keeps the colon. These rules make every name valid on the FAT32 and exFAT cards Android phones use.

An artist folder's name is the album artist **after these rules**. The checker compares names this way.

### 5.5 Album identity [App]

The app groups an album by the **album artist** (or the track artist when there is none) and the **album** tag, both in normalized form. It does not use the year or the folder. So:
- every track of an album **must** have the same album artist and album tags;
- two different albums of one album artist **must not** have the same album title after normalization. A second edition gets its edition suffix (`(Japan Edition)`); a second copy of the same album gets the localized copy suffix, in the folder name and in the album tag.

The app groups an artist by the album artist (or the track artist), normalized.

### 5.6 Track order [App]

Inside an album the app orders by disc (none counts as disc 1), then track number (none goes after the numbered tracks), then the normalized file name. A track number of `0` counts as none.

---

## 6. Genres

### 6.1 The closed list

The standard uses a **closed list of 26 genres**. Each genre has a stable `id`, a definition, and a name per locale. The genre folder's name and the genre tag are the name in the library's locale (section 7).

| # | id | en | pt-BR | es | Definition |
|---|---|---|---|---|---|
| 1 | `classic-rock` | Classic Rock | Rock Clássico | Rock Clásico | Rock of the 1950s to 1970s and its central names, solo careers included |
| 2 | `hard-rock` | Hard Rock | Hard Rock | Hard Rock | Heavy, riff-driven rock that is not metal |
| 3 | `heavy-metal` | Heavy Metal | Heavy Metal | Heavy Metal | Traditional metal, thrash, nu metal, sludge |
| 4 | `melodic-metal` | Melodic Metal | Metal Melódico | Metal Melódico | Power metal and symphonic metal |
| 5 | `progressive-rock` | Progressive Rock | Rock Progressivo | Rock Progresivo | Classic progressive rock and progressive metal |
| 6 | `alternative-rock` | Alternative Rock | Rock Alternativo | Rock Alternativo | Alternative rock, grunge, post-punk and Britpop (1980s to 2000s) |
| 7 | `indie-rock` | Indie Rock | Indie Rock | Indie Rock | Indie and garage rock from the 2000s on |
| 8 | `pop-rock` | Pop Rock | Pop Rock | Pop Rock | Melodic, radio-friendly rock from outside Brazil |
| 9 | `brazilian-rock` | Brazilian Rock | Rock Brasileiro | Rock Brasileño | Brazilian rock, from the rawest to manguebeat |
| 10 | `brazilian-pop-rock` | Brazilian Pop Rock | Pop Rock Brasileiro | Pop Rock Brasileño | Melodic, radio-friendly Brazilian rock |
| 11 | `pop` | Pop | Pop | Pop | Pop from any country without the guitar at its center |
| 12 | `mpb` | MPB | MPB | MPB | Brazilian popular music (música popular brasileira), Northeastern singer-songwriters included |
| 13 | `bossa-nova` | Bossa Nova | Bossa Nova | Bossa Nova | Bossa nova |
| 14 | `samba` | Samba | Samba | Samba | Samba and pagode |
| 15 | `forro` | Forró | Forró | Forró | Forró |
| 16 | `brega` | Brega | Brega | Brega | Brega, arrocha, and keyboard-led seresta ("teclados") |
| 17 | `axe` | Axé | Axé | Axé | Axé |
| 18 | `sertanejo` | Sertanejo | Sertanejo | Sertanejo | Sertanejo and caipira music |
| 19 | `rap` | Rap | Rap | Rap | Rap and hip hop |
| 20 | `folk` | Folk | Folk | Folk | Folk and acoustic singer-songwriters |
| 21 | `electronic` | Electronic | Eletrônica | Electrónica | Electronic music, electro swing included |
| 22 | `blues` | Blues | Blues | Blues | Blues |
| 23 | `reggae` | Reggae | Reggae | Reggae | Reggae |
| 24 | `world-music` | World Music | Música do Mundo | Música del Mundo | Regional music of other countries |
| 25 | `classical` | Classical | Clássica | Clásica | Classical music, classical guitar, string quartets |
| 26 | `soundtrack` | Soundtrack | Trilha Sonora | Banda Sonora | Soundtracks of games, films and series |

**Routing rules** for music that sits between genres:
- country music goes to **Folk**;
- reggaeton and other Latin pop go to **World Music**;
- classic seresta and bolero singers go to **MPB** (keyboard-led seresta stays in **Brega**).

### 6.2 Genre rules [Standard + App]

1. **The genre belongs to the artist.** All tracks of an album artist are in the same genre, in one genre folder. A band's members' solo careers normally go to the band's genre.
2. **The genre tag equals the genre folder's name**, with the same spelling, letter case and accents.
3. **One value, as text:** no `/`, `;`, `,` or NUL in it, no numeric ID3v1 code (`17`, `(17)`), and no second value.
4. **Unique names:** no two genre names in a library are equal in normalized form, and no genre name starts with `_`. The app would merge the first case into one genre.
5. **Compilations** go to the genre that most of their tracks have, in that genre's localized "Various Artists" folder.
6. **A genre outside the list** is created only when no listed genre fits, with the user's explicit approval, and the report records it. Its name follows rules 3 and 4.
7. **Size:** the target is about 50 to 2,000 tracks per genre. The app **hides genres with fewer than 3 songs**; the report warns about any such genre and suggests merging it into the nearest one, with the user's approval.

### 6.3 How a genre is chosen [Standard]

For each new artist, in this order, recording the source and the confidence in the plan:
1. the skill's table of well-known example artists;
2. the artist's genres and tags in MusicBrainz, mapped to the 26 genres by the skill's keyword table;
3. the agent's judgment from the definitions above, using public reference pages when the agent has web access (as facts, without copying text).

Ambiguous artists are listed for the user to decide **before** anything is written. A user may also supply their own artist-to-genre table, which wins over all of the above.

### 6.4 How the app reads the genre [App]

- **The tag comes first.** The app splits the genre tag on NUL, `;` and `/`, trims the parts, and takes the first usable one. ID3v1 codes are mapped to names.
- **The folder is the fallback**, when the song has no usable genre tag. It is the folder right above the folder named after the song's artist (album artist, else track artist, compared in normalized form), and only when that folder is strictly inside the library root. A song without an artist never gets a genre from a folder.
- **Grouping:** genres group by normalized form; the shown name is the spelling most songs use. A genre with fewer than 3 songs is hidden.

The standard makes the tag and the folder say the same thing, so both paths give the same genre.

---

## 7. Locale and fixed names

### 7.1 Which locale

- The locale is the user's language: the language they write in, or, with no conversation, the system's (`LANG`). An explicit request ("use English names") wins.
- It applies to everything the user sees: messages, the plan, the report, and the **fixed names that go into folders and tags**: the genres (6.1) and the names below.
- **It does not apply to** artist, album and track names, which stay as published; to country codes; or to this repository's technical files.

### 7.2 Fixed names

| Key | en | pt-BR | es | Where |
|---|---|---|---|---|
| `various_artists` | Various Artists | Vários Artistas | Varios Artistas | Album artist and artist folder of a compilation of several artists |
| `loose_tracks` | Loose Tracks | Avulsas | Canciones Sueltas | Album and album folder of loose tracks with no album |
| `compilation` | Compilation | Coletânea | Recopilación | Album and album folder of a home-made compilation without a name |
| `unidentified` | Unidentified | Não Identificada | No Identificada | Title of a track that couldn't be identified |
| `booklet_folder` | Booklet | Encarte | Encarte | Subfolder of the album folder for booklet scans |
| `lyrics_conflict_suffix` | ` (lyrics 2)` | ` (letra 2)` | ` (letra 2)` | Added to a lyrics file's base name when a different one already has the target name; `2` counts up |
| `copy_suffix` | ` (copy 2)` | ` (cópia 2)` | ` (copia 2)` | Added to the album tag and album folder of a second copy of the same album; `2` counts up |

`(bootleg)` and the ` (2)` duplicate-name suffix are the same in every locale.

### 7.3 Other languages and stability

- For a language not in the tables, the agent translates the names from the English concept, shows them in the plan for the user to approve, and stores them in the state file. They are then used as fixed names. Translated names must follow section 6.2 rules 3 and 4.
- **State file:** `.vitrola-organizer.json` in the library root. It records at least the contract version, the locale, and the fixed and genre names in use. The app ignores it (it is not audio, image or lyrics). Later runs reuse it, so a library never mixes "Various Artists" and "Vários Artistas", or one genre in two languages.
- Changing a library's locale is an explicit rename of genre folders, "Various Artists" folders and the matching tags, with a plan and an undo, like any other change.

---

## 8. Images

### 8.1 How the app picks a folder image [App]

The same rule applies to artist folders (photo) and album folders (cover). In each folder the app uses:
1. a file named `folder.jpg`, `folder.jpeg` or `folder.png`, any letter case (`.jpg` first when there are several);
2. otherwise, when the folder has **exactly one** image (`.jpg`, `.jpeg` or `.png`), that image;
3. otherwise, no folder image.

Only `.jpg`, `.jpeg` and `.png` count; other image types are ignored.

Fallbacks:
- **album:** folder image → cover embedded in the audio → a generated cover;
- **artist:** folder image → the first album's cover in a circle.

### 8.2 The standard

| Folder | Image | Rule |
|---|---|---|
| Album folder | `cover.jpg` | JPEG, longest side at most 500 px, and the **only** image at the top of the album folder, so rule 2 of 8.1 picks it. The same image is embedded in every track that can carry it. |
| Artist folder (including "Various Artists") | `folder.jpg` | JPEG, longest side at most 500 px. Picked by rule 1 of 8.1. |
| Booklet folder | any | Scans keep their name; a repeated name gets ` (2)`. |

### 8.3 Where images come from

The skill **never downloads or searches for images**. It uses only images the user already has:
1. an image in the album folder (`folder`, `cover`, `front` and similar names), but not small variants such as `AlbumArtSmall` or `_small`;
2. a cover embedded in the album's tracks, when it is at least 200 px;
3. an image the user points to, for an album or an artist, matched in the plan for review.

For a compilation or loose tracks, the album's `cover.jpg` is the cover most tracks share (60 % or more, or fewer than 4 different covers), otherwise a 2×2 mosaic of the 4 most common ones.

The **artist photo** is the cover of the artist's only album, or a 2×2 mosaic of their albums' covers, or an image the user supplies. Never a photo from the internet.

Without any image, the folder stays without one, and the report lists it so the user can provide it. The app then uses its fallbacks (8.1).

### 8.4 Generic images

A generic image is never used as a cover or photo: a site's logo, an empty avatar, the operating system's music icon, a solid black square, a "no cover" placeholder. The skill detects them by visual similarity and by size, and shows the new covers on a contact sheet for the user to check before writing.

---

## 9. Lyrics

### 9.1 How the app finds lyrics [App]

In the song's own folder, a file with the **same base name** as the audio file (compared case-insensitively):
1. `<name>.lrc`: synced lyrics when it has `[mm:ss.xx]` timestamps, else plain;
2. otherwise `<name>.txt`: plain lyrics;
3. otherwise the lyrics embedded in the audio file (`USLT`, `LYRICS`/`UNSYNCEDLYRICS`, `©lyr`; `SYLT` is not read);
4. otherwise none.

Files are read as UTF-8 (a BOM is ignored); a file that is not valid UTF-8 is read as Windows-1252.

### 9.2 The standard

- A lyrics file's base name is **exactly** the audio file's, with the extension in lowercase (`.lrc`, `.txt`).
- Lyrics files are **UTF-8 without BOM**. Other encodings are converted.
- **Every operation on an audio file applies to its lyrics files:** copy, move, rename, and moving to the trash.
- **Conflict:** when a different lyrics file already has the target name, nothing is overwritten; the new one gets the localized lyrics conflict suffix (7.2), and the report lists it.
- **No orphans:** every `.lrc` and `.txt` in a music folder has an audio file with the same base name.
- Embedded lyrics are **never removed**.
- The skill **only organizes lyrics the user already has**. It never downloads, searches for or adds lyrics, and never copies them out of the user's library.

---

## 10. Checklist

A library passes the contract when every item holds. The skill's `verify` step checks them all.

**Files and names**
1. Every audio file has one of the 12 extensions (3.1), in lowercase.
2. Every audio file is at `<Genre>/<Album artist>/<Album folder>/` with no deeper level (5.1).
3. File names follow 5.3 and 5.4; the number in the name equals the track tag and, on multi-disc albums, the disc equals the disc tag.
4. No two tracks in a folder have the same disc and track number, except identical copies marked with ` (2)`.
5. No audio file is outside the library structure inside the library root (working files are outside it, 5.2).

**Tags** (taggable formats only, 3.3)
6. Title, artist, album artist, album, track and genre are present; the cover is present when the album has one.
7. MP3: ID3v2.3, UTF-16 text, no ID3v1, the year in `TYER`, no v2.4-only frame (4.2).
8. No text stored as Latin-1.
9. The album artist equals the artist folder's name (after 5.4), and is the same on every track of the album.
10. In a `(YYYY) Album` folder, every track's year is `YYYY`. Tracks without a year only where it is unknown, and listed in the report.
11. Artist country, when present, is valid (4.7) and the same on every track of a track artist.
12. FLAC: the `STREAMINFO` MD5 is unchanged. Every format: the audio data's hash is unchanged.

**Genres**
13. The genre tag equals the genre folder's name, with one value and no forbidden character (6.2).
14. Every album artist (except "Various Artists") is in one genre only.
15. No two genre names are equal in normalized form; none starts with `_`.
16. Every genre with fewer than 3 tracks is reported.

**Images**
17. Every album folder with a cover has exactly one image at its top level, `cover.jpg`, at most 500 px.
18. Every artist folder with a photo has `folder.jpg`, at most 500 px.
19. Every album or artist folder without an image is listed in the report.
20. No generic image as a cover or photo, in folders or embedded.

**Lyrics**
21. No orphan `.lrc`/`.txt`; all in UTF-8.
22. No embedded lyrics were removed.

**Report-only and unverified formats**
23. Every report-only file (3.3) is in the standard folder and name, and listed in the report; every WAV file is listed with the note that its tags are unverified in the app.

---

## 11. Copyright and data

- The skill works only with files the user already has, and is meant for music the user owns legally. It never downloads music, lyrics or images, and this contract names no source for them.
- Files with DRM are never changed and are listed in the report.
- Metadata comes from **MusicBrainz**, by the MetaBrainz Foundation (https://musicbrainz.org). Its core data (artists, releases, recordings, dates, countries) is CC0. Its genres and tags are CC BY-NC-SA 3.0, used here for the user's own, non-commercial library and credited in the report. This repository stores and redistributes no MusicBrainz data.
- Requests to the MusicBrainz API: at most 1 per second, a User-Agent that names the skill and the user's contact, and a local cache on the user's machine.
