# Pitfalls from real collections

Lessons from organizing large real collections (tens of thousands of tracks, from CDs, downloads, old phones and USB sticks). Read once before the first `plan`.

## Files that aren't what they say

- **Empty "MP3" files are common** on old USB sticks: files of the right size made only of zero bytes, even the largest ones. Separate them in the inventory and list them; never plan them as music.
- **A file with a music extension may be something else**, for example an archive named `.mp3` that holds several tracks. Detect the format by the first bytes, not the extension; list such files for the person.
- **Garbage before the first frame:** some rips have hundreds of `0xFF` bytes or junk before the first MPEG frame. Copy from the first valid frame **followed by two more valid frames**. The hash then differs from a naive file hash, but nothing is lost: check that the discarded part has no valid frame.
- **Broken ID3 header:** rewrite only the audio from the first valid frame, and check the audio hash.
- **Unreadable files** (no audio frame at all): never drop them silently. Report them.

## Names and tags that lie

- **Folder names lie.** A folder named after one artist can hold another's album; "Album (1)" can be a compilation. Decide by the majority of the tags.
- **Broken artist tags** (an artist with a nickname and a track number in it, a misspelled band name): compare inside an album by title and track number, and fix the spelling everywhere at once (tags, artist folder, file names, lyrics file names), with a before/after log.
- **Uploader instead of artist:** in downloaded files, the artist tag is often whoever uploaded the video. Trust it only when the name also appears in the file name.
- **Translated or respelled titles** of the same song: only the audio hash proves it's the same.
- **Variable-bitrate rips** measure durations several seconds apart from the release: allow up to 6–8 s inside a matched album, and use the track number.
- **Mojibake** (`Ã£` for `ã`) and **HTML entities** (`&amp;`) in names from the web: repair before matching.

## MusicBrainz

- **The first answer is often a compilation.** Always refine years with the artist id and an earlier-date filter (`identify.md`).
- **Matching an album with too few tracks** imports another album's titles: require 70 % of the tracks.
- **Searching by title alone** with an unknown artist returns someone else's recording.
- **Batch the artist lookups.** One request per hypothesis per track is far too slow.
- **Save the cache as you go**, so a stopped run resumes.

## Writing tags

- **ID3v2.3 with `TDRC`:** with mutagen, always `update_to_v23()` before `save(v2_version=3)`, or the year becomes invisible to strict readers. A file can be "v2.3" in its header and still hold v2.4 frames.
- **Embedded lyrics disappear** when tags are rewritten from scratch without keeping `USLT`. Keep them explicitly.
- **A track added to an album inherits its tags from a neighbor**, never from itself; check the first track of each disc afterward.
- **Read-only source files:** the copy needs write permission before its tags are written; trashing a read-only folder needs write permission on it too.

## Lyrics

- **Lyrics are lost silently** when an audio file is copied, renamed or trashed without its `.lrc`/`.txt`. One shared helper for every file operation prevents it.

## Covers

- **Site logos and placeholders look like covers.** A download site's logo, an empty avatar, the system's music icon and plain black squares must be rejected by similarity; always show a contact sheet.
- **The same image on many unrelated albums** is generic.

## Process

- **Fix what exists before filling what's missing** (for example convert wrong year frames first, then fill missing years).
- **The plan must simulate cleanly:** no "already has a value" or "destination exists" warning left before applying.
- **Prove the audio didn't change:** hash every renamed folder's tracks, plus a random sample.
- **The app reflects the file, not the folder:** a problem seen in the player (albums out of order) is investigated in the tags it reads before renaming anything.
- **With little free space, work in batches** (one genre at a time): write, verify by hash, then trash that batch's originals.
- **Don't stop processes by a name pattern:** the pattern can match your own session. A wait loop that searches for a script's name in the process list finds itself and never ends; wait for the process id or the output file instead.
- **After renaming folders, update everything that depends on the paths:** playlists the person keeps, copies on other devices (tell the person they are now out of date), folder icons.
- **Formats the app doesn't accept:** convert them before planning, so each track joins its album normally; files with DRM can't be converted and stay as they are.
