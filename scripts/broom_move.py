"""Broom move: move planned items into Desktop/Broom/Trash or Desktop/Broom/Maybe trash.

Usage: python broom_move.py <trash|maybe> <Scope> <plan.tsv>
plan.tsv lines: <absolute path> TAB <category> TAB <evidence or doubt>   (lines starting with # are ignored)

Keeps the full original path (drive letter as first folder), appends every moved item to MANIFEST.txt
the moment it moves, refuses never-touch locations, skips locked items. Never deletes anything.
"""
import datetime
import errno
import os
import shutil
import stat
import sys

from broom_common import absolute, bin_dir, ext, refusal, stored_path, utf8_stdout


def is_link(p):
    """Symlink, junction or other reparse point (os.path.isjunction needs Python 3.12)."""
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def size_of(p):
    p = ext(p)
    if os.path.isfile(p):
        return os.path.getsize(p)
    total = 0
    for dp, dn, fn in os.walk(p):
        for f in fn:
            try:
                total += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    return total


def main():
    utf8_stdout()
    if len(sys.argv) != 4 or sys.argv[1] not in ("trash", "maybe"):
        sys.exit(__doc__)
    kind, scope, plan = sys.argv[1], sys.argv[2], sys.argv[3]
    dated = os.path.join(bin_dir(kind), f"{scope}-{datetime.date.today():%Y-%m-%d}")
    os.makedirs(dated, exist_ok=True)
    manifest = os.path.join(dated, "MANIFEST.txt")
    moved = total = 0
    skipped = []
    with open(plan, encoding="utf-8-sig") as f:
        rows = [ln.rstrip("\n").split("\t") for ln in f if ln.strip() and not ln.startswith("#")]
    for row in rows:
        src = absolute(row[0])
        cat = row[1] if len(row) > 1 else ""
        why = row[2] if len(row) > 2 else ""
        if is_link(ext(src)):
            skipped.append((src, "is a link or junction; move its target instead"))
            continue
        if not os.path.lexists(ext(src)):
            skipped.append((src, "does not exist"))
            continue
        reason = refusal(src)
        if reason:
            skipped.append((src, "refused: " + reason))
            continue
        dst = stored_path(dated, src)
        if os.path.lexists(ext(dst)):
            skipped.append((src, "already in this folder: " + dst))
            continue
        size = size_of(src)
        os.makedirs(ext(os.path.dirname(dst)), exist_ok=True)
        try:
            os.rename(ext(src), ext(dst))  # same drive: all or nothing, so a folder with a locked file stays put
        except OSError as e:
            if e.errno != errno.EXDEV:
                skipped.append((src, f"locked or failed: {e}"))
                continue
            try:  # another drive: copy, then remove the source
                shutil.move(ext(src), ext(dst))
            except (OSError, shutil.Error) as e:
                # A partial cross-drive copy may exist at dst; the source is untouched or partly moved: report it.
                skipped.append((src, f"locked or failed: {e}"))
                continue
        with open(manifest, "a", encoding="utf-8") as m:
            m.write(f"{src}\t{size}\t{cat}\t{why}\n")
        moved += 1
        total += size
        print(f"moved {size / 2**20:9.1f} MB  {src}")
    print(f"\n{moved} items, {total / 2**30:.2f} GB -> {dated}")
    for s, r in skipped:
        print(f"SKIPPED {s}  ({r})")


if __name__ == "__main__":
    main()
