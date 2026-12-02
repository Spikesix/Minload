import os, tempfile, threading, unittest
from pathlib import Path
from minload.core import device as dev

class Device(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name)
        self.lib=root/'library'; self.player=root/'player'; self.player.mkdir()
        # Names as yt-dlp writes them with --windows-filenames: ： and ？ stand in for : and ?
        trip=self.lib/'Road： trip'; trip.mkdir(parents=True); (self.lib/'.raw').mkdir()
        for i,name in enumerate(('Été & co [x].mp3','Ete and co [x].mp3','Zed？.m4a')):
            f=trip/name; f.write_bytes(b'a'*(i+1)); os.utime(f,(i,i))   # download order: as listed
        for a in (trip/'.minload-audio-mp3-best.txt',trip/'.minload-audio-m4a-192.txt',trip/'.minload-video-webm-best.txt',self.lib/'.minload-audio-mp3-best.txt'):
            a.write_text('youtube x')   # the archives say what Minload saved there, and as what
        (trip/'cover.jpg').write_bytes(b'j'); (trip/'clip.webm').write_bytes(b'v')
        (self.lib/'single.mp3').write_bytes(b's'); (self.lib/'.raw'/'stream.webm').write_bytes(b'r')
        other=self.lib/'Podcasts'; other.mkdir(); (other/'episode.mp3').write_bytes(b'p')   # not Minload's: no archive
    def tearDown(self): self.tmp.cleanup()
    def test_plain_name(self):
        self.assertEqual(dev.plain_name('Beyoncé & Jay‐Z – Déjà Vu？.MP3'),'Beyonce and Jay Z - Deja Vu.mp3')
        self.assertEqual(dev.plain_name('Œuvre.ogg'),'OEuvre.ogg'); self.assertEqual(dev.plain_name('日本.mp3'),'track.mp3')
        self.assertEqual(dev.plain_name('Mr. Brightside'),'Mr. Brightside')   # a folder: no extension to keep
    def test_send(self):
        n,gone=dev.send(self.lib,self.player,style='slash')
        music=self.player/'Music'
        self.assertEqual((n,gone),(4,0)); self.assertTrue((music/'single.mp3').is_file())
        for gone in ('.raw','Podcasts','Road： trip/clip.webm','Road： trip/cover.jpg'): self.assertFalse((music/gone).exists(),gone)
        self.assertEqual(sorted(p.name for p in (music/'Road： trip').iterdir()),['Ete and co [x].mp3','Zed？.m4a','Été & co [x].mp3'])
        self.assertEqual((music/'Road： trip.m3u8').read_bytes(),'#EXTM3U\r\nRoad： trip/Été & co [x].mp3\r\nRoad： trip/Ete and co [x].mp3\r\nRoad： trip/Zed？.m4a\r\n'.encode())
        self.assertEqual(dev.send(self.lib,self.player),(0,0))   # nothing new; the playlist is rewritten with backslashes
        self.assertIn('Road： trip\\Zed？.m4a',(music/'Road： trip.m3u8').read_text(encoding='utf-8'))
        (music/'Road： trip'/'Zed？.m4a').write_bytes(b'x'); (music/'mine.mp3').write_bytes(b'm')
        self.assertEqual(dev.send(self.lib,self.player),(1,0)); self.assertTrue((music/'mine.mp3').is_file())   # a size change is copied; nothing deleted
    def test_plain_send(self):
        copies,lists,_=dev.plan(self.lib,self.player,plain=True)
        names=[t.relative_to(self.player).as_posix() for _,t in copies]
        # two titles meeting on one plain name both arrive
        self.assertEqual(names,['Music/single.mp3','Music/Road- trip/Ete and co x.mp3','Music/Road- trip/Ete and co x (2).mp3','Music/Road- trip/Zed.m4a'])
        self.assertEqual(list(lists.values()),['#EXTM3U\r\nRoad- trip\\Ete and co x.mp3\r\nRoad- trip\\Ete and co x (2).mp3\r\nRoad- trip\\Zed.m4a\r\n'])
    def test_mirror(self):
        dev.send(self.lib,self.player); music=self.player/'Music'; trip=music/'Road： trip'
        (self.lib/'Road： trip'/'Zed？.m4a').unlink()   # dropped from the playlist here
        for extra in (music/'mine.mp3',trip/'notes.txt',music/'Podcasts'/'ep.mp3'): extra.parent.mkdir(exist_ok=True); extra.write_bytes(b'o')
        self.assertEqual(dev.plan(self.lib,self.player)[2],[trip/'Zed？.m4a'])
        self.assertEqual(dev.send(self.lib,self.player),(0,0)); self.assertTrue((trip/'Zed？.m4a').is_file())   # only a mirror deletes
        self.assertEqual(dev.send(self.lib,self.player,mirror=True),(0,1)); self.assertFalse((trip/'Zed？.m4a').exists())
        for extra in (music/'mine.mp3',trip/'notes.txt',music/'Podcasts'/'ep.mp3',trip/'Ete and co [x].mp3'): self.assertTrue(extra.is_file(),extra)
        self.assertNotIn('Zed',(music/'Road： trip.m3u8').read_text(encoding='utf-8'))
        for f in (self.lib/'Road： trip').glob('*.mp3'): f.unlink()   # a playlist emptied here empties its copy
        self.assertEqual(dev.send(self.lib,self.player,mirror=True),(0,2)); self.assertEqual([f.name for f in trip.iterdir()],['notes.txt'])
    def test_cancel(self):
        stop=threading.Event(); stop.set()
        with self.assertRaises(InterruptedError): dev.send(self.lib,self.player,cancelled=stop)
