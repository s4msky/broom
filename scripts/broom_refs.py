"""Broom reference check: before moving anything, find every doc, note, script and config that mentions it.

Usage: python broom_refs.py <project_root> <plan.tsv | path ...>
For each candidate it prints the files that mention it (by relative path, by folder name or by file name),
the lines, and whether the line sounds like unfinished work. It also lists the individual files INSIDE a
candidate folder that docs link to: those must stay (move the rest of the folder, or keep it whole).
Read-only.
"""
import os
import re
import sys

from broom_common import absolute, utf8_stdout

TEXT = (".md", ".txt", ".rst", ".adoc", ".html", ".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".py", ".js",
        ".ts", ".gd", ".cs", ".ps1", ".cmd", ".bat", ".sh", ".tscn", ".tres", ".godot", ".csproj", ".gitignore")
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", ".godot", "Library", "DerivedDataCache"}
PENDING = re.compile(r"todo|pending|not done|unfinished|unverified|wip|next step|resume|rollback|restore|compare|"
                     r"build method|template|baseline|остал|не сделан|не доделан|не готов|откат|сравн|недотест|"
                     r"не провер|следующ|сборк|шаблон", re.I)


def texts(root, exclude):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP and not os.path.normcase(os.path.join(dp, d)).startswith(exclude)]
        for f in fn:
            if f.lower().endswith(TEXT) and os.path.getsize(os.path.join(dp, f)) < 4 * 2**20:
                yield os.path.join(dp, f)


def main():
    utf8_stdout()
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    root = absolute(sys.argv[1])
    args = sys.argv[2:]
    if len(args) == 1 and args[0].lower().endswith(".tsv"):
        args = [ln.split("\t")[0] for ln in open(args[0], encoding="utf-8-sig") if ln.strip() and not ln.startswith("#")]
    for cand in args:
        path = absolute(cand if os.path.isabs(cand) else os.path.join(root, cand))
        rel = os.path.relpath(path, root)
        name = os.path.basename(path)
        parts = rel.replace("\\", "/").lower().split("/")
        keys = set()
        # the path and its tails of 2+ parts: docs often link relative to their own folder (screens/G39/x.png)
        for i in range(len(parts) - 1):
            tail = parts[i:]
            keys.add("/".join(tail))
            keys.add("\\".join(tail))
        keys.add("/".join(parts))
        # the bare name only when distinctive: short names ("out", "bin") or the project's own name match everything
        if len(name) >= 6 and name.lower() != os.path.basename(root).lower():
            keys.add(name.lower())
        inside = {}
        if os.path.isdir(path):
            for dp, _, fn in os.walk(path):
                for f in fn:
                    inside[f.lower()] = os.path.relpath(os.path.join(dp, f), root)
        excl = os.path.normcase(path)
        hits, linked_inside = [], set()
        for t in texts(root, excl):
            try:
                lines = open(t, encoding="utf-8", errors="replace").read().splitlines()
            except OSError:
                continue
            for i, ln in enumerate(lines):
                low = ln.lower()
                if any(k in low for k in keys):
                    ctx = " ".join(lines[max(0, i - 1): i + 2])
                    hits.append((os.path.relpath(t, root), i + 1, bool(PENDING.search(ctx)), ln.strip()[:160]))
                if inside and any(k in low.replace("\\", "/") for k in keys if "/" in k):
                    for m in re.findall(r"[\w\-. ]+\.\w{2,5}", ln):
                        if m.strip().lower() in inside:
                            linked_inside.add(inside[m.strip().lower()])
        flag = "UNFINISHED-WORK HINTS" if any(h[2] for h in hits) else ("MENTIONED" if hits else "no mentions")
        print(f"\n### {rel}  [{flag}: {len(hits)} lines in {len({h[0] for h in hits})} files]")
        for h in sorted(hits, key=lambda h: not h[2])[:12]:
            print(f"  {'!' if h[2] else ' '} {h[0]}:{h[1]}  {h[3]}")
        if linked_inside:
            print(f"  files inside that docs link to ({len(linked_inside)}): keep these")
            for x in sorted(linked_inside)[:20]:
                print("     ", x)


if __name__ == "__main__":
    main()
