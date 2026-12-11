# Lyrics files

**This skill only organizes lyrics the person already has.** It never downloads, searches for, or adds lyrics, not even as an option, and never copies them out of the person's library. Lyrics are copyrighted.

## What the app reads (contract 9.1)

In the song's folder, a file with the **same base name** as the audio (case-insensitive):
1. `<name>.lrc`: synced when it has `[mm:ss.xx]` timestamps;
2. else `<name>.txt`: plain;
3. else the embedded lyrics (`USLT`, `LYRICS`/`UNSYNCEDLYRICS`, `©lyr`);
4. else none.

Example (fictitious): `Example Band - 01 - Opening Song.mp3` → `Example Band - 01 - Opening Song.lrc`.

## The rules

1. **Same base name**, exactly the audio file's, with a lowercase extension (`.lrc`, `.txt`).
2. **UTF-8 without BOM.** Convert other encodings while copying: detect UTF-16 (BOM), then strict UTF-8, then Windows-1252/Latin-1. Normalize line endings to `\n`.
3. **Lyrics follow their audio, always:** copy, move, rename (including two-step renames through a temporary name) and trash. A script that moves an audio file without its lyrics loses them silently. Implement it once (copy-with, move-with, trash-with) and use it everywhere.
4. **Conflict:** when a different lyrics file already has the target name, never overwrite. The new one gets the localized conflict suffix (` (lyrics 2)`, ` (letra 2)`) before the extension, and goes to the report. Identical content is not a conflict: keep one.
5. **No orphans:** every `.lrc`/`.txt` in a music folder has an audio file with the same base name. A lyrics file whose song isn't found is listed in the report and left in the work folder, not deleted.
6. **Embedded lyrics are never removed** when tags are rewritten (`tags-by-format.md`).

## Matching lyrics files to songs

Lyrics files in a messy collection often have another name than their song. Match them, in order:
1. the same base name (case-insensitive);
2. the same base name after cleaning both names the same way as titles (`structure-and-naming.md`);
3. the same track number and a similar title (similarity ≥ 0.8) in the same folder.

Anything matched by rule 2 or 3 appears in the plan for review. An `.lrc` header (`[ar:]`, `[ti:]`) may help confirm the match; never trust it alone.

## In a merge

- If the copy that goes to the trash has lyrics and the copy that stays has none, the lyrics move to the one that stays: files and embedded lyrics.
- When a file is replaced by a better copy, the old file's lyrics stay; the new one's are added only where missing.
