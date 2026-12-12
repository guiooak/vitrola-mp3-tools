# Installing the Mp3 Collection Organizer

The skill is one folder, `skill/mp3-collection-organizer/`, plus the library contract in `contract/`. Every tool
reads the same core (`INSTRUCTIONS.md`); the files in `adapters/` only tell each tool where it is.

## 1. Get the files

Download the latest release of this repository (the "Source code (zip)" of a tagged release) and unzip it, or
clone it with git. Below, `<repo>` is that folder.

**Installing the skill folder alone** (some tools want a skills folder somewhere else): copy
`<repo>/skill/mp3-collection-organizer/` to the new place and copy `<repo>/contract/` **into** it, so it holds
`contract/contract.json`. The scripts look for the contract there first.

## 2. Requirements (only to run the scripts)

- Python 3.10 or newer.
- The packages: `python -m pip install -r scripts/requirements.txt` (from the skill's folder): `mutagen` and `Pillow`.
- Optional: `ffmpeg`, only for the `--convert` option.

Your agent will offer the install command; it doesn't install anything without asking.

## 3. Your tool

| Tool | What to do |
|---|---|
| **Claude Code** | Copy the skill folder (with `contract/` inside, see above) to `~/.claude/skills/mp3-collection-organizer/`, then copy `adapters/claude/SKILL.md` to the root of that folder. |
| **Claude apps** (skills enabled) | Make a zip of the skill folder with `contract/` inside and `adapters/claude/SKILL.md` at its root, and add it as a skill in the app's settings. Running the scripts needs code execution. |
| **Codex, Jules, Amp and other agents that read `AGENTS.md`** | Open `<repo>` as the workspace and copy `adapters/AGENTS.md` to its root (or add its lines to your own `AGENTS.md`). |
| **Cursor** | Open `<repo>` as the workspace and copy `adapters/cursor/mp3-collection-organizer.mdc` to `.cursor/rules/`. |
| **GitHub Copilot** (agent mode) | Open `<repo>` as the workspace and copy `adapters/copilot-instructions.md` to `.github/copilot-instructions.md`. |
| **Gemini CLI** | Open `<repo>` as the workspace and copy `adapters/GEMINI.md` to its root. |
| **A chat without file access** (ChatGPT, Gemini, Claude or any other) | Paste or attach `prompt/PROMPT.md`. The chat can explain the standard, review listings you paste and help choose genres, but can't change your files. |

## 4. First run

Ask your agent, in your language, something like: "Organize my music in `/path/to/music` into a new library in
`/path/to/library`". It will ask for a contact for MusicBrainz, simulate everything, and show you the plan before
writing anything. The usage guides in `docs/` walk through it step by step.
