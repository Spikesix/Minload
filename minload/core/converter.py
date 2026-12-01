"""Local conversion; no shell and no input overwriting.

With no adjustments a file converts exactly as the profiles below say. Every audio track and every subtitle the
output container can hold is kept. Adjustments (trim, size, resolution, tracks, copy without re-encoding…) are
optional and validated here, so the interface can stay simple.
"""
from pathlib import Path
import subprocess, json, math, os
from . import timecode
from .paths import path_limit, units, trim

# Speed-first encoder settings: measured on a 2-core machine, 'veryfast' x264 is ~2.3x quicker than 'medium'
# at a similar size, and realtime VP9 ~6x quicker than 'good'. A desktop converter should not take an hour.
AUDIO_FORMATS = ('mp3','wav','flac','m4a','opus','ogg')
VIDEO_FORMATS = ('mp4','mkv','mov','webm','avi')
FORMATS = VIDEO_FORMATS + AUDIO_FORMATS
QUALITIES = ('small','balanced','high')
HEIGHTS = (2160,1440,1080,720,480,360)
RATES = (24,25,30,50,60)

TEXT_SUBS = {'subrip','srt','ass','ssa','webvtt','mov_text','text'}
PICTURE_SUBS = {'hdmv_pgs_subtitle','dvd_subtitle','dvb_subtitle'}
# What each container takes as-is, for "keep original quality" (stream copy).
VIDEO_COPY = {'mp4':{'h264','hevc','av1','vp9','mpeg4'},'mov':{'h264','hevc','mpeg4','prores','mjpeg'},'webm':{'vp8','vp9','av1'},'avi':set()}
AUDIO_COPY = {'mp4':{'aac','mp3','ac3','eac3','alac','opus','flac'},'mov':{'aac','mp3','ac3','alac','pcm_s16le','pcm_s24le'},'webm':{'opus','vorbis'},'avi':{'mp3','ac3'},
              'mp3':{'mp3'},'m4a':{'aac','alac'},'opus':{'opus'},'ogg':{'vorbis'},'flac':{'flac'},'wav':{'pcm_s16le','pcm_s24le','pcm_s32le','pcm_f32le','pcm_u8'}}
NAMES = {'h264':'H.264','hevc':'H.265','av1':'AV1','vp9':'VP9','vp8':'VP8','mpeg4':'MPEG-4','prores':'ProRes','aac':'AAC','mp3':'MP3','opus':'Opus','vorbis':'Vorbis','flac':'FLAC','ac3':'AC-3','eac3':'E-AC-3'}

def _video_codec(fmt, quality, kbps=None):
    if fmt == 'webm':
        rate = ['-b:v', f'{kbps}k'] if kbps else ['-crf', {'small':'38','balanced':'32','high':'26'}[quality], '-b:v', '0']
        return ['-c:v','libvpx-vp9',*rate,'-row-mt','1','-deadline','realtime','-cpu-used','6','-tile-columns','2']
    if fmt == 'avi':
        return ['-c:v','mpeg4',*(['-b:v', f'{kbps}k'] if kbps else ['-q:v', {'small':'7','balanced':'4','high':'2'}[quality]])]
    rate = ['-b:v', f'{kbps}k', '-maxrate', f'{int(kbps * 1.5)}k', '-bufsize', f'{kbps * 2}k'] if kbps else ['-crf', {'small':'26','balanced':'21','high':'18'}[quality]]
    return ['-c:v','libx264','-preset','veryfast',*rate]

def _audio_codec(fmt, quality, kbps=None):
    bitrate = lambda table: ['-b:a', f'{kbps}k' if kbps else table[quality]]
    if fmt == 'mp3': return ['-c:a','libmp3lame',*(['-b:a', f'{kbps}k'] if kbps else ['-q:a', {'small':'5','balanced':'2','high':'0'}[quality]])]
    if fmt == 'wav': return ['-c:a','pcm_s16le']
    if fmt == 'flac': return ['-c:a','flac']
    if fmt == 'm4a': return ['-c:a','aac',*bitrate({'small':'128k','balanced':'192k','high':'256k'})]
    if fmt == 'opus': return ['-c:a','libopus',*bitrate({'small':'96k','balanced':'128k','high':'192k'})]
    if fmt == 'ogg': return ['-c:a','libvorbis',*(['-b:a', f'{kbps}k'] if kbps else ['-q:a', {'small':'3','balanced':'5','high':'7'}[quality]])]
    codec = {'webm':'libopus','avi':'libmp3lame'}.get(fmt, 'aac')
    if kbps: return ['-c:a', codec, '-b:a', f'{kbps}k']
    return ['-c:a', codec, *({'small':['-b:a','96k'],'high':['-b:a','256k' if codec != 'libopus' else '192k']}.get(quality, []))]

def _profile(fmt):
    """The plain, unadjusted profile; also what PROFILES used to list."""
    if fmt in AUDIO_FORMATS: return ['-vn', *_audio_codec(fmt, 'balanced')]
    return [*_video_codec(fmt, 'balanced'), *_audio_codec(fmt, 'balanced'), *(['-movflags','+faststart'] if fmt == 'mp4' else [])]
PROFILES = {f: _profile(f) for f in FORMATS}

STAGING_ROOM = len('\\.minload-') + 8 + len('\\')   # the staging folder tempfile.mkdtemp makes beside the target, with its separators

def destination(source, folder, fmt):
    source, folder = Path(source).resolve(), Path(folder).resolve()
    if not source.is_file() or not folder.is_dir() or fmt not in PROFILES:
        raise ValueError('Choose an existing source file, folder and supported format.')
    stem = source.stem
    limit = path_limit()
    if limit:
        # The file is first written in a ".minload-xxxxxxxx" folder beside the target, so that path must fit too.
        room = limit - units(str(folder)) - STAGING_ROOM - len(f' (999).{fmt}')
        if room < 8: raise ValueError("This folder's path is too long for Windows file names. Choose a folder with a shorter path.")
        stem = trim(stem, room)
    target = folder / (stem + '.' + fmt)
    i = 1
    while target.exists() or target == source:
        target = folder / f'{stem} ({i}).{fmt}'; i += 1
    return target

def clean(adjust):
    """Adjustments from the interface, checked and typed. Unknown keys are ignored; an empty map means none."""
    a = dict(adjust or {})
    out = {'start': timecode.parse(a.get('start')), 'end': timecode.parse(a.get('end')),
           'copy': bool(a.get('copy')), 'normalize': bool(a.get('normalize')), 'mute': bool(a.get('mute')),
           'subtitles': a.get('subtitles', True) is not False, 'quality': a.get('quality') or 'balanced'}
    if out['start'] == 0: out['start'] = None
    if out['start'] is not None and out['end'] is not None and out['end'] <= out['start']:
        raise ValueError('The end of the clip must come after its start.')
    if out['quality'] not in QUALITIES: raise ValueError('Unknown quality setting.')
    for key, allowed in (('height', HEIGHTS), ('fps', RATES)):
        v = a.get(key) or None
        try: v = int(v) if v is not None else None
        except (TypeError, ValueError): v = -1
        if v is not None and v not in allowed: raise ValueError(f'Unsupported {"resolution" if key == "height" else "frame rate"}.')
        out[key] = v
    size = a.get('sizeMb') or None
    try: size = float(size) if size is not None else None
    except (TypeError, ValueError): size = -1
    if size is not None and not (1 <= size <= 100000): raise ValueError('Choose a target size between 1 MB and 100 GB.')
    out['size'] = size
    track = a.get('audio', 'all')
    if track not in ('all', 'first'):
        try: track = int(track)
        except (TypeError, ValueError): raise ValueError('Unknown audio track.')
        if track < 0: raise ValueError('Unknown audio track.')
    out['audio'] = track
    if out['copy']:   # streams are copied, so nothing that needs re-encoding applies
        out.update(height=None, fps=None, size=None, normalize=False, quality='balanced')
    return out

def probe(tools, source):
    """Duration and streams in one FFprobe call."""
    p = subprocess.run([tools['ffprobe'],'-v','error','-show_format','-show_streams','-of','json',str(source)], capture_output=True, text=True, encoding='utf-8', errors='replace',
                       timeout=20, check=True, **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}))
    raw = json.loads(p.stdout or '{}')
    try:
        n = float((raw.get('format') or {}).get('duration'))
        seconds = n if math.isfinite(n) and n > 0 else None
    except (TypeError, ValueError): seconds = None
    return {'duration': seconds, 'streams': raw.get('streams') or []}

def _rate(stream):
    try:
        n, d = str(stream.get('avg_frame_rate') or stream.get('r_frame_rate') or '0/1').split('/')
        return float(n) / float(d) if float(d) else 0.0
    except (ValueError, ZeroDivisionError): return 0.0

def _sub_codec(fmt, codec):
    if fmt == 'mkv': return 'srt' if codec == 'mov_text' else 'copy' if codec in TEXT_SUBS | PICTURE_SUBS else None
    if codec not in TEXT_SUBS: return None
    return {'mp4':'mov_text','mov':'mov_text','webm':'webvtt'}.get(fmt)

def plan(tools, source, target, adjust=None, info=None):
    """(arguments, notes for the person, seconds of output for the progress bar)."""
    source, target = Path(source).resolve(), Path(target).resolve()
    fmt = target.suffix[1:].lower()
    if fmt not in PROFILES or source == target or target.exists(): raise ValueError('Invalid or existing output file.')
    a = clean(adjust); notes = []
    streams = (info or {}).get('streams')
    total = (info or {}).get('duration')
    start = a['start'] or 0.0
    if total and start >= total: raise ValueError(f'The clip starts at {timecode.clock(start)}, after the file ends ({timecode.clock(total)}).')
    end = min(a['end'], total) if a['end'] is not None and total else a['end']
    seconds = (end if end is not None else total) - start if (end is not None or total) else None

    args = [tools['ffmpeg'], '-hide_banner','-nostdin','-n','-loglevel','error','-progress','pipe:1','-nostats']
    if a['start']: args += ['-ss', f'{start:g}']
    args += ['-i', str(source)]
    if end is not None: args += ['-t', f'{end - start:g}']

    if streams is None:   # not inspected: the classic mapping, but every audio track
        maps = ['-map','0:a:0'] if fmt in AUDIO_FORMATS else ['-map','0:V:0','-map','0:a?']
        return [*args, *maps, *PROFILES[fmt], str(target)], notes, seconds

    video = [s for s in streams if s.get('codec_type') == 'video' and not (s.get('disposition') or {}).get('attached_pic')]
    audio = [s for s in streams if s.get('codec_type') == 'audio']
    subs = [s for s in streams if s.get('codec_type') == 'subtitle']

    if fmt in AUDIO_FORMATS:
        if not audio: raise ValueError('This file has no audio to convert.')
        pick = a['audio'] if isinstance(a['audio'], int) and a['audio'] < len(audio) else 0
        chosen = [audio[pick]]
        maps = ['-map', f'0:{chosen[0]["index"]}', '-vn']
    else:
        if not video: raise ValueError('This file has no video stream. Choose an audio format.')
        chosen = [] if a['mute'] else audio if a['audio'] == 'all' else [audio[a['audio'] if isinstance(a['audio'], int) and a['audio'] < len(audio) else 0]] if audio else []
        maps = ['-map', f'0:{video[0]["index"]}'] + [x for s in chosen for x in ('-map', f'0:{s["index"]}')]

    # size target: one bitrate for the whole clip, a little under so the file lands inside the limit
    vkbps = akbps = None
    if a['size'] and fmt not in AUDIO_FORMATS:
        if not seconds: raise ValueError('The length of this file is unknown, so it cannot be fitted to a size.')
        total_kbps = a['size'] * 8 * 1000 * 1000 * .95 / seconds / 1000   # decimal MB, the stricter reading of a size limit
        akbps = 0 if not chosen else 128 if total_kbps > 1200 else 96 if total_kbps > 400 else 64
        vkbps = int(total_kbps - akbps * len(chosen))
        if vkbps < 100:
            raise ValueError(f'{a["size"]:g} MB is too small for {timecode.clock(seconds)} of video. Choose a larger size, or trim the clip.')

    codecs = []
    if fmt not in AUDIO_FORMATS:
        v = video[0]; vname = v.get('codec_name', '')
        if a['copy'] and (fmt == 'mkv' or vname in VIDEO_COPY.get(fmt, set())):
            codecs += ['-c:v', 'copy']
        else:
            if a['copy']: notes.append(f'Video re-encoded: {NAMES.get(vname, vname or "this codec")} cannot be copied into {fmt.upper()}.')
            filters = []
            if a['height'] and int(v.get('height') or 0) > a['height']: filters.append(f'scale=-2:{a["height"]}')
            if a['fps'] and _rate(v) > a['fps'] + .5: filters.append(f'fps={a["fps"]}')
            if filters: codecs += ['-vf', ','.join(filters)]
            codecs += _video_codec(fmt, a['quality'], vkbps)
    if chosen:
        names = {s.get('codec_name', '') for s in chosen}
        if a['copy'] and (fmt == 'mkv' or names <= AUDIO_COPY.get(fmt, set())):
            codecs += ['-c:a', 'copy']
        else:
            if a['copy']: notes.append(f'Audio re-encoded: {", ".join(NAMES.get(n, n) for n in sorted(names))} cannot be copied into {fmt.upper()}.')
            if a['normalize']: codecs += ['-af', 'loudnorm=I=-16:TP=-1.5:LRA=11']
            codecs += _audio_codec(fmt, a['quality'], akbps)
    elif fmt not in AUDIO_FORMATS:
        codecs += ['-an']

    # subtitles: keep what the container can hold, say what it cannot
    kept = 0; dropped = 0
    if fmt not in AUDIO_FORMATS and subs and a['subtitles'] and a['start']:
        # FFmpeg does not move subtitle timings with a seek, so they would show up early or late. Leave them out and say so.
        notes.append('Subtitles left out: they cannot be kept in time when the clip starts later.')
    elif fmt not in AUDIO_FORMATS and fmt != 'avi' and a['subtitles']:
        for s in subs:
            codec = _sub_codec(fmt, s.get('codec_name', ''))
            if not codec: dropped += 1; continue
            maps += ['-map', f'0:{s["index"]}']; codecs += [f'-c:s:{kept}', codec]; kept += 1
    elif fmt == 'avi' and subs: dropped = len(subs)
    if dropped:
        notes.append(f'{dropped} subtitle track{"s" if dropped > 1 else ""} left out: {fmt.upper()} cannot hold '
                     + ('subtitles.' if fmt == 'avi' else 'picture subtitles. MKV keeps them.'))
    if a['copy'] and a['start']: notes.append('Copied streams start at the nearest keyframe, so the clip may begin a moment early.')
    if fmt == 'mp4': codecs += ['-movflags', '+faststart']
    return [*args, *maps, *codecs, str(target)], notes, seconds

def command(tools, source, target, adjust=None, info=None):
    return plan(tools, source, target, adjust, info)[0]

def duration(tools, source):
    p = subprocess.run([tools['ffprobe'],'-v','error','-show_entries','format=duration','-of','json',str(source)], capture_output=True, text=True, timeout=20, check=True, **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}))
    try:
        n = float(json.loads(p.stdout)['format']['duration'])
        return n if math.isfinite(n) and n > 0 else None
    except (ValueError, KeyError, TypeError): return None

def progress(line, seconds):
    if line.startswith('out_time_us=') and seconds:
        try: return min(99, max(0, int(line.split('=',1)[1]) / 1e6 / seconds * 100))
        except ValueError: pass
    return None
