"""Broom scanner: read-only disk usage analysis. Never moves or deletes anything.

Project mode:  python broom_scan.py <root> [--top N]
  largest folders/files, size by extension, archives with unpacked coverage, duplicates,
  known cache/build/dependency folders.
Computer mode: python broom_scan.py --computer [--top N]
  free space per drive, largest folders in the user profile and other drives, files >= 1 GB,
  known cache locations, installers/archives in Downloads with age, duplicate large files (hashed).
"""
import argparse
import collections
import hashlib
import os
import shutil
import string
import tarfile
import time
import zipfile

from broom_common import WIN, refusal, utf8_stdout

CACHE_NAMES = {
    "node_modules", ".venv", "venv", "env", ".tox", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".cache", ".parcel-cache", ".turbo", ".next", ".nuxt", ".gradle", "target", "dist",
    "build", "out", "obj", "bin", "Library", "DerivedDataCache", "Intermediate", "Saved", ".godot",
    "shader_cache", "vulkan",
}
ARCHIVES = (".zip", ".7z", ".rar", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".unitypackage")
INSTALLERS = (".exe", ".msi", ".msix", ".dmg", ".pkg", ".iso", ".appimage", ".deb")


def mb(n):
    return f"{n / 2**20:10.1f} MB"


RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}
reserved_found = []  # Windows files named NUL/CON/... (usually from a mistaken `> NUL` in a POSIX shell)


def walk(root, skip_dirs=(".git",)):
    files = []
    for dp, dn, fn in os.walk(root, onerror=lambda e: None):
        dn[:] = [d for d in dn if d not in skip_dirs and not os.path.islink(os.path.join(dp, d))]
        for f in fn:
            p = os.path.join(dp, f)
            if WIN and os.path.splitext(f)[0].lower() in RESERVED:
                reserved_found.append(p)  # plain APIs resolve these to the device, not the file
                continue
            try:
                if not os.path.islink(p):
                    files.append((p, os.path.getsize(p)))
            except OSError:
                pass
    return files


def rel(p, root):
    return p[len(root):].lstrip("\\/") if root and p.startswith(root) else p


def members(path):
    low = path.lower()
    try:
        if low.endswith((".zip", ".unitypackage")) and zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                return [(os.path.basename(i.filename), i.file_size) for i in z.infolist() if not i.is_dir()]
        if low.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
            with tarfile.open(path) as t:
                return [(os.path.basename(m.name), m.size) for m in t.getmembers() if m.isfile()]
    except Exception as e:
        return f"unreadable: {e}"
    return None


def folder_sizes(files, root, depths=(1, 2)):
    dirs = collections.Counter()
    for p, s in files:
        parts = rel(p, root).split(os.sep)
        for d in depths:
            if len(parts) > d:
                dirs[os.sep.join(parts[:d])] += s
    return dirs


def archive_report(files, root, index):
    print("\n== archives (members already present unpacked elsewhere, same name+size)")
    for p, s in sorted(files, key=lambda x: -x[1]):
        if not p.lower().endswith(ARCHIVES):
            continue
        m = members(p)
        if m is None:
            cov = "cannot read (.7z/.rar): check by hand"
        elif isinstance(m, str):
            cov = m
        else:
            hit = sum(1 for n, z in m if any(q != p for q in index.get((n.lower(), z), [])))
            cov = f"{hit}/{len(m)}" + ("  FULLY UNPACKED" if m and hit == len(m) else "")
        print(mb(s), cov, " ", rel(p, root))


def quick_hash(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        h.update(f.read(1 << 20))
        try:
            f.seek(-(1 << 20), os.SEEK_END)
        except OSError:
            pass
        h.update(f.read(1 << 20))
    return h.hexdigest()


def duplicates(files, root, min_size, hashed):
    print(f"\n== duplicate files >= {min_size // 2**20} MB (same name and size{', same head/tail hash' if hashed else ''})")
    groups = collections.defaultdict(list)
    for p, s in files:
        if s >= min_size:
            groups[(os.path.basename(p).lower(), s)].append(p)
    for (n, s), ps in sorted(groups.items(), key=lambda kv: -kv[0][1]):
        if len(ps) < 2:
            continue
        if hashed:
            by = collections.defaultdict(list)
            for q in ps:
                try:
                    by[quick_hash(q)].append(q)
                except OSError:
                    pass
            sets = [v for v in by.values() if len(v) > 1]
        else:
            sets = [ps]
        for v in sets:
            print(mb(s), n)
            for q in v:
                print("            ", rel(q, root))


def project(root, top):
    files = walk(root)
    print(f"ROOT {root}\nTOTAL {mb(sum(s for _, s in files))} in {len(files)} files (.git excluded)\n")
    print("== largest folders (depth 1-2)")
    for d, s in folder_sizes(files, root).most_common(top):
        print(mb(s), d)
    print("\n== largest files")
    for p, s in sorted(files, key=lambda x: -x[1])[:top]:
        print(mb(s), rel(p, root))
    ext, cnt = collections.Counter(), collections.Counter()
    for p, s in files:
        e = os.path.splitext(p)[1].lower() or "(none)"
        ext[e] += s
        cnt[e] += 1
    print("\n== size by extension")
    for e, s in ext.most_common(20):
        print(mb(s), f"{cnt[e]:7} {e}")
    index = collections.defaultdict(list)
    for p, s in files:
        index[(os.path.basename(p).lower(), s)].append(p)
    archive_report(files, root, index)
    duplicates(files, root, 2**20, hashed=False)
    print("\n== known cache/build/dependency folder names")
    seen = collections.Counter()
    for p, s in files:
        parts = rel(p, root).split(os.sep)[:-1]
        for i, part in enumerate(parts):
            if part in CACHE_NAMES:
                seen[os.sep.join(parts[: i + 1])] += s
                break
    for d, s in seen.most_common(top):
        print(mb(s), d)


def cache_locations():
    home = os.path.expanduser("~")
    la = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    ra = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    fixed = [os.environ.get("TEMP", ""), os.path.join(la, "CrashDumps"), os.path.join(la, "npm-cache"),
             os.path.join(la, "pip", "Cache"), os.path.join(la, "Yarn", "Cache"), os.path.join(la, "pnpm", "store"),
             os.path.join(la, "uv", "cache"), os.path.join(home, ".nuget", "packages"),
             os.path.join(home, ".gradle", "caches"), os.path.join(home, ".cache"),
             os.path.join(home, "Library", "Caches")]
    found = [p for p in fixed if p and os.path.isdir(p)]
    # browser / Electron caches and engine shader caches, two levels below AppData roots
    for base in (la, ra):
        if not os.path.isdir(base):
            continue
        for dp, dn, fn in os.walk(base, onerror=lambda e: None):
            depth = dp[len(base):].count(os.sep)
            hit = [d for d in dn if d.lower() in ("cache", "code cache", "gpucache", "shader_cache", "shadercache")]
            for d in hit:
                found.append(os.path.join(dp, d))
            dn[:] = [d for d in dn if d not in hit] if depth < 5 else []
    return found


def computer(top):
    home = os.path.expanduser("~")
    print("== drives")
    drives = [f"{c}:\\" for c in string.ascii_uppercase if os.path.exists(f"{c}:\\")] if WIN else ["/"]
    for d in drives:
        try:
            u = shutil.disk_usage(d)
            print(f"{d:4} total {u.total / 2**30:7.1f} GB  used {u.used / 2**30:7.1f} GB  free {u.free / 2**30:7.1f} GB")
        except OSError:
            pass
    skip = {".git", "AppData", "Library"} if WIN else {".git", "Library"}
    files = walk(home, skip_dirs=skip)
    print(f"\n== user profile {home}: {mb(sum(s for _, s in files))} outside AppData/Library")
    for d, s in folder_sizes(files, home).most_common(top):
        print(mb(s), d)
    sysdrive = os.environ.get("SystemDrive", "C:").upper()
    for d in drives:
        if d.upper().startswith(sysdrive):
            continue
        df = walk(d, skip_dirs={"$RECYCLE.BIN", "System Volume Information", ".git"})
        files += df
        print(f"\n== drive {d}: {mb(sum(s for _, s in df))}")
        for x, s in folder_sizes(df, d).most_common(top):
            print(mb(s), x)
    print("\n== files >= 1 GB (outside AppData/system)")
    for p, s in sorted(files, key=lambda x: -x[1]):
        if s < 2**30:
            break
        print(mb(s), p, "" if not refusal(p) else "  [never-touch]")
    print("\n== known cache locations (TRASH candidates)")
    rows = []
    for c in cache_locations():
        rows.append((sum(s for _, s in walk(c, skip_dirs=())), c))
    for s, c in sorted(rows, reverse=True)[: top * 2]:
        if s >= 50 * 2**20:
            print(mb(s), c, "" if not refusal(c) else f"  [refused: {refusal(c)}]")
    dl = os.path.join(home, "Downloads")
    if os.path.isdir(dl):
        print("\n== installers and archives in Downloads (age in days)")
        now = time.time()
        for p, s in sorted(walk(dl), key=lambda x: -x[1]):
            if p.lower().endswith(INSTALLERS + ARCHIVES) and s >= 2**20:
                print(mb(s), f"{(now - os.path.getmtime(p)) / 86400:5.0f}d", rel(p, dl))
    duplicates(files, "", 100 * 2**20, hashed=True)
    print("\nWindows' own space (Update leftovers, old installs, Recycle Bin): use Disk Cleanup > Clean up system files.")


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?")
    ap.add_argument("--computer", action="store_true")
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args()
    if a.computer:
        computer(a.top)
    elif a.root:
        project(os.path.abspath(a.root), a.top)
    else:
        ap.error("give a project root or --computer")
    if reserved_found:
        print("\n== files with reserved Windows names (junk from a mistaken `> NUL`; broom_move.py can move them)")
        for p in reserved_found:
            print("           ", p)


if __name__ == "__main__":
    main()
