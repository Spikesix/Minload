"""Copying the downloaded music to a player plugged in as a USB drive. Phones that connect over MTP are not drives
and are not listed. Nothing on the player is ever deleted: a song is copied when it is missing or its size differs."""
from pathlib import Path
import os, re, shutil, subprocess, sys, unicodedata

AUDIO = ('.mp3', '.m4a', '.opus', '.flac', '.wav', '.ogg', '.webm', '.aac')
MUSIC = 'Music'   # many players only index playlists under a top-level Music folder
STYLES = {'backslash': '\\', 'slash': '/'}
# What NFKD cannot take apart, and the look-alikes yt-dlp writes in place of characters Windows refuses.
_SPELLED = {'œ': 'oe', 'Œ': 'OE', 'æ': 'ae', 'Æ': 'AE', 'ø': 'o', 'Ø': 'O', 'ß': 'ss', 'ł': 'l', 'Ł': 'L', 'đ': 'd', 'Đ': 'D',
            'ð': 'd', 'þ': 'th', 'Þ': 'Th', '&': ' and ', '⧸': '-', '⁄': '-', '：': '-', '｜': '-', '–': '-', '—': '-', '‘': "'", '’': "'"}


def plain_name(name):
    """Letters, digits, spaces and . _ ( ) - only: some players cannot find a file whose name has accents or symbols."""
    stem, ext = os.path.splitext(name) if Path(name).suffix.lower() in AUDIO else (name, '')
    for a, b in _SPELLED.items(): stem = stem.replace(a, b)
    # Accents are dropped from their letter (é → e); anything else outside ASCII becomes a space, so words stay apart.
    stem = ''.join(c for c in unicodedata.normalize('NFKD', stem) if not unicodedata.combining(c))
    stem = re.sub(r'\s+', ' ', re.sub(r"[^A-Za-z0-9 ._()\-]", ' ', stem)).strip(' .-_')
    return (stem or 'track') + ext.lower()


def plan(library, device, plain=False, style='backslash'):
    """What a send does: [(source, destination)] to copy, {playlist path: text} for one playlist per folder, and
    [file] that a mirror removes: songs in the player's copy of a playlist folder that are gone from this computer.
    Songs at the root of Music, and folders Minload does not send, may be the owner's own and are never listed.
    The library is the download folder: its loose songs go to Music, each sub-folder (a playlist) to Music/<folder>.
    Only what Minload saved as audio goes: the folder's audio archive names the format, so the rest of a Downloads
    folder (other music, videos, a WebM video beside WebM audio aside) stays on the computer."""
    library, music = Path(library), Path(device) / MUSIC
    folders = [library] + sorted(p for p in library.iterdir() if p.is_dir() and not p.name.startswith('.'))
    copies, playlists, removals = [], {}, []
    for folder in folders:
        kinds = {'.' + m.group(1) for a in folder.glob('.minload-audio-*.txt') if (m := re.match(r'\.minload-audio-(\w+)-', a.name))}
        songs = sorted((f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in kinds and not f.name.startswith('.')),
                       key=lambda f: (f.stat().st_mtime, f.name))   # download order, which is the playlist's order
        sub = '' if folder == library else plain_name(folder.name) if plain else folder.name
        if not songs and not (sub and kinds): continue   # a playlist emptied here still has its copy cleaned
        names, taken = [], set()
        for f in songs:
            name = plain_name(f.name) if plain else f.name
            stem, ext, n = Path(name).stem, Path(name).suffix, 2
            while name.lower() in taken: name = f'{stem} ({n}){ext}'; n += 1   # two titles can share a plain name
            taken.add(name.lower()); names.append(name)
            target = music / sub / name
            if not target.is_file() or target.stat().st_size != f.stat().st_size: copies.append((f, target))
        if sub:
            # Beside the folder, not in it, with paths relative to it: the form these players read.
            sep = STYLES.get(style, '\\')
            playlists[music / (sub + '.m3u8')] = '#EXTM3U\r\n' + ''.join(f'{sub}{sep}{n}\r\n' for n in names)
            there = music / sub
            if there.is_dir():
                removals += sorted(f for f in there.iterdir() if f.is_file() and f.suffix.lower() in AUDIO and f.name.lower() not in taken)
    return copies, playlists, removals


def send(library, device, plain=False, style='backslash', progress=lambda done, total, name: None, cancelled=None, mirror=False):
    """Copy what `plan` lists, each song under a temporary name first so an unplugged player keeps no half file.
    With `mirror`, the songs `plan` lists as gone are deleted from the player afterwards.
    Returns the numbers of songs copied and removed."""
    copies, playlists, removals = plan(library, device, plain, style)
    for i, (source, target) in enumerate(copies):
        if cancelled is not None and cancelled.is_set(): raise InterruptedError
        progress(i, len(copies), source.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + '.part')
        shutil.copyfile(source, part); os.replace(part, target)
    for path, text in playlists.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file() or path.read_text(encoding='utf-8', errors='replace') != text:
            with open(path, 'w', encoding='utf-8', newline='') as f: f.write(text)
    if not mirror: return len(copies), 0
    for f in removals: f.unlink(missing_ok=True)
    return len(copies), len(removals)


def drives():
    """Removable drives plugged in now: [{'path', 'id', 'label'}]. The id is the volume's serial or UUID, which stays
    the same whatever letter or mount point the drive gets, so a known player is recognised and other drives are not."""
    found = []
    if os.name == 'nt':
        import ctypes, string
        k = ctypes.windll.kernel32; mask = k.GetLogicalDrives()
        for i, letter in enumerate(string.ascii_uppercase):
            root = f'{letter}:\\'
            if not mask >> i & 1 or k.GetDriveTypeW(root) != 2: continue   # 2: DRIVE_REMOVABLE
            label, serial = ctypes.create_unicode_buffer(261), ctypes.c_uint32()
            if k.GetVolumeInformationW(root, label, 261, ctypes.byref(serial), None, None, None, 0):
                found.append({'path': root, 'id': f'{serial.value:08X}', 'label': label.value or root})
        return found
    if sys.platform == 'darwin':
        roots = [p for p in Path('/Volumes').iterdir() if p.is_dir() and os.path.realpath(p) != '/'] if Path('/Volumes').is_dir() else []
        def ident(p):
            out = _run(['diskutil', 'info', str(p)])
            m = re.search(r'Volume UUID:\s*(\S+)', out)
            return m.group(1) if m else ''
    else:
        user = os.environ.get('USER') or os.environ.get('LOGNAME') or ''
        roots = [p for base in (Path('/run/media', user), Path('/media', user)) if base.is_dir() for p in sorted(base.iterdir()) if p.is_dir()]
        def ident(p): return _run(['findmnt', '-n', '-o', 'UUID', '--target', str(p)]).strip()
    for p in roots:
        found.append({'path': str(p), 'id': ident(p), 'label': p.name})   # no id: listed, but never recognised as a known player
    return found


def _run(args):
    try: return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError): return ''
