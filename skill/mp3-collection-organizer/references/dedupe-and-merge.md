# Duplicates, merging and reorganizing

Two situations, with different rules:
- **Organizing one collection:** duplicates are **kept and reported**, never removed. The only exception: a whole album identical byte for byte to another is not copied twice, and the case is recorded.
- **Merging** an organized collection into an existing library: duplicates are removed and the best version stays, following the rules below, with the person's "yes".

In both, nothing is deleted for good: removed files go to the trash.

## Audio hash

The hash of the audio data only, without tags (for MP3: from the first valid frame to the end of the last frame, without ID3v1/APE; for FLAC: the `STREAMINFO` MD5 and the hash of the frames; for others: the audio stream as the container gives it). Two files with the same audio hash are **identical copies**, whatever their tags say. It is also the proof that organizing changed nothing in the audio.

## What counts as the same recording

1. **Same main artist, same base title, durations within 2 s.**
   - Main artist: the first name before `&`, `feat.`, `ft.`, `,`, ` e `, ` y `, ` and `, without a leading article ("The", "Os", "Los"…).
   - Base title: without parentheses and without a ` - …` tail.
2. **Inside an album already matched**, compare titles only, accepting:
   - similar spelling (similarity ≥ 0.75, or one title contained in the other) and up to 6 s apart; **or**
   - the same title and the same track number.

   This covers broken artist tags and rips whose measured durations differ.
3. Translated or differently spelled titles of the same song are proven only by the audio hash.

The duplicates report (`duplicates.csv`) lists the same song (same main artist and base title) in more than one place, with the type: identical copy, probably the same recording, another version.

## Merging into an existing library

**Before anything:**
1. Organize the new collection to the standard and pass `verify`.
2. Hash the audio of every track that will be moved, copied or removed, on both sides.

**Albums:**
- **Matched album:** 60 % or more of its tracks are the same as an album in the library, or the same album artist and base title. Counting tracks by title across the albums of the same artist folder also counts.
  - A duplicate track is dropped **only** when it is in the matched album.
  - A track the library's album lacks is **added** to it, even if it exists on a compilation.
- **Unmatched album:** goes in **whole**. Never break an album apart because one track exists on a compilation.
- **Loose tracks and compilations** of the new collection: only tracks that exist nowhere in the library go in.

**Which version stays:**
- The one with the **higher bitrate**, only when the difference is **48 kbps or more** and the durations are within 6 s. Otherwise the library's copy stays.
- The new file takes the old one's name, number and **all its tags**. The new one's embedded lyrics and lyrics files are added only where the old one had none (`lyrics-files.md`). The old file goes to the trash.

**A track added to an album** takes album, album artist, year, genre and cover from a **neighbor** track, never from itself; check the first track of each disc afterward. Its number: the original if free, else after the end of the disc.

**Special cases:**
- **A new album by an artist already in the library** goes to that artist's folder, even in another genre, and its genre tag is adjusted. A new artist goes to its own genre, with its `folder.jpg`.
- **"Various Artists" is never merged across genres.**
- **Post-check by hash** before copying: identical audio already in an album of the same artist is not copied. Identical audio only in a loose folder, when the source has the organized album: copy the album and send the loose copy to the trash.
- **Editions repeated inside the library** ("same album" or "the larger edition contains the smaller"): treat them as **groups** (connected components). The edition with more tracks stays, then the higher bitrate; tracks found only in the other editions move to it. If one copy is left, remove its copy suffix.
- **Unreadable files** (no audio frame, only zeros): never drop them silently. Report them, and check whether they are another kind of file (an archive renamed `.mp3`).

**Safety:**
- The source is **copied, never moved**. It goes to the trash only after every track is confirmed in the library (audio hash in the destination, or a twin already there), and only with the person's "yes". If the person wants to keep the source, check afterward that it is intact (file list, sizes and dates before and after).
- **Ask before** sending any duplicate album to the trash, and keep the list of what left in the work folder.
- At the end: folders left without audio go to the trash; run `verify`.

## The same album found later inside the library

Confirm it's the same recording (same tracks, durations within 2 s). The higher-bitrate copy stays. Before removing the other, move to the one that stays any lyrics files and embedded lyrics only the other has. Ask before trashing.

## Reorganizing old genre folders

For a library with another genre scheme (a "National/International" level, improvised genres such as "Fake Rock", "Misc", "Nordeste"):
1. List the old genre folders and their artists.
2. Propose a mapping of each **artist** to one of the 26 genres (`genres-and-country.md`); old folders often mix several real genres.
3. Show the mapping for approval, with the ambiguous artists to decide.
4. Move whole artist folders with their albums, lyrics and images; merge an artist that existed under two old folders.
5. Rewrite the genre tags; write the artist country if the old structure carried origin ("National" → the person's country only after checking MusicBrainz, never assumed).
6. Log every move for `undo`; then `verify`.
