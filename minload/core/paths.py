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
