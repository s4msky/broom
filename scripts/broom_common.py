"""Shared paths and safety rules for the Broom scripts."""
import os
import sys

WIN = os.name == "nt"


def desktop():
    home = os.path.expanduser("~")
    if WIN:
        try:  # the real Desktop (it may be redirected to OneDrive)
            import ctypes
            from ctypes import wintypes
            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)
            if buf.value:
                return buf.value
        except Exception:
            pass
    return os.path.join(home, "Desktop")


def broom_root():
    return os.path.join(desktop(), "Broom")


def bin_dir(kind):
    """kind: 'trash' or 'maybe'."""
    return os.path.join(broom_root(), "Trash" if kind == "trash" else "Maybe trash")


def absolute(p):
    """Absolute path without resolving reserved names (abspath turns C:\\x\\NUL into \\\\.\\NUL)."""
    p = os.path.expanduser(os.path.expandvars(p.strip()))
    return os.path.normpath(p) if os.path.isabs(p) else os.path.abspath(p)


def ext(p):
    """Windows extended-length form: reaches files named NUL/CON/... and paths over 260 characters."""
    if not WIN:
        return p
    a = absolute(p)
    if a.startswith("\\\\?\\"):
        return a
    return "\\\\?\\UNC\\" + a[2:] if a.startswith("\\\\") else "\\\\?\\" + a


def stored_path(dated, original):
    """C:\\Users\\me\\x -> <dated>/C/Users/me/x ; /home/me/x -> <dated>/home/me/x"""
    drive, rest = os.path.splitdrive(absolute(original))
    parts = [drive.rstrip(":\\/")] if drive else []
    parts += [p for p in rest.replace("\\", "/").split("/") if p]
    return os.path.join(dated, *parts)


def _long(p):
    """Expand 8.3 short names (C:\\PROGRA~1) so they cannot slip past the never-touch checks."""
    if WIN and "~" in p:
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(32768)
            if ctypes.windll.kernel32.GetLongPathNameW(p, buf, 32768):
                return buf.value
        except Exception:
            pass
    return p


def _norm(p):
    return os.path.normcase(_long(absolute(p))).rstrip("\\/") + os.sep


def never_touch():
    """Roots Broom must never move anything from (or move entirely)."""
    home = os.path.expanduser("~")
    roots = []
    if WIN:
        sysdrive = os.environ.get("SystemDrive", "C:") + "\\"
        for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData"):
            if os.environ.get(v):
                roots.append(os.environ[v])
        roots += [os.path.join(sysdrive, n) for n in ("$Recycle.Bin", "System Volume Information", "Recovery", "Boot")]
    else:
        roots += ["/System", "/Library", "/usr", "/bin", "/sbin", "/etc", "/var", "/opt", "/Applications", "/private"]
    roots += [broom_root(), os.path.join(desktop(), "Skills"), os.path.join(home, ".git")]
    for sync in ("OneDrive", "Dropbox", "Google Drive", "iCloudDrive"):
        roots.append(os.path.join(home, sync))
    return [_norm(r) for r in roots]


# AppData / Library is user data except these cache folders (checked as path substrings).
CACHE_HINTS = ("\\temp\\", "/tmp/", "crashdumps", "npm-cache", "\\pip\\cache", "yarn\\cache", "pnpm\\store",
               ".nuget\\packages", ".gradle\\caches", "\\.cache\\", "uv\\cache", "\\cache\\", "\\code cache\\",
               "\\gpucache\\", "shader_cache", "/caches/", "/.cache/")


def refusal(path):
    """Return a reason string if Broom must not move this path, else None."""
    p = _norm(path)
    home = _norm(os.path.expanduser("~"))
    if p == home or len(p.strip("\\/")) <= 3:
        return "is a drive root or the home folder"
    for r in never_touch():
        if p.startswith(r) or r.startswith(p):
            return f"inside or containing a never-touch location ({r.rstrip(os.sep)})"
    low = p.lower()
    if os.sep + ".git" + os.sep in low:
        return "a git repository's .git folder"
    for user_data in (os.sep + "appdata" + os.sep, os.sep + "library" + os.sep):
        if user_data in low and not any(h in low for h in CACHE_HINTS):
            return "app data that is not a cache folder"
    for agent in (".claude", ".codex", ".agents"):
        if os.sep + agent + os.sep in low and os.sep + "skills" + os.sep not in low:
            return f"{agent} internals"
    return None


def utf8_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
