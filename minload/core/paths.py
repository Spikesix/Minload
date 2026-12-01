"""Portable storage by default, independent of the working directory."""
import sys
from pathlib import Path


def project_root():
    return Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[2]


def data_root(default=None):
    return project_root() / 'data'


def stored_path(value, root):
    """Store internal locations relatively so moving the app keeps them usable."""
    root = Path(root).resolve()
    path = Path(value).expanduser().resolve()
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def resolve_path(value, root):
    return (Path(root) / Path(value)).resolve()


# Windows refuses a full path longer than 259 UTF-16 units unless long paths are switched on system-wide,
# and even then Explorer and many players cannot open such files. Names are fitted to the limit instead.
WINDOWS_PATH_LIMIT = 259


def path_limit():
    import os
    return WINDOWS_PATH_LIMIT if os.name == 'nt' else None


def units(text):
    """Length as Windows counts it (UTF-16 code units)."""
    return len(str(text).encode('utf-16-le')) // 2


def trim(text, limit):
    """Shorten to at most `limit` UTF-16 units without splitting a character, and without a trailing space or dot."""
    out = ''
    for ch in str(text):
        if units(out + ch) > limit: break
        out += ch
    return out.rstrip(' .') or out
