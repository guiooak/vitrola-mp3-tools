# Vitrola Mp3 Tools

**[English](#english) · [Português (Brasil)](#português-brasil) · [Español](#español)**

Free, open tools (MIT license) to organize the music files you already have. The first one is the
**Mp3 Collection Organizer**, an AI skill that works with any model and any agent.

---

## English

**Mp3 Collection Organizer** turns a messy music folder into a clean library: one folder per genre, artist and
album, complete tags, a cover for each album, an image for each artist, and your lyrics files next to their songs.

```
Before                                   After
Downloads/                               Classic Rock/
  track01.mp3                              Example Band/
  example band - opening song (1).mp3        folder.jpg
  New Folder/AlbumArtSmall.jpg               (1998) First Album/
  02 second song.flac                          cover.jpg
                                               Example Band - 01 - Opening Song.mp3
                                               Example Band - 02 - Second Song.flac
```

- Works with MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus, WAV, MKA, AMR and 3GP.
- Uses [MusicBrainz](https://musicbrainz.org) for names, years and countries.
- **Safe:** it simulates first, shows you the plan, writes only after your "yes", and every change can be undone.
  Nothing is ever deleted for good.
- **For music you own legally.** It never downloads music, lyrics or images.
- Made for the Vitrola Mp3 Android app, but the result works with any player that reads folders and tags.
  You don't need the app to use it.

👉 **[Read the usage guide](docs/USAGE.en.md)**: installation in each tool, first use step by step, and how your
library will look.

---

## Português (Brasil)

O **Mp3 Collection Organizer** transforma uma pasta de músicas bagunçada numa biblioteca organizada: uma pasta por
gênero, artista e álbum, tags completas, capa em cada álbum, imagem em cada artista, e os seus arquivos de letra
ao lado das músicas.

- Funciona com MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus, WAV, MKA, AMR e 3GP.
- Usa o [MusicBrainz](https://musicbrainz.org) para nomes, anos e países.
- **Seguro:** simula primeiro, mostra o plano, só grava depois do seu "sim", e toda mudança pode ser desfeita.
  Nada é apagado de vez.
- **Para músicas que você possui legalmente.** Nunca baixa músicas, letras nem imagens.
- Feito para o app Android Vitrola Mp3, mas o resultado funciona em qualquer player que leia pastas e tags.
  Você não precisa do app para usá-lo.

👉 **[Leia o guia de uso](docs/USAGE.pt-BR.md)**: instalação em cada ferramenta, primeiro uso passo a passo e
como a sua biblioteca vai ficar.

---

## Español

**Mp3 Collection Organizer** convierte una carpeta de música desordenada en una biblioteca ordenada: una carpeta
por género, artista y álbum, etiquetas completas, una portada en cada álbum, una imagen en cada artista, y tus
archivos de letras junto a sus canciones.

- Funciona con MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus, WAV, MKA, AMR y 3GP.
- Usa [MusicBrainz](https://musicbrainz.org) para nombres, años y países.
- **Seguro:** primero simula, te muestra el plan, solo escribe después de tu "sí", y cada cambio se puede deshacer.
  Nunca se borra nada definitivamente.
- **Para música que posees legalmente.** Nunca descarga música, letras ni imágenes.
- Hecho para la app Android Vitrola Mp3, pero el resultado funciona con cualquier reproductor que lea carpetas y
  etiquetas. No necesitas la app para usarlo.

👉 **[Lee la guía de uso](docs/USAGE.es.md)**: instalación en cada herramienta, primer uso paso a paso y cómo
quedará tu biblioteca.

---

## What's in this repository

| Path | What it is |
|---|---|
| [`skill/mp3-collection-organizer/`](skill/mp3-collection-organizer/) | The skill: instructions, references, scripts, locales, adapters for each tool, [`INSTALL.md`](skill/mp3-collection-organizer/INSTALL.md) |
| [`skill/mp3-collection-organizer/prompt/PROMPT.md`](skill/mp3-collection-organizer/prompt/PROMPT.md) | The whole skill in one file, for chats without file access |
| [`contract/`](contract/) | The Vitrola Mp3 Library Contract: the technical standard the skill writes and checks |
| [`docs/`](docs/) | The usage guides |
| [`tests/`](tests/), [`tools/`](tools/) | Tests (synthetic audio only) and repository checks |

## Data sources and credits

- **Metadata comes from [MusicBrainz](https://musicbrainz.org)**, by the
  [MetaBrainz Foundation](https://metabrainz.org). Its core data (artists, releases, recordings, dates, countries)
  is in the public domain ([CC0](https://creativecommons.org/publicdomain/zero/1.0/)). Its genres and tags are
  licensed under [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)
  (see [MusicBrainz's data license](https://musicbrainz.org/doc/About/Data_License)).
- The skill is free and for non-commercial use: it reads MusicBrainz on your own machine, for your own library.
  This repository stores and redistributes no MusicBrainz data.
- MusicBrainz is built by volunteers. If it helps you, consider [supporting the MetaBrainz Foundation](https://metabrainz.org/donate)
  or [contributing to MusicBrainz](https://musicbrainz.org/doc/How_to_Contribute).
- Third-party software the scripts use is listed in [`NOTICE`](NOTICE).

## License

[MIT](LICENSE). Contributions are welcome: see [`CONTRIBUTING.md`](CONTRIBUTING.md). Changes are in
[`CHANGELOG.md`](CHANGELOG.md).
