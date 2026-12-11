# Artwork: covers, artist photos and booklet scans

**This skill never downloads, searches for or fetches images.** Covers and photos are copyrighted. It only organizes images the person already has: images in their folders, covers embedded in their files, and images they point to. If an album has none, it stays without a cover and goes to the report, so the person can provide one.

## What the app reads (contract 8.1)

In each folder: `folder.jpg`/`.jpeg`/`.png` (any case), else **the only** image in the folder, else nothing. Only `.jpg`, `.jpeg` and `.png` count.
- Album without a folder image: the embedded cover, else a generated cover.
- Artist without a folder image: the first album's cover in a circle.

## The standard

| Folder | File | Content |
|---|---|---|
| Album | `cover.jpg` | The album cover, JPEG, at most 500 px on its longest side, and **the only image** at the top of the album folder. The same image is embedded in every taggable track. |
| Artist (including "Various Artists") | `folder.jpg` | The artist image, JPEG, at most 500 px. |
| Album › localized "Booklet" | any name | Back cover, inside, disc, booklet pages. A repeated name gets ` (2)`. |

Resize keeping the aspect ratio; never upscale. Save as JPEG quality about 90, RGB (convert PNG transparency onto white), no EXIF.

## Choosing the album cover

In this order:
1. **An image already in the album folder**: names like `folder`, `cover`, `front`, `capa`, `portada`, `albumart`, or the only large image. Skip small variants (`AlbumArtSmall`, `*_small`, thumbnails under 200 px).
2. **A cover embedded in the album's tracks**, if it is at least 200 px. When tracks disagree, use the one most tracks share.
3. **An image the person supplies**:
   - one image for one album: `--image "<album folder>=<image file>"`;
   - a folder of their images: `--images-dir <folder>`, matched by artist and album name (normalized). Every match appears in the plan for review before anything is written.

**Booklet scans** (names like `back`, `inside`, `inlay`, `booklet`, `cd`, `disc`, `tray`, numbered pages) move to the booklet folder, so the album folder keeps one image.

## Compilations and loose tracks

- Each track keeps its own embedded cover when it has one.
- The folder's `cover.jpg` is the cover most tracks share when one covers **60 % or more** of the tracks, or when there are **fewer than 4** different covers. Otherwise, a **2×2 mosaic** of the 4 most common covers.
- Tracks without a cover of their own get the folder's `cover.jpg` embedded.

## The artist image

Never a photo from the internet. In this order:
1. an image the person supplies for the artist;
2. an image already in the artist folder (`folder`, `artist`, `artista` and similar names), if it is a real image;
3. the cover of the artist's only album;
4. a **2×2 mosaic** of the covers of the artist's albums (the 4 most recent, or all if fewer; with 2 or 3, repeat diagonally).

"Various Artists" folders also get a mosaic of their compilations' covers.

## Generic images: reject them

Never use as a cover or photo:
- a site's logo or watermark image;
- an empty avatar or "no cover" placeholder;
- the operating system's default music icon;
- a solid black, white or single-color square;
- an image smaller than 200 px used as a cover.

Detect them by:
- **size and uniformity** (a tiny image, or very low pixel variance);
- **visual similarity**: an average hash (16×16 grayscale) compared with known generic images and with each other. The same image appearing as the cover of many unrelated albums is generic.

Then **show a contact sheet**: a grid of the new covers and photos with their album or artist names, for the person to check before writing. Anything they reject is removed from the plan and goes to the report.

## Optional: folder icons on Linux

On GNOME, a folder can show its `folder.jpg` or `cover.jpg` as its icon (`gio set <folder> metadata::custom-icon file://<image>`). This is only file-manager metadata, it doesn't change files, and it doesn't follow copies or moves: set it again after copying a library. Offer it only on Linux with GNOME, as an extra.
