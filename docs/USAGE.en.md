<!-- contract-version: 1.0.0 -->
# Mp3 Collection Organizer: usage guide

**Languages:** English · [Português (Brasil)](USAGE.pt-BR.md) · [Español](USAGE.es.md)

The Mp3 Collection Organizer is a free AI skill (MIT license) that organizes the music files you already have into
a clean library. You talk to an AI agent in your own language; the agent follows the skill's instructions and
runs its scripts on your computer.

This guide follows version 1.0.0 of the [library contract](../contract/CONTRACT.md).

## Contents

1. [What it does, and what it doesn't](#1-what-it-does-and-what-it-doesnt)
2. [Installation](#2-installation)
3. [First use, step by step](#3-first-use-step-by-step)
4. [Safety](#4-safety)
5. [How your library will look](#5-how-your-library-will-look)
6. [FAQ](#6-faq)
7. [Credits](#7-credits)

---

## 1. What it does, and what it doesn't

**It does:**
- read every file in the formats the Vitrola Mp3 app accepts: MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus, WAV, MKA,
  AMR and 3GP, and find problems (empty files, a `.zip` named `.mp3`, damaged headers, garbled text);
- identify artists, albums, tracks, years and the artist's country in [MusicBrainz](https://musicbrainz.org);
- put each file in a folder by genre, artist and album, with a clear name;
- write complete tags (title, artist, album artist, album, year, track and disc number, genre, artist country);
- make a `cover.jpg` for each album and a `folder.jpg` for each artist **from images you already have**;
- keep your lyrics files (`.lrc`, `.txt`) next to their songs, in UTF-8;
- find duplicates and propose which copy to keep;
- write a report of everything it did, in your language.

**It doesn't:**
- **download music, lyrics or images**, or tell you where to get them. It works only with files you already have,
  and it is meant for music you **own legally**;
- touch files protected by DRM (they stay as they are, and the report lists them);
- delete anything for good: removed files go to your system's trash;
- send your file names or folders anywhere, except the searches it needs to make in MusicBrainz;
- advertise anything.

---

## 2. Installation

### 2.1 Get the files

Download the latest release of the repository (the "Source code (zip)" of the newest
[release](https://github.com/guiooak/vitrola-mp3-tools/releases)) and unzip it, or clone it with git.

### 2.2 Requirements

To run the scripts, your computer needs:
- **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/));
- two Python packages, `mutagen` and `Pillow`. From the folder `skill/mp3-collection-organizer/`:
  ```
  python -m pip install -r scripts/requirements.txt
  ```
- optional: **ffmpeg**, only if you want to convert formats the app doesn't accept.

Your agent will offer to install what is missing; it doesn't install anything without asking.

### 2.3 Your tool

| Tool | What to do |
|---|---|
| **Claude Code** | Copy the folder `skill/mp3-collection-organizer/` to `~/.claude/skills/mp3-collection-organizer/`, copy the repository's `contract/` folder into it, and copy `adapters/claude/SKILL.md` to its root. |
| **Claude apps** (with skills and code execution) | Make a zip of `skill/mp3-collection-organizer/` with `contract/` inside and `adapters/claude/SKILL.md` at its root, and add it as a skill in the app's settings. |
| **Codex, Jules, Amp** and other agents that read `AGENTS.md` | Open the repository folder as your workspace and copy `skill/mp3-collection-organizer/adapters/AGENTS.md` to its root. |
| **Cursor** | Open the repository folder and copy `adapters/cursor/mp3-collection-organizer.mdc` to `.cursor/rules/`. |
| **GitHub Copilot** (agent mode) | Open the repository folder and copy `adapters/copilot-instructions.md` to `.github/copilot-instructions.md`. |
| **Gemini CLI** | Open the repository folder and copy `adapters/GEMINI.md` to its root. |
| **ChatGPT, Gemini, Claude or another chat without file access** | Attach or paste [`prompt/PROMPT.md`](../skill/mp3-collection-organizer/prompt/PROMPT.md). The chat can explain the standard, review lists you paste and help choose genres, but it can't change your files. |

More details are in [`INSTALL.md`](../skill/mp3-collection-organizer/INSTALL.md).

---

## 3. First use, step by step

1. **Back up first** if you can. The skill never changes your originals by default, but a backup is always a good idea.
2. **Ask your agent**, in your language, something like:
   > Organize my music in `/path/to/music` into a new library in `/path/to/library`.
3. **Answer its questions.** It will ask for:
   - a **contact for MusicBrainz** (an email or a web page). It is sent only to MusicBrainz, which asks every
     program to identify itself. Without one, the skill works, but slower;
   - optionally, a folder of your own cover images, and whether you want formats the app doesn't accept converted.
4. **Look at what was found.** After the inventory, the agent tells you how many files there are, in which
   formats, and which problems need a decision (for example, files with DRM or formats the app doesn't read).
5. **Review the plan.** The agent shows a summary: albums, artists, genres, duplicates, what will be renamed. It
   also lists the **artists whose genre is uncertain**, for you to pick. The full plan is in `plan.csv`, in the
   work folder; you can open it in any spreadsheet program.
6. **Say "yes"** when the plan is right. Only then does the agent write the new library.
7. **Check the covers.** The agent makes a contact sheet (`contact-sheet.jpg`) with the new covers, so you can
   reject a wrong or generic one before it is written.
8. **Read the report.** `report.md` in the work folder says what was done, what is still missing (albums without a
   cover, tracks without a year) and how to undo it.
9. **Open the new library** in your player. In Vitrola Mp3, choose the library folder (the one with the genre
   folders inside).

The **work folder** holds the plan, the cache, the logs and the tag backups. It must be **outside** the library,
because the app reads every subfolder of the library.

---

## 4. Safety

- **Simulation first.** Every step that changes something only shows what it would do, until you say "yes".
- **Your originals stay as they are.** By default the skill writes a **new** library and leaves your original
  folder untouched. Organizing "in place" is possible only if you ask, and then the old tags are backed up first.
- **Everything can be undone.** Each change is logged; the agent can undo all of it, and it checks each file by
  its audio fingerprint (hash) afterwards.
- **The audio never changes.** Only tags, names and folders change. The skill checks that each file's audio data
  is exactly the same before and after.
- **Nothing is deleted for good.** Duplicates and originals you no longer want go to the system trash, only after
  your "yes". You empty the trash yourself, when you want.
- **Your data stays with you.** Only the searches MusicBrainz needs leave your computer.

---

## 5. How your library will look

### 5.1 Folders and names

```
Library/
  Classic Rock/
    Example Band/
      folder.jpg                             ← the artist's image
      (1998) First Album/
        cover.jpg                            ← the album's cover
        Example Band - 01 - Opening Song.mp3
        Example Band - 01 - Opening Song.lrc ← your lyrics file, if you had one
        Example Band - 02 - Second Song.mp3
      (2003) Double Album/
        cover.jpg
        Example Band - 1-01 - Side One.flac  ← disc 1, track 01
        Example Band - 2-01 - Side Three.flac
    Various Artists/
      Summer Hits/
        cover.jpg
        Sample Singer - 01 - Hot Day.mp3
        Demo Duo - 02 - Cold Night.mp3
  Folk/
    Sample Singer/
      ...
```

- **Genre** first, then **artist**, then **album**: `<Genre>/<Artist>/(<Year>) <Album>/`.
- The year is the album's **first release** year. Without a known year, the folder is just `<Album>`.
- Each file is called `<Artist> - <Number> - <Title>.<extension>`. A multi-disc album stays in one folder, and the
  disc goes in the name (`1-01`, `2-01`).
- Compilations of several artists go to **Various Artists**, inside the genre most of their tracks have.
- Loose tracks without an album go to an album folder called **Loose Tracks**.
- Booklet scans (back cover, inside pages) go to a **Booklet** subfolder of the album.
- Characters that don't work in every system are replaced: `/` becomes `-`, `: ` becomes ` - `, and `? " * < > |`
  are removed.

### 5.2 Genres

Every artist goes to **one** genre, from a fixed list of 26. The genre tag of each file is exactly the name of its
genre folder, so the app shows the same genre either way.

| Genre | What goes there |
|---|---|
| Classic Rock | Rock of the 1950s to 1970s and its central names, solo careers included |
| Hard Rock | Heavy, riff-driven rock that is not metal |
| Heavy Metal | Traditional metal, thrash, nu metal, sludge |
| Melodic Metal | Power metal and symphonic metal |
| Progressive Rock | Classic progressive rock and progressive metal |
| Alternative Rock | Alternative rock, grunge, post-punk and Britpop (1980s to 2000s) |
| Indie Rock | Indie and garage rock from the 2000s on |
| Pop Rock | Melodic, radio-friendly rock from outside Brazil |
| Brazilian Rock | Brazilian rock, from the rawest to manguebeat |
| Brazilian Pop Rock | Melodic, radio-friendly Brazilian rock |
| Pop | Pop from any country without the guitar at its center |
| MPB | Brazilian popular music (música popular brasileira), Northeastern singer-songwriters included |
| Bossa Nova | Bossa nova |
| Samba | Samba and pagode |
| Forró | Forró |
| Brega | Brega, arrocha, and keyboard-led seresta ("teclados") |
| Axé | Axé |
| Sertanejo | Sertanejo and caipira music |
| Rap | Rap and hip hop |
| Folk | Folk and acoustic singer-songwriters (country music goes here too) |
| Electronic | Electronic music, electro swing included |
| Blues | Blues |
| Reggae | Reggae |
| World Music | Regional music of other countries (reggaeton and other Latin pop go here too) |
| Classical | Classical music, classical guitar, string quartets |
| Soundtrack | Soundtracks of games, films and series |

- The skill picks the genre from MusicBrainz and the definitions above. When it isn't sure, **it asks you**.
- You can give it your own choices (a list of `artist;genre` lines) and they always win.
- A new genre outside the list is created only if nothing fits, and only with your OK.
- Vitrola Mp3 hides genres with fewer than 3 songs; the report warns you and suggests where to move them.

### 5.3 Names in your language

The genres and the fixed names go into folders and tags **in your language**. In English: "Various Artists",
"Loose Tracks", "Compilation", "Unidentified" (a track that couldn't be identified) and "Booklet". Brazilian
Portuguese and Spanish have their own names (see the other guides). For any other language, the agent translates
them and shows them to you for approval. The names are saved in the library (`.vitrola-organizer.json`), so a
library never mixes two languages. Artist, album and song names are **never** translated.

### 5.4 Covers and artist images

- Each album gets a `cover.jpg` (at most 500 px), made from the image already in its folder or the cover embedded
  in its files. The same cover is embedded in the tracks that don't have it.
- Each artist gets a `folder.jpg`: the cover of their album, or a 2×2 mosaic of their albums' covers.
- You can give your own images, one per album or artist, or a folder of them.
- Generic images (a site's logo, a "no cover" placeholder, a black square) are rejected.
- **Nothing is downloaded.** An album without any image stays without one, and the report lists it for you to add.

### 5.5 Lyrics

- Your lyrics files get the same name as their song (`.lrc` for synchronized lyrics, `.txt` for plain text) and
  are converted to UTF-8, so accents show correctly.
- If two different lyrics files would get the same name, the second one gets ` (lyrics 2)`.
- Lyrics embedded in the audio files are kept. **The skill never fetches lyrics.**

### 5.6 Formats

| Formats | Tags |
|---|---|
| MP3, M4A, M4B, AAC in MP4, FLAC, OGG, OGA, Opus | Written in full |
| WAV | Written, but not every player reads them |
| MKA, AMR, 3GP, raw AAC | Not written reliably: the file goes to the right folder with the right name, and the report lists it. Converting it to MP3 is offered, only if you want. |
| WMA, AIFF, APE and others the app doesn't play | Left out and listed. Converting them to MP3 is offered, only if you want. |

---

## 6. FAQ

**Do I need the Vitrola Mp3 app?**
No. The library works with any player that reads folders and standard tags. The skill is free and independent.

**Does it work without internet?**
Reading your files, the covers, the lyrics and the checks work offline. Identifying artists, years and countries
needs MusicBrainz; once they are in the cache on your computer, they don't need the internet again.

**Why does it ask for my email?**
MusicBrainz asks every program to identify itself with a contact, so they can reach the developer if something
goes wrong. Your email is sent only to MusicBrainz. You can give a web page instead, or nothing (it gets slower).

**It's slow. Why?**
MusicBrainz allows one request per second. A large collection takes a while the first time; the results are
cached on your computer, so later runs are fast.

**Can it get the lyrics or covers that are missing?**
No. Lyrics and covers are protected by copyright, so the skill only organizes the ones you already have. The
report lists what is missing.

**I already have an organized library. Can I add new music to it?**
Yes. Tell the agent the new music should go into your existing library; it compares the new files with the ones
you have and asks before replacing anything.

**Can I change the genre the skill chose?**
Yes. Before writing, tell the agent, or give it a list of `artist;genre` lines. After writing, ask the agent: it
plans the move of the artist's folder and the new genre tags, and asks you before writing.

**How do I undo?**
Ask the agent to undo. It reverses every logged change, newest first, and checks each file.

**What about files with DRM?**
They stay exactly as they are and the report lists them. The skill doesn't try to work around DRM.

---

## 7. Credits

- Metadata from [MusicBrainz](https://musicbrainz.org), by the [MetaBrainz Foundation](https://metabrainz.org).
  Core data is in the public domain (CC0); genres and tags are under
  [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). The skill uses them for your own,
  non-commercial library. If MusicBrainz helps you, consider [supporting it](https://metabrainz.org/donate).
- The scripts use [mutagen](https://github.com/quodlibet/mutagen) and [Pillow](https://python-pillow.org), installed
  by pip. See [`NOTICE`](../NOTICE).
- Mp3 Collection Organizer is free software under the [MIT license](../LICENSE).
