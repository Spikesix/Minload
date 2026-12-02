"""Pure argument construction and machine-readable progress parsing."""
from pathlib import Path
from urllib.parse import urlsplit
import json
import math
import re
from .paths import data_root, path_limit, units
from . import timecode

AUDIO = ('mp3', 'wav', 'flac', 'm4a', 'opus', 'webm')
VIDEO = ('mp4', 'mkv', 'webm')
HEIGHTS = ('Best', '2160p', '1440p', '1080p', '720p', '480p', '360p')
QUALITIES = ('Best', '320', '256', '192', '128')

def valid_url(url):
    try:
        p = urlsplit(url)
        return p.scheme in ('http', 'https') and bool(p.hostname) and not p.username and not p.password and not any(c.isspace() for c in url)
    except (ValueError,TypeError,AttributeError):
        return False

RATES = (1, 2, 5, 10, 20)
NAMES = ('profile', 'title', 'channel')
COVER_FORMATS = ('mp4', 'mkv', 'mp3', 'm4a', 'opus', 'flac')
# Room kept after the name for what yt-dlp adds while it works, the longest being a fragment of a separate stream:
# ".f<format id>.<ext>.part-Frag<n>.part". Also covers ".temp.<ext>", ".<lang>.vtt" and the cover's ".webp"/".jpg".
SUFFIX_ROOM = 50
ID_ROOM = 32
MIN_TITLE = 16
MANIFEST = '.minload-files.txt'   # one line per file saved: '<extractor> <id>\t<path>'
# yt-dlp downloads and converts here, and moves a file into the folder only once it is finished. Converting to
# another format writes straight into the final name, so a stopped job left a cut file there that the next run
# took as already downloaded, and archived for good. The task manager empties this folder before and after a job.
WORK = '.minload-work'
LONG_FOLDER = "This folder's path is too long for Windows file names. Choose a folder with a shorter path."

def stem_template(style, profile, clip_tag, folder):
    """The file name without its extension. On Windows the title is shortened, only as much as needed, so the folder,
    the name and every temporary or cover file yt-dlp writes beside it stay within the path limit."""
    limit = path_limit()
    room = 10**6 if limit is None else limit - units(str(folder)) - 1 - SUFFIX_ROOM - units(clip_tag)
    if style == 'channel':
        rest = room - 3
        uploader = min(60, max(MIN_TITLE, rest // 3)); title = min(120, rest - uploader)
        stem = f'%(uploader,channel|Unknown).{uploader}B - %(title).{title}B'
    elif style == 'title':
        title = min(160, room); stem = f'%(title).{title}B'
    else:
        # In a deep folder the id gives way first (never below 11, a YouTube id), then the title.
        room -= units(f' [] [{profile}]'); ident = min(ID_ROOM, max(11, room - MIN_TITLE)); title = min(140, room - ident)
        stem = f'%(title).{title}B [%(id).{ident}B] [{profile}]'
    # A title cut to bytes never has more UTF-16 units than bytes, so the byte limit is also a safe length limit.
    if title < MIN_TITLE: raise ValueError(LONG_FOLDER)
    return stem + clip_tag

_ITEMS = re.compile(r'^\d+(?:[-:]\d+)?(?:,\d+(?:[-:]\d+)?)*$')
_LANGS = re.compile(r'^[A-Za-z0-9.*_-]+(?:,[A-Za-z0-9.*_-]+)*$')

def clean(adjust, kind='Video', playlist=False):
    """Optional adjustments from the interface, checked. An empty map means the download runs as before."""
    a = dict(adjust or {})
    start, end = timecode.parse(a.get('start')), timecode.parse(a.get('end'))
    if start == 0: start = None
    if start is not None and end is not None and end <= start: raise ValueError('The end of the part must come after its start.')
    items = re.sub(r'\s+', '', str(a.get('items') or ''))
    if items and not _ITEMS.match(items): raise ValueError('Write playlist items as numbers and ranges, like 1-5,8,10.')
    langs = ','.join(x for x in re.split(r'[,\s]+', str(a.get('subLangs') or '')) if x) or 'en'
    if not _LANGS.match(langs): raise ValueError('Write subtitle languages as codes separated by commas, like en,el.')
    try: rate = int(a.get('rate') or 0)
    except (TypeError, ValueError): rate = -1
    if rate and rate not in RATES: raise ValueError('Unsupported speed limit.')
    name = a.get('name') or 'profile'
    if name not in NAMES: raise ValueError('Unknown file name style.')
    # Subtitles arrive for the whole video, so in a part they would be out of time: a part goes without them.
    # 'embed' is the older single switch for title, chapters and cover together.
    return {'start': start, 'end': end, 'items': items if playlist else '', 'subtitles': bool(a.get('subtitles')) and kind == 'Video' and start is None and end is None,
            'subLangs': langs, 'autoSubs': bool(a.get('autoSubs')), 'rate': rate, 'name': name, 'exact': bool(a.get('exact')) and kind == 'Video',
            'metadata': bool(a.get('metadata') or a.get('embed')), 'cover': bool(a.get('cover') or a.get('embed')), 'coverFile': bool(a.get('coverFile'))}

def archive_name(kind, fmt, quality):
    """The archive of one output profile: what yt-dlp skips as already saved in that format."""
    return f'.minload-{kind.lower()}-{fmt}-{quality.lower()}.txt'

def command(tools, url, folder, kind, fmt, quality, playlist=False, dedupe=True, info_json=None, adjust=None, batch=None, album=None, search=False):
    """`batch` is a file of links (one playlist from sources.py) read instead of `url`; `album` is that playlist's name;
    `search` means each link is a search whose first result is the song."""
    if batch is None and not valid_url(url):
        raise ValueError('Enter a valid HTTP or HTTPS media URL.')
    if kind not in ('Audio', 'Video') or fmt not in (AUDIO if kind == 'Audio' else VIDEO):
        raise ValueError('Unsupported output format.')
    if quality not in (QUALITIES if kind == 'Audio' else HEIGHTS):
        raise ValueError('Unsupported quality.')
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError('Choose an existing output folder.')
    a = clean(adjust, kind, playlist)
    clip = a['start'] is not None or a['end'] is not None
    profile = f'{kind.lower()}-{fmt}-{quality.lower()}'
    clip_tag = f' [part {timecode.tag(a["start"] or 0)}-{timecode.tag(a["end"]) if a["end"] is not None else "end"}]' if clip else ''
    stem = stem_template(a['name'], profile, clip_tag, folder / WORK)   # the deeper of the two places a file lives
    args = ['--cache-dir', str(data_root() / 'cache' / 'yt-dlp'), '--ignore-config', '--no-plugin-dirs', '--newline', '--no-color', '--windows-filenames', '--no-overwrites', '--no-mtime',
            '--progress', '--no-simulate', '--progress-template', 'download:MINLOAD_PROGRESS %(progress)j',
            '--progress-template', 'postprocess:MINLOAD_POST %(progress)j',
            '--print', 'before_dl:MINLOAD_TITLE %(title)j',
            '--print', 'after_move:MINLOAD_FILE %(filepath)j', '--no-quiet', '--ffmpeg-location', tools['ffmpeg'],
            '--paths', str(folder), '--paths', 'temp:' + str(folder / WORK), '-o', stem + '.%(ext)s',
            '--yes-playlist' if playlist else '--no-playlist']
    if tools.get('deno'):
        args += ['--js-runtimes', 'deno:' + tools['deno']]
    if dedupe and not clip:
        # Per folder and output profile so MP3 never blocks a subsequent MP4. A part never marks the whole video as saved.
        args += ['--download-archive', str(folder / archive_name(kind, fmt, quality))]
    if kind == 'Audio':
        if fmt == 'webm':
            args += ['-f', 'bestaudio[ext=webm]', '--remux-video', 'webm']
        else:
            # Best AAC is FFmpeg's -q:a 4: 250-430 kb/s from a ~140 kb/s YouTube Opus stream, twice the size for no audible gain.
            best = '192K' if fmt == 'm4a' else '0'
            args += ['-x', '--audio-format', fmt, '--audio-quality', best if quality == 'Best' else quality + 'K']
    else:
        cap = '' if quality == 'Best' else '[height<=' + quality[:-1] + ']'
        # Prefer streams that already fit the container, so the result is merged or remuxed, never re-encoded.
        sort = {'mp4': 'res,vcodec:h264,acodec:aac', 'webm': 'res,vcodec:vp9,acodec:opus'}.get(fmt, 'res')
        args += ['-f', 'bv*'+cap+'+ba/b'+cap, '-S', sort, '--merge-output-format', fmt, '--remux-video', fmt]
    if clip:
        args += ['--download-sections', f'*{a["start"] or 0:g}-{a["end"]:g}' if a['end'] is not None else f'*{a["start"] or 0:g}-inf']
        if a['exact']: args += ['--force-keyframes-at-cuts']   # re-encodes the part so it starts on the exact second
    if a['items']: args += ['--playlist-items', a['items']]
    if a['subtitles']:
        args += ['--write-subs', '--sub-langs', a['subLangs'], '--embed-subs'] + (['--write-auto-subs'] if a['autoSubs'] else [])
    if a['metadata']:
        # WAV and FLAC have no chapters, and a part would carry the whole video's chapters at the wrong times.
        # yt-dlp adds chapters along with the metadata unless told not to, so the choice is always explicit.
        args += ['--embed-metadata', '--embed-chapters' if fmt not in ('wav', 'flac') and not clip else '--no-embed-chapters']
        if kind == 'Audio' and playlist:
            # Music players group by album: a track without one is filed under the playlist it came from.
            # The regex needs a value, so an item outside any playlist keeps no album rather than an empty one.
            args += ['--parse-metadata', '%(album,series,playlist_title|)s:(?P<meta_album>.+)']
        elif kind == 'Audio' and album:
            # A literal for yt-dlp: '%' and ':' escaped, '#' so a one-word name is not read as a field name, and an
            # explicit stage so a name like "video: x" is not read as one. The track's own album still comes first.
            literal = '#' + album.replace('%', '%%').replace(':', '\\:')
            args += ['--parse-metadata', f'pre_process:{literal}:#(?P<meta_album>.+)',
                     '--parse-metadata', 'pre_process:%(album,series|)s:(?P<meta_album>.+)']
    if a['cover'] and fmt in COVER_FORMATS: args += ['--embed-thumbnail']
    if a['coverFile']:
        # One JPG beside each file, named like it. JPG because many players and file managers do not read WebP;
        # no playlist-level image, so a playlist folder holds exactly one picture per item.
        args += ['--write-thumbnail', '--convert-thumbnails', 'jpg', '--no-write-playlist-metafiles']
    if a['rate']: args += ['--limit-rate', f'{a["rate"]}M']
    if search: args += ['--playlist-items', '1']
    if not clip:
        # Each saved file is noted with its video: a song dropped from a playlist, or a file gone from the folder,
        # can be found again. A part is not the video, so it is not noted.
        args += ['--print-to-file', 'after_move:%(extractor_key)s %(id)s\t%(filepath)s', str(folder / MANIFEST)]
    if batch is not None:
        # A dead link in a saved playlist must not stop the rest; the job reports how many could not be saved.
        return [tools['yt-dlp'], *args, '--ignore-errors', '--batch-file', str(batch)]
    if info_json and Path(info_json).is_file():
        return [tools['yt-dlp'], *args, '--load-info-json', str(info_json)]
    return [tools['yt-dlp'], *args, '--', url]

STAGES = (
    (re.compile(r'Extracting URL', re.I), 'Contacting the site'),
    (re.compile(r'Downloading (?:webpage|initial data|[\w ]*API JSON|[\w ]*client config)', re.I), 'Reading the page'),
    (re.compile(r'Downloading player ', re.I), "Loading the site's player"),
    (re.compile(r'(?:jsc:|Solving|challenge)', re.I), "Solving the site's JavaScript check"),
    (re.compile(r'Downloading (?:m3u8|MPD|[\w ]*formats?\b(?! *\())', re.I), 'Listing the available streams'),
    (re.compile(r'^\[info\].*Downloading \d+ format', re.I), 'Choosing the best streams'),
    (re.compile(r'^\[Merger\]'), 'Merging video and audio'),
    (re.compile(r'^\[ExtractAudio\]'), 'Extracting the audio'),
    (re.compile(r'^\[VideoRemuxer\]'), 'Checking the container'),
    (re.compile(r'^\[VideoConvertor\]'), 'Re-encoding video'),
    (re.compile(r'^\[(?:Fixup\w*|EmbedThumbnail|Metadata)\]'), 'Finishing the file'),
    (re.compile(r'has already been (?:downloaded|recorded in the archive)', re.I), 'Already in this folder'),
)
STAGE_ORDER = [text for _, text in STAGES]

def stage_rank(text):
    return STAGE_ORDER.index(text) if text in STAGE_ORDER else -1

POSTPROCESSORS = {
    'Merger': 'Merging video and audio', 'ExtractAudio': 'Extracting the audio', 'VideoRemuxer': 'Checking the container',
    'VideoConvertor': 'Re-encoding video', 'FixupM3u8': 'Finishing the file', 'FixupM4a': 'Finishing the file',
    'FixupDuplicateMoov': 'Finishing the file', 'FixupStretched': 'Finishing the file', 'MoveFiles': 'Moving it into the folder',
    'EmbedSubtitle': 'Adding the subtitles', 'EmbedThumbnail': 'Adding the cover', 'ThumbnailsConvertor': 'Preparing the cover',
    'Metadata': 'Adding the title and chapters',
}

def stage_of(line):
    """A short, human description of what the engine is doing, or None."""
    for pattern, text in STAGES:
        if pattern.search(line): return text
    if re.match(r'^\[[\w:.-]+\]', line) and not line.startswith(('[download]', '[debug]')): return 'Reading the source'
    return None

def parse_line(line):
    if line.startswith('MINLOAD_FILE '):
        try: return {'file': json.loads(line.removeprefix('MINLOAD_FILE '))}
        except (ValueError, TypeError): return {}
    if line.startswith('MINLOAD_TITLE '):
        try: return {'title': str(json.loads(line.removeprefix('MINLOAD_TITLE ')))}
        except (ValueError, TypeError): return {}
    if line.startswith('MINLOAD_POST '):
        try: post = json.loads(line.removeprefix('MINLOAD_POST '))
        except (ValueError, TypeError): post = {}
        name = post.get('postprocessor') if isinstance(post, dict) else None
        if isinstance(post, dict) and post.get('status') == 'started' and name in POSTPROCESSORS:
            return {'phase': 'Processing', 'progress': -1, 'stage': POSTPROCESSORS[name]}
        return {'phase': 'Processing', 'progress': -1}
    m = re.match(r'^\[info\].*Downloading \d+ format\(s\): (\S+)', line)
    if m: return {'parts': m.group(1).count('+') + 1, 'stage': 'Choosing the best streams', 'log': line}
    if line.startswith('[download] Destination:'): return {'part_start': True, 'log': line}
    if 'has already been recorded in the archive' in line: return {'stage': 'Already in this folder', 'skipped': True, 'log': line}
    if not line.startswith('MINLOAD_PROGRESS '): return {}
    try:
        p = json.loads(line.removeprefix('MINLOAD_PROGRESS '))
        total = p.get('total_bytes') or p.get('total_bytes_estimate') or 0
        done = p.get('downloaded_bytes') or 0
        progress = min(99, max(0, done * 100 / total)) if total else -1
        if not math.isfinite(progress): progress = -1
        return {'phase': 'Downloading', 'progress': progress, 'speed': p.get('speed'), 'eta': p.get('eta'), 'done': done, 'total': total}
    except (ValueError, TypeError, AttributeError, ArithmeticError): return {}
