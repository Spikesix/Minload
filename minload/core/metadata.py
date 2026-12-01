"""Read-only inspection using the same engines as download and conversion."""
import hashlib, json, os, subprocess
from pathlib import Path
from .downloader import valid_url
from .paths import data_root

def inspect_json(args, timeout=60):
    opts = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8', errors='replace', timeout=timeout, **opts)
    if result.returncode:
        raise RuntimeError((result.stderr.strip().splitlines() or ['Inspection failed.'])[-1][:600])
    return json.loads(result.stdout)

HINTS = (
    ('unsupported url', 'yt-dlp does not recognise this page as media. Check the link, or update yt-dlp in Engines.'),
    ('http error 404', 'The page was not found. Check the link.'),
    ('private video', 'This video is private.'),
    ('video unavailable', 'The site reports this video as unavailable.'),
    ('sign in to confirm', 'The site asks for a sign-in before it serves this media.'),
    ('getaddrinfo failed', 'The site could not be reached. Check the network connection.'),
    ('timed out', 'The site took too long to answer. Try again in a moment.'),
    ('requested format is not available', 'That quality is not offered by the source. Choose Best, or a lower resolution.'),
    ('mutagen', 'This copy of yt-dlp cannot add a cover to this format. Use the portable yt-dlp from Engines, or turn off the cover.'),
)

def friendly(message):
    """Engine errors without their prefixes, led by a sentence that says what to do."""
    import re
    text = (message or '').strip().splitlines()[-1] if (message or '').strip() else 'The engine stopped without saying why.'
    text = re.sub(r'^(ERROR:\s*)?(\[[^\]]+\]\s*)?([A-Za-z0-9_-]{8,}:\s+)?', '', text).strip()
    for needle, hint in HINTS:
        if needle in text.lower(): return hint
    return text[:300]

def seconds_text(value):
    try:
        n = max(0, int(float(value))); h, rem = divmod(n, 3600); m, s = divmod(rem, 60)
        return f'{h}:{m:02}:{s:02}' if h else f'{m}:{s:02}'
    except (ValueError, TypeError, OverflowError): return 'Unknown duration'

def inspect_streaming(args, on_stage, timeout=90):
    """Like inspect_json, but reports the engine's own progress lines as they happen."""
    import threading
    from .downloader import stage_of, stage_rank
    opts = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8', errors='replace', **opts)
    out = []
    reader = threading.Thread(target=lambda: out.append(p.stdout.read()), daemon=True); reader.start()
    expired = threading.Event()
    def expire():
        expired.set()
        try: p.kill()
        except OSError: pass
    timer = threading.Timer(timeout, expire); timer.daemon = True; timer.start()
    errors = []; last = None
    try:
        for line in p.stderr:
            line = line.rstrip()
            if line.startswith('[debug]'): continue
            if line.startswith(('ERROR', 'WARNING')): errors.append(line)
            text = stage_of(line)
            # stages only move forward, so the message never flickers back to an earlier step
            if text and text != last and stage_rank(text) >= stage_rank(last or ''): last = text; on_stage(text)
        p.wait(); reader.join(5)
    finally:
        timer.cancel()
    if expired.is_set(): raise RuntimeError('The site took too long to answer. Try again in a moment.')
    if p.returncode:
        raise RuntimeError(([e for e in errors if e.startswith('ERROR')] or errors or ['Inspection failed.'])[-1][:600])
    return json.loads(out[0] if out else '')

def remote(tools, url, playlist=False, on_stage=None):
    if not valid_url(url): raise ValueError('Enter an HTTP or HTTPS media link.')
    args = [tools['yt-dlp'], '--cache-dir', str(data_root() / 'cache' / 'yt-dlp'), '--ignore-config', '--no-plugin-dirs', '--skip-download', '--dump-single-json', '--no-warnings', '--socket-timeout', '15', '--retries', '1']
    if tools.get('deno'): args += ['--js-runtimes', 'deno:' + tools['deno']]
    if playlist: args += ['--yes-playlist', '--flat-playlist', '--playlist-end', '30']
    else: args += ['--no-playlist']
    raw = inspect_streaming([a for a in args if a != '--no-warnings'] + ['--verbose', '--', url], on_stage, 90) if on_stage else inspect_json([*args, '--', url], 65)
    info_file = ''
    if on_stage and not playlist and raw.get('_type') not in ('playlist', 'multi_video'):
        # Keep what the engine just read, so the download can start without reading the page a second time.
        try:
            folder = data_root() / 'cache' / 'info'; folder.mkdir(parents=True, exist_ok=True)
            target = folder / (hashlib.sha1(url.encode('utf-8')).hexdigest()[:20] + '.info.json')
            target.write_text(json.dumps(raw), encoding='utf-8'); info_file = str(target)
        except OSError: info_file = ''
    heights = sorted({f['height'] for f in (raw.get('formats') or []) if isinstance(f.get('height'), int) and f.get('vcodec') != 'none'}, reverse=True)
    thumb = raw.get('thumbnail') or ''
    thumbs = [t.get('url') for t in (raw.get('thumbnails') or []) if isinstance(t, dict) and valid_url(t.get('url') or '')]
    if not valid_url(thumb): thumb = thumbs[-1] if thumbs else ''
    playlist = raw.get('_type') in ('playlist','multi_video')
    entries = [e for e in (raw.get('entries') or []) if isinstance(e, dict)]
    count = raw.get('playlist_count') or raw.get('n_entries') or len(entries)
    if playlist and not thumb:
        for e in entries:
            for t in (e.get('thumbnails') or []):
                if isinstance(t, dict) and valid_url(t.get('url') or ''): thumb = t['url']
            if thumb: break
    date = str(raw.get('upload_date') or '')
    date = f'{date[:4]}-{date[4:6]}-{date[6:8]}' if len(date) == 8 and date.isdigit() else ''
    size = raw.get('filesize') or raw.get('filesize_approx')
    return {'title': str(raw.get('title') or 'Untitled media'), 'author': str(raw.get('uploader') or raw.get('channel') or raw.get('extractor_key') or ''),
            'duration': f'{count} items (preview up to 30)' if playlist else seconds_text(raw.get('duration')),
            'seconds': float(raw.get('duration') or 0) if not playlist else 0,
            'thumbnail': thumb, 'heights': heights, 'video': bool(heights) or playlist, 'playlist': playlist,
            'count': int(count or 0), 'site': str(raw.get('extractor_key') or raw.get('webpage_url_domain') or ''), 'date': date,
            'size': human_size(size), 'url': url, 'infoFile': info_file, 'thumbnails': list(dict.fromkeys(([thumb] if thumb else []) + thumbs[::-1]))[:8],
            'entries': [{'title': str(e.get('title') or e.get('url') or 'Untitled'), 'duration': seconds_text(e.get('duration')) if e.get('duration') else ''} for e in entries[:30]]}

def cache_remote_thumbnail(candidates, timeout=8):
    """Fetch the first reachable thumbnail into the portable cache; the UI then shows a local file."""
    import urllib.request
    folder = data_root() / 'cache' / 'thumbs'
    for url in candidates or []:
        if not valid_url(url): continue
        target = folder / (hashlib.sha1(url.encode('utf-8')).hexdigest()[:20] + '.img')
        if target.is_file() and target.stat().st_size: return str(target)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            request = urllib.request.Request(url, headers={'User-Agent': 'Minload-Studio'})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                if not str(response.headers.get('Content-Type', 'image/')).startswith('image/'): continue
                data = response.read(8 * 1024 * 1024 + 1)
            if not data or len(data) > 8 * 1024 * 1024: continue
            target.write_bytes(data); return str(target)
        except Exception:
            continue
    return ''

def human_size(value):
    try: n = float(value)
    except (TypeError, ValueError): return ''
    if n <= 0: return ''
    for unit in ('B','KB','MB','GB','TB'):
        if n < 1024 or unit == 'TB': return f'{n:.0f} {unit}' if unit in ('B','KB') else f'{n:.1f} {unit}'
        n /= 1024

def thumbnail(tools, source, seconds=None):
    """Grab one representative frame into the portable cache. Returns a path or ''."""
    if not tools.get('ffmpeg'): return ''
    src = Path(source)
    try: stat = src.stat()
    except OSError: return ''
    key = hashlib.sha1(f'{src.resolve()}|{stat.st_size}|{stat.st_mtime_ns}'.encode('utf-8', 'replace')).hexdigest()[:20]
    folder = data_root() / 'cache' / 'thumbs'; target = folder / f'{key}.jpg'
    if target.is_file(): return str(target)
    folder.mkdir(parents=True, exist_ok=True)
    at = max(0.0, min(30.0, (seconds or 0) * 0.15))
    opts = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    try:
        subprocess.run([tools['ffmpeg'], '-hide_banner', '-nostdin', '-loglevel', 'error', '-y', '-ss', f'{at:.2f}', '-i', str(src), '-frames:v', '1', '-vf', 'scale=480:-2', '-q:v', '4', str(target)],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=20, **opts)
    except (OSError, subprocess.SubprocessError): return ''
    return str(target) if target.is_file() and target.stat().st_size else ''

def eval_rate(text):
    n, d = str(text or '0/1').split('/') if '/' in str(text or '') else (str(text or 0), '1')
    return float(n) / float(d) if float(d) else 0.0

def local(tools, source):
    raw=inspect_json([tools['ffprobe'],'-v','error','-show_format','-show_streams','-of','json',str(source)],20)
    streams=raw.get('streams',[]); fmt=raw.get('format',{})
    video=next((x for x in streams if x.get('codec_type')=='video' and not x.get('disposition',{}).get('attached_pic')),None)
    audio=next((x for x in streams if x.get('codec_type')=='audio'),None)
    cover=next((x for x in streams if x.get('codec_type')=='video' and x.get('disposition',{}).get('attached_pic')),None)
    try: seconds=float(fmt.get('duration'))
    except (TypeError, ValueError): seconds=None
    thumb = thumbnail(tools, source, seconds) if (video or cover) else ''
    rate = ''
    if audio and audio.get('sample_rate'):
        try: rate = f"{int(audio['sample_rate'])/1000:g} kHz"
        except (TypeError, ValueError): pass
    audios=[x for x in streams if x.get('codec_type')=='audio']
    subs=[x for x in streams if x.get('codec_type')=='subtitle']
    def track(i, s):
        tags=s.get('tags') or {}; lang=str(tags.get('language') or '').strip()
        name=str(tags.get('title') or '').strip()
        parts=[f'Track {i+1}', lang if lang and lang!='und' else '', name[:24], s.get('codec_name','')]
        return {'label':' · '.join(x for x in parts if x), 'codec':s.get('codec_name','')}
    try: fps=round(eval_rate((video or {}).get('avg_frame_rate')),2)
    except Exception: fps=0
    return {'title':Path(source).name,'duration':seconds_text(fmt.get('duration')), 'video':bool(video),'audio':bool(audio),
            'seconds': seconds or 0, 'height': int((video or {}).get('height') or 0), 'fps': fps, 'videoCodec': (video or {}).get('codec_name',''),
            'audioTracks': [track(i,s) for i,s in enumerate(audios)], 'subtitles': len(subs),
            'dimensions':f"{video.get('width','?')} × {video.get('height','?')}" if video else '',
            'codec':(video or audio or {}).get('codec_name','Unknown'), 'audioCodec': (audio or {}).get('codec_name',''), 'rate': rate,
            'size': human_size(fmt.get('size')), 'thumbnail': thumb, 'path': str(source)}
