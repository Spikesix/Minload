import json, tempfile, unittest, shutil, subprocess, sys, time, hashlib, zipfile
from pathlib import Path
from minload.core import downloader as d, converter as c, dependencies as dep
from minload.core.history import History
from minload.core.task_manager import TaskManager
from minload.core.process_manager import ProcessManager, Cancelled

class Core(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def test_url(self):
        for url in ('https://example.org/a','http://example.org?a=1&b=2'): self.assertTrue(d.valid_url(url))
        for url in ('--help','file:///etc/passwd','https://','https://u:p@example.org','https://a b'): self.assertFalse(d.valid_url(url))
    def test_video_format_and_quality(self):
        cmd=d.command({'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg','deno':'deno'},'https://example.org/a',self.root,'Video','mp4','720p',True)
        self.assertIn('bv*[height<=720]+ba/b[height<=720]',cmd); self.assertIn('--yes-playlist',cmd); self.assertEqual(cmd[cmd.index('--remux-video')+1],'mp4'); self.assertNotIn('--recode-video',cmd); self.assertEqual(cmd[-2],'--')
    def test_archive_separation(self):
        tools={'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg'}
        a=d.command(tools,'https://example.org',self.root,'Audio','mp3','192'); b=d.command(tools,'https://example.org',self.root,'Video','mp4','Best')
        self.assertNotEqual(a[a.index('--download-archive')+1],b[b.index('--download-archive')+1]); self.assertIn('192K',a)
    def test_music_tags(self):
        tools={'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg'}; url='https://example.org/a'
        aq=lambda cmd: cmd[cmd.index('--audio-quality')+1]
        self.assertEqual(aq(d.command(tools,url,self.root,'Audio','m4a','Best')),'192K')
        self.assertEqual(aq(d.command(tools,url,self.root,'Audio','mp3','Best')),'0')
        self.assertEqual(aq(d.command(tools,url,self.root,'Audio','m4a','256')),'256K')
        album=lambda *a: '--parse-metadata' in d.command(tools,url,self.root,*a,adjust={'metadata':True})
        self.assertTrue(album('Audio','mp3','Best',True))
        self.assertFalse(album('Audio','mp3','Best',False)); self.assertFalse(album('Video','mp4','Best',True))
    def test_work_folder(self):
        cmd=d.command({'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg'},'https://example.org/a',self.root,'Audio','mp3','Best')
        # a stopped conversion stays in the work folder instead of passing for a saved file
        self.assertIn('temp:'+str(self.root.resolve()/d.WORK),cmd)
    def test_progress(self):
        self.assertEqual(d.parse_line('MINLOAD_PROGRESS {"downloaded_bytes":25,"total_bytes":100}')['progress'],25)
        self.assertEqual(d.parse_line('MINLOAD_PROGRESS {}')['progress'],-1)
        self.assertEqual(d.parse_line('MINLOAD_PROGRESS garbage'),{})
        self.assertEqual(d.parse_line('MINLOAD_FILE "hello.mp3"')['file'],'hello.mp3')
        self.assertEqual(c.progress('out_time_us=500000',2),25)
    def test_collision(self):
        s=self.root/'a.wav'; s.touch(); self.assertEqual(c.destination(s,self.root,'wav').name,'a (1).wav')
        (self.root/'a.mp3').touch(); self.assertEqual(c.destination(s,self.root,'mp3').name,'a (1).mp3')
    def test_history(self):
        h=History(self.root/'h.sqlite'); h.save(dict(id='1',kind='Convert',title='a',status='Completed',output='b')); self.assertEqual(h.rows()[0]['output'],'b'); h.clear(); self.assertEqual(h.rows(),[]); h.close()
    def test_assets(self):
        self.assertEqual(dep.assets_for('Windows','AMD64')[0][1],'yt-dlp_win.zip'); self.assertEqual(dep.assets_for('Linux','aarch64')[0][1],'yt-dlp_linux_aarch64')
    def test_archive_safe_extract(self):
        z=self.root/'asset.zip'; out=self.root/'stage'; out.mkdir()
        with zipfile.ZipFile(z,'w') as f: f.writestr('../escape.txt','bad'); f.writestr('folder/deno'+dep.suffix(),'ok')
        dep.extract(z,'asset.zip',('deno',),out); self.assertEqual((out/('deno'+dep.suffix())).read_text(),'ok'); self.assertFalse((self.root/'escape.txt').exists())
    def test_process_cancel(self):
        import threading
        p=ProcessManager(); result=[]
        def work():
            try: p.run([sys.executable,'-c','import time; time.sleep(20)'],lambda s:None)
            except Cancelled: result.append('cancelled')
        t=threading.Thread(target=work); t.start(); time.sleep(.2); p.cancel(); t.join(10); self.assertEqual(result,['cancelled'])
    def test_queue_fake_download(self):
        # Substitute a deterministic local command for the network extractor.
        from unittest.mock import patch
        tm=TaskManager(); tm.add('Download','test',{})
        with patch.object(d,'command',return_value=[sys.executable,'-c','print(\'MINLOAD_PROGRESS {"downloaded_bytes":10,"total_bytes":20}\'); print(\'MINLOAD_FILE "test.mp4"\')']):
            self.wait(tm,{})
        self.assertEqual(tm.jobs[0]['status'],'Completed'); self.assertEqual(tm.jobs[0]['output'],'test.mp4')
    def wait(self,tm,tools):
        until=time.monotonic()+120
        while time.monotonic()<until:
            tm.tick(tools)
            if all(j['status'] in ('Completed','Failed','Cancelled') for j in tm.jobs): return
            time.sleep(.02)
        self.fail('Queue timed out')
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg not installed')
    def test_real_conversion(self):
        source=self.root/'tone.wav'; ff=shutil.which('ffmpeg'); probe=shutil.which('ffprobe')
        subprocess.run([ff,'-v','error','-f','lavfi','-i','sine=frequency=440:duration=1',str(source)],check=True)
        tm=TaskManager(); tm.add('Convert',source.name,dict(source=str(source),folder=str(self.root),fmt='mp3')); tm.add('Convert',source.name,dict(source=str(source),folder=str(self.root),fmt='mp3'))
        self.wait(tm,{'ffmpeg':ff,'ffprobe':probe})
        for j in tm.jobs:
            self.assertEqual(j['status'],'Completed',j['logs']); self.assertGreater(c.duration({'ffprobe':probe},j['output']),.9)
        self.assertTrue(source.exists()); self.assertTrue((self.root/'tone (1).mp3').exists())
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg not installed')
    def test_real_video_conversion(self):
        ff=shutil.which('ffmpeg'); probe=shutil.which('ffprobe'); source=self.root/'clip.mkv'
        subprocess.run([ff,'-v','error','-f','lavfi','-i','color=c=blue:s=160x120:d=1','-c:v','ffv1',str(source)],check=True)
        tm=TaskManager(); tm.add('Convert',source.name,dict(source=str(source),folder=str(self.root),fmt='mp4')); self.wait(tm,{'ffmpeg':ff,'ffprobe':probe}); self.assertEqual(tm.jobs[0]['status'],'Completed',tm.jobs[0]['logs']); self.assertTrue((self.root/'clip.mp4').is_file())

class NewFlows(unittest.TestCase):
    setUp=Core.setUp
    tearDown=Core.tearDown
    def test_metadata_remote(self):
        from minload.core import metadata as m
        from unittest.mock import patch
        with patch.object(m,'inspect_json',return_value={'title':'A clip','duration':90,'thumbnail':'https://example.org/a.jpg','formats':[{'height':720,'vcodec':'avc1'},{'height':1080,'vcodec':'vp9'}]}) as run:
            result=m.remote({'yt-dlp':'yt-dlp','deno':'deno'},'https://example.org/video')
        self.assertEqual(result['duration'],'1:30'); self.assertEqual(result['heights'],[1080,720]); self.assertIn('--skip-download',run.call_args.args[0])
    def test_playlist_preview(self):
        from minload.core import metadata as m
        from unittest.mock import patch
        with patch.object(m,'inspect_json',return_value={'title':'Playlist','_type':'playlist','playlist_count':50,'entries':[]}) as run:
            result=m.remote({'yt-dlp':'yt-dlp'},'https://example.org/playlist',True)
        self.assertTrue(result['playlist']); self.assertIn('50 items',result['duration']); self.assertIn('--flat-playlist',run.call_args.args[0])
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg not installed')
    def test_local_probe(self):
        from minload.core import metadata as m
        source=self.root/'with spaces.wav'
        subprocess.run([shutil.which('ffmpeg'),'-v','error','-f','lavfi','-i','sine=frequency=440:duration=1',str(source)],check=True)
        result=m.local({'ffprobe':shutil.which('ffprobe')},source)
        self.assertTrue(result['audio']); self.assertFalse(result['video']); self.assertEqual(result['duration'],'0:01')
    def test_profile_output_separation(self):
        tools={'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg'}
        a=d.command(tools,'https://example.org',self.root,'Video','mp4','720p'); b=d.command(tools,'https://example.org',self.root,'Video','mp4','1080p')
        self.assertNotEqual(a[a.index('-o')+1],b[b.index('-o')+1])
    def test_digest_rejection(self):
        from unittest.mock import patch
        import io
        class Response(io.BytesIO):
            headers={}
        with patch.object(dep,'fetch',return_value=Response(b'bad')):
            with self.assertRaisesRegex(RuntimeError,'SHA-256 mismatch'): dep.download('https://example.org/file','0'*64,self.root/'asset')
    def test_atomic_engine_rollback(self):
        from unittest.mock import patch
        import os
        stage=self.root/'stage'; stage.mkdir(); root=self.root/'tools'; root.mkdir()
        for name in ('ffmpeg','ffprobe'):
            (stage/(name+dep.suffix())).write_bytes(b'new'); (root/(name+dep.suffix())).write_bytes(b'old')
        original=os.replace
        def fail_second(src,dst):
            if Path(src).name=='ffprobe'+dep.suffix(): raise OSError('locked')
            return original(src,dst)
        with patch.object(dep,'validate_binary'),patch.object(dep.os,'replace',side_effect=fail_second):
            with self.assertRaises(OSError): dep.publish(stage,root,('ffmpeg','ffprobe'))
        self.assertEqual((root/('ffmpeg'+dep.suffix())).read_bytes(),b'old')
        self.assertEqual((root/('ffprobe'+dep.suffix())).read_bytes(),b'old')
    def test_portable(self):
        from minload.core import paths
        from unittest.mock import patch
        with patch.object(paths,'project_root',return_value=self.root):
            self.assertEqual(paths.data_root(self.root/'installed'),self.root/'data')
            self.assertEqual(paths.data_root(),self.root/'data')

    def test_internal_path_moves(self):
        from minload.core import paths
        self.assertEqual(paths.stored_path(self.root/'data'/'tools',self.root),str(Path('data')/'tools'))
        self.assertEqual(paths.resolve_path(str(Path('data')/'tools'),self.root/'new'), self.root/'new'/'data'/'tools')
        self.assertEqual(paths.stored_path(self.root/'external',self.root/'other'),str(self.root/'external'))
    def test_path_discovery_opt_in(self):
        from unittest.mock import patch
        with patch.object(dep.shutil,'which',return_value='/system/engine') as which:
            self.assertFalse(any(dep.discover(self.root).values())); which.assert_not_called()
            self.assertEqual(dep.discover(self.root,True)['deno'],'/system/engine')
        local=self.root/('deno'+dep.suffix()); local.write_text('local'); local.chmod(0o755)
        with patch.object(dep.shutil,'which',return_value='/system/engine'):
            self.assertEqual(dep.discover(self.root,True)['deno'],str(local.resolve()))
    def test_select_only_deno(self):
        from unittest.mock import patch
        groups=[('yt-dlp/yt-dlp','yt',('yt-dlp',)),('denoland/deno','deno.zip',('deno',)),('FFmpeg-Builds/FFmpeg-Builds','ff.zip',('ffmpeg','ffprobe'))]
        with patch.object(dep,'assets_for',return_value=groups),patch.object(dep,'release_asset',return_value=('https://github.com/x','a'*64)) as release,patch.object(dep,'download'),patch.object(dep,'extract'),patch.object(dep,'publish') as publish:
            self.assertEqual(dep.install(self.root/'custom',selected=['deno']),[])
            release.assert_called_once_with('denoland/deno','deno.zip'); self.assertEqual(publish.call_args.args[1],self.root/'custom')
    def test_ffmpeg_selection_is_atomic(self):
        from unittest.mock import patch
        with patch.object(dep,'assets_for',return_value=[('ff','ff.zip',('ffmpeg','ffprobe'))]),patch.object(dep,'release_asset',return_value=('https://github.com/x','a'*64)),patch.object(dep,'download'),patch.object(dep,'extract'),patch.object(dep,'publish') as publish:
            self.assertEqual(dep.install(self.root/'tools',selected=['ffprobe']),[])
            self.assertEqual(publish.call_args.args[2],('ffmpeg','ffprobe'))
    def test_empty_or_invalid_engine_selection(self):
        for names in ([],['unknown']):
            with self.assertRaises(ValueError): dep.install(self.root/'not-created',selected=names)
        self.assertFalse((self.root/'not-created').exists())
    def test_install_does_not_skip_system_engine(self):
        from unittest.mock import patch
        with patch.object(dep,'assets_for',return_value=[('yt','yt',('yt-dlp',))]),patch.object(dep.shutil,'which',return_value='/system/yt-dlp'),patch.object(dep,'release_asset',return_value=('https://github.com/x','a'*64)) as release,patch.object(dep,'download'),patch.object(dep,'extract'),patch.object(dep,'publish'):
            self.assertEqual(dep.install(self.root/'portable',selected=['yt-dlp']),[])
            release.assert_called_once()


class Feedback(unittest.TestCase):
    setUp=Core.setUp
    tearDown=Core.tearDown
    def test_stage_text_moves_forward(self):
        self.assertEqual(d.stage_of('[youtube] abc: Downloading webpage'),'Reading the page')
        self.assertEqual(d.stage_of('[youtube] [jsc:deno] Solving JS challenges using deno'),"Solving the site's JavaScript check")
        self.assertGreater(d.stage_rank('Choosing the best streams'),d.stage_rank('Reading the page'))
        self.assertEqual(d.parse_line('[info] abc: Downloading 1 format(s): 137+140')['parts'],2)
        self.assertEqual(d.parse_line('MINLOAD_POST {"status":"started","postprocessor":"Merger"}')['stage'],'Merging video and audio')
    def test_preview_reuse_and_no_reencode(self):
        info=self.root/'x.info.json'; info.write_text('{}')
        cmd=d.command({'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg'},'https://example.org/a',self.root,'Video','mp4','Best',info_json=str(info))
        self.assertEqual(cmd[-2:],['--load-info-json',str(info)]); self.assertNotIn('--recode-video',cmd); self.assertIn('--no-quiet',cmd)
        self.assertEqual(d.command({'yt-dlp':'yt-dlp','ffmpeg':'ffmpeg'},'https://example.org/a',self.root,'Video','mp4','Best',info_json=str(self.root/'gone.json'))[-1],'https://example.org/a')
    def test_folder_build_rejects_traversal(self):
        z=self.root/'w.zip'
        with zipfile.ZipFile(z,'w') as f: f.writestr('../evil.exe','x')
        with self.assertRaisesRegex(RuntimeError,'Unsafe path'): dep.extract_tree(z,self.root/'out')
        self.assertFalse((self.root/'evil.exe').exists())
    def test_install_reports_each_step_and_where(self):
        from unittest.mock import patch
        steps=[]
        with patch.object(dep,'assets_for',return_value=[('denoland/deno','deno.zip',('deno',))]),patch.object(dep,'release_asset',return_value=('https://github.com/x','a'*64)),patch.object(dep,'download'),patch.object(dep,'extract'),patch.object(dep,'publish'),patch.object(dep,'_local',return_value='/tools/deno.exe'):
            dep.install(self.root/'t',update=True,selected=['deno'],step=lambda b,s,d='':steps.append((b,s,d)))
        self.assertEqual([s for _,s,_ in steps],['queued','checking','downloading','unpacking','verifying','done'])
        self.assertEqual(steps[-1],('deno','done','/tools/deno.exe'))
    def test_install_failure_is_explained(self):
        import urllib.error
        from unittest.mock import patch
        steps=[]
        with patch.object(dep,'assets_for',return_value=[('denoland/deno','deno.zip',('deno',))]),patch.object(dep,'release_asset',side_effect=urllib.error.URLError('offline')):
            errors=dep.install(self.root/'t',selected=['deno'],step=lambda b,s,d='':steps.append((b,s,d)))
        self.assertIn('internet connection',errors[0]); self.assertEqual(steps[-1][1],'failed')
        self.assertIn('limiting',dep.friendly_error(urllib.error.HTTPError('u',403,'x',{},None)))
    def test_folder_build_found_before_single_file(self):
        (self.root/'yt-dlp').mkdir(); exe=self.root/'yt-dlp'/('yt-dlp'+dep.suffix()); exe.write_text('x'); exe.chmod(0o755)
        self.assertEqual(dep.discover(self.root)['yt-dlp'],str(exe.resolve()))
