# Broom 🧹

**Safe disk cleanup for AI coding agents.** Broom is an [Agent Skill](https://docs.claude.com/en/docs/claude-code/skills) for Claude Code. It also works with Codex and any agent that reads `SKILL.md`. It analyses a project folder, or your whole computer, and frees space without ever deleting a file:

- **Proven junk** goes to `Desktop/Broom/Trash`.
- **Anything uncertain** goes to `Desktop/Broom/Maybe trash`, for you to review.
- **Skill packs** go to `Desktop/Skills`; the old location keeps working through a link.
- **Every move** is logged in a manifest and can be undone with one command.

You empty the folders yourself, when you are ready.

## Why
Agents download, unpack, render, build and cache a lot of files. Projects grow to tens of gigabytes, and nobody remembers what is safe to remove. Broom makes the agent prove each item is junk before touching it:
- the archive is 100 % unpacked;
- the build can be recreated from source;
- the backup is already in git;
- the file is an exact duplicate.

When there is doubt, the item goes to *Maybe trash*, never to *Trash*.

## Install
Clone it into your skills folder:

```bash
# Claude Code (user-level, all projects)
git clone https://github.com/s4msky/broom ~/.claude/skills/broom
# Codex
git clone https://github.com/s4msky/broom ~/.codex/skills/broom
```

It needs Python 3.8+ and nothing else; it uses the standard library only. It runs on Windows, macOS and Linux.

## Use
Ask your agent in plain words:

| You say | Broom does |
|---|---|
| `broom` / "clean up this project" | Project mode on the current folder |
| "broom Downloads" | Project mode on that folder |
| "broom the whole computer" / "disk is full" | Computer mode: user profile, caches, other drives |

Broom also cleans up after every task it runs: scratch files, render and test output, archives it unpacked, unused downloads.

## How it decides
1. **Understand.** It reads the README, build files, `.gitignore` and `git status`, and checks running or paused jobs. That tells it what the project loads at runtime and what can be regenerated.
2. **Measure.** `scripts/broom_scan.py` is a read-only report. It shows:
   - the largest folders and files, and size by type;
   - archives, with how many of their files already exist unpacked;
   - duplicates (hashed in computer mode);
   - cache folders and their sizes.
3. **Check references.** `scripts/broom_refs.py` finds every handoff, note, script or config that mentions a candidate, including links relative to a doc's own folder. It flags lines that sound like unfinished work (resume, rollback, "compare with", build method, template, TODO). It also lists files inside a folder that docs link to.
4. **Classify.** Every item gets exactly one verdict, with written evidence:
   - **TRASH** if it is proven junk;
   - **MAYBE** if it is probably junk but not proven;
   - **KEEP** if it is needed.
5. **Move.** `scripts/broom_move.py` keeps the full original path and writes the manifest as it goes. It skips locked files and refuses protected locations.
6. **Report.** You get the size before and after, what moved, the *Maybe trash* table, what was kept and why, and the restore command.

### Never touched
- System folders: `Windows`, `Program Files`, `ProgramData`, `/System`, `/usr`, ….
- Installed apps.
- `AppData` and `~/Library`, except known cache folders.
- Browser profiles, except their caches.
- Sync folders (OneDrive, Dropbox, Google Drive): moving out of them deletes the files in the cloud.
- `.git` folders.
- Source code, lockfiles and secrets.
- Anything the app loads at runtime.
- Your original asset packs, if they are not fully duplicated.
- Docs and licenses.
- Anything a paused job needs to resume.

`broom_move.py` enforces the path rules in code, not only in the instructions. Windows short names like `C:\PROGRA~1` are expanded before checking.

## Undo

```bash
python scripts/broom_restore.py "~/Desktop/Broom/Trash/<Scope>-<date>"            # everything
python scripts/broom_restore.py "~/Desktop/Broom/Maybe trash/<Scope>-<date>" Build # matching items
```

Restore never overwrites a file that exists again at the original path.

## Layout

```
SKILL.md                 instructions the agent follows
scripts/broom_scan.py    read-only analysis (project or --computer)
scripts/broom_refs.py    read-only: what mentions or links each candidate
scripts/broom_move.py    safe move + manifest
scripts/broom_restore.py undo
scripts/broom_common.py  paths, Desktop detection, never-touch rules
```

## Results
On a real Godot game project of 45 GB, Broom moved:
- 15 GB of proven junk (11 000 test shader caches, a duplicate build zip, fully unpacked archives) to *Trash*;
- 15 GB (an unused 6 GB tool environment, old QA runs) to *Maybe trash*, for the owner to decide.

Nothing was deleted. Its reference check is the result of a real mistake. A first pass moved a build folder that held the only copy of the release template and backups that older handoffs and tools still used. Both came back with the restore script. Broom now catches such items before moving them.

## License
MIT © s4msky
