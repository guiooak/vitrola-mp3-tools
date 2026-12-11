# Identifying artists, albums, tracks and years

MusicBrainz (https://musicbrainz.org) is the only metadata source.

## Using the MusicBrainz API properly

- **At most 1 request per second** from the machine; the skill waits about 1.1 s between requests.
- **User-Agent** names the skill and the person's contact: `Mp3CollectionOrganizer/<version> ( <contact> )`.
- **Retry** on HTTP 503 with a growing pause; give up after a few tries and mark the item uncertain.
- **Local cache** in the work folder, saved as it goes, so a stopped run resumes without repeating requests. The cache stays on the person's machine and is never shared.
- **No mass scraping:** query only what the collection needs.

## The order of work

1. **Clean the names** first (`structure-and-naming.md`, "Titles"), and decide each folder's artist and album by the majority of its tags.
2. **Artists in batches:** search up to 10 names per query (`artist:"a" OR artist:"b" …`). Keep the MusicBrainz id (`arid`), the type, the country and area, the genres and tags.
3. **Albums** by title and track durations (below).
4. **Loose tracks** by recording, filtered by the artist id (below).
5. **Years** (below).

Querying every hypothesis track by track costs several seconds per track; batching artists first and filtering by `arid` is much faster.

## Matching an album

- Search release groups and releases by album artist and title. Compare each candidate's track list with the folder:
  - titles normalized (accents, case, punctuation removed), and
  - durations within **±3 s**.
- **Accept** a release only when **70 % or more** of the folder's tracks match it. Below that, the folder doesn't take titles, numbers or the year from it: a wrong match would rename the whole album.
- With several candidate releases, prefer the one with the same number of tracks, then the original release over reissues.
- **Tracks with no name** ("Track 01", "AudioTrack 05"): match by duration only when **several consecutive tracks** match **in sequence** on the same disc. Otherwise the title becomes the localized "Unidentified".
- Duration-only matches, title changes and number changes all appear in the plan for review.

## Matching a loose track

- Search recordings by title, **filtered by the artist id** (`arid:`). Accept only a title equal after normalization.
- **Without a reliable artist, never search by title alone.** With an artist like "Unknown" or "Various", the result would be someone else's recording.
- When the artist is generic ("Various Artists", a label or series name) and the title carries the artist (`Title - Artist`, `Artist-Title`), split it and search for each part.
- **"Title - Artist" or "Artist - Title"?** The name that repeats is the artist: a name that appears with 3 or more different titles in the collection is an artist.
- **The artist tag is trusted only when it also appears in the file name.** In downloaded files the artist tag is often the uploader, not the performer.
- Channel-style file names (`somechannel-04-some-song`) may get an alias: the person tells which artist the channel is; store it in the plan.

## The year

- The standard year is the **first release** of the release group (`first-release-date`), not a reissue or remaster's year.
- If MusicBrainz matched a later box set or reissue, set the year by hand to the original album's and record it.
- When a better source (the artist's official discography) disagrees with MusicBrainz, the better source wins and the decision is recorded.

### Album mode and track mode, decided per folder

- **Album mode:** the folder is a real album and matches a release group. Every track gets the album's year, and the folder becomes `(YYYY) Album`.
- **Track mode:** loose tracks, compilations, bootlegs and folders that don't match an album. Each track gets the year of its **recording's first release**, and the folder has no year.
- **Live albums and cover albums** go through album mode with the album's year. In track mode each song would get the year of the original recording, which isn't the year of the version in the file.

### The first answer is not enough

A recording search returns only 25 results, and a popular song has hundreds, most of them on compilations. The earliest date in the first answer is often a compilation's. **Refine:** repeat the search with the same title, the artist id and `firstreleasedate:[* TO <year - 1>]`, accepting only an equal title after normalization, until no earlier date appears.

### Check that the years make sense

Before writing, flag:
- a year **after** the collection's era (a CD series from the 1990s with tracks dated decades later);
- a year **before** the artist's career began (a match with another recording);
- a cover version matched to another artist's original.

Fix them by hand or leave the year empty, and record each case. Tracks still without a year are listed in the report.

### When identification can't work

Tracks with no information in their title ("Track 1", "Unidentified") can only be identified by an audio fingerprint, which needs a key the person creates with a fingerprint service. Without it, they stay without a year and are listed. Never guess.

## The artist's country

From the MusicBrainz artist: its `country`, else the country of its `area`. Details in `genres-and-country.md`.
