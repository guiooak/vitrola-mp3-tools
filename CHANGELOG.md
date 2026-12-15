# Changelog

All notable changes to this repository are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/). Each release pins one version of the library contract.

## [Unreleased]

## [1.0.0] - 2026-12-14

First release. Pins library contract 1.0.0.

### Added
- **Library contract 1.0.0** (`contract/CONTRACT.md`, `contract/contract.json`): what a library must look like for
  the Vitrola Mp3 app to read all of it, format by format.
- **Mp3 Collection Organizer skill** (`skill/mp3-collection-organizer/`):
  - model-neutral core instructions (`INSTRUCTIONS.md`) and 9 references;
  - the `mco.py` command line (inventory, identify, plan, apply, artwork, lyrics, verify, report, undo), simulation by
    default, undo log, audio hash checks, MusicBrainz as the only metadata source;
  - fixed names and the 26 genres in English, Brazilian Portuguese and Spanish (`locales/`);
  - adapters for Claude, `AGENTS.md` agents, Cursor, GitHub Copilot and Gemini CLI, and `INSTALL.md`;
  - `prompt/PROMPT.md`, the whole skill in one file for chats without file access (generated).
- README in three languages and usage guides (`docs/USAGE.en.md`, `docs/USAGE.pt-BR.md`, `docs/USAGE.es.md`).
- Tests with synthetic audio only, repository checks (`tools/`) and CI.
- An end-to-end test through the command line on a synthetic collection with all 12 formats, in copy mode and in
  place, ending with an undo checked by hash.

[Unreleased]: https://github.com/guiooak/vitrola-mp3-tools/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/guiooak/vitrola-mp3-tools/releases/tag/v1.0.0
