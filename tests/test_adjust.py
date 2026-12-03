import json, tempfile, unittest, shutil, subprocess, sys, time
from pathlib import Path
from minload.core import downloader as d, converter as c, timecode as t
from minload.core.task_manager import TaskManager

T = {'ffmpeg': 'ffmpeg', 'ffprobe': 'ffprobe', 'yt-dlp': 'yt-dlp'}
INFO = {'duration': 120.0, 'streams': [
    {'index': 0, 'codec_type': 'video', 'codec_name': 'h264', 'height': 1080, 'avg_frame_rate': '60/1'},
    {'index': 1, 'codec_type': 'audio', 'codec_name': 'aac'}, {'index': 2, 'codec_type': 'audio', 'codec_name': 'opus'},
    {'index': 3, 'codec_type': 'subtitle', 'codec_name': 'subrip'}, {'index': 4, 'codec_type': 'subtitle', 'codec_name': 'hdmv_pgs_subtitle'},
    {'index': 5, 'codec_type': 'video', 'codec_name': 'mjpeg', 'disposition': {'attached_pic': 1}}]}

def wait(test, tm, tools):
    until = time.monotonic() + 120   # an upper bound: a busy machine must not fail a correct conversion
    while time.monotonic() < until:
        tm.tick(tools)
        if all(j['status'] in ('Completed', 'Failed', 'Cancelled') for j in tm.jobs): return
        time.sleep(.02)
    test.fail('Queue timed out')

class Adjust(unittest.TestCase):
    """The optional Adjust station: nothing changes without it, and what it asks for reaches the engines."""
    def setUp(self): self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def plan(self, fmt, adjust=None, info=INFO):
        src = self.root / 'in.mkv'; src.touch(); return c.plan(T, src, self.root / ('out.' + fmt), adjust, info)
    @staticmethod
    def maps(args): return [args[i + 1] for i, x in enumerate(args) if x == '-map']

    def test_timecode(self):
        self.assertEqual(t.parse('90'), 90); self.assertEqual(t.parse('1:30'), 90); self.assertEqual(t.parse('1:02:03.5'), 3723.5); self.assertIsNone(t.parse(' '))
        for bad in ('1:75', 'abc', '-3'):
            with self.assertRaises(ValueError): t.parse(bad)
        self.assertEqual(t.clock(90), '1:30'); self.assertEqual(t.tag(3723), '1h02m03s')

    def test_unadjusted_keeps_every_track_it_can(self):
        args, notes, secs = self.plan('mp4')
        self.assertEqual(self.maps(args), ['0:0', '0:1', '0:2', '0:3'])   # cover art and the picture subtitle stay out
        self.assertIn('mov_text', args); self.assertIn('picture subtitles', notes[0]); self.assertEqual(secs, 120)
        self.assertEqual(args[args.index('-c:v') + 1], 'libx264'); self.assertEqual(args[args.index('-crf') + 1], '21')
        mkv, notes, _ = self.plan('mkv'); self.assertEqual(self.maps(mkv), ['0:0', '0:1', '0:2', '0:3', '0:4']); self.assertEqual(notes, [])
        mp3, _, _ = self.plan('mp3'); self.assertEqual(self.maps(mp3), ['0:1']); self.assertIn('-vn', mp3)

    def test_profiles_unchanged(self):
        self.assertEqual(c.PROFILES['mp4'], ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-c:a', 'aac', '-movflags', '+faststart'])
        self.assertEqual(c.PROFILES['mp3'], ['-vn', '-c:a', 'libmp3lame', '-q:a', '2'])
        self.assertEqual(c.PROFILES['avi'], ['-c:v', 'mpeg4', '-q:v', '4', '-c:a', 'libmp3lame'])

    def test_copy_trim_and_tracks(self):
        args, notes, secs = self.plan('mp4', {'copy': True, 'start': '0:30', 'end': '1:00', 'audio': 0, 'height': 720})
        self.assertEqual(args[args.index('-c:v') + 1], 'copy'); self.assertEqual(args[args.index('-c:a') + 1], 'copy'); self.assertNotIn('-vf', args)
        self.assertLess(args.index('-ss'), args.index('-i')); self.assertEqual(args[args.index('-t') + 1], '30'); self.assertEqual(secs, 30)
        self.assertEqual(self.maps(args), ['0:0', '0:1']); self.assertIn('Subtitles left out', notes[0]); self.assertIn('keyframe', notes[-1])
        ends, _, _ = self.plan('mkv', {'end': '1:00'}); self.assertIn('0:3', self.maps(ends))
        webm, notes, _ = self.plan('webm', {'copy': True})
        self.assertEqual(webm[webm.index('-c:v') + 1], 'libvpx-vp9'); self.assertIn('H.264 cannot be copied', notes[0])

    def test_size_resolution_and_sound(self):
        args, _, _ = self.plan('mp4', {'sizeMb': 25, 'height': 720, 'fps': 30, 'mute': True, 'normalize': True})
        self.assertIn('-b:v', args); self.assertNotIn('-crf', args); self.assertIn('scale=-2:720,fps=30', args); self.assertIn('-an', args)
        self.assertNotIn('0:1', self.maps(args))
        with self.assertRaisesRegex(ValueError, 'too small'): self.plan('mp4', {'sizeMb': 1})
        with self.assertRaisesRegex(ValueError, 'after its start'): self.plan('mp4', {'start': '1:00', 'end': '0:30'})
        with self.assertRaisesRegex(ValueError, 'after the file ends'): self.plan('mp4', {'start': '5:00'})
        loud, _, _ = self.plan('m4a', {'normalize': True, 'quality': 'high'})
        self.assertIn('loudnorm=I=-16:TP=-1.5:LRA=11', loud); self.assertIn('256k', loud)
        nosub, _, _ = self.plan('mkv', {'subtitles': False}); self.assertEqual(self.maps(nosub), ['0:0', '0:1', '0:2'])

    def test_download_unadjusted_is_unchanged(self):
        a = d.command(T, 'https://example.org/a', self.root, 'Video', 'mp4', 'Best')
        b = d.command(T, 'https://example.org/a', self.root, 'Video', 'mp4', 'Best', adjust={})
        self.assertEqual(a, b)
        from unittest.mock import patch
        with patch.object(d, 'path_limit', return_value=None):   # where paths have room, names keep their full length
            a = d.command(T, 'https://example.org/a', self.root, 'Video', 'mp4', 'Best')
        self.assertEqual(a[a.index('-o') + 1], '%(title).140B [%(id).32B] [video-mp4-best].%(ext)s')

    def test_download_adjustments(self):
        cmd = d.command(T, 'https://example.org/a', self.root, 'Video', 'mkv', 'Best', True, True,
                        adjust={'start': '0:30', 'end': '1:45', 'items': '1-3, 7', 'subtitles': True, 'subLangs': 'el,en', 'embed': True, 'rate': 5, 'name': 'title'})
        self.assertEqual(cmd[cmd.index('--download-sections') + 1], '*30-105'); self.assertNotIn('--download-archive', cmd)
        self.assertEqual(cmd[cmd.index('--playlist-items') + 1], '1-3,7'); self.assertNotIn('--write-subs', cmd)   # a part goes without subtitles
        subs = d.command(T, 'https://example.org/a', self.root, 'Video', 'mkv', 'Best', adjust={'subtitles': True, 'subLangs': 'el en'})
        self.assertEqual(subs[subs.index('--sub-langs') + 1], 'el,en'); self.assertIn('--embed-subs', subs); self.assertNotIn('--playlist-items', subs)
        self.assertIn('--embed-thumbnail', cmd); self.assertEqual(cmd[cmd.index('--limit-rate') + 1], '5M')
        self.assertRegex(cmd[cmd.index('-o') + 1], r'^%\(title\)\.\d+B \[part 0m30s-1m45s\]\.%\(ext\)s$')
        audio = d.command(T, 'https://example.org/a', self.root, 'Audio', 'wav', 'Best', adjust={'subtitles': True, 'embed': True})
        exact = d.command(T, 'https://example.org/a', self.root, 'Video', 'mp4', 'Best', adjust={'start': '10', 'exact': True})
        self.assertIn('--force-keyframes-at-cuts', exact); self.assertEqual(exact[exact.index('--download-sections') + 1], '*10-inf')
        self.assertNotIn('--force-keyframes-at-cuts', d.command(T, 'https://example.org/a', self.root, 'Video', 'mp4', 'Best', adjust={'exact': True}))
        self.assertNotIn('--write-subs', audio); self.assertNotIn('--embed-thumbnail', audio); self.assertIn('--embed-metadata', audio)
        for bad in ({'items': '1;rm'}, {'subLangs': 'en;el'}, {'rate': 3}, {'start': '2:00', 'end': '1:00'}):
            with self.assertRaises(ValueError): d.command(T, 'https://example.org/a', self.root, 'Video', 'mp4', 'Best', True, adjust=bad)

    def test_download_extras_are_independent(self):
        u = 'https://example.org/a'; cmd = lambda kind, fmt, extra, playlist=False: d.command(T, u, self.root, kind, fmt, 'Best', playlist, adjust=extra)
        has = lambda args, *flags: [f for f in flags if f in args]
        meta = cmd('Audio', 'mp3', {'metadata': True})
        self.assertEqual(has(meta, '--embed-metadata', '--embed-chapters', '--embed-thumbnail', '--write-thumbnail'), ['--embed-metadata', '--embed-chapters'])
        cover = cmd('Video', 'mp4', {'cover': True})
        self.assertEqual(has(cover, '--embed-metadata', '--embed-thumbnail', '--write-thumbnail'), ['--embed-thumbnail'])
        image = cmd('Audio', 'm4a', {'coverFile': True})
        self.assertEqual(has(image, '--embed-metadata', '--embed-thumbnail', '--write-thumbnail'), ['--write-thumbnail'])
        self.assertEqual(image[image.index('--convert-thumbnails') + 1], 'jpg'); self.assertIn('--no-write-playlist-metafiles', image)
        for kind, fmt in (('Audio', 'wav'), ('Audio', 'webm'), ('Video', 'webm')):   # no room for a picture: the cover is left out, nothing else
            args = cmd(kind, fmt, {'metadata': True, 'cover': True, 'coverFile': True})
            self.assertNotIn('--embed-thumbnail', args); self.assertIn('--write-thumbnail', args); self.assertIn('--embed-metadata', args)
            self.assertEqual('--embed-chapters' in args, fmt != 'wav')
        self.assertNotIn('--embed-chapters', cmd('Audio', 'flac', {'metadata': True}))
        part = cmd('Video', 'mp4', {'metadata': True, 'cover': True, 'start': '2', 'end': '8'})   # the whole video's chapters would be out of time
        self.assertIn('--embed-metadata', part); self.assertIn('--embed-thumbnail', part); self.assertNotIn('--embed-chapters', part)
        for kind, fmt in (('Audio', f) for f in ('mp3', 'm4a', 'opus', 'flac')):
            self.assertIn('--embed-thumbnail', cmd(kind, fmt, {'cover': True}))
        for fmt in ('mp4', 'mkv'): self.assertIn('--embed-thumbnail', cmd('Video', fmt, {'cover': True}))
        listed = cmd('Video', 'mkv', {'metadata': True, 'cover': True, 'coverFile': True, 'items': '1-2'}, True)
        self.assertIn('--yes-playlist', listed); self.assertEqual(listed[listed.index('--playlist-items') + 1], '1-2')
        self.assertEqual(has(listed, '--embed-metadata', '--embed-thumbnail', '--write-thumbnail'), ['--embed-metadata', '--embed-thumbnail', '--write-thumbnail'])
        self.assertEqual(cmd('Video', 'mp4', {'embed': True}), cmd('Video', 'mp4', {'metadata': True, 'cover': True}))   # the older single switch
        self.assertEqual(cmd('Video', 'mp4', {'metadata': False, 'cover': False, 'coverFile': False}), cmd('Video', 'mp4', {}))

    def test_display_title_strips_part_tag(self):
        try: from minload.controller import display_title, adjust_label
        except ImportError: self.skipTest('PySide6 not installed')
        self.assertEqual(display_title('Song [abcdef12] [audio-mp3-best] [part 0m30s-1m45s].mp3'), 'Song')
        self.assertEqual(adjust_label({'start': '30', 'end': '1:45', 'sizeMb': 25}), ' · 0:30–1:45 · ≤ 25 MB')
        self.assertEqual(adjust_label({}), '')

    def test_cancelled_playlist_says_what_was_saved(self):
        from unittest.mock import patch
        saved = self.root / 'first.mp4'

        def command(tools, staging=None, **options):
            if staging is None:
                return []
            path = staging / '1-first.mp4'
            receipt = json.dumps({'filepath': str(path)})
            script = (f'from pathlib import Path; import time; Path({str(path)!r}).write_bytes(b"fixture"); '
                      f'print({("MINLOAD_FILE " + receipt)!r}, flush=True); time.sleep(20)')
            return [sys.executable, '-c', script]

        tm = TaskManager()
        job = tm.add('Download', 'list', dict(folder=str(self.root), kind='Video', fmt='mp4', quality='Best'))
        with patch.object(d, 'command', side_effect=command):
            until = time.monotonic() + 60
            while time.monotonic() < until and not job.get('output'): tm.tick({}); time.sleep(.05)
            tm.cancel(job['id']); wait(self, tm, {})
        self.assertEqual(job['status'], 'Cancelled'); self.assertIn('1 file already saved', job['detail']); self.assertEqual(job['output'], str(saved))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg not installed')
    def test_real_conversion_keeps_tracks(self):
        ff = shutil.which('ffmpeg'); probe = shutil.which('ffprobe'); srt = self.root / 's.srt'; src = self.root / 'two tracks.mkv'
        srt.write_text('1\n00:00:00,000 --> 00:00:01,000\nHello\n', encoding='utf-8')
        subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'color=c=blue:s=160x120:d=2', '-f', 'lavfi', '-i', 'sine=f=440:d=2', '-f', 'lavfi', '-i', 'sine=f=660:d=2', '-i', str(srt),
                        '-map', '0', '-map', '1', '-map', '2', '-map', '3', '-c:v', 'libx264', '-c:a', 'aac', '-c:s', 'srt', '-metadata:s:a:1', 'language=ell', str(src)], check=True)
        tools = {'ffmpeg': ff, 'ffprobe': probe}
        tm = TaskManager(); tm.add('Convert', src.name, dict(source=str(src), folder=str(self.root), fmt='mp4'))
        tm.add('Convert', src.name, dict(source=str(src), folder=str(self.root), fmt='mkv', adjust={'start': '0.5', 'end': '1.5'}))
        tm.add('Convert', src.name, dict(source=str(src), folder=str(self.root), fmt='mov', adjust={'copy': True}))
        wait(self, tm, tools)
        for j in tm.jobs: self.assertEqual(j['status'], 'Completed', j['logs'])
        kinds = lambda f: [s['codec_type'] for s in c.probe(tools, f)['streams']]
        self.assertEqual(kinds(tm.jobs[0]['output']), ['video', 'audio', 'audio', 'subtitle'])
        self.assertEqual(kinds(tm.jobs[1]['output']), ['video', 'audio', 'audio'])
        self.assertAlmostEqual(c.probe(tools, tm.jobs[1]['output'])['duration'], 1.0, delta=.1)
        self.assertEqual(kinds(tm.jobs[2]['output']), ['video', 'audio', 'audio', 'subtitle'])
        self.assertTrue(tm.jobs[2]['stage'] == 'Saved')
