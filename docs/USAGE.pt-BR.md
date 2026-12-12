<!-- contract-version: 1.0.0 -->
# Mp3 Collection Organizer: guia de uso

**Idiomas:** [English](USAGE.en.md) · Português (Brasil) · [Español](USAGE.es.md)

O Mp3 Collection Organizer é uma skill de IA gratuita (licença MIT) que organiza os arquivos de música que você já
tem numa biblioteca bem arrumada. Você conversa com um agente de IA no seu idioma; o agente segue as instruções da
skill e roda os scripts dela no seu computador.

Este guia segue a versão 1.0.0 do [contrato da biblioteca](../contract/CONTRACT.md) (especificação técnica, em inglês).

## Sumário

1. [O que ela faz, e o que não faz](#1-o-que-ela-faz-e-o-que-não-faz)
2. [Instalação](#2-instalação)
3. [Primeiro uso, passo a passo](#3-primeiro-uso-passo-a-passo)
4. [Segurança](#4-segurança)
5. [Como a sua biblioteca vai ficar](#5-como-a-sua-biblioteca-vai-ficar)
6. [Perguntas frequentes](#6-perguntas-frequentes)
7. [Créditos](#7-créditos)

---

## 1. O que ela faz, e o que não faz

**Ela:**
- lê todos os arquivos nos formatos que o app Vitrola Mp3 aceita: MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus, WAV,
  MKA, AMR e 3GP, e encontra problemas (arquivo vazio, um `.zip` com nome `.mp3`, cabeçalho danificado, texto
  embaralhado);
- identifica artistas, álbuns, faixas, anos e o país do artista no [MusicBrainz](https://musicbrainz.org);
- coloca cada arquivo numa pasta por gênero, artista e álbum, com um nome claro;
- grava as tags completas (título, artista, artista do álbum, álbum, ano, número da faixa e do disco, gênero, país
  do artista);
- cria um `cover.jpg` em cada álbum e um `folder.jpg` em cada artista **a partir das imagens que você já tem**;
- mantém os seus arquivos de letra (`.lrc`, `.txt`) ao lado das músicas, em UTF-8;
- encontra músicas repetidas e propõe qual cópia manter;
- escreve um relatório de tudo o que fez, no seu idioma.

**Ela não:**
- **baixa músicas, letras nem imagens**, nem diz onde conseguir. Ela trabalha só com os arquivos que você já tem e
  é feita para músicas que você **possui legalmente**;
- mexe em arquivos protegidos por DRM (eles ficam como estão e aparecem no relatório);
- apaga nada de vez: o que sai vai para a lixeira do sistema;
- envia os nomes dos seus arquivos ou pastas para lugar nenhum, além das buscas que precisa fazer no MusicBrainz;
- faz propaganda de nada.

---

## 2. Instalação

### 2.1 Pegue os arquivos

Baixe a versão mais recente do repositório (o "Source code (zip)" da
[release](https://github.com/guiooak/vitrola-mp3-tools/releases) mais nova) e descompacte, ou clone com o git.

### 2.2 Requisitos

Para rodar os scripts, o computador precisa de:
- **Python 3.10 ou mais novo** ([python.org](https://www.python.org/downloads/));
- dois pacotes Python, `mutagen` e `Pillow`. Na pasta `skill/mp3-collection-organizer/`:
  ```
  python -m pip install -r scripts/requirements.txt
  ```
- opcional: **ffmpeg**, só se você quiser converter formatos que o app não aceita.

O agente oferece instalar o que faltar; ele não instala nada sem perguntar.

### 2.3 A sua ferramenta

| Ferramenta | O que fazer |
|---|---|
| **Claude Code** | Copie a pasta `skill/mp3-collection-organizer/` para `~/.claude/skills/mp3-collection-organizer/`, copie para dentro dela a pasta `contract/` do repositório, e copie `adapters/claude/SKILL.md` para a raiz dela. |
| **Apps do Claude** (com skills e execução de código) | Faça um zip de `skill/mp3-collection-organizer/` com `contract/` dentro e `adapters/claude/SKILL.md` na raiz, e adicione como skill nas configurações do app. |
| **Codex, Jules, Amp** e outros agentes que leem `AGENTS.md` | Abra a pasta do repositório como espaço de trabalho e copie `skill/mp3-collection-organizer/adapters/AGENTS.md` para a raiz dela. |
| **Cursor** | Abra a pasta do repositório e copie `adapters/cursor/mp3-collection-organizer.mdc` para `.cursor/rules/`. |
| **GitHub Copilot** (modo agente) | Abra a pasta do repositório e copie `adapters/copilot-instructions.md` para `.github/copilot-instructions.md`. |
| **Gemini CLI** | Abra a pasta do repositório e copie `adapters/GEMINI.md` para a raiz dela. |
| **ChatGPT, Gemini, Claude ou outro chat sem acesso a arquivos** | Anexe ou cole o [`prompt/PROMPT.md`](../skill/mp3-collection-organizer/prompt/PROMPT.md). O chat consegue explicar o padrão, revisar listas que você colar e ajudar a escolher gêneros, mas não consegue mudar os seus arquivos. |

Mais detalhes no [`INSTALL.md`](../skill/mp3-collection-organizer/INSTALL.md) (em inglês).

---

## 3. Primeiro uso, passo a passo

1. **Faça um backup antes**, se puder. Por padrão a skill nunca altera os originais, mas um backup é sempre uma boa ideia.
2. **Peça ao agente**, em português mesmo, algo como:
   > Organize as minhas músicas de `/caminho/das/musicas` numa biblioteca nova em `/caminho/da/biblioteca`.
3. **Responda às perguntas.** Ele vai pedir:
   - um **contato para o MusicBrainz** (um e-mail ou uma página web). Ele vai só para o MusicBrainz, que pede que
     todo programa se identifique. Sem contato, a skill funciona, mas mais devagar;
   - opcionalmente, uma pasta com as suas imagens de capa, e se você quer converter formatos que o app não aceita.
4. **Veja o que foi encontrado.** Depois do inventário, o agente conta quantos arquivos há, em quais formatos, e
   quais problemas precisam de uma decisão (por exemplo, arquivos com DRM ou formatos que o app não lê).
5. **Revise o plano.** O agente mostra um resumo: álbuns, artistas, gêneros, repetidas, o que vai ser renomeado. Ele
   também lista os **artistas com gênero incerto**, para você escolher. O plano completo está no `plan.csv`, na
   pasta de trabalho; dá para abrir em qualquer planilha.
6. **Diga "sim"** quando o plano estiver certo. Só então o agente grava a biblioteca nova.
7. **Confira as capas.** O agente gera uma folha de contato (`contact-sheet.jpg`) com as capas novas, para você
   recusar alguma errada ou genérica antes de gravar.
8. **Leia o relatório.** O `report.md` na pasta de trabalho diz o que foi feito, o que ainda falta (álbuns sem capa,
   faixas sem ano) e como desfazer.
9. **Abra a biblioteca nova** no seu player. No Vitrola Mp3, escolha a pasta da biblioteca (a que tem as pastas de
   gênero dentro).

A **pasta de trabalho** guarda o plano, o cache, os logs e o backup das tags. Ela tem de ficar **fora** da
biblioteca, porque o app lê todas as subpastas da biblioteca.

---

## 4. Segurança

- **Simulação primeiro.** Todo passo que muda alguma coisa só mostra o que faria, até você dizer "sim".
- **Os originais ficam como estão.** Por padrão a skill grava uma biblioteca **nova** e não mexe na pasta original.
  Organizar "no lugar" só acontece se você pedir, e aí as tags antigas são copiadas antes.
- **Tudo pode ser desfeito.** Cada mudança fica registrada; o agente desfaz tudo e confere cada arquivo pela
  impressão digital do áudio (hash).
- **O áudio nunca muda.** Só mudam tags, nomes e pastas. A skill confere que o áudio de cada arquivo é exatamente o
  mesmo antes e depois.
- **Nada é apagado de vez.** Repetidas e originais que você não quer mais vão para a lixeira do sistema, só depois
  do seu "sim". Você esvazia a lixeira quando quiser.
- **Os seus dados ficam com você.** Só as buscas que o MusicBrainz precisa saem do seu computador.

---

## 5. Como a sua biblioteca vai ficar

### 5.1 Pastas e nomes

```
Biblioteca/
  Rock Clássico/
    Example Band/
      folder.jpg                             ← a imagem do artista
      (1998) First Album/
        cover.jpg                            ← a capa do álbum
        Example Band - 01 - Opening Song.mp3
        Example Band - 01 - Opening Song.lrc ← o seu arquivo de letra, se você tinha
        Example Band - 02 - Second Song.mp3
      (2003) Double Album/
        cover.jpg
        Example Band - 1-01 - Side One.flac  ← disco 1, faixa 01
        Example Band - 2-01 - Side Three.flac
    Vários Artistas/
      Summer Hits/
        cover.jpg
        Sample Singer - 01 - Hot Day.mp3
        Demo Duo - 02 - Cold Night.mp3
  Folk/
    Sample Singer/
      ...
```

- Primeiro o **gênero**, depois o **artista**, depois o **álbum**: `<Gênero>/<Artista>/(<Ano>) <Álbum>/`.
- O ano é o do **primeiro lançamento** do álbum. Sem ano conhecido, a pasta é só `<Álbum>`.
- Cada arquivo se chama `<Artista> - <Número> - <Título>.<extensão>`. Um álbum de vários discos fica numa pasta só,
  e o disco vai no nome (`1-01`, `2-01`).
- Coletâneas de vários artistas vão para **Vários Artistas**, dentro do gênero da maioria das faixas.
- Faixas soltas, sem álbum, vão para uma pasta de álbum chamada **Avulsas**.
- Scans do encarte (contracapa, páginas internas) vão para a subpasta **Encarte** do álbum.
- Caracteres que não funcionam em todo sistema são trocados: `/` vira `-`, `: ` vira ` - `, e `? " * < > |` são
  removidos.

### 5.2 Gêneros

Cada artista fica em **um** gênero, de uma lista fixa de 26. A tag de gênero de cada arquivo é exatamente o nome da
pasta de gênero, então o app mostra o mesmo gênero de qualquer jeito.

| Gênero | O que entra |
|---|---|
| Rock Clássico | Rock dos anos 1950 a 1970 e seus nomes centrais, incluindo as carreiras solo |
| Hard Rock | Rock pesado, guiado por riffs, que não é metal |
| Heavy Metal | Metal tradicional, thrash, nu metal, sludge |
| Metal Melódico | Power metal e metal sinfônico |
| Rock Progressivo | Rock progressivo clássico e metal progressivo |
| Rock Alternativo | Rock alternativo, grunge, pós-punk e britpop (anos 1980 a 2000) |
| Indie Rock | Indie e garage rock dos anos 2000 em diante |
| Pop Rock | Rock melódico, de rádio, de fora do Brasil |
| Rock Brasileiro | Rock brasileiro, do mais cru ao manguebeat |
| Pop Rock Brasileiro | Rock brasileiro melódico, de rádio |
| Pop | Pop de qualquer país sem a guitarra no centro |
| MPB | Música popular brasileira, incluindo os cantautores nordestinos |
| Bossa Nova | Bossa nova |
| Samba | Samba e pagode |
| Forró | Forró |
| Brega | Brega, arrocha e seresta de teclado ("teclados") |
| Axé | Axé |
| Sertanejo | Sertanejo e música caipira |
| Rap | Rap e hip hop |
| Folk | Folk e cantautores acústicos (a música country também entra aqui) |
| Eletrônica | Música eletrônica, incluindo electro swing |
| Blues | Blues |
| Reggae | Reggae |
| Música do Mundo | Música regional de outros países (reggaeton e outros pops latinos também entram aqui) |
| Clássica | Música clássica, violão clássico, quartetos de cordas |
| Trilha Sonora | Trilhas sonoras de jogos, filmes e séries |

- A skill escolhe o gênero pelo MusicBrainz e pelas definições acima. Quando não tem certeza, **ela pergunta a você**.
- Você pode dar as suas próprias escolhas (uma lista de linhas `artista;gênero`), e elas sempre valem.
- Um gênero novo, fora da lista, só é criado se nenhum servir, e só com o seu ok.
- O Vitrola Mp3 esconde gêneros com menos de 3 músicas; o relatório avisa e sugere para onde movê-las.

### 5.3 Nomes no seu idioma

Os gêneros e os nomes fixos vão para as pastas e tags **no seu idioma**. Em português: "Vários Artistas", "Avulsas",
"Coletânea", "Não Identificada" (faixa que não deu para identificar) e "Encarte". Inglês e espanhol têm os seus
próprios nomes (veja os outros guias). Para outro idioma, o agente traduz e mostra os nomes para você aprovar. Os
nomes ficam salvos na biblioteca (`.vitrola-organizer.json`), para ela nunca misturar dois idiomas. Nomes de
artista, álbum e música **nunca** são traduzidos.

### 5.4 Capas e imagens de artista

- Cada álbum recebe um `cover.jpg` (de até 500 px), feito da imagem que já está na pasta ou da capa embutida nos
  arquivos. A mesma capa é embutida nas faixas que não a têm.
- Cada artista recebe um `folder.jpg`: a capa do álbum dele, ou um mosaico 2×2 com as capas dos álbuns.
- Você pode dar as suas próprias imagens, uma por álbum ou artista, ou uma pasta com elas.
- Imagens genéricas (logo de site, aviso de "sem capa", um quadrado preto) são recusadas.
- **Nada é baixado.** Um álbum sem nenhuma imagem fica sem capa, e o relatório o lista para você providenciar.

### 5.5 Letras

- Os seus arquivos de letra ganham o mesmo nome da música (`.lrc` para letra sincronizada, `.txt` para texto
  simples) e são convertidos para UTF-8, para os acentos aparecerem certos.
- Se duas letras diferentes ficarem com o mesmo nome, a segunda recebe ` (letra 2)`.
- As letras embutidas nos arquivos de áudio são mantidas. **A skill nunca busca letras.**

### 5.6 Formatos

| Formatos | Tags |
|---|---|
| MP3, M4A, M4B, AAC em MP4, FLAC, OGG, OGA, Opus | Gravadas por completo |
| WAV | Gravadas, mas nem todo player as lê |
| MKA, AMR, 3GP, AAC cru | Sem gravação confiável: o arquivo vai para a pasta certa com o nome certo, e o relatório o lista. A conversão para MP3 é oferecida, só se você quiser. |
| WMA, AIFF, APE e outros que o app não toca | Ficam de fora e são listados. A conversão para MP3 é oferecida, só se você quiser. |

---

## 6. Perguntas frequentes

**Preciso do app Vitrola Mp3?**
Não. A biblioteca funciona em qualquer player que leia pastas e tags padrão. A skill é gratuita e independente.

**Funciona sem internet?**
A leitura dos arquivos, as capas, as letras e as conferências funcionam sem internet. Identificar artistas, anos e
países precisa do MusicBrainz; depois que os dados estão no cache do seu computador, não precisam mais da internet.

**Por que ela pede o meu e-mail?**
O MusicBrainz pede que todo programa se identifique com um contato, para poderem falar com quem roda o programa se
algo der errado. O seu e-mail vai só para o MusicBrainz. Você pode dar uma página web, ou nada (fica mais lento).

**Está lento. Por quê?**
O MusicBrainz permite uma consulta por segundo. Uma coleção grande demora na primeira vez; os resultados ficam
guardados no seu computador, então as próximas vezes são rápidas.

**Ela consegue as letras ou capas que faltam?**
Não. Letras e capas têm direitos autorais, então a skill só organiza as que você já tem. O relatório lista o que
falta.

**Já tenho uma biblioteca organizada. Posso juntar músicas novas a ela?**
Pode. Diga ao agente que as músicas novas vão para a sua biblioteca existente; ele compara os arquivos novos com
os que você já tem e pergunta antes de substituir qualquer coisa.

**Posso mudar o gênero que a skill escolheu?**
Pode. Antes de gravar, é só dizer ao agente, ou dar uma lista de linhas `artista;gênero`. Depois de gravar, peça ao
agente: ele planeja a mudança da pasta do artista e das tags de gênero, e pergunta antes de gravar.

**Como desfaço?**
Peça ao agente para desfazer. Ele reverte cada mudança registrada, da mais nova para a mais antiga, e confere cada
arquivo.

**E os arquivos com DRM?**
Ficam exatamente como estão, e o relatório os lista. A skill não tenta contornar o DRM.

---

## 7. Créditos

- Metadados do [MusicBrainz](https://musicbrainz.org), da [MetaBrainz Foundation](https://metabrainz.org). Os dados
  centrais são de domínio público (CC0); gêneros e tags estão sob
  [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/deed.pt_BR). A skill os usa para a sua
  biblioteca pessoal, sem fins comerciais. Se o MusicBrainz ajuda você, considere [apoiá-lo](https://metabrainz.org/donate).
- Os scripts usam o [mutagen](https://github.com/quodlibet/mutagen) e o [Pillow](https://python-pillow.org),
  instalados pelo pip. Veja o [`NOTICE`](../NOTICE).
- O Mp3 Collection Organizer é software livre, sob a [licença MIT](../LICENSE).
