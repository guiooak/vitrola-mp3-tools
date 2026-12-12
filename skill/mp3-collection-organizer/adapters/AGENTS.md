# Mp3 Collection Organizer (agent instructions)

When the person asks to organize, tag, rename, clean up or deduplicate their **own** music files, use the
Mp3 Collection Organizer skill.

- The skill's folder is `skill/mp3-collection-organizer/` in the vitrola-mp3-tools repository (or wherever the
  person installed it; see `INSTALL.md`).
- Read `INSTRUCTIONS.md` in that folder and follow it exactly. It is the single source of the rules; this file
  adds nothing to it.
- Read the files in `references/` when their situation comes up.
- Run the scripts from the skill's folder: `python scripts/mco.py <command> --work <work folder>`.
- Talk to the person in their language. Simulate first; write only with `--apply`, after their explicit "yes".
- Never download, search for or suggest a source for music, lyrics or images.
