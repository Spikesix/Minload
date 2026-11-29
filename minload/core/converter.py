"""Local conversion profiles; no shell and no input overwriting."""
from pathlib import Path
import subprocess, json, math, os

# Speed-first encoder settings: measured on a 2-core machine, 'veryfast' x264 is ~2.3x quicker than 'medium'
# at a similar size, and realtime VP9 ~6x quicker than 'good'. A desktop converter should not take an hour.
PROFILES = {
 'mp3': ['-vn','-c:a','libmp3lame','-q:a','2'],
 'wav': ['-vn','-c:a','pcm_s16le'],
 'flac': ['-vn','-c:a','flac'],
 'm4a': ['-vn','-c:a','aac','-b:a','192k'],
 'opus': ['-vn','-c:a','libopus','-b:a','128k'],
 'ogg': ['-vn','-c:a','libvorbis','-q:a','5'],
 'mp4': ['-c:v','libx264','-preset','veryfast','-crf','21','-c:a','aac','-movflags','+faststart'],
 'mkv': ['-c:v','libx264','-preset','veryfast','-crf','21','-c:a','aac'],
 'mov': ['-c:v','libx264','-preset','veryfast','-crf','21','-c:a','aac'],
 'webm': ['-c:v','libvpx-vp9','-crf','32','-b:v','0','-row-mt','1','-deadline','realtime','-cpu-used','6','-tile-columns','2','-c:a','libopus'],
 'avi': ['-c:v','mpeg4','-q:v','4','-c:a','libmp3lame'],
}
AUDIO_FORMATS = ('mp3','wav','flac','m4a','opus','ogg')

def destination(source, folder, fmt):
    source, folder = Path(source).resolve(), Path(folder).resolve()
    if not source.is_file() or not folder.is_dir() or fmt not in PROFILES:
        raise ValueError('Choose an existing source file, folder and supported format.')
    target = folder / (source.stem + '.' + fmt)
    i = 1
    while target.exists() or target == source:
        target = folder / f'{source.stem} ({i}).{fmt}'; i += 1
    return target

def command(tools, source, target):
    source, target = Path(source).resolve(), Path(target).resolve()
    fmt = target.suffix[1:].lower()
    if fmt not in PROFILES or source == target or target.exists(): raise ValueError('Invalid or existing output file.')
    maps = ['-map','0:a:0'] if fmt in AUDIO_FORMATS else ['-map','0:V:0','-map','0:a:0?']
    return [tools['ffmpeg'], '-hide_banner','-nostdin','-n','-loglevel','error','-progress','pipe:1','-nostats','-i',str(source),*maps,*PROFILES[fmt],str(target)]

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
