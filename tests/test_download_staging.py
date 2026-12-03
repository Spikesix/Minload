"""Exercise download publication with real engines on synthetic media over loopback."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from minload.core import download_staging, downloader
from minload.core.task_manager import FINAL, TaskManager

TOOLS = {name: shutil.which(name) for name in ('yt-dlp', 'ffmpeg', 'ffprobe')}
ROOT = Path(__file__).resolve().parents[1]
CHILD = '''
import sys, time
sys.path.insert(0, sys.argv[1])
from unittest.mock import patch
from minload.core import downloader
from minload.core.task_manager import FINAL, TaskManager
from pathlib import Path

tools = dict(zip(("yt-dlp", "ffmpeg", "ffprobe"), sys.argv[2:5]))
url, folder, slow = sys.argv[5:8]
real = downloader.command
def command(*args, **kwargs):
    result = real(*args, **kwargs)
    if slow == "slow":
        result[1:1] = ["--postprocessor-args", "ExtractAudio+ffmpeg_i:-re",
                       "--postprocessor-args", "ExtractAudio+ffmpeg_o:-flush_packets 1"]
    return result
with patch.object(downloader, "command", side_effect=command):
    tm = TaskManager()
    job = tm.add("Download", "fixture", dict(url=url, folder=folder, kind="Audio", fmt="mp3", quality="Best"))
    end = time.monotonic() + 120
    while job["status"] not in FINAL and time.monotonic() < end:
        tm.tick(tools)
        time.sleep(.025)
    print(job["status"], job["detail"], flush=True)
    sys.exit(job["status"] != "Completed")
'''


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(all(TOOLS.values()), 'yt-dlp, FFmpeg and FFprobe required')
class DownloadStaging(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.media = self.root / 'media'
        self.media.mkdir()
        self.folder = self.root / 'saved'
        self.folder.mkdir()
        self.tm = TaskManager()
        subprocess.run([TOOLS['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=523:duration=12',
                        '-c:a', 'libopus', str(self.media / 'tone.webm')], check=True)
        self.http = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(QuietHandler, directory=self.media))
        self.addCleanup(self.http.server_close)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.http.shutdown)
        self.url = f'http://127.0.0.1:{self.http.server_port}/tone.webm'
        self.archive = self.folder / downloader.archive_name('Audio', 'mp3', 'Best')

    def add(self):
        return self.tm.add('Download', 'fixture',
                           dict(url=self.url, folder=str(self.folder), kind='Audio', fmt='mp3', quality='Best'))

    def wait(self, condition, timeout=90):
        deadline = time.monotonic() + timeout
        while not condition():
            self.assertLess(time.monotonic(), deadline, self.tm.jobs)
            self.tm.tick(TOOLS)
            time.sleep(.025)

    def engine_options(self, *options):
        real = downloader.command

        def command(*args, **kwargs):
            result = real(*args, **kwargs)
            result[1:1] = options
            return result
        return patch.object(downloader, 'command', side_effect=command)

    def partial_exists(self):
        try:
            return any(file.stat().st_size > 8192 for file in self.root.rglob('*.mp3'))
        except FileNotFoundError:
            return False

    def assert_full(self):
        files = list(self.folder.glob('*.mp3'))
        self.assertEqual(len(files), 1)
        duration = subprocess.check_output([TOOLS['ffprobe'], '-v', 'error', '-show_entries', 'format=duration',
                                            '-of', 'csv=p=0', str(files[0])], text=True)
        self.assertGreater(float(duration), 11.9)
        self.assertEqual(self.archive.read_text().splitlines(), ['generic tone'])

    def launch_instance(self, slow=False):
        process = subprocess.Popen([sys.executable, '-I', '-S', '-B', '-c', CHILD, str(ROOT),
                                    *TOOLS.values(), self.url, str(self.folder), 'slow' if slow else 'normal'],
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        def stop():
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=10)
        self.addCleanup(stop)
        return process

    def wait_for_child_partial(self, process):
        def partial():
            if process.poll() is not None:
                out, _ = process.communicate()
                self.fail('The test instance ended before FFmpeg wrote a partial file: ' + out)
            return self.partial_exists()
        self.wait(partial)

    def test_real_cancel_and_retry(self):
        first = self.add()
        with self.engine_options('--postprocessor-args', 'ExtractAudio+ffmpeg_i:-re',
                                 '--postprocessor-args', 'ExtractAudio+ffmpeg_o:-flush_packets 1'):
            self.wait(self.partial_exists)
            self.assertEqual(list(self.folder.glob('*.mp3')), [])
            self.tm.cancel(first['id'])
            self.wait(lambda: first['status'] in FINAL)
        self.assertEqual(first['status'], 'Cancelled')
        self.assertFalse(self.archive.exists())
        self.assertEqual(list(self.folder.glob('.ml*')), [])
        second = self.add()
        self.wait(lambda: second['status'] in FINAL)
        self.assertEqual(second['status'], 'Completed', second['logs'])
        self.assert_full()

    @unittest.skipUnless(os.name == 'nt', 'Windows crash also verifies Job Object containment')
    def test_worker_crash_and_retry(self):
        process = self.launch_instance(slow=True)
        self.wait_for_child_partial(process)
        process.kill()
        process.communicate(timeout=10)  # FFmpeg cannot keep the pipe open after its owner exits.
        self.assertEqual(list(self.folder.glob('*.mp3')), [])
        self.assertFalse(self.archive.exists())
        self.assertTrue(list(self.folder.glob('.ml*')))
        second = self.add()
        self.wait(lambda: second['status'] in FINAL)
        self.assertEqual(second['status'], 'Completed', second['logs'])
        self.assert_full()

    def test_ffmpeg_failure_keeps_archive_clean(self):
        job = self.add()
        with self.engine_options('--postprocessor-args', 'ExtractAudio+ffmpeg_o:-minload_invalid_test_option'):
            self.wait(lambda: job['status'] in FINAL)
        self.assertEqual(job['status'], 'Failed', job['logs'])
        self.assertFalse(self.archive.exists())
        self.assertEqual(list(self.folder.glob('*.mp3')), [])
        retry = self.add()
        self.wait(lambda: retry['status'] in FINAL)
        self.assert_full()

    def test_two_instances_share_archive_safely(self):
        first = self.launch_instance(slow=True)
        self.wait_for_child_partial(first)
        second = self.launch_instance()
        out1, _ = first.communicate(timeout=90)
        out2, _ = second.communicate(timeout=90)
        self.assertEqual(first.returncode, 0, out1)
        self.assertEqual(second.returncode, 0, out2)
        self.assertIn('1 file saved', out1)
        self.assertIn('Nothing new', out2)
        self.assert_full()

    def test_existing_unverified_file_is_retained_and_unarchived(self):
        existing = self.folder / 'tone [tone] [audio-mp3-best].mp3'
        existing.write_bytes(b'pre-existing user data')
        job = self.add()
        self.wait(lambda: job['status'] in FINAL)
        self.assertEqual(existing.read_bytes(), b'pre-existing user data')
        self.assertEqual(job['status'], 'Failed', job['logs'])
        self.assertFalse(self.archive.exists())

    def test_next_job_waits_for_cleanup(self):
        first, second = self.add(), self.add()
        entered, release = threading.Event(), threading.Event()
        discard = download_staging.discard

        def slow_cleanup(*args):
            entered.set()
            release.wait(5)
            return discard(*args)

        with patch.object(download_staging, 'discard', side_effect=slow_cleanup):
            try:
                self.wait(entered.is_set)
                self.tm.tick(TOOLS)
                self.assertNotIn(first['status'], FINAL)
                self.assertEqual(second['status'], 'Queued')
            finally:
                release.set()
            self.wait(lambda: second['status'] in FINAL)
        self.assertEqual(second['status'], 'Completed', second['logs'])
        self.assert_full()
