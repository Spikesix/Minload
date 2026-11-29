"""Pure argument construction and machine-readable progress parsing."""
from pathlib import Path
from urllib.parse import urlsplit
import json
import math
import re
from .paths import data_root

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

def command(tools, url, folder, kind, fmt, quality, playlist=False, dedupe=True, info_json=None):
    if not valid_url(url):
        raise ValueError('Enter a valid HTTP or HTTPS media URL.')
    if kind not in ('Audio', 'Video') or fmt not in (AUDIO if kind == 'Audio' else VIDEO):
        raise ValueError('Unsupported output format.')
    if quality not in (QUALITIES if kind == 'Audio' else HEIGHTS):
        raise ValueError('Unsupported quality.')
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError('Choose an existing output folder.')
    args = ['--cache-dir', str(data_root() / 'cache' / 'yt-dlp'), '--ignore-config', '--no-plugin-dirs', '--newline', '--no-color', '--windows-filenames', '--no-overwrites', '--no-mtime',
            '--progress', '--no-simulate', '--progress-template', 'download:MINLOAD_PROGRESS %(progress)j',
            '--progress-template', 'postprocess:MINLOAD_POST %(progress)j',
            '--print', 'before_dl:MINLOAD_TITLE %(title)j',
            '--print', 'after_move:MINLOAD_FILE %(filepath)j', '--no-quiet', '--ffmpeg-location', tools['ffmpeg'],
            '--paths', str(folder), '-o', f'%(title).140B [%(id)s] [{kind.lower()}-{fmt}-{quality.lower()}].%(ext)s',
            '--yes-playlist' if playlist else '--no-playlist']
    if tools.get('deno'):
        args += ['--js-runtimes', 'deno:' + tools['deno']]
    if dedupe:
        # Per folder and output profile so MP3 never blocks a subsequent MP4.
        args += ['--download-archive', str(folder / f'.minload-{kind.lower()}-{fmt}-{quality.lower()}.txt')]
    if kind == 'Audio':
        if fmt == 'webm':
            args += ['-f', 'bestaudio[ext=webm]', '--remux-video', 'webm']
        else:
            args += ['-x', '--audio-format', fmt, '--audio-quality', '0' if quality == 'Best' else quality + 'K']
    else:
        cap = '' if quality == 'Best' else '[height<=' + quality[:-1] + ']'
        # Prefer streams that already fit the container, so the result is merged or remuxed, never re-encoded.
        sort = {'mp4': 'res,vcodec:h264,acodec:aac', 'webm': 'res,vcodec:vp9,acodec:opus'}.get(fmt, 'res')
        args += ['-f', 'bv*'+cap+'+ba/b'+cap, '-S', sort, '--merge-output-format', fmt, '--remux-video', fmt]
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
