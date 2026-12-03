import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

from minload.core import downloader, sources

A = 'aaaaaaaaaaa'
B = 'bbbbbbbbbbb'


class PlaylistSources(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, name, contents):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding='utf-8')
        return path

    def newpipe(self):
        db = self.root / 'newpipe.db'
        with sqlite3.connect(db) as con:
            con.executescript(f'''
                CREATE TABLE playlists (uid INTEGER PRIMARY KEY, name TEXT);
                CREATE TABLE streams (uid INTEGER PRIMARY KEY, url TEXT);
                CREATE TABLE playlist_stream_join (playlist_id INTEGER, stream_id INTEGER, join_index INTEGER);
                INSERT INTO playlists VALUES (1,'Mix'),(2,'Mix'),(3,'Empty');
                INSERT INTO streams VALUES (1,'https://youtu.be/{A}'),(2,'https://youtu.be/{B}'),
                                            (3,'file:///not-media'),(4,'https://youtube.com/watch?v={A}');
                INSERT INTO playlist_stream_join VALUES (1,1,1),(1,3,2),(1,4,3),(2,2,1);
            ''')
        con.close()
        return db

    def test_backup_keeps_distinct_and_empty_playlists(self):
        db = self.newpipe()
        archive = self.root / 'backup.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as zipped:
            zipped.write(db, 'newpipe.db')
        result, errors = sources.load([str(archive)])
        self.assertEqual(errors, [])
        self.assertEqual([(row.name, len(row.urls)) for row in result], [('Mix', 1), ('Mix', 1), ('Empty', 0)])
        self.assertEqual(len({row.key for row in result}), 3)
        self.assertEqual(sources.load([str(archive)])[0], result)
        self.assertEqual([len(row.urls) for row in sources.load([str(db)])[0]], [1, 1, 0])

    def test_backup_checks_track_budget_while_reading(self):
        db = self.newpipe()
        with patch.object(sources, 'MAX_TRACK_BYTES', 40):
            rows, errors = sources.load([str(db)])
        self.assertEqual(rows, [])
        self.assertIn('too much track data', errors[0])

    def test_same_name_exports_and_bad_neighbor(self):
        first = self.write('one/Mix.m3u8', f'#EXTM3U\nhttps://youtube.com/watch?v={A}\nfile:///local.mp3\n')
        second = self.write('two/Mix.m3u8', f'https://youtu.be/{B}\nhttps://youtube.com/shorts/{B}\n')
        unsupported = self.write('broken.csv', 'x,y\n')
        rows, errors = sources.load([str(first), str(unsupported), str(second), str(first)])
        self.assertEqual([(row.name, len(row.urls)) for row in rows], [('Mix', 1), ('Mix', 1)])
        self.assertNotEqual(rows[0].key, rows[1].key)
        self.assertEqual(len(errors), 1)

    def test_takeout_lastwave_and_share(self):
        takeout = self.write('Export/Trips-videos.csv', f'Playlist ID,Title\n42,Trips\n\nVideo ID,Time Added\n{A},today\n')
        lastwave = self.write('LastWave.csv', 'Artist,Track\nAda,"One, two"\n')
        first, errors = sources.load([str(takeout.parent)])
        self.assertEqual(errors, [])
        self.assertEqual(first[0].name, 'Trips')
        self.assertEqual(sources.video_id(first[0].urls[0]), A)
        rows, errors = sources.load([str(lastwave), f'https://www.youtube.com/watch_videos?video_ids={A},{B}'])
        self.assertEqual(errors, [])
        self.assertTrue(rows[0].search)
        self.assertIn('Ada+One%2C+two', rows[0].urls[0])
        self.assertEqual(len(rows[1].urls), 2)
        self.assertFalse(sources.share_link(f'https://notyoutube.com/watch_videos?video_ids={A}'))
        self.assertIsNone(sources.video_id(f'https://notyoutube.com/watch?v={A}'))

    def test_caps_and_windows_names(self):
        oversized = self.write('huge.m3u', 'x' * 24)
        with patch.object(sources, 'MAX_TEXT', 8):
            rows, errors = sources.load([str(oversized)])
            self.assertFalse(rows)
            self.assertIn('too large', errors[0])
        for name in ('CON.txt', 'LPT¹.mp3', 'AUX', 'NUL .x', '.'):
            safe = sources.folder_name(name)
            self.assertFalse(sources.RESERVED.match(safe))
            (self.root / safe).mkdir()
        self.assertFalse(downloader.valid_url('https://@example.org/file'))

    def test_archive_reports_profile_membership_only(self):
        row = sources.Playlist('key', 'Mix', 'fixture', (f'https://youtu.be/{A}', 'https://example.test/tone'), False)
        mp3 = downloader.archive_name('Audio', 'mp3', 'Best')
        m4a = downloader.archive_name('Audio', 'm4a', 'Best')
        self.write(mp3, f'youtube {A}\nyoutube {B}\nsoundcloud unrelated\n')
        self.assertEqual(sources.status(self.root, row, mp3),
                         {'available': True, 'archived': 1, 'new': 0, 'outside': 1, 'unknown': 1})
        self.assertEqual(sources.status(self.root, row, m4a)['archived'], 0)
        self.assertEqual(sources.status(self.root, row, m4a)['new'], 1)
        self.assertEqual(sources.status(self.root, sources.Playlist('k', 'S', 'x', (), True), m4a), {'available': False})
