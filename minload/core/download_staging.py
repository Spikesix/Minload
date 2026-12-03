"""Private download staging and non-replacing publication on the output volume."""
from contextlib import contextmanager
import errno
import os
import ntpath
from pathlib import Path, PureWindowsPath
import shutil
import stat
import tempfile
import time

from .process_manager import Cancelled

PREFIX = '.ml'
# Include the separator between the per-item sequence number and the filename.
ITEM_ROOM = 7
STAGE_EXAMPLE = PREFIX + '00000000'


def _regular(entry):
    return stat.S_ISREG(entry.st_mode) and not (
        getattr(entry, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _identity(entry):
    return entry.st_dev, entry.st_ino


@contextmanager
def output_lock(folder, cancelled):
    """Serialize Minload writers to the same folder, including archive updates."""
    path = folder / '.minload-download.lock'
    flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(path, flags, 0o600)
    try:
        entry = path.lstat()
        if not _regular(entry) or _identity(entry) != _identity(os.fstat(fd)):
            raise OSError('The download lock is not a regular file.')
        if os.name == 'nt':
            import msvcrt

            def acquire():
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            def acquire():
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while not cancelled.is_set():
            try:
                acquire()
                break
            except OSError as error:
                if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                cancelled.wait(.1)
        if cancelled.is_set():
            raise Cancelled()
        yield
    finally:
        os.close(fd)


def create_stage(folder, check_path):
    """Use a short sibling on Windows when it keeps a deep output folder usable."""
    locations = [folder]
    if os.name == 'nt' and folder.parent != folder:
        try:
            if folder.parent.stat().st_dev == folder.stat().st_dev:
                locations.append(folder.parent)
        except OSError:
            pass
    error = None
    for parent in locations:
        try:
            check_path(parent / STAGE_EXAMPLE)
            return Path(tempfile.mkdtemp(prefix=PREFIX, dir=parent))
        except (ValueError, PermissionError) as failure:
            error = failure
    raise error


def discard(folder, identity):
    # On Windows, terminated children can take a moment to release file handles.
    for attempt in range(5):
        try:
            if _identity(folder.lstat()) != identity:
                return False
            shutil.rmtree(folder)
            return True
        except FileNotFoundError:
            if not folder.exists():
                return True
        except OSError:
            pass
        if attempt < 4:
            time.sleep(.05 * (attempt + 1))
    return False


def stamp(folder):
    return _identity(folder.lstat())


def seed_archive(source, staged):
    try:
        entry = source.lstat()
    except FileNotFoundError:
        return
    if not _regular(entry):
        raise OSError('The download archive is not a regular file.')
    shutil.copyfile(source, staged)


def append_archive(archive, key, ident):
    # Match yt-dlp archive keys and keep the on-disk format readable by older versions.
    if not isinstance(key, str) or not isinstance(ident, str) or not key or not ident:
        raise ValueError('yt-dlp did not report an archive identifier.')
    if any(c.isspace() or c == '\0' for c in key) or any(c in '\r\n\0' for c in ident):
        raise ValueError('yt-dlp reported an invalid archive identifier.')
    try:
        if not _regular(archive.lstat()):
            raise OSError('The download archive is not a regular file.')
    except FileNotFoundError:
        pass
    with archive.open('a+b') as file:
        if file.tell():
            file.seek(-1, os.SEEK_END)
            if file.read(1) != b'\n':
                file.write(b'\n')
        file.write(f'{key.lower()} {ident}\n'.encode('utf-8'))


def publish_file(source, destination):
    """Publish a complete file in one operation without replacing a destination."""
    if os.name == 'nt':
        os.rename(source, destination)
    else:
        os.link(source, destination)
        source.unlink()


def publish_download(receipt, staged, folder, fmt, cover):
    source = Path(receipt.get('filepath') or '')
    number, separator, name = source.name.partition('-')
    if (source.parent != staged or not separator or not number.isascii() or not number.isdecimal()
            or len(number) >= ITEM_ROOM or source.suffix.lower() != '.' + fmt):
        raise ValueError('yt-dlp did not produce the expected finished file.')
    entry = source.lstat()
    if not _regular(entry) or entry.st_size == 0:
        raise ValueError('yt-dlp did not produce the expected finished file.')
    # The private numeric prefix can hide a reserved DOS name from yt-dlp's filename filter.
    if os.name == 'nt':
        reserved = ntpath.isreserved(name) if hasattr(ntpath, 'isreserved') else PureWindowsPath(name).is_reserved()
        if reserved:
            name = '_' + name
    target = folder / name
    publish_file(source, target)

    notes = []
    # Depending on the container, yt-dlp can keep subtitle sidecars when embedding is unavailable.
    sidecars = [Path(info['filepath']) for info in (receipt.get('requested_subtitles') or {}).values()
                if info.get('filepath')]
    if cover:
        sidecars.append(source.with_suffix('.jpg'))
    for sidecar in dict.fromkeys(sidecars):
        if sidecar.parent != staged or not sidecar.name.startswith(source.stem + '.'):
            continue
        try:
            entry = sidecar.lstat()
            if _regular(entry) and entry.st_size:
                publish_file(sidecar, target.with_name(target.stem + sidecar.name[len(source.stem):]))
        except FileNotFoundError:
            continue
        except FileExistsError:
            notes.append(f'Kept existing sidecar: {sidecar.name[len(number) + 1:]}')
        except OSError as error:
            notes.append(f'Could not save sidecar: {error}')
    return target, notes
