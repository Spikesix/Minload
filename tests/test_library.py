import tempfile, unittest
from pathlib import Path
from minload.core import library as lib, downloader as d

class Library(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        run=self.root/'Run'; run.mkdir(); (self.root/'Notes').mkdir(); (self.root/'Notes'/'a.mp3').write_bytes(b'x')   # no archive: not Minload's
        (run/'One [aaaaaaaaaaa] [audio-mp3-best].mp3').write_bytes(b'1'); (run/'Two.mp3').write_bytes(b'2'); (run/'Mine.mp3').write_bytes(b'3')
        (run/'Old title only.mp3').write_bytes(b'4')
        (run/d.archive_name('Audio','mp3','Best')).write_text('youtube aaaaaaaaaaa\nyoutube bbbbbbbbbbb\nyoutube ccccccccccc\nyoutube ddddddddddd\n')
        (run/d.MANIFEST).write_text(f'Youtube bbbbbbbbbbb\t{run}/Two.mp3\nYoutube ccccccccccc\t{run}/Three.mp3\n')   # Three was deleted
        (run/d.WORK).mkdir()
        self.run_=run
    def tearDown(self): self.tmp.cleanup()
    def test_scan(self):
        rows=lib.scan(self.root)
        self.assertEqual([r['name'] for r in rows],['Run'])
        r=rows[0]
        self.assertEqual((r['songs'],r['formats'],r['missing'],r['unchecked'],r['leftover']),(4,['MP3'],1,1,True))
        # Mine.mp3 and the old title-only file cannot be tied to a video: reported, never touched
        self.assertEqual(lib.check(self.run_)['foreign'],['Mine.mp3','Old title only.mp3'])
    def test_formats(self):
        # the same song in MP3 and M4A: each archive is checked against its own file only
        (self.run_/d.archive_name('Audio','m4a','Best')).write_text('youtube bbbbbbbbbbb\n')
        with open(self.run_/d.MANIFEST,'a') as f: f.write(f'Youtube bbbbbbbbbbb\t{self.run_}/Two.m4a\n')
        c=lib.check(self.run_)
        self.assertEqual(c['missing'],{d.archive_name('Audio','m4a','Best'):['bbbbbbbbbbb'],d.archive_name('Audio','mp3','Best'):['ccccccccccc']})
    def test_profile(self):
        self.assertEqual(lib.profile(d.archive_name('Audio','mp3','Best')),('Audio','mp3','Best')); self.assertEqual(lib.profile('.minload-video-mp4-1080p.txt'),('Video','mp4','1080p'))
