<!-- contract-version: 1.0.0 -->
# Mp3 Collection Organizer: guía de uso

**Idiomas:** [English](USAGE.en.md) · [Português (Brasil)](USAGE.pt-BR.md) · Español

Mp3 Collection Organizer es una skill de IA gratuita (licencia MIT) que organiza los archivos de música que ya
tienes en una biblioteca ordenada. Hablas con un agente de IA en tu idioma; el agente sigue las instrucciones de la
skill y ejecuta sus scripts en tu computadora.

Esta guía sigue la versión 1.0.0 del [contrato de la biblioteca](../contract/CONTRACT.md) (especificación técnica,
en inglés).

## Contenido

1. [Qué hace y qué no hace](#1-qué-hace-y-qué-no-hace)
2. [Instalación](#2-instalación)
3. [Primer uso, paso a paso](#3-primer-uso-paso-a-paso)
4. [Seguridad](#4-seguridad)
5. [Cómo quedará tu biblioteca](#5-cómo-quedará-tu-biblioteca)
6. [Preguntas frecuentes](#6-preguntas-frecuentes)
7. [Créditos](#7-créditos)

---

## 1. Qué hace y qué no hace

**Hace:**
- lee todos los archivos en los formatos que acepta la app Vitrola Mp3: MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus,
  WAV, MKA, AMR y 3GP, y encuentra problemas (archivos vacíos, un `.zip` con nombre `.mp3`, cabeceras dañadas,
  texto ilegible);
- identifica artistas, álbumes, pistas, años y el país del artista en [MusicBrainz](https://musicbrainz.org);
- pone cada archivo en una carpeta por género, artista y álbum, con un nombre claro;
- escribe las etiquetas completas (título, artista, artista del álbum, álbum, año, número de pista y de disco,
  género, país del artista);
- crea un `cover.jpg` en cada álbum y un `folder.jpg` en cada artista **a partir de las imágenes que ya tienes**;
- mantiene tus archivos de letras (`.lrc`, `.txt`) junto a sus canciones, en UTF-8;
- encuentra canciones repetidas y propone qué copia conservar;
- escribe un informe de todo lo que hizo, en tu idioma.

**No:**
- **descarga música, letras ni imágenes**, ni dice dónde conseguirlas. Trabaja solo con los archivos que ya tienes
  y está hecha para música que **posees legalmente**;
- toca archivos protegidos con DRM (se quedan como están y aparecen en el informe);
- borra nada definitivamente: lo que se quita va a la papelera del sistema;
- envía los nombres de tus archivos o carpetas a ningún sitio, salvo las búsquedas que necesita hacer en MusicBrainz;
- hace publicidad de nada.

---

## 2. Instalación

### 2.1 Consigue los archivos

Descarga la versión más reciente del repositorio (el "Source code (zip)" del
[release](https://github.com/guiooak/vitrola-mp3-tools/releases) más nuevo) y descomprímelo, o clónalo con git.

### 2.2 Requisitos

Para ejecutar los scripts, tu computadora necesita:
- **Python 3.10 o más nuevo** ([python.org](https://www.python.org/downloads/));
- dos paquetes de Python, `mutagen` y `Pillow`. Desde la carpeta `skill/mp3-collection-organizer/`:
  ```
  python -m pip install -r scripts/requirements.txt
  ```
- opcional: **ffmpeg**, solo si quieres convertir formatos que la app no acepta.

El agente te ofrecerá instalar lo que falte; no instala nada sin preguntar.

### 2.3 Tu herramienta

| Herramienta | Qué hacer |
|---|---|
| **Claude Code** | Copia la carpeta `skill/mp3-collection-organizer/` a `~/.claude/skills/mp3-collection-organizer/`, copia dentro de ella la carpeta `contract/` del repositorio, y copia `adapters/claude/SKILL.md` a su raíz. |
| **Apps de Claude** (con skills y ejecución de código) | Haz un zip de `skill/mp3-collection-organizer/` con `contract/` dentro y `adapters/claude/SKILL.md` en la raíz, y agrégalo como skill en la configuración de la app. |
| **Codex, Jules, Amp** y otros agentes que leen `AGENTS.md` | Abre la carpeta del repositorio como espacio de trabajo y copia `skill/mp3-collection-organizer/adapters/AGENTS.md` a su raíz. |
| **Cursor** | Abre la carpeta del repositorio y copia `adapters/cursor/mp3-collection-organizer.mdc` a `.cursor/rules/`. |
| **GitHub Copilot** (modo agente) | Abre la carpeta del repositorio y copia `adapters/copilot-instructions.md` a `.github/copilot-instructions.md`. |
| **Gemini CLI** | Abre la carpeta del repositorio y copia `adapters/GEMINI.md` a su raíz. |
| **ChatGPT, Gemini, Claude u otro chat sin acceso a archivos** | Adjunta o pega [`prompt/PROMPT.md`](../skill/mp3-collection-organizer/prompt/PROMPT.md). El chat puede explicar el estándar, revisar listas que pegues y ayudar a elegir géneros, pero no puede cambiar tus archivos. |

Más detalles en [`INSTALL.md`](../skill/mp3-collection-organizer/INSTALL.md) (en inglés).

---

## 3. Primer uso, paso a paso

1. **Haz una copia de seguridad antes**, si puedes. Por defecto la skill nunca cambia tus originales, pero una copia
   siempre es buena idea.
2. **Pídele al agente**, en español, algo como:
   > Organiza mi música de `/ruta/de/la/musica` en una biblioteca nueva en `/ruta/de/la/biblioteca`.
3. **Responde sus preguntas.** Te pedirá:
   - un **contacto para MusicBrainz** (un correo o una página web). Se envía solo a MusicBrainz, que pide que todo
     programa se identifique. Sin contacto, la skill funciona, pero más lento;
   - opcionalmente, una carpeta con tus imágenes de portada, y si quieres convertir formatos que la app no acepta.
4. **Mira lo que encontró.** Después del inventario, el agente te dice cuántos archivos hay, en qué formatos, y qué
   problemas necesitan una decisión (por ejemplo, archivos con DRM o formatos que la app no lee).
5. **Revisa el plan.** El agente muestra un resumen: álbumes, artistas, géneros, repetidas, qué se va a renombrar.
   También enumera los **artistas con género dudoso**, para que elijas. El plan completo está en `plan.csv`, en la
   carpeta de trabajo; puedes abrirlo en cualquier hoja de cálculo.
6. **Di "sí"** cuando el plan esté bien. Solo entonces el agente escribe la biblioteca nueva.
7. **Revisa las portadas.** El agente crea una hoja de contactos (`contact-sheet.jpg`) con las portadas nuevas, para
   que rechaces alguna equivocada o genérica antes de escribirla.
8. **Lee el informe.** `report.md` en la carpeta de trabajo dice qué se hizo, qué falta todavía (álbumes sin
   portada, pistas sin año) y cómo deshacerlo.
9. **Abre la biblioteca nueva** en tu reproductor. En Vitrola Mp3, elige la carpeta de la biblioteca (la que tiene
   las carpetas de género dentro).

La **carpeta de trabajo** guarda el plan, la caché, los registros y la copia de las etiquetas. Debe estar **fuera**
de la biblioteca, porque la app lee todas las subcarpetas de la biblioteca.

---

## 4. Seguridad

- **Primero se simula.** Cada paso que cambia algo solo muestra lo que haría, hasta que digas "sí".
- **Tus originales se quedan como están.** Por defecto la skill escribe una biblioteca **nueva** y no toca tu carpeta
  original. Organizar "en el sitio" solo ocurre si lo pides, y entonces las etiquetas antiguas se copian antes.
- **Todo se puede deshacer.** Cada cambio queda registrado; el agente puede deshacerlo todo y comprueba cada archivo
  por la huella de su audio (hash).
- **El audio nunca cambia.** Solo cambian etiquetas, nombres y carpetas. La skill comprueba que el audio de cada
  archivo es exactamente el mismo antes y después.
- **Nunca se borra nada definitivamente.** Las repetidas y los originales que ya no quieres van a la papelera del
  sistema, solo después de tu "sí". Tú vacías la papelera cuando quieras.
- **Tus datos se quedan contigo.** Solo salen de tu computadora las búsquedas que MusicBrainz necesita.

---

## 5. Cómo quedará tu biblioteca

### 5.1 Carpetas y nombres

```
Biblioteca/
  Rock Clásico/
    Example Band/
      folder.jpg                             ← la imagen del artista
      (1998) First Album/
        cover.jpg                            ← la portada del álbum
        Example Band - 01 - Opening Song.mp3
        Example Band - 01 - Opening Song.lrc ← tu archivo de letra, si lo tenías
        Example Band - 02 - Second Song.mp3
      (2003) Double Album/
        cover.jpg
        Example Band - 1-01 - Side One.flac  ← disco 1, pista 01
        Example Band - 2-01 - Side Three.flac
    Varios Artistas/
      Summer Hits/
        cover.jpg
        Sample Singer - 01 - Hot Day.mp3
        Demo Duo - 02 - Cold Night.mp3
  Folk/
    Sample Singer/
      ...
```

- Primero el **género**, luego el **artista**, luego el **álbum**: `<Género>/<Artista>/(<Año>) <Álbum>/`.
- El año es el del **primer lanzamiento** del álbum. Sin año conocido, la carpeta es solo `<Álbum>`.
- Cada archivo se llama `<Artista> - <Número> - <Título>.<extensión>`. Un álbum de varios discos queda en una sola
  carpeta, y el disco va en el nombre (`1-01`, `2-01`).
- Las recopilaciones de varios artistas van a **Varios Artistas**, dentro del género de la mayoría de sus pistas.
- Las pistas sueltas, sin álbum, van a una carpeta de álbum llamada **Canciones Sueltas**.
- Los escaneos del libreto (contraportada, páginas interiores) van a la subcarpeta **Encarte** del álbum.
- Los caracteres que no funcionan en todos los sistemas se reemplazan: `/` pasa a `-`, `: ` pasa a ` - `, y
  `? " * < > |` se eliminan.

### 5.2 Géneros

Cada artista va a **un** género, de una lista fija de 26. La etiqueta de género de cada archivo es exactamente el
nombre de su carpeta de género, así la app muestra el mismo género de las dos maneras.

| Género | Qué entra |
|---|---|
| Rock Clásico | Rock de los años 1950 a 1970 y sus nombres centrales, incluidas las carreras solistas |
| Hard Rock | Rock pesado, basado en riffs, que no es metal |
| Heavy Metal | Metal tradicional, thrash, nu metal, sludge |
| Metal Melódico | Power metal y metal sinfónico |
| Rock Progresivo | Rock progresivo clásico y metal progresivo |
| Rock Alternativo | Rock alternativo, grunge, post-punk y britpop (años 1980 a 2000) |
| Indie Rock | Indie y garage rock desde los años 2000 |
| Pop Rock | Rock melódico, de radio, de fuera de Brasil |
| Rock Brasileño | Rock brasileño, del más crudo al manguebeat |
| Pop Rock Brasileño | Rock brasileño melódico, de radio |
| Pop | Pop de cualquier país sin la guitarra en el centro |
| MPB | Música popular brasileña (MPB), incluidos los cantautores del Nordeste |
| Bossa Nova | Bossa nova |
| Samba | Samba y pagode |
| Forró | Forró |
| Brega | Brega, arrocha y seresta de teclado ("teclados") |
| Axé | Axé |
| Sertanejo | Sertanejo y música caipira |
| Rap | Rap y hip hop |
| Folk | Folk y cantautores acústicos (la música country también va aquí) |
| Electrónica | Música electrónica, incluido el electro swing |
| Blues | Blues |
| Reggae | Reggae |
| Música del Mundo | Música regional de otros países (el reggaetón y otros pop latinos también van aquí) |
| Clásica | Música clásica, guitarra clásica, cuartetos de cuerda |
| Banda Sonora | Bandas sonoras de videojuegos, películas y series |

- La skill elige el género con MusicBrainz y las definiciones de arriba. Cuando no está segura, **te pregunta**.
- Puedes darle tus propias elecciones (una lista de líneas `artista;género`) y siempre ganan.
- Un género nuevo, fuera de la lista, solo se crea si ninguno sirve, y solo con tu visto bueno.
- Vitrola Mp3 oculta los géneros con menos de 3 canciones; el informe te avisa y sugiere a dónde moverlas.

### 5.3 Nombres en tu idioma

Los géneros y los nombres fijos van a las carpetas y etiquetas **en tu idioma**. En español: "Varios Artistas",
"Canciones Sueltas", "Recopilación", "No Identificada" (una pista que no se pudo identificar) y "Encarte". El inglés
y el portugués tienen sus propios nombres (mira las otras guías). Para otro idioma, el agente los traduce y te los
muestra para que los apruebes. Los nombres se guardan en la biblioteca (`.vitrola-organizer.json`), así una
biblioteca nunca mezcla dos idiomas. Los nombres de artistas, álbumes y canciones **nunca** se traducen.

### 5.4 Portadas e imágenes de artista

- Cada álbum recibe un `cover.jpg` (de hasta 500 px), hecho con la imagen que ya está en su carpeta o con la portada
  incrustada en sus archivos. La misma portada se incrusta en las pistas que no la tienen.
- Cada artista recibe un `folder.jpg`: la portada de su álbum, o un mosaico 2×2 con las portadas de sus álbumes.
- Puedes dar tus propias imágenes, una por álbum o artista, o una carpeta con ellas.
- Las imágenes genéricas (el logo de un sitio, un aviso de "sin portada", un cuadrado negro) se rechazan.
- **No se descarga nada.** Un álbum sin ninguna imagen se queda sin portada, y el informe lo enumera para que la añadas.

### 5.5 Letras

- Tus archivos de letras reciben el mismo nombre que su canción (`.lrc` para letras sincronizadas, `.txt` para texto
  simple) y se convierten a UTF-8, para que los acentos se vean bien.
- Si dos letras distintas quedaran con el mismo nombre, la segunda recibe ` (letra 2)`.
- Las letras incrustadas en los archivos de audio se conservan. **La skill nunca busca letras.**

### 5.6 Formatos

| Formatos | Etiquetas |
|---|---|
| MP3, M4A, M4B, AAC en MP4, FLAC, OGG, OGA, Opus | Se escriben completas |
| WAV | Se escriben, pero no todos los reproductores las leen |
| MKA, AMR, 3GP, AAC sin contenedor | Sin escritura fiable: el archivo va a la carpeta correcta con el nombre correcto, y el informe lo enumera. Se ofrece convertirlo a MP3, solo si quieres. |
| WMA, AIFF, APE y otros que la app no reproduce | Se quedan fuera y se enumeran. Se ofrece convertirlos a MP3, solo si quieres. |

---

## 6. Preguntas frecuentes

**¿Necesito la app Vitrola Mp3?**
No. La biblioteca funciona con cualquier reproductor que lea carpetas y etiquetas estándar. La skill es gratuita e
independiente.

**¿Funciona sin internet?**
La lectura de los archivos, las portadas, las letras y las comprobaciones funcionan sin internet. Identificar
artistas, años y países necesita MusicBrainz; cuando los datos ya están en la caché de tu computadora, no vuelven a
necesitar internet.

**¿Por qué pide mi correo?**
MusicBrainz pide que todo programa se identifique con un contacto, para poder avisar a quien lo usa si algo sale mal.
Tu correo se envía solo a MusicBrainz. Puedes dar una página web, o nada (va más lento).

**Va lento. ¿Por qué?**
MusicBrainz permite una consulta por segundo. Una colección grande tarda la primera vez; los resultados se guardan
en tu computadora, así que las siguientes veces son rápidas.

**¿Puede conseguir las letras o portadas que faltan?**
No. Las letras y las portadas tienen derechos de autor, así que la skill solo organiza las que ya tienes. El informe
enumera lo que falta.

**Ya tengo una biblioteca organizada. ¿Puedo añadirle música nueva?**
Sí. Dile al agente que la música nueva va a tu biblioteca existente; compara los archivos nuevos con los que ya
tienes y pregunta antes de reemplazar nada.

**¿Puedo cambiar el género que eligió la skill?**
Sí. Antes de escribir, díselo al agente, o dale una lista de líneas `artista;género`. Después de escribir, pídeselo
al agente: planifica el cambio de la carpeta del artista y de las etiquetas de género, y te pregunta antes de escribir.

**¿Cómo deshago?**
Pídele al agente que deshaga. Revierte cada cambio registrado, del más nuevo al más antiguo, y comprueba cada archivo.

**¿Y los archivos con DRM?**
Se quedan exactamente como están y el informe los enumera. La skill no intenta saltarse el DRM.

---

## 7. Créditos

- Metadatos de [MusicBrainz](https://musicbrainz.org), de la [MetaBrainz Foundation](https://metabrainz.org). Los
  datos centrales son de dominio público (CC0); los géneros y etiquetas están bajo
  [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/deed.es). La skill los usa para tu biblioteca
  personal, sin fines comerciales. Si MusicBrainz te ayuda, considera [apoyarlo](https://metabrainz.org/donate).
- Los scripts usan [mutagen](https://github.com/quodlibet/mutagen) y [Pillow](https://python-pillow.org),
  instalados con pip. Consulta el [`NOTICE`](../NOTICE).
- Mp3 Collection Organizer es software libre, bajo la [licencia MIT](../LICENSE).
