import sqlite3, tempfile, unittest, zipfile
from pathlib import Path
from minload.core import sources as s, downloader as d

class Sources(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def write(self, name, text): p=self.root/name; p.write_text(text,encoding='utf-8'); return p
    def newpipe(self, path):
        con=sqlite3.connect(path)
        con.executescript("""CREATE TABLE playlists(uid INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE streams(uid INTEGER PRIMARY KEY, url TEXT);
            CREATE TABLE playlist_stream_join(playlist_id INTEGER, stream_id INTEGER, join_index INTEGER);
            INSERT INTO playlists VALUES (1,'Run'),(2,'Calm');
            INSERT INTO streams VALUES (1,'https://www.youtube.com/watch?v=aaaaaaaaaaa'),(2,'https://www.youtube.com/watch?v=bbbbbbbbbbb'),(3,'--exec rm');
            INSERT INTO playlist_stream_join VALUES (1,2,1),(1,1,0),(2,1,0),(2,3,1);""")
        con.commit(); con.close(); return path
    def test_newpipe_backup(self):
        db=self.newpipe(self.root/'newpipe.db')
        with zipfile.ZipFile(self.root/'NewPipe.zip','w') as z: z.write(db,'newpipe.db')
        for src in (db, self.root/'NewPipe.zip'):
            lists={p['name']:p['urls'] for p in s.load([str(src)])}
            # in playlist order, and a value that is not a web link never reaches yt-dlp
            self.assertEqual(lists,{'Run':['https://www.youtube.com/watch?v=aaaaaaaaaaa','https://www.youtube.com/watch?v=bbbbbbbbbbb'],'Calm':['https://www.youtube.com/watch?v=aaaaaaaaaaa']})
        with zipfile.ZipFile(self.root/'other.zip','w') as z: z.writestr('a.txt','x')
        with self.assertRaises(ValueError): s.load([str(self.root/'other.zip')])
    def test_exports(self):
        self.write('Road trip-videos.csv','Playlist ID,Title\nPLx,Road trip\n\nVideo ID,Time Added\nccccccccccc,2024\n')
        self.write('Pump.csv','Track,Artist\nOne More Time,Daft Punk\n')
        self.write('Mix.m3u','#EXTM3U\n#EXTINF:-1,A - B\nhttps://music.youtube.com/watch?v=ddddddddddd\n')
        lists={p['name']:p for p in s.load([str(self.root)])}
        self.assertEqual(lists['Road trip']['urls'],['https://music.youtube.com/watch?v=ccccccccccc'])
        self.assertTrue(lists['Pump']['search']); self.assertIn('Daft+Punk+One+More+Time',lists['Pump']['urls'][0])
        self.assertEqual(lists['Mix']['urls'],['https://music.youtube.com/watch?v=ddddddddddd'])
    def test_share_link(self):
        link='https://www.youtube.com/watch_videos?video_ids=aaaaaaaaaaa,bad,bbbbbbbbbbb'
        self.assertEqual(s.load([link]),[{'name':s.SHARE_NAME,'urls':['https://www.youtube.com/watch?v=aaaaaaaaaaa','https://www.youtube.com/watch?v=bbbbbbbbbbb'],'search':False}])
        self.assertIsNone(s.share_link('https://www.youtube.com/watch?v=aaaaaaaaaaa'))
    def test_folder_name(self):
        self.assertEqual(s.folder_name('AC/DC: best?'),'AC_DC_ best_'); self.assertEqual(s.folder_name('CON'),'CON_'); self.assertEqual(s.folder_name(' .. '),'Playlist')
    def test_batch_command(self):
        tools={'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg'}; batch=self.write('b.txt','https://example.org/a\n')
        cmd=d.command(tools,'',self.root,'Audio','mp3','Best',batch=batch,album='Run: 100%',search=True,adjust={'metadata':True})
        self.assertEqual(cmd[cmd.index('--print-to-file')+2],str(self.root/d.MANIFEST))
        self.assertEqual(cmd[-2:],['--batch-file',str(batch)]); self.assertIn('--ignore-errors',cmd); self.assertIn('pre_process:#Run\\: 100%%:#(?P<meta_album>.+)',cmd)
        self.assertEqual(cmd[cmd.index('--playlist-items')+1],'1'); self.assertNotIn('--',cmd)
        with self.assertRaises(ValueError): d.command(tools,'',self.root,'Audio','mp3','Best')

    def test_stale_and_prune(self):
        folder=self.root/'Run'; folder.mkdir()
        for name in ('a.mp3','b.mp3','c.mp3'): (folder/name).write_bytes(b'x')
        (folder/d.MANIFEST).write_text(f'Youtube aaaaaaaaaaa\t{folder}/a.mp3\nYoutube bbbbbbbbbbb\t{folder}/b.mp3\nSoundcloud 123\t{folder}/c.mp3\n',encoding='utf-8')
        (folder/'.minload-audio-mp3-best.txt').write_text('youtube aaaaaaaaaaa\nyoutube bbbbbbbbbbb\nsoundcloud 123\n',encoding='utf-8')
        playlist={'name':'Run','urls':['https://music.youtube.com/watch?v=aaaaaaaaaaa','https://soundcloud.com/x'],'search':False}
        # b was dropped; the SoundCloud song has no YouTube id to compare, so it stays
        songs=s.stale(folder,playlist); self.assertEqual(songs,[('bbbbbbbbbbb',folder/'b.mp3')])
        self.assertEqual(s.stale(folder,dict(playlist,search=True)),[])
        self.assertEqual(s.prune(folder,songs,lambda f:False),0); self.assertIn('bbbbbbbbbbb',(folder/'.minload-audio-mp3-best.txt').read_text())   # not moved: still remembered
        self.assertEqual(s.prune(folder,songs,lambda f:f.unlink() or True),1)
        self.assertEqual((folder/'.minload-audio-mp3-best.txt').read_text(),'youtube aaaaaaaaaaa\nsoundcloud 123\n')
        self.assertNotIn('bbbbbbbbbbb',(folder/d.MANIFEST).read_text()); self.assertEqual(s.stale(folder,playlist),[])
        self.assertEqual(s.video_id('https://youtu.be/aaaaaaaaaaa'),'aaaaaaaaaaa'); self.assertIsNone(s.video_id('https://example.org/watch?v=aaaaaaaaaaa'))
    def test_status(self):
        folder=self.root/'Run'; folder.mkdir()
        (folder/d.archive_name('Audio','mp3','Best')).write_text('youtube aaaaaaaaaaa\n')
        p={'name':'Run','urls':['https://www.youtube.com/watch?v=aaaaaaaaaaa','https://www.youtube.com/watch?v=bbbbbbbbbbb','https://soundcloud.com/x'],'search':False}
        self.assertEqual(s.status(folder,p,d.archive_name('Audio','mp3','Best')),{'compared':True,'saved':1,'new':1,'removed':0})
        # another format has its own archive: nothing of it is here yet
        self.assertEqual(s.status(folder,p,d.archive_name('Audio','m4a','Best'))['saved'],0)
        self.assertFalse(s.status(folder,dict(p,search=True),'x')['compared'])
