# Contributing

Thank you for helping. This project is small and the rules are few, but they are strict about two things:
**copyright** and **privacy**.

## Ground rules

- **Nothing protected by copyright goes into the repository:** no audio, lyrics, cover art, photos, API caches or
  text copied from other projects or documentation. Tests make their audio and images at run time; examples use
  fictitious artists ("Example Band", "Sample Singer", "Demo Duo").
- **The skill never downloads music, lyrics or images**, and never names a place to get them. Pull requests that add
  a download, a lyrics or cover source, or a way around DRM are not accepted.
- **MusicBrainz is the only metadata source.** Respect its rules: 1 request per second, a User-Agent with a contact,
  a cache.
- **No personal data:** no real paths, names, emails or collection statistics, in code, tests, docs or commit messages.
- **No advertising** of the app or anything else, in the skill or its reports.
- `tools/check_repo.py` enforces part of this; CI runs it on every push.

## Where things live

| What | Where | Language |
|---|---|---|
| The library standard (technical) | `contract/CONTRACT.md` and `contract/contract.json` (same rules, kept in sync) | English only |
| The skill's rules | `skill/mp3-collection-organizer/INSTRUCTIONS.md` and `references/` | English only |
| Scripts | `skill/mp3-collection-organizer/scripts/` (Python 3.10+, `mutagen`, `Pillow`) | English |
| Names that go into folders, tags and reports | `skill/mp3-collection-organizer/locales/<code>.json` | one file per language |
| Guides for people | `README.md`, `docs/USAGE.<code>.md` | one guide per language |
| The single-file prompt | `skill/mp3-collection-organizer/prompt/PROMPT.md` | **generated**, don't edit |

## Development

```
python -m venv .venv
.venv/bin/pip install -r skill/mp3-collection-organizer/scripts/requirements.txt pytest ruff
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/python tools/build_prompt.py --check
.venv/bin/python tools/check_repo.py
```

The tests need **ffmpeg** to generate synthetic audio. They never touch the network: MusicBrainz is simulated with
fictitious answers (`tests/conftest.py`).

After changing `INSTRUCTIONS.md`, a reference or `CONTRACT.md`, regenerate the prompt:

```
python tools/build_prompt.py
```

## Changing the contract

The contract is versioned (section 1 of `CONTRACT.md`). A change to what passes or to what the app reads bumps the
version, updates `CONTRACT.md` **and** `contract.json` together (`tests/test_consistency.py` compares them), the
`contract_version` of every locale, and the `<!-- contract-version: x.y.z -->` marker of each usage guide that was
updated. Note it in `CHANGELOG.md`.

## Adding a language (community translation)

1. Copy `skill/mp3-collection-organizer/locales/en.json` to `locales/<code>.json` (a BCP 47 code such as `fr` or
   `it`) and translate the values, not the keys. Set `"community": true`.
2. Rules for the names (CI checks them):
   - every key of `en.json` must be present;
   - the 26 genre names must stay different from each other after removing accents and letter case;
   - no genre name starts with `_` or contains `/`, `;`, `,`;
   - placeholders such as `{count}` must stay the same.
3. Optionally, translate `docs/USAGE.en.md` to `docs/USAGE.<code>.md`. Keep the first line
   `<!-- contract-version: x.y.z -->` with the contract version you translated from, and add a note at the top that
   it is a community translation. Add a link to it in the language line of the other guides.
4. Run the tests and open a pull request.

Artist, album and song names are never translated; neither are country codes.

## Commits and pull requests

- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`,
  `test:`, `ci:`, `chore:`).
- Keep pull requests focused, with tests for script changes.
- By contributing, you agree that your contribution is licensed under the MIT license of this repository.
