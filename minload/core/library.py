"""What the download folder holds: the folders Minload saved into, and whether every file it saved is still there."""
from datetime import datetime
from pathlib import Path
import re
from .downloader import MANIFEST, WORK

ARCHIVE = re.compile(r'^\.minload-(audio|video)-(\w+)-(\w+)\.txt$')   # .minload-<kind>-<format>-<quality>.txt


def _ids(path):
    out = []
    for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == 'youtube': out.append(parts[1])
    return out


def _manifest(folder):
    """{video id: file} from the list Minload keeps of what it saved there."""
    try: text = (folder / MANIFEST).read_text(encoding='utf-8', errors='replace')
    except OSError: return {}
    found = {}
    for line in text.splitlines():
        head, _, path = line.partition('\t'); parts = head.split()
        if len(parts) == 2 and parts[0] == 'Youtube' and path: found[parts[1]] = folder / Path(path).name
    return found


def _archives(folder):
    return [(a, *ARCHIVE.match(a.name).groups()) for a in sorted(folder.glob('.minload-*.txt')) if ARCHIVE.match(a.name)]


def check(folder):
    """One folder: its archives, the songs whose file is gone, and the files Minload cannot account for."""
    folder = Path(folder); names = [f.name for f in folder.iterdir() if f.is_file() and not f.name.startswith('.')]
    manifest = _manifest(folder); archives = _archives(folder)
    kinds = {'.' + fmt for _, _, fmt, _ in archives}
    files = [n for n in names if Path(n).suffix.lower() in kinds]
    missing, unchecked, known = {}, 0, {f.name for f in manifest.values()}
    for archive, *_ in archives:
        for vid in _ids(archive):
            if vid in manifest:
                if not manifest[vid].is_file(): missing.setdefault(archive.name, []).append(vid)
                continue
            tagged = [n for n in files if f'[{vid}]' in n]   # the default file name carries the video id
            if tagged: known.update(tagged)
            else: unchecked += 1   # saved under a name without its id, before Minload kept a list: cannot tell
    return {'archives': archives, 'files': files, 'missing': missing, 'unchecked': unchecked,
            'foreign': sorted(n for n in files if n not in known), 'leftover': (folder / WORK).is_dir()}


def scan(library):
    """The folders that hold Minload downloads: the download folder itself, then each playlist folder in it."""
    library = Path(library); rows = []
    for folder in [library] + sorted(p for p in library.iterdir() if p.is_dir() and not p.name.startswith('.')):
        if not _archives(folder): continue
        c = check(folder)
        stamps = [(folder / n).stat().st_mtime for n in c['files']]
        rows.append({'name': '' if folder == library else folder.name, 'path': str(folder), 'songs': len(c['files']),
                     'formats': sorted({fmt.upper() for _, _, fmt, _ in c['archives']}),
                     'updated': datetime.fromtimestamp(max(stamps)).isoformat(timespec='seconds') if stamps else '',
                     'missing': sum(map(len, c['missing'].values())), 'unchecked': c['unchecked'],
                     'foreign': len(c['foreign']), 'leftover': c['leftover']})
    return rows


def forget(folder, archive, ids):
    """Drop songs whose file is gone from one archive and from the list, so the next download fetches them again."""
    folder = Path(folder); ids = set(ids)
    for book in (folder / archive, folder / MANIFEST):
        if not book.is_file(): continue
        lines = book.read_text(encoding='utf-8', errors='replace').splitlines(keepends=True)
        kept = [l for l in lines if (l.split('\t')[0].split()[1:2] or [''])[0] not in ids]
        if len(kept) != len(lines): book.write_text(''.join(kept), encoding='utf-8')


def profile(archive):
    """(kind, format, quality) as the download page names them, from an archive's file name."""
    kind, fmt, quality = ARCHIVE.match(archive).groups()
    return kind.capitalize(), fmt, 'Best' if quality == 'best' else quality
