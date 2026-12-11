# Genres and the artist's country

## The closed list

The standard uses the **26 genres** of contract section 6.1, with their names in the library's language. The genre folder is the first level of the library, and the genre tag is exactly the folder's name.

| id | en | pt-BR | es | What goes in |
|---|---|---|---|---|
| `classic-rock` | Classic Rock | Rock Clássico | Rock Clásico | Rock of the 1950s to 1970s and its central names, solo careers included |
| `hard-rock` | Hard Rock | Hard Rock | Hard Rock | Heavy, riff-driven rock that is not metal |
| `heavy-metal` | Heavy Metal | Heavy Metal | Heavy Metal | Traditional metal, thrash, nu metal, sludge |
| `melodic-metal` | Melodic Metal | Metal Melódico | Metal Melódico | Power metal and symphonic metal |
| `progressive-rock` | Progressive Rock | Rock Progressivo | Rock Progresivo | Classic progressive rock and progressive metal |
| `alternative-rock` | Alternative Rock | Rock Alternativo | Rock Alternativo | Alternative rock, grunge, post-punk and Britpop (1980s to 2000s) |
| `indie-rock` | Indie Rock | Indie Rock | Indie Rock | Indie and garage rock from the 2000s on |
| `pop-rock` | Pop Rock | Pop Rock | Pop Rock | Melodic, radio-friendly rock from outside Brazil |
| `brazilian-rock` | Brazilian Rock | Rock Brasileiro | Rock Brasileño | Brazilian rock, from the rawest to manguebeat |
| `brazilian-pop-rock` | Brazilian Pop Rock | Pop Rock Brasileiro | Pop Rock Brasileño | Melodic, radio-friendly Brazilian rock |
| `pop` | Pop | Pop | Pop | Pop from any country without the guitar at its center |
| `mpb` | MPB | MPB | MPB | Brazilian popular music (música popular brasileira), Northeastern singer-songwriters included |
| `bossa-nova` | Bossa Nova | Bossa Nova | Bossa Nova | Bossa nova |
| `samba` | Samba | Samba | Samba | Samba and pagode |
| `forro` | Forró | Forró | Forró | Forró |
| `brega` | Brega | Brega | Brega | Brega, arrocha, and keyboard-led seresta ("teclados") |
| `axe` | Axé | Axé | Axé | Axé |
| `sertanejo` | Sertanejo | Sertanejo | Sertanejo | Sertanejo and caipira music |
| `rap` | Rap | Rap | Rap | Rap and hip hop |
| `folk` | Folk | Folk | Folk | Folk and acoustic singer-songwriters |
| `electronic` | Electronic | Eletrônica | Electrónica | Electronic music, electro swing included |
| `blues` | Blues | Blues | Blues | Blues |
| `reggae` | Reggae | Reggae | Reggae | Reggae |
| `world-music` | World Music | Música do Mundo | Música del Mundo | Regional music of other countries |
| `classical` | Classical | Clássica | Clásica | Classical music, classical guitar, string quartets |
| `soundtrack` | Soundtrack | Trilha Sonora | Banda Sonora | Soundtracks of games, films and series |


## Rules

1. **The genre belongs to the artist.** All of an album artist's albums are in one genre folder. A band's members' solo careers normally go to the band's genre (the members of a 1960s band that is Classic Rock stay in Classic Rock).
2. **Tag = folder.** Same spelling, case and accents. One value, as text, with no `/`, `;`, `,` or numeric code.
3. **Compilations** go to the genre most of their tracks have, in that genre's "Various Artists" folder. "Various Artists" folders are never merged across genres.
4. **Routing:** country → Folk; reggaeton and other Latin pop → World Music; classic seresta and bolero singers → MPB; keyboard-led seresta → Brega.
5. **A new genre** only when none of the 26 fits, with the person's explicit approval, recorded in the report and in the state file. Its name follows rule 2, is unique after normalization (accents and case ignored) and doesn't start with `_`.
6. **Size:** aim for about 50 to 2,000 tracks per genre. The app hides genres with fewer than 3 songs: the report warns about them and suggests merging into the nearest genre, with the person's approval.

## How a genre is chosen

For each album artist, in this order:
1. **The person's own table**, if they gave one (`--genre-table`, a CSV `artist;genre` with genre ids or names). It wins over everything else.
2. **The example table** below.
3. **MusicBrainz genres and tags** of the artist, mapped by the keyword table below. Tags with more votes weigh more.
4. **Your judgment** from the definitions. With web access, you may consult public reference pages about the artist, as facts, without copying text.

Every choice goes into the plan with its **source** (table, examples, MusicBrainz, judgment) and **confidence** (high, medium, low).

**Ambiguous artists are decided by the person before anything is written.** List them with the two or three candidate genres and one line on why. Typical cases:
- a band between two rock genres (Classic Rock or Hard Rock; Alternative or Indie);
- a Brazilian band between Brazilian Rock and Brazilian Pop Rock, or between Brazilian Pop Rock and MPB;
- a vocal group between MPB and Pop;
- an artist whose career changed genre: use the genre of most of the albums the person has.

## Example artists

Well-known artists, as public facts, to anchor the definitions.

| Genre | Examples |
|---|---|
| Classic Rock | The Beatles (and the four members' solo careers), Queen, The Who, Led Zeppelin, Dire Straits, Eric Clapton |
| Hard Rock | AC/DC, Aerosmith, Guns N' Roses, Bon Jovi, Deep Purple |
| Heavy Metal | Metallica, Black Sabbath, Slipknot, System of a Down, Mastodon |
| Melodic Metal | Angra, Sonata Arctica, Nightwish, Blind Guardian |
| Progressive Rock | Pink Floyd, Rush, Kansas, Dream Theater |
| Alternative Rock | Foo Fighters, Pearl Jam, Radiohead, U2, The Cure, Oasis, Muse |
| Indie Rock | Arctic Monkeys, The Strokes, The Killers, The White Stripes, Coldplay |
| Pop Rock | Elton John, Bryan Adams, Supertramp, Paramore, Maroon 5 |
| Brazilian Rock | Raul Seixas, Titãs, Legião Urbana, Engenheiros do Hawaii, Raimundos, Mamonas Assassinas |
| Brazilian Pop Rock | Os Paralamas do Sucesso, Skank, Jota Quest, Kid Abelha, Lulu Santos |
| Pop | Michael Jackson, Madonna, ABBA, Bee Gees, Ana Carolina |
| MPB | Chico Buarque, Elis Regina, Marisa Monte, Alceu Valença, Zé Ramalho, Roupa Nova |
| Bossa Nova | João Gilberto, Tom Jobim, Nara Leão |
| Samba | Cartola, Zeca Pagodinho, Seu Jorge |
| Forró | Luiz Gonzaga, Dominguinhos, Falamansa, Aviões do Forró |
| Brega | Amado Batista, Reginaldo Rossi, Odair José, Wando |
| Axé | Ivete Sangalo, Chiclete com Banana, Ara Ketu, Banda Eva |
| Sertanejo | Chitãozinho & Xororó, Almir Sater, Renato Teixeira, Sérgio Reis |
| Rap | Racionais MC's, Gabriel o Pensador, Eminem |
| Folk | Jack Johnson, The Lumineers, Devendra Banhart, Johnny Cash |
| Electronic | Daft Punk, The Chemical Brothers, Caravan Palace |
| Blues | B.B. King, Muddy Waters, Stevie Ray Vaughan |
| Reggae | Bob Marley, Jimmy Cliff, Cidade Negra |
| World Music | Buena Vista Social Club, Cesária Évora, Zaz |
| Classical | Johann Sebastian Bach, Wolfgang Amadeus Mozart, Domenico Scarlatti, Francisco Tárrega |
| Soundtrack | Ennio Morricone, John Williams, Hans Zimmer |

## Keyword table: MusicBrainz genres and tags → the 26

Keywords are in English, the language of MusicBrainz tags, and work for any output language. Match whole tags, lowercase, accents ignored. The first row that matches wins, so specific rows come first.

**Brazilian rule:** for rows marked **BR**, when the artist's country is `BR`, use the Brazilian genre in the last column.

| MusicBrainz genre or tag | Genre | BR |
|---|---|---|
| soundtrack, film score, film soundtrack, video game music, television music, musical theatre | Soundtrack | |
| classical, baroque, romantic classical, opera, chamber music, string quartet, classical guitar, contemporary classical, minimalism | Classical | |
| bossa nova | Bossa Nova | |
| samba, pagode, samba-enredo, partido alto, samba-rock | Samba | |
| forró, baião, xote, xaxado | Forró | |
| brega, arrocha, tecnobrega, brega romântico | Brega | |
| axé | Axé | |
| sertanejo, sertanejo universitário, música caipira, moda de viola | Sertanejo | |
| mpb, tropicália, música popular brasileira, jovem guarda, choro, frevo, maracatu, seresta, bolero | MPB | |
| manguebeat | Brazilian Rock | |
| power metal, symphonic metal, melodic metal, neoclassical metal | Melodic Metal | |
| progressive metal, progressive rock, art rock, symphonic prog, canterbury scene | Progressive Rock | |
| heavy metal, thrash metal, nu metal, sludge metal, groove metal, death metal, black metal, doom metal, alternative metal, metalcore | Heavy Metal | |
| hard rock, glam metal, sleaze rock, arena rock | Hard Rock | Brazilian Rock |
| indie rock, garage rock revival, indie pop, post-punk revival, dance-punk | Indie Rock | Brazilian Rock |
| alternative rock, grunge, post-punk, britpop, shoegaze, new wave, punk rock, pop punk, emo | Alternative Rock | Brazilian Rock |
| pop rock, soft rock, power pop, adult contemporary | Pop Rock | Brazilian Pop Rock |
| classic rock, rock and roll, rockabilly, psychedelic rock, blues rock, folk rock, british invasion | Classic Rock | Brazilian Rock |
| rock | Classic Rock (by era) or Alternative Rock (1980s on) | Brazilian Rock |
| hip hop, rap, trap, boom bap, gangsta rap | Rap | |
| reggae, roots reggae, dub, dancehall, ska | Reggae | |
| blues, delta blues, chicago blues, electric blues | Blues | |
| country, americana, bluegrass, folk, singer-songwriter, indie folk, contemporary folk | Folk | |
| electronic, house, techno, trance, drum and bass, electro swing, downtempo, trip hop, edm, synth-pop, electropop | Electronic | |
| reggaeton, latin pop, salsa, cumbia, son cubano, flamenco, fado, chanson, world music, afrobeat, tango, bachata | World Music | |
| pop, dance-pop, disco, teen pop, europop | Pop | |

**No direct genre: suggest and ask.** These have no place in the 26. Suggest the closest, and offer a new genre only with the person's approval:
- soul, r&b, funk, motown → suggest Pop;
- jazz, smooth jazz, big band → suggest Bossa Nova for Brazilian jazz, otherwise ask (a new genre "Jazz" with approval);
- gospel, christian music, worship → ask;
- funk carioca, brazilian funk → ask (suggest Rap);
- children's music, comedy, spoken word, audiobooks → ask; audiobooks often belong in a separate library.

Synth-pop and electropop map to Electronic only when the artist has no stronger pop or rock tag; look at the vote counts.

## The artist's country

- **Tag:** `ARTISTCOUNTRY` (contract 4.7): ISO 3166-1 alpha-2 in uppercase, or `XW` (worldwide), `XE` (Europe).
- **Source:** the MusicBrainz artist's `country`; else the country of its `area` (a city or state resolves to its country). Nothing else.
- **Never guessed.** Not from the language of the titles, not from an old "National" folder. When MusicBrainz has nothing, the field stays absent and the artist goes to the report.
- **Same code on every track** of a track artist. In a compilation, each track carries its track artist's country.
- **Collaborations** (`A & B`): the country of the first name, when both differ; record it.
- The app shows the country on the artist page and lets the person filter by it, so a wrong code is visible: when in doubt, leave it out.
