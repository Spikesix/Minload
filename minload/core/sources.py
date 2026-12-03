"""Read local playlist exports without retaining their links on disk."""
from contextlib import closing
from dataclasses import dataclass, field
import csv
import hashlib
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import tempfile
import time
import unicodedata
from urllib.parse import parse_qs, quote_plus, urlsplit
import zipfile

from .downloader import valid_url
from .paths import trim

EXTENSIONS = {'.zip', '.db', '.csv', '.m3u', '.m3u8'}
MAX_FILES = 256
MAX_PLAYLISTS = 1024
MAX_ITEMS = 100_000
MAX_TEXT = 8 * 1024 * 1024
MAX_BACKUP = 64 * 1024 * 1024
MAX_URL = 8192
MAX_TRACK_BYTES = 32 * 1024 * 1024
VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')
RESERVED = re.compile(r'^(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³])(?:\s*\.|$)', re.I)


@dataclass(frozen=True)
class Playlist:
    key: str
    name: str
    source: str
    urls: tuple
    search: bool

    link_size: int = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, 'link_size', sum(len(url.encode('utf-8')) for url in self.urls))


def label(value):
    clean = re.sub(r'[\x00-\x1f\x7f]', ' ', str(value or '')).strip()
    return trim(unicodedata.normalize('NFC', clean), 160) or 'Playlist'


def folder_name(name):
    clean = re.sub(r'[<>:"/\\|?*]', '_', label(name))
    clean = trim(clean.strip(' .'), 80) or 'Playlist'
    return '_' + trim(clean, 79) if RESERVED.match(clean) else clean


def _youtube(host):
    return host == 'youtube.com' or host.endswith('.youtube.com')


def _query(link):
    return parse_qs(link.query, max_num_fields=512)


def share_link(url):
    if not valid_url(url):
        return ()
    link = urlsplit(url)
    if not _youtube(link.hostname) or link.path != '/watch_videos':
        return ()
    try:
        values = _query(link).get('video_ids', [])
    except ValueError:
        return ()
    return tuple(_watch(vid) for value in values for vid in value.split(',') if VIDEO_ID.fullmatch(vid))


def _watch(vid, music=False):
    return 'https://' + ('music' if music else 'www') + '.youtube.com/watch?v=' + vid


def video_id(url):
    try:
        link = urlsplit(url)
        path = link.path.strip('/').split('/')
        if link.hostname == 'youtu.be':
            vid = path[0]
        elif _youtube(link.hostname or '') and path[0] == 'watch':
            vid = _query(link).get('v', [''])[0]
        elif _youtube(link.hostname or '') and len(path) == 2 and path[0] in ('shorts', 'live', 'embed'):
            vid = path[1]
        else:
            return None
        return vid if VIDEO_ID.fullmatch(vid) else None
    except (ValueError, TypeError):
        return None


def _playlist(source_key, local_key, name, source_label, urls, search=False):
    kept = {}
    for url in urls:
        if isinstance(url, str) and len(url) <= MAX_URL and valid_url(url):
            key = video_id(url) if not search else None
            kept.setdefault(key or url, url)
    key = hashlib.sha256(f'{source_key}\0{local_key}'.encode('utf-8')).hexdigest()
    return Playlist(key, label(name), label(source_label), tuple(kept.values()), search)


def _check_size(path, limit):
    entry = path.stat()
    if not stat.S_ISREG(entry.st_mode):
        raise ValueError(f'{path.name} is not a regular file.')
    if entry.st_size > limit:
        raise ValueError(f'{path.name} is too large to import.')


def _newpipe(db):
    lists = {}
    size = 0
    _check_size(db, MAX_BACKUP)
    deadline = time.monotonic() + 8
    try:
        with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as connection:
            connection.execute('PRAGMA trusted_schema=OFF')
            connection.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10_000)
            rows = connection.execute(
                'SELECT p.uid, substr(p.name, 1, 200), substr(s.url, 1, ?) FROM playlists p '
                'LEFT JOIN playlist_stream_join j ON j.playlist_id = p.uid '
                'LEFT JOIN streams s ON s.uid = j.stream_id ORDER BY p.uid, j.join_index LIMIT ?',
                (MAX_URL + 1, MAX_ITEMS + 1))
            for count, (ident, name, url) in enumerate(rows, 1):
                if count > MAX_ITEMS or len(lists) >= MAX_PLAYLISTS and ident not in lists:
                    raise ValueError('The backup contains too many playlists or tracks.')
                playlist = lists.setdefault(ident, (name, []))
                if isinstance(url, str) and url and len(url) <= MAX_URL:
                    size += len(url.encode('utf-8'))
                    if size > MAX_TRACK_BYTES:
                        raise ValueError('The backup contains too much track data.')
                    playlist[1].append(url)
    except sqlite3.Error as error:
        raise ValueError('This is not a readable NewPipe database.') from error
    return lists


def _backup(path):
    _check_size(path, MAX_BACKUP)
    with zipfile.ZipFile(path) as archive:
        members = [item for item in archive.infolist() if item.filename == 'newpipe.db']
        if len(members) != 1 or members[0].file_size > MAX_BACKUP or members[0].flag_bits & 1:
            raise ValueError('The ZIP must contain one readable newpipe.db within the size limit.')
        with tempfile.TemporaryDirectory() as temporary:
            db = Path(temporary) / 'newpipe.db'
            with archive.open(members[0]) as source, db.open('xb') as destination:
                shutil.copyfileobj(source, destination)
            return _newpipe(db)


def _csv(path):
    # Takeout can include a block of playlist details above the Video ID header.
    with path.open(encoding='utf-8-sig', newline='') as stream:
        index = None
        urls = []
        for count, row in enumerate(csv.reader(stream, strict=True), 1):
            if count > MAX_ITEMS:
                raise ValueError('The CSV contains too many rows.')
            if not row:
                continue
            if index is None:
                header = [field.strip().lower() for field in row]
                if header[:1] == ['video id']:
                    index = (0,)
                elif 'track' in header and 'artist' in header:
                    index = (header.index('track'), header.index('artist'))
                continue
            if len(row) <= max(index):
                continue
            track = row[index[0]].strip()
            if len(index) == 1:
                if VIDEO_ID.fullmatch(track):
                    urls.append(_watch(track, music=True))
            elif track:
                artist = row[index[1]].strip()
                urls.append('https://music.youtube.com/search?q=' + quote_plus(f'{artist} {track}'.strip()) + '#songs')
        if index is None:
            raise ValueError('The CSV has no Video ID or Track and Artist columns.')
        return urls, len(index) == 2


def _m3u(path):
    with path.open(encoding='utf-8-sig') as file:
        for index, line in enumerate(file, 1):
            if index > MAX_ITEMS * 3:
                raise ValueError('The M3U contains too many lines.')
            line = line.strip()
            if line and not line.startswith('#'):
                yield line


def _file(path):
    extension = path.suffix.lower()
    source_key = os.path.normcase(str(path.resolve()))
    if extension in ('.zip', '.db'):
        lists = _backup(path) if extension == '.zip' else _newpipe(path)
        return [_playlist(source_key, ident, name, f'{path.parent.name}/{path.name} · #{ident}', urls) for ident, (name, urls) in lists.items()]
    if extension not in EXTENSIONS:
        raise ValueError('Choose a NewPipe backup, CSV or M3U playlist.')
    _check_size(path, MAX_TEXT)
    urls, search = _csv(path) if extension == '.csv' else (_m3u(path), False)
    return [_playlist(source_key, '', re.sub(r'-videos$', '', path.stem, flags=re.I), f'{path.parent.name}/{path.name}', urls, search)]


def load(inputs):
    found = {}
    files_read = 0
    tracks = size = 0
    errors = []
    def append(playlists):
        nonlocal tracks, size
        for playlist in playlists:
            if playlist.key in found:
                continue
            tracks += len(playlist.urls)
            size += playlist.link_size
            if tracks > MAX_ITEMS or size > MAX_TRACK_BYTES or len(found) >= MAX_PLAYLISTS:
                return False
            found[playlist.key] = playlist
        return True

    for value in inputs:
        if files_read >= MAX_FILES:
            errors.append('Too many import sources.')
            break
        urls = share_link(value)
        if urls:
            files_read += 1
            if not append([_playlist(value, '', 'NewPipe share', 'YouTube share link', urls)]):
                errors.append('The import reached its playlist or track limit.')
                break
            continue
        path = Path(value)
        try:
            if path.is_dir():
                paths = []
                for entry in path.iterdir():
                    if entry.suffix.lower() == '.csv' and entry.is_file():
                        paths.append(entry)
                    if len(paths) > MAX_FILES - files_read:
                        raise ValueError('The folder contains too many CSV files.')
                if not paths:
                    raise ValueError('The folder contains no CSV playlists.')
                paths.sort()
            else:
                paths = [path]
        except (OSError, ValueError) as error:
            errors.append(f'{label(path.name)}: {error}')
            continue
        for item in paths:
            files_read += 1
            try:
                if not append(_file(item)):
                    return list(found.values()), [*errors, 'The import reached its playlist or track limit.']
            except (OSError, RuntimeError, ValueError, csv.Error, zipfile.BadZipFile) as error:
                errors.append(f'{label(item.name)}: {error}')
    return list(found.values()), errors


def status(folder, playlist, archive):
    if playlist.search:
        return {'available': False}
    ids = {ident for url in playlist.urls if (ident := video_id(url))}
    if not ids:
        return {'available': False}
    path = folder / archive
    try:
        entry = path.lstat()
        if (not stat.S_ISREG(entry.st_mode) or entry.st_size > MAX_TEXT
                or getattr(entry, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            return {'available': False}
        with path.open(encoding='utf-8', errors='replace') as lines:
            archived = {entry[1] for line in lines if len(entry := line.split()) == 2 and entry[0] == 'youtube'}
    except FileNotFoundError:
        archived = set()
    except (OSError, ValueError):
        return {'available': False}
    return {'available': True, 'archived': len(ids & archived), 'new': len(ids - archived),
            'outside': len(archived - ids), 'unknown': len(playlist.urls) - len(ids)}


def target_folder(root, name):
    """Refuse an output alias that leaves the selected Downloads folder."""
    root = Path(root).expanduser().resolve(strict=True)
    target = root / folder_name(name)
    if target.resolve() != target:
        raise ValueError(f'The playlist folder is a link: {target.name}')
    return target
