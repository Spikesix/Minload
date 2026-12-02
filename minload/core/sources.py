"""Playlists kept outside a site: a NewPipe backup, a Google Takeout or LastWave export, a NewPipe share link.
Each becomes {'name', 'urls', 'search'}; `search` means the links are YouTube Music searches, one song each."""
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, quote_plus
import csv, re, sqlite3, tempfile, zipfile
from .downloader import valid_url, MANIFEST
from .paths import trim

FILES = ('.zip', '.db', '.csv', '.m3u', '.m3u8')
SHARE_NAME = 'NewPipe share'
DB_LIMIT = 500 * 1024 * 1024   # a NewPipe database is a few MB; refuse to unpack anything absurd
_VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')
_RESERVED = re.compile(r'^(CON|PRN|AUX|NUL|COM\d|LPT\d)(\..*)?$', re.I)


def share_link(text):
    """The videos of a NewPipe share link (youtube.com/watch_videos?video_ids=a,b,c), or None.
    yt-dlp turns such a link into an untitled list and may drop entries, so the ids are read from the link."""
    try: p = urlsplit(text.strip())
    except (ValueError, AttributeError): return None
    if not (p.hostname or '').endswith('youtube.com') or p.path != '/watch_videos': return None
    ids = ','.join(parse_qs(p.query).get('video_ids', [])).split(',')
    return ['https://www.youtube.com/watch?v=' + i for i in ids if _VIDEO_ID.fullmatch(i)] or None


def folder_name(name):
    """A playlist name usable as a folder on Windows, macOS and Linux."""
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(name)).strip(' .')
    if _RESERVED.match(clean): clean += '_'
    return trim(clean, 80) or 'Playlist'


def _newpipe(db):
    con = sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        rows = con.execute('SELECT p.name, s.url FROM playlists p JOIN playlist_stream_join j ON j.playlist_id = p.uid '
                           'JOIN streams s ON s.uid = j.stream_id ORDER BY p.uid, j.join_index').fetchall()
    except sqlite3.DatabaseError as e:
        raise ValueError('This is not a NewPipe database.') from e
    finally: con.close()
    lists = {}
    for name, url in rows: lists.setdefault(name or 'Playlist', []).append(url)
    return [{'name': n, 'urls': u, 'search': False} for n, u in lists.items()]


def _backup(path):
    with zipfile.ZipFile(path) as z:
        try: info = z.getinfo('newpipe.db')
        except KeyError: raise ValueError('This zip has no newpipe.db: export it from NewPipe, Settings > Backup and restore.') from None
        if info.file_size > DB_LIMIT: raise ValueError('The database in this backup is too large to read.')
        with tempfile.TemporaryDirectory() as tmp: return _newpipe(z.extract(info, tmp))


def _csv(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    for start, row in enumerate(rows):
        head = [c.strip().lower() for c in row]
        if head[:1] == ['video id']:   # Google Takeout; older files put playlist details above this header
            return [r[0].strip() for r in rows[start + 1:] if r and _VIDEO_ID.fullmatch(r[0].strip())], False
        if 'track' in head and 'artist' in head:   # LastWave: only names, so each song is looked up
            t, a = head.index('track'), head.index('artist')
            return ['https://music.youtube.com/search?q=' + quote_plus(f'{r[a].strip()} {r[t].strip()}') + '#songs'
                    for r in rows[start + 1:] if len(r) > max(t, a) and r[t].strip()], True
    raise ValueError(f'{Path(path).name}: no "Video ID" or "Track, Artist" columns.')


def _file(path):
    ext = path.suffix.lower()
    if ext == '.zip': return _backup(path)
    if ext == '.db': return _newpipe(path)
    if ext == '.csv':
        urls, search = _csv(path)
        if not search: urls = ['https://music.youtube.com/watch?v=' + i for i in urls]
    else:
        with open(path, encoding='utf-8-sig') as f: urls = [l.strip() for l in f if l.strip() and not l.startswith('#')]
        search = False
    # Takeout names each file "<playlist>-videos.csv".
    return [{'name': re.sub(r'-videos$', '', path.stem), 'urls': urls, 'search': search}]


def load(sources):
    """Playlists from local paths (files, or folders of them) and share links. Raises ValueError with a readable reason."""
    found = []
    for source in sources:
        urls = share_link(source)
        if urls: found.append({'name': SHARE_NAME, 'urls': urls, 'search': False}); continue
        path = Path(source)
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in FILES) if path.is_dir() else [path]
        for f in files:
            try: found += _file(f)
            except (OSError, UnicodeDecodeError, zipfile.BadZipFile, sqlite3.Error) as e:
                raise ValueError(f'{f.name} could not be read: {e}') from e
    merged = {}
    for p in found:
        urls = [u for u in p['urls'] if valid_url(u)]   # the files come from elsewhere: only plain web links go to yt-dlp
        if urls:
            m = merged.setdefault(p['name'], {'name': p['name'], 'urls': [], 'search': p['search']})
            m['urls'] += [u for u in urls if u not in m['urls']]
    if not merged: raise ValueError('No playlist with web links was found there.')
    return list(merged.values())


def video_id(url):
    """The YouTube video id of a link, or None."""
    p = urlsplit(url); host = p.hostname or ''
    v = p.path[1:] if host == 'youtu.be' else parse_qs(p.query).get('v', [''])[0] if host.endswith('youtube.com') else ''
    return v if _VIDEO_ID.fullmatch(v or '') else None


def stale(folder, playlist):
    """Songs saved in `folder` from YouTube whose video is no longer in the playlist: [(id, file)].
    A playlist of searches has no ids to compare, and a file never noted in the folder's list is never touched."""
    manifest = Path(folder) / MANIFEST
    if playlist['search'] or not manifest.is_file(): return []
    keep = {video_id(u) for u in playlist['urls']}
    found = {}
    for line in manifest.read_text(encoding='utf-8', errors='replace').splitlines():
        head, _, path = line.partition('\t'); kind, _, ident = head.partition(' ')
        if kind == 'Youtube' and ident not in keep and path: found[ident] = Path(folder) / Path(path).name
    return [(i, f) for i, f in found.items() if f.is_file()]


def prune(folder, songs, trash):
    """Move `songs` (from `stale`) away with `trash(path) -> bool`, and forget them in the folder's archives and list,
    so a song put back in the playlist later is downloaded again. A file that could not be moved is remembered as is."""
    gone = {i for i, f in songs if trash(f)}
    for book in Path(folder).glob('.minload-*.txt'):
        lines = book.read_text(encoding='utf-8', errors='replace').splitlines(keepends=True)
        kept = [l for l in lines if not _names(l, gone)]
        if len(kept) != len(lines): book.write_text(''.join(kept), encoding='utf-8')
    return len(gone)


def _names(line, ids):
    """Whether an archive line ('youtube <id>') or a list line ('Youtube <id>\t<path>') is about one of `ids`."""
    head = line.split('\t', 1)[0].split()
    return len(head) == 2 and head[0].lower() == 'youtube' and head[1] in ids


def status(folder, playlist, archive):
    """How much of a playlist is already in `folder` in the chosen format (`archive` is that format's archive name):
    {'compared', 'saved', 'new', 'removed'}. Searched songs have no id to compare; links to other sites are not counted."""
    if playlist['search']: return {'compared': False, 'saved': 0, 'new': 0, 'removed': 0}
    have = set()
    try:
        for line in (Path(folder) / archive).read_text(encoding='utf-8', errors='replace').splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0] == 'youtube': have.add(parts[1])
    except OSError: pass
    ids = {i for i in map(video_id, playlist['urls']) if i}
    saved = len(ids & have)
    return {'compared': True, 'saved': saved, 'new': len(ids) - saved, 'removed': len(stale(folder, playlist))}
