"""Verify the imported playlist worker with real yt-dlp and FFmpeg."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

from minload.core import downloader
from minload.core.task_manager import FINAL
import test_download_staging as fixtures

TOOLS = fixtures.TOOLS


@unittest.skipUnless(all(TOOLS.values()), 'yt-dlp, FFmpeg and FFprobe required')
class PlaylistEngine(unittest.TestCase):
    setUp = fixtures.DownloadStaging.setUp
    wait = fixtures.DownloadStaging.wait

    def payload(self, links, name='Road: 100% Μελωδία'):
        return dict(url='', links=tuple(links), folder=str(self.folder), kind='Audio', fmt='mp3', quality='Best',
                    adjust={'metadata': True}, album=name)

    def probe_album(self, path):
        return subprocess.check_output(
            [TOOLS['ffprobe'], '-v', 'error', '-show_entries', 'format_tags=album',
             '-of', 'default=noprint_wrappers=1:nokey=1', str(path)], text=True, encoding='utf-8').strip()

    def test_playlist_runs_past_unavailable_and_archives_only_saved_track(self):
        missing = self.url.replace('tone.webm', 'missing.webm')
        job = self.tm.add('Download', 'Road', self.payload((missing, self.url)))
        self.wait(lambda: job['status'] in FINAL)
        self.assertEqual(job['status'], 'Failed', job['logs'])
        self.assertIn('1 saved', job['detail'])
        self.assertIn('1 could not be saved', job['detail'])
        self.assertEqual(self.archive.read_text().splitlines(), ['generic tone'])
        self.assertEqual(self.probe_album(Path(job['output'])), 'Road: 100% Μελωδία')
        self.assertFalse(list(self.folder.glob('.ml*')))

    def test_batch_does_not_treat_failed_postprocessing_as_saved(self):
        second = self.media / 'second.webm'
        shutil.copyfile(self.media / 'tone.webm', second)
        other = self.url.replace('tone.webm', second.name)
        job = self.tm.add('Download', 'Road', self.payload((self.url, other)))
        real = downloader.command

        def command(*args, **kwargs):
            result = real(*args, **kwargs)
            result[1:1] = ['--postprocessor-args', 'ExtractAudio+ffmpeg_o:-minload_invalid_test_option']
            return result
        with patch.object(downloader, 'command', side_effect=command):
            self.wait(lambda: job['status'] in FINAL)
        self.assertEqual(job['status'], 'Failed', job['logs'])
        self.assertIn('0 saved', job['detail'])
        self.assertIn('2 could not be saved', job['detail'])
        self.assertFalse(self.archive.exists())
        self.assertFalse(list(self.folder.glob('*.mp3')))

    def test_batch_progress_covers_every_track(self):
        second = self.media / 'second.webm'
        shutil.copyfile(self.media / 'tone.webm', second)
        other = self.url.replace('tone.webm', second.name)
        with patch.object(self.tm.events, 'put', wraps=self.tm.events.put) as events:
            job = self.tm.add('Download', 'Road', self.payload((self.url, other)))
            self.wait(lambda: job['status'] in FINAL)
        self.assertEqual(job['status'], 'Completed', job['logs'])
        updates = [args[0][1] for args, _ in events.call_args_list if args[0][0] == job['id']]
        first = [event['progress'] for event in updates if event.get('detail', '').startswith('0 of 2 saved')
                 and event.get('progress', -1) >= 0]
        second = [event['progress'] for event in updates if event.get('detail', '').startswith('1 of 2 saved')
                  and event.get('progress', -1) >= 0]
        self.assertTrue(first and second)
        self.assertLessEqual(max(first), 50)
        self.assertGreaterEqual(min(second), 50)
        self.assertEqual(len(list(self.folder.glob('*.mp3'))), 2)

    def test_album_fallback_keeps_the_original_album(self):
        raw = dict(id='tone', title='tone', url=self.url, ext='webm', webpage_url=self.url,
                   extractor='generic', extractor_key='Generic', album='Original album',
                   playlist_title='Ordinary playlist')
        info = self.root / 'info.json'
        info.write_text(json.dumps(raw), encoding='utf-8')
        opts = self.payload(())
        opts.update(url=self.url, info_json=str(info), playlist=True, album=None)
        job = self.tm.add('Download', 'Road', opts)
        self.wait(lambda: job['status'] in FINAL)
        self.assertEqual(job['status'], 'Completed', job['logs'])
        self.assertEqual(self.probe_album(Path(job['output'])), 'Original album')
