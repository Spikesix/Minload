"""Windows path limit: every file a download or conversion writes must fit in 259 UTF-16 units without long-path support."""
import functools, http.server, os, re, shutil, subprocess, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote
from minload.core import downloader as d, converter as c, paths as p
from minload.core.task_manager import TaskManager

LIMIT = p.WINDOWS_PATH_LIMIT

def widest(template):
    """The longest name a template can produce: every field filled to its byte cap with one-unit characters."""
    return re.sub(r'%\([^)]*\)\.(\d+)B', lambda m: 'x' * int(m.group(1)), template)

def tool(name):
    local = Path(__file__).resolve().parents[1] / 'data' / 'tools'
    for candidate in (local / name / (name + '.exe'), local / (name + '.exe')):
        if candidate.is_file(): return str(candidate)
    return shutil.which(name)

def run(test, tm, tools, timeout=120):
    until = time.monotonic() + timeout
    while time.monotonic() < until and any(j['status'] not in ('Completed', 'Failed', 'Cancelled') for j in tm.jobs):
        tm.tick(tools); time.sleep(.05)
    for job in tm.jobs:
        test.assertEqual(job['status'], 'Completed', job['detail'] + '\n' + '\n'.join(job['logs'][-8:]))

class Paths(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()

    def test_units_and_trim(self):
        self.assertEqual(p.units('abc'), 3); self.assertEqual(p.units('αβγ'), 3); self.assertEqual(p.units('a✨😀'), 4)
        self.assertEqual(p.trim('ab😀cd', 3), 'ab'); self.assertEqual(p.trim('ab😀cd', 4), 'ab😀'); self.assertEqual(p.trim('abc. d', 5), 'abc')

    def test_every_download_name_fits(self):
        with patch.object(d, 'path_limit', return_value=LIMIT):
            for depth in range(3, 200, 7):
                folder = 'C:\\' + 'f' * depth
                for style in d.NAMES:
                    for profile in ('video-mp4-best', 'video-webm-2160p', 'audio-flac-best'):
                        for clip in ('', ' [part 1h02m03s-1h05m00s]'):
                            try: stem = d.stem_template(style, profile, clip, folder)
                            except ValueError as e: self.assertIn('shorter path', str(e)); continue
                            self.assertLessEqual(len(folder) + 1 + len(widest(stem)) + d.SUFFIX_ROOM, LIMIT, (folder, stem))
            # a usual folder keeps long, readable titles; a very deep one is refused before anything starts
            usual = d.stem_template('profile', 'video-mp4-1080p', '', 'C:\\Users\\Someone\\Downloads')
            self.assertGreaterEqual(int(re.search(r'title\)\.(\d+)B', usual).group(1)), 100)
            with self.assertRaisesRegex(ValueError, 'shorter path'): d.stem_template('profile', 'video-mp4-best', '', 'C:\\' + 'f' * 180)
            deep = self.root / ('f' * (196 - len(str(self.root)))); deep.mkdir()
            with self.assertRaisesRegex(ValueError, 'shorter path'):
                d.command({'ffmpeg': 'ffmpeg', 'yt-dlp': 'yt-dlp'}, 'https://example.org/a', deep, 'Video', 'mp4', 'Best')

    def test_suffix_room_covers_what_ytdlp_adds(self):
        for suffix in ('.f399-drc.mp4.part-Frag9999.part', '.fhls-2176-1.mp4.part-Frag9999.part', '.temp.webm', '.en-US.vtt', '.webp', '.f251.webm.ytdl'):
            self.assertLessEqual(len(suffix), d.SUFFIX_ROOM, suffix)

    def test_conversion_name_and_staging_fit(self):
        deep = 'C:\\' + 'd' * 190
        src = self.root / ('s' * 120 + '.mkv'); src.touch()
        with patch.object(c, 'path_limit', return_value=LIMIT), patch.object(Path, 'is_dir', return_value=True):
            target = c.destination(src, deep, 'mp4')
            self.assertLessEqual(p.units(str(target.parent)) + c.STAGING_ROOM + p.units(target.stem) + len(' (999).mp4'), LIMIT)
            self.assertTrue(target.stem.startswith('sss')); self.assertLess(len(target.stem), 120)
            self.assertEqual(c.destination(src, self.root, 'mp4').name, src.stem + '.mp4')   # untouched when it fits
            with self.assertRaisesRegex(ValueError, 'shorter path'): c.destination(src, 'C:\\' + 'd' * 240, 'mp4')

    @unittest.skipUnless(os.name == 'nt' and tool('yt-dlp') and tool('ffmpeg') and tool('ffprobe'), 'needs Windows, yt-dlp and FFmpeg')
    def test_real_download_and_conversion_in_deep_folder(self):
        """A 200-character name served over local HTTP, saved and then converted inside a folder whose path is about 150 characters."""
        tools = {'yt-dlp': tool('yt-dlp'), 'ffmpeg': tool('ffmpeg'), 'ffprobe': tool('ffprobe')}
        serve = self.root / 'srv'; serve.mkdir()
        name = 'A very long title ' + 'Ω' * 20 + ' ' + 'x' * 160 + '.mp4'
        subprocess.run([tools['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=160x120:d=2', '-f', 'lavfi', '-i', 'sine=d=2',
                        '-c:v', 'libx264', '-c:a', 'aac', '-shortest', str(serve / 'clip.mp4')], check=True)
        os.replace(serve / 'clip.mp4', serve / name)
        deep = self.root / ('deep folder ' + 'y' * max(1, 150 - len(str(self.root)) - 13)); deep.mkdir()
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args): pass
        handler = functools.partial(Quiet, directory=str(serve))
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f'http://127.0.0.1:{server.server_address[1]}/{quote(name)}'
            tm = TaskManager()
            tm.add('Download', 'long', dict(url=url, folder=str(deep), kind='Video', fmt='mkv', quality='Best', playlist=False, dedupe=True, adjust={'metadata': True}))
            tm.add('Download', 'long', dict(url=url, folder=str(deep), kind='Audio', fmt='mp3', quality='Best', playlist=False, dedupe=True, adjust={'name': 'channel', 'metadata': True}))
            run(self, tm, tools)
        finally: server.shutdown(); server.server_close()
        outputs = [j['output'] for j in tm.jobs]
        for out in outputs:
            self.assertTrue(Path(out).is_file()); self.assertLessEqual(p.units(out), LIMIT); self.assertTrue(Path(out).name.startswith(('A very long', 'Unknown - A very long')), out)
        conv = TaskManager(); conv.add('Convert', 'long', dict(source=outputs[0], folder=str(deep), fmt='mp4'))
        run(self, conv, tools)
        self.assertTrue(Path(conv.jobs[0]['output']).is_file()); self.assertLessEqual(p.units(conv.jobs[0]['output']), LIMIT)
        self.assertEqual([x.name for x in deep.iterdir() if x.name.startswith('.minload-') and x.is_dir()], [])   # staging cleaned up

if __name__ == '__main__': unittest.main()
