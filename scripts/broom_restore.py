"""Broom restore: move items from a dated Broom folder back to where they came from.

Usage: python broom_restore.py <dated folder> [filter ...]
Reads MANIFEST.txt (first column = original absolute path). Without filters restores every item;
with filters restores items whose original path contains any filter (case-insensitive).
Never overwrites: an item whose original path exists again is skipped and reported.
"""
import os
import shutil
import sys

from broom_common import absolute, ext, stored_path, utf8_stdout


def main():
    utf8_stdout()
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    dated = absolute(sys.argv[1])
    filters = [f.lower() for f in sys.argv[2:]]
    with open(os.path.join(dated, "MANIFEST.txt"), encoding="utf-8-sig") as f:
        originals = [ln.split("\t")[0].strip() for ln in f if "\t" in ln]
    for orig in originals:
        if filters and not any(x in orig.lower() for x in filters):
            continue
        src = stored_path(dated, orig)
        if not os.path.lexists(ext(src)):
            print("not in folder (already restored?):", orig)
        elif os.path.lexists(ext(orig)):
            print("skipped, original path exists again:", orig)
        else:
            os.makedirs(ext(os.path.dirname(orig)), exist_ok=True)
            shutil.move(ext(src), ext(orig))
            print("restored:", orig)


if __name__ == "__main__":
    main()
