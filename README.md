# Broom: safe disk cleanup skill for Claude Code, Codex and other AI coding agents

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-d97757.svg)](https://code.claude.com/docs/en/skills)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#does-it-work-on-macos-and-linux)

Broom finds the junk files, caches and old builds that fill your disk, checks that each one really is junk, and moves it to a folder on your Desktop. It works on one project folder or on the whole computer. **It never deletes a file.** Every move is logged with its reason, and one command puts everything back.

Broom is an Agent Skill: a `SKILL.md` file plus a few small Python scripts. In Claude Code, Codex or any agent that reads skills, saying "broom" or "free up disk space" runs the whole cleanup. Without an agent, the scripts work as a plain command line tool.

## Why

AI coding agents download asset packs, unpack archives, render test frames, run builds and fill caches. After a few weeks a project can weigh 40 GB, and nobody remembers which files are safe to remove. Cleaning by guesswork is how people lose a build, a backup or a week of work.

Broom does the slow, careful version:

1. It reads the project first: the README, handoff and TODO notes, build files, `.gitignore`, `git status`, and any jobs that are running or paused.
2. It checks every candidate against your docs and scripts. Some things stay even though they look like junk: a backup folder that a script still reads, a build folder that holds the only copy of an export template, a screenshot your notes link to.
3. Proven junk goes to `Desktop/Broom/Trash`.
4. Anything it is not sure about goes to `Desktop/Broom/Maybe trash` for you to review.
5. You empty those folders yourself, when you are ready.

The check in step 2 exists because of a real mistake. An early version moved a build folder that held the only copy of a game's release export template. Nothing was lost, because Broom only moves files, and the folder went back to its original path from the manifest. Since then, every candidate is searched for in the project's notes and scripts before it moves.

## What it cleans

- Archives you already extracted (`.zip`, `.tar.gz`, `.unitypackage`), after checking that every file inside exists unpacked with the same name and size.
- Build output that a build command can recreate: `dist`, `build`, `out`, `target`, `obj`, `bin`, `.next`.
- Dependency folders such as `node_modules` and `.venv`, in projects you no longer work on.
- Tool caches: `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.parcel-cache`, `.turbo`, `.gradle`, shader caches from test runs, Blender `*.blend1` backups.
- Old test output: screenshots, render frames, probe runs and logs from finished tasks.
- Duplicates with the same name and size. The copy that something references stays.
- Crash dumps, `*.stackdump`, `Thumbs.db` and `.DS_Store` files.

Heavy engine caches (Unity `Library`, Unreal `DerivedDataCache` and `Intermediate`, Godot `.godot`) only go to Maybe trash, and only for projects you no longer work on, because rebuilding them means a long reimport.

In computer mode it also looks at:
- your temp folder and crash dumps;
- npm, pip, uv, Yarn and pnpm caches;
- NuGet and Gradle caches;
- browser and Electron app caches;
- old installers and archives in Downloads;
- large duplicate files, compared by size and by a hash of their first and last megabyte.

## What it never touches

- Windows, Program Files, ProgramData, `/System`, `/usr` and other system folders, so no installed apps.
- App settings, saves and browser profiles in `AppData` or `~/Library`. Only their cache folders count as junk.
- OneDrive, Dropbox and Google Drive folders. Moving files out of a sync folder deletes them in the cloud.
- `.git` folders.
- Source code, lockfiles and `.env` files.
- Anything your app loads at runtime, such as model weights, audio and data files.
- Original asset packs that exist only once.
- Docs, licenses and anything a paused job needs to resume.

The first four rules are also enforced in `broom_move.py`, so a wrong line in a plan gets refused instead of moved. Windows short names like `C:\PROGRA~1` are expanded before that check. The other rules are part of the judgement the skill asks the agent to make.

## Install

Claude Code:

```bash
git clone https://github.com/s4msky/broom ~/.claude/skills/broom
```

Codex:

```bash
git clone https://github.com/s4msky/broom ~/.codex/skills/broom
```

Other agents: put the folder wherever your agent loads skills from, or point it at `SKILL.md`.

Python 3.8 or newer is the only requirement. The scripts use the standard library, so there is nothing to pip install.

## Use it

Tell your agent:

- "broom" or "clean up this project"
- "broom my Downloads folder"
- "my disk is full, broom the whole computer"

The skill also asks the agent to tidy up after its own tasks: downloads, unpacked archives and renders it no longer needs.

### Example report

A real run on a 48 GB Godot game project, with names changed:

```text
Broom report: GameProject (project mode)
Size before: 48.2 GB    after: 20.5 GB

Trash, proven junk (15.0 GB)
  9.7 GB   11,335 shader cache files from throwaway test profiles
  3.6 GB   Build/Game.zip, an old build archive already unpacked in Build/Game/
  1.5 GB   17 asset archives, every file already unpacked
  0.2 GB   a cloned reference repo, notes already written

Maybe trash, please review (12.6 GB)
  6.5 GB   tools/UniRig, not used by any doc or script since Nov 30
  2.5 GB   QA runs from an older milestone (frames and logs)
  2.3 GB   QA screenshots that no doc links to
  1.3 GB   before/after renders of a recent fix

Kept on purpose
  Build/Game/Game.exe   only copy of the release export template
  .g42-backup/          two asset scripts read it as their source
  86 screenshots        linked from the project's notes

Undo: python scripts/broom_restore.py "~/Desktop/Broom/Trash/GameProject-2026-12-03"
```

## Command line use, no agent needed

```bash
# What takes space (read only)
python scripts/broom_scan.py /path/to/project
python scripts/broom_scan.py --computer

# Where each candidate is mentioned in docs, notes and scripts (read only)
python scripts/broom_refs.py /path/to/project plan.tsv

# Move the items in plan.tsv to Trash ("maybe" sends them to Maybe trash) and write the manifest
python scripts/broom_move.py trash MyProject plan.tsv

# Undo everything, or only the items whose path contains a word
python scripts/broom_restore.py "~/Desktop/Broom/Trash/MyProject-2026-12-03"
python scripts/broom_restore.py "~/Desktop/Broom/Trash/MyProject-2026-12-03" node_modules
```

`plan.tsv` has one item per line: `path <TAB> category <TAB> reason`. Lines starting with `#` are ignored.

| Script | What it does |
|---|---|
| `broom_scan.py` | Largest folders and files, size by file type, how much of each archive is already unpacked, duplicates, cache folders. `--computer` adds free space per drive, files of 1 GB or more, cache locations and old installers. |
| `broom_refs.py` | Finds every doc, note, script or config line that mentions a candidate, and flags lines about unfinished work, such as "resume", "rollback", "baseline" or "build method". |
| `broom_move.py` | Moves items and keeps their full original path. Writes the manifest one line per item and refuses protected locations, links and junctions. On the same drive each move is all or nothing, so a folder with a locked file stays where it is. Handles paths over 260 characters and files named `NUL` or `CON`. |
| `broom_restore.py` | Puts items back where they came from, and never overwrites a file that exists again. |

## FAQ

### Does Broom delete files?

No. It only moves them. Files are deleted when you empty `Desktop/Broom/Trash` yourself.

### How do I undo a cleanup?

Run `broom_restore.py` on the dated folder. Each item goes back to its exact original path. Add a word after the folder to restore only the items whose path contains it.

### What is the difference between Trash and Maybe trash?

Trash holds items Broom could prove are junk: rebuildable, duplicated, cached or fully unpacked. Maybe trash holds items it could not prove either way. Look through Maybe trash before you empty it.

### Why not use the Recycle Bin?

The Windows Recycle Bin has a size limit. When it fills up, Windows permanently deletes the oldest items, and it offers to permanently delete files that are too big to fit. A large cleanup can lose things that way. Broom keeps everything until you decide, records why each item was moved, and restores with one command.

### Is it safe to run on the whole computer?

Computer mode works only in your user folders, known cache locations and project folders on other drives. System folders, app data and sync folders are refused in code. For Windows Update leftovers and old Windows installs, Broom points you to the built-in Disk Cleanup instead of touching system files.

### Does it work on macOS and Linux?

The scripts know the protected folders on Windows, macOS and Linux. Most real-world testing so far has been on Windows 11, so reports from macOS and Linux users are very welcome.

### Can I use it without Claude or Codex?

Yes. The scripts are plain Python. The agent adds the judgement: it reads your notes and decides between Trash, Maybe trash and keep.

## Contributing

Issues and pull requests are welcome, especially:
- new cache locations or junk patterns, with where they come from and how they get rebuilt;
- test reports from macOS and Linux;
- cases where Broom kept something it should have moved, or moved something it should have kept.

## License

MIT, see [LICENSE](LICENSE).

If Broom gave you back some disk space, a star helps other developers find it.
