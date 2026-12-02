"""Qt adapter for the independent media engines. All network and engine work stays off the GUI thread."""
import hashlib, json, os, platform, queue, re, subprocess, sys, threading
from pathlib import Path
from PySide6.QtCore import QFile, QObject, Signal, Slot, Property, QTimer, QStandardPaths, QUrl, QAbstractListModel, QModelIndex, Qt
from PySide6.QtGui import QDesktopServices, QGuiApplication
from .core import downloader, converter, dependencies, metadata
from .core import sources as sources_mod, device, library
from .core.task_manager import TaskManager
from .core.settings import Settings
from .core.history import History
from .core.paths import data_root, project_root

FINAL = ('Completed','Failed','Cancelled')
APP_VERSION = '26.3'
DOWNLOAD_EXTRAS = ('metadata', 'cover', 'coverFile')
# Music player: send new downloads on their own, plain names on the player, and the separator in its playlists.
PLAYER_DEFAULTS = {'auto': 'true', 'plain': 'false', 'style': 'backslash', 'mirror': 'false'}
ENGINE_INFO = {
    'yt-dlp': {'name': 'yt-dlp', 'role': 'Reads links and downloads media', 'needed': 'Download',
               'plain': 'Reads a link (YouTube and over a thousand other sites) and downloads the video or audio.',
               'without': 'Without it, Download will not work. Convert still works.', 'disk': 'about 40 MB'},
    'ffmpeg': {'name': 'FFmpeg + FFprobe', 'role': 'Converts, merges and inspects media', 'needed': 'Download and Convert',
               'plain': 'Joins the video and audio of a download into one file, and converts files between formats.',
               'without': 'Without it, neither Download nor Convert will work.', 'disk': 'about 330 MB'},
    'deno': {'name': 'Deno', 'role': 'Solves JavaScript challenges on some sites', 'needed': 'Optional',
             'plain': 'Answers the JavaScript check some sites use. YouTube needs it for some formats and qualities.',
             'without': 'Without it most sites still work, but some YouTube qualities may be missing.', 'disk': 'about 95 MB'},
}


def display_title(path):
    """A readable title for a local file, without the id/profile tags Minload adds to downloads."""
    stem=Path(path).stem
    clean=re.sub(r'\s*\[[A-Za-z0-9_-]{5,}\]\s*\[(?:video|audio)-[a-z0-9]+-[a-z0-9]+\](?:\s*\[part [0-9hms]+-(?:[0-9hms]+|end)\])?(?:\s*\(\d+\))?$','',stem).strip()
    return clean or stem

def adjust_label(adjust):
    """The few words History and Activity show after the profile, so an adjusted job never looks like a plain one."""
    from .core import timecode
    a=adjust or {}; bits=[]
    try:
        s,e=timecode.parse(a.get('start')),timecode.parse(a.get('end'))
        if s or e is not None: bits.append(f'{timecode.clock(s or 0)}–{timecode.clock(e) if e is not None else "end"}')
    except ValueError: pass
    if a.get('copy'): bits.append('original quality')
    if a.get('sizeMb'): bits.append(f'≤ {float(a["sizeMb"]):g} MB')
    if a.get('height'): bits.append(f'{a["height"]}p')
    if a.get('subtitles') is True: bits.append('subtitles')
    if a.get('mute'): bits.append('no sound')
    if a.get('normalize'): bits.append('even volume')
    return ''.join(' · '+b for b in bits[:3])

def reduce_motion():
    """Honour the operating system's 'show animations' preference where it can be read."""
    if os.environ.get('MINLOAD_REDUCE_MOTION'): return os.environ['MINLOAD_REDUCE_MOTION'] == '1'
    if os.name == 'nt':
        try:
            import ctypes
            value = ctypes.c_int(1)
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(value), 0): return not bool(value.value)
        except Exception: pass
    return False


class JobModel(QAbstractListModel):
    def __init__(self,parent=None): super().__init__(parent); self.rows=[]
    def rowCount(self,parent=QModelIndex()): return 0 if parent.isValid() else len(self.rows)
    def roleNames(self): return {Qt.ItemDataRole.UserRole.value+1:b'job'}
    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and 0<=index.row()<len(self.rows) and role==Qt.ItemDataRole.UserRole.value+1: return self.rows[index.row()]
        return None
    def sync(self,items):
        if [x['id'] for x in self.rows]!=[x['id'] for x in items]:
            self.beginResetModel(); self.rows=items; self.endResetModel(); return
        for i,item in enumerate(items):
            if item!=self.rows[i]:
                self.rows[i]=item; self.dataChanged.emit(self.index(i,0),self.index(i,0),[Qt.ItemDataRole.UserRole.value+1])


class Controller(QObject):
    changed=Signal(); noticeChanged=Signal(); settingsChanged=Signal(); toolsChanged=Signal(); previewChanged=Signal(); historyChanged=Signal()
    versionsChanged=Signal(); updatesChanged=Signal(); setupChanged=Signal(); playersChanged=Signal(); libraryChanged=Signal()
    def __init__(self):
        super().__init__(); self.settings=Settings(); self.manager=TaskManager(); self.model=JobModel(self)
        self.root=data_root(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)); self.root.mkdir(parents=True,exist_ok=True)
        self.bin=self.settings.tool_folder; self.system={}; self.tools={}
        self.history=History(self.root/'history.sqlite3'); self._notice=''; self._tone='info'; self._busy=False; self.dep_events=queue.Queue()
        self._preview={}; self._local=[]; self._running=set(); self._errors={'remote':'','local':''}; self._gen={'remote':0,'local':0}; self._inspection_workers=0
        self._versions={}; self._version_cache={}; self._updates={}; self._checking=False
        self._setup_log=[]; self._setup_progress=-1.0; self._setup_bundle=''; self._setup_steps={}; self._batches={'Download':[],'Convert':[]}; self._lists=[]; self._players=[]; self._library=[]
        self._reduce=reduce_motion()
        self.changed.connect(self.toolsChanged); self.previewChanged.connect(self.toolsChanged)
        self._resolve()
        self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(100)

    # ---- engine resolution -------------------------------------------------
    def _sources(self):
        legacy=self.settings.system_tools
        result={}
        for bundle in dependencies.BUNDLES:
            value=self.settings.get('engineSource/'+bundle,'')
            if value not in ('portable','system'):
                # Older settings used one PATH switch; honour it only where no portable copy exists.
                names=dependencies.BUNDLES[bundle]
                value='system' if legacy and not all(dependencies._local(self.bin,n) for n in names) else 'portable'
            result[bundle]=value
        return result
    def _resolve(self):
        self.system=dependencies.system_copies(self.bin)
        self.tools=dependencies.resolve(self.bin,self._sources(),self.system)
        self.toolsChanged.emit(); self._probe_versions()
    def _probe_versions(self):
        portable=[('port:'+n,dependencies._local(self.bin,n)) for n in dependencies.TOOLS]
        paths={n:p for n,p in list(self.tools.items())+[('sys:'+k,v) for k,v in self.system.items()]+portable if p}
        def stamp(p):
            try: return os.stat(p).st_mtime_ns
            except OSError: return 0
        wanted={k:(p,stamp(p)) for k,p in paths.items()}
        if not self._version_cache: self._version_cache=self._load_versions()
        cache=dict(self._version_cache); self._probe_id=getattr(self,'_probe_id',0)+1; probe=self._probe_id
        # Known binaries answer instantly from the cache; the rest are asked in parallel.
        out={k:cache[p][1] for k,(p,mt) in wanted.items() if p in cache and cache[p][0]==mt}
        if out: self._versions=dict(out)
        todo={k:v for k,v in wanted.items() if k not in out}
        def work():
            from concurrent.futures import ThreadPoolExecutor
            jobs={}
            with ThreadPoolExecutor(max_workers=6) as pool:
                for key,(path,mt) in todo.items():
                    if path not in jobs: jobs[path]=(mt,pool.submit(dependencies.version,path,key.split(':')[-1]))
            for path,(mt,future) in jobs.items(): cache[path]=(mt,future.result())
            result=dict(out); result.update({k:cache[p][1] for k,(p,mt) in todo.items()})
            self.dep_events.put(('versions',(probe,result,cache)))
        threading.Thread(target=work,daemon=True).start()

    def _load_versions(self):
        import json
        try:
            raw=json.loads((self.root/'cache'/'engine-versions.json').read_text(encoding='utf-8'))
            return {p:(int(v[0]),str(v[1])) for p,v in raw.items() if isinstance(v,list) and len(v)==2}
        except (OSError,ValueError,TypeError): return {}
    def _save_versions(self):
        import json
        try:
            (self.root/'cache').mkdir(parents=True,exist_ok=True)
            (self.root/'cache'/'engine-versions.json').write_text(json.dumps({p:[mt,v] for p,(mt,v) in self._version_cache.items() if v}),encoding='utf-8')
        except OSError: pass

    @Property(QObject,constant=True)
    def jobModel(self): return self.model
    @Property(int,notify=changed)
    def jobCount(self): return len(self.manager.jobs)
    @Property(int,notify=changed)
    def activeCount(self): return sum(j['status'] not in FINAL for j in self.manager.jobs)
    @Property('QVariantList',notify=changed)
    def jobs(self): return [{k:v for k,v in j.items() if k not in ('payload','logs')} for j in self.manager.jobs]
    @Property('QVariantMap',notify=changed)
    def batches(self): return self._batches
    @Property('QVariantList',notify=historyChanged)
    def records(self): return self.history.rows()
    @Property('QVariantMap',notify=toolsChanged)
    def engines(self): return self.tools
    @Property('QVariantList',notify=toolsChanged)
    def engineRows(self):
        sources=self._sources(); rows=[]
        for bundle,names in dependencies.BUNDLES.items():
            portable=all(dependencies._local(self.bin,n) for n in names)
            system=all(self.system.get(n) for n in names)
            active=all(self.tools.get(n) for n in names)
            lead=names[0]
            using='system' if active and sources[bundle]=='system' else 'portable' if active else ''
            info=ENGINE_INFO[bundle]
            rows.append({'id':bundle,'name':info['name'],'role':info['role'],'needed':info['needed'],'ready':active,'using':using,
                         'plain':info['plain'],'without':info['without'],'disk':info['disk'],'portableVersion':self._versions.get('port:'+lead,''),
                         'preference':sources[bundle],'portable':portable,'portablePath':dependencies._local(self.bin,lead),
                         'system':system,'systemPath':self.system.get(lead,''),'path':self.tools.get(lead,''),
                         'version':self._versions.get(lead,''),'systemVersion':self._versions.get('sys:'+lead,''),
                         'update':self._updates.get(bundle,{}),
                         'legacy':bundle=='yt-dlp' and using=='portable' and dependencies.is_legacy_onefile(self.bin)})
        return rows
    @Property(bool,notify=toolsChanged)
    def readyDownload(self): return all(self.tools.get(x) for x in ('yt-dlp','ffmpeg','ffprobe'))
    @Property(bool,notify=toolsChanged)
    def readyConvert(self): return all(self.tools.get(x) for x in ('ffmpeg','ffprobe'))
    @Property(bool,notify=toolsChanged)
    def systemFound(self): return any(self.system.values())
    @Property(bool,notify=toolsChanged)
    def installing(self): return self._busy
    @Property(str,notify=noticeChanged)
    def notice(self): return self._notice
    @Property(str,notify=noticeChanged)
    def noticeTone(self): return self._tone
    @Property(str,notify=settingsChanged)
    def folder(self): return self.settings.folder
    @Property(str,notify=settingsChanged)
    def theme(self): return 'Dark'
    @Property(bool,notify=settingsChanged)
    def firstRun(self): return self.settings.get('onboarded','false')!='true'
    @Property(bool,notify=settingsChanged)
    def dedupeDefault(self): return self.settings.get('dedupe','true')!='false'
    @Property('QVariantMap',notify=settingsChanged)
    def downloadExtras(self):
        """Remembered switches for what goes into, and beside, every downloaded file. All off until chosen."""
        return {k:self.settings.get('download/'+k,'false')=='true' for k in DOWNLOAD_EXTRAS}
    @Property(str,constant=True)
    def dataPath(self): return str(self.root)
    @Property(str,constant=True)
    def appVersion(self): return APP_VERSION
    @Property(bool,constant=True)
    def portable(self): return True
    @Property(bool,constant=True)
    def reduceMotion(self): return self._reduce
    @Property(str,notify=toolsChanged)
    def toolPath(self): return str(self.bin)
    @Property(bool,notify=toolsChanged)
    def toolPathIsDefault(self):
        try: return Path(self.bin).resolve()==(self.root/'tools').resolve()
        except OSError: return False
    @Property(bool,notify=toolsChanged)
    def useSystemTools(self): return any(v=='system' for v in self._sources().values())
    @Property(bool,notify=toolsChanged)
    def canChangeTools(self): return not (self._busy or self.active or self._inspection_workers)
    @Property(bool,notify=changed)
    def active(self): return self.activeCount>0
    @Property('QVariantMap',notify=previewChanged)
    def preview(self): return self._preview
    @Property('QVariantList',notify=previewChanged)
    def localMedia(self): return self._local
    @Property(str,notify=previewChanged)
    def inspecting(self): return ','.join(sorted(self._running))
    @Property(bool,notify=previewChanged)
    def inspectingRemote(self): return 'remote' in self._running
    @Property(bool,notify=previewChanged)
    def inspectingLocal(self): return 'local' in self._running
    @Property(str,notify=previewChanged)
    def inspectError(self): return self._errors['remote'] or self._errors['local']
    @Property(str,notify=previewChanged)
    def remoteError(self): return self._errors['remote']
    @Property(str,notify=previewChanged)
    def inspectStage(self): return getattr(self,'_stage','')
    @Property(str,notify=previewChanged)
    def localError(self): return self._errors['local']
    @Property('QVariantMap',notify=updatesChanged)
    def updates(self): return self._updates
    @Property(bool,notify=updatesChanged)
    def checkingUpdates(self): return self._checking
    @Property('QVariantList',notify=setupChanged)
    def setupLog(self): return self._setup_log
    @Property(float,notify=setupChanged)
    def setupProgress(self): return self._setup_progress
    @Property(str,notify=setupChanged)
    def setupBundle(self): return self._setup_bundle
    @Property('QVariantMap',notify=setupChanged)
    def setupSteps(self): return self._setup_steps

    def message(self,s,tone='info'): self._notice=s; self._tone=tone; self.noticeChanged.emit()
    def publish(self):
        self.model.sync([{k:v for k,v in j.items() if k not in ('payload','logs')} for j in self.manager.jobs]); self.changed.emit()

    # ---- settings ----------------------------------------------------------
    @Slot(str)
    def setTheme(self,s): self.settingsChanged.emit()
    @Slot(QUrl)
    def setFolder(self,url):
        if url.isLocalFile() and Path(url.toLocalFile()).is_dir(): self.settings.set_folder(url.toLocalFile()); self.settingsChanged.emit()
    @Slot(bool)
    def setDedupeDefault(self,value): self.settings.set('dedupe','true' if value else 'false'); self.settingsChanged.emit()
    @Slot(str,bool)
    def setDownloadExtra(self,name,value):
        if name in DOWNLOAD_EXTRAS: self.settings.set('download/'+name,'true' if value else 'false'); self.settingsChanged.emit()
    @Slot()
    def finishOnboarding(self): self.settings.set('onboarded','true'); self.settingsChanged.emit()
    @Slot(result=str)
    def clipboard(self): return QGuiApplication.clipboard().text().strip()
    @Slot(str)
    def copyText(self,text): QGuiApplication.clipboard().setText(text); self.message('Copied to clipboard.','success')
    @Slot(str,result='QVariantMap')
    def validateLinks(self,text):
        lines=[x.strip() for x in text.splitlines() if x.strip()]
        bad=[i+1 for i,x in enumerate(lines) if not downloader.valid_url(x)]
        return {'count':len(lines),'unique':len(dict.fromkeys(lines)),'invalid':bad}

    # ---- inspection --------------------------------------------------------
    def _clear(self,kind):
        self._gen[kind]+=1; self._running.discard(kind); self._errors[kind]=''
        if kind=='remote': self._preview={}
        else: self._local=[]
    @Slot()
    def clearPreview(self):
        self._clear('remote'); self._clear('local'); self.previewChanged.emit()
    @Slot()
    def clearRemote(self): self._clear('remote'); self.previewChanged.emit()
    @Slot()
    def clearLocal(self): self._clear('local'); self.previewChanged.emit()
    @Slot(str,bool)
    def inspectRemote(self,urls,playlist):
        entries=[x.strip() for x in urls.splitlines() if x.strip()]
        if not entries or not all(downloader.valid_url(x) for x in entries): self.message('Paste valid HTTP or HTTPS links, one per line.','error'); return
        if not self.tools.get('yt-dlp') or self._busy: self.message('Set up yt-dlp in Engines first.','error'); return
        gen=self._gen['remote']+1   # the generation _start_inspection is about to assign
        def remote(tools):
            result=metadata.remote(tools,entries[0],playlist,lambda text:self.dep_events.put(('istage',(gen,text))))
            local=metadata.cache_remote_thumbnail(result.get('thumbnails'))
            result['thumbnail']=QUrl.fromLocalFile(local).toString() if local else ''
            return result
        self._start_inspection('remote',remote)
    @Slot('QVariantList')
    def inspectLocal(self,urls):
        files=self._files(urls)
        if not files or not self.tools.get('ffprobe') or self._busy: return
        if len(files)>20: self._errors['local']='Choose up to 20 files per batch.'; self.previewChanged.emit(); return
        self._start_inspection('local',lambda tools:[metadata.local(tools,f) for f in files])
    @staticmethod
    def _files(urls):
        return list(dict.fromkeys((QUrl(u) if isinstance(u,str) else u).toLocalFile() for u in urls))
    def _start_inspection(self,kind,fn):
        if kind in self._running: return
        if self._inspection_workers>=3: self.message('The previous inspection is still finishing. Try again in a moment.'); return
        self._inspection_workers+=1
        self._clear(kind); generation=self._gen[kind]; self._running.add(kind); self._stage='Starting yt-dlp' if kind=='remote' else 'Reading streams with FFprobe'; self.previewChanged.emit(); tools=dict(self.tools)
        def work():
            try: value=fn(tools); error=''
            except Exception as e: value=None; error=metadata.friendly(str(e))
            self.dep_events.put(('inspect',(generation,kind,value,error)))
        threading.Thread(target=work,daemon=True).start()

    # ---- jobs --------------------------------------------------------------
    @Slot(str,str,str,str,str,bool,bool,'QVariantMap',result=bool)
    def download(self,urls,folder,kind,fmt,quality,playlist,dedupe,adjust=None):
        try:
            if self._busy or not self.readyDownload: raise ValueError('Set up yt-dlp, FFmpeg and FFprobe in Engines first.')
            entries=list(dict.fromkeys(x.strip() for x in urls.splitlines() if x.strip()))
            if not entries: raise ValueError('Enter at least one link.')
            adjust={k:v for k,v in dict(adjust or {}).items() if v not in (None,'',False,0)}
            for url in entries: downloader.command(self.tools,url,folder,kind,fmt,quality,playlist,dedupe,adjust=adjust)
            profile=f'{fmt.upper()} · {quality if quality!="Best" else "best quality"}'+adjust_label(adjust)
            ids=[]
            import time as _t
            info=self._preview.get('infoFile','')
            fresh=bool(info) and not playlist and Path(info).is_file() and _t.time()-Path(info).stat().st_mtime<2*3600
            for i,url in enumerate(entries):
                payload=dict(url=url,folder=folder,kind=kind,fmt=fmt,quality=quality,playlist=playlist,dedupe=dedupe,adjust=adjust)
                if fresh and self._preview.get('url')==url: payload['info_json']=info
                ids.append(self.manager.add('Download',self._preview.get('title',url) if self._preview.get('url')==url else url,payload,profile)['id'])
            self._queued(ids)
            self.publish(); self.message(f'{len(entries)} download{"s" if len(entries)>1 else ""} added to the queue.','success'); return True
        except Exception as e: self.message(str(e),'error'); return False
    @Slot('QVariantList',str,str,'QVariantMap',result=bool)
    def convert(self,urls,folder,fmt,adjust=None):
        try:
            if self._busy or not self.readyConvert: raise ValueError('Set up FFmpeg and FFprobe in Engines first.')
            files=self._files(urls)
            if not files: raise ValueError('Choose media files first.')
            if len(files)>20: raise ValueError('Choose up to 20 files per batch.')
            for f in files: converter.destination(f,folder,fmt)
            adjust={k:v for k,v in dict(adjust or {}).items() if v not in (None,'',False) or k=='subtitles'}
            converter.clean(adjust)
            if self._local and len(self._local)==len(files):
                if fmt not in converter.AUDIO_FORMATS and any(not x['video'] for x in self._local): raise ValueError('At least one file has no video stream. Choose an audio format.')
                if fmt in converter.AUDIO_FORMATS and any(not x['audio'] for x in self._local): raise ValueError('At least one file has no audio stream.')
            ids=[self.manager.add('Convert',display_title(f),dict(source=f,folder=folder,fmt=fmt,adjust=adjust),f'{Path(f).suffix[1:].upper() or "FILE"} → {fmt.upper()}'+adjust_label(adjust))['id'] for f in files]
            self._batches['Convert']=ids
            self.publish(); self.message(f'{len(files)} conversion{"s" if len(files)>1 else ""} added to the queue.','success'); return True
        except Exception as e: self.message(str(e),'error'); return False
    @Slot('QVariantList',result='QVariantList')
    def loadPlaylists(self,sources):
        """Playlists from dropped or chosen files and folders, or a pasted share link. Read on the spot: these are small files."""
        paths=[s if sources_mod.share_link(s) else QUrl(s).toLocalFile() or s for s in map(str,sources)]
        try: self._lists=sources_mod.load(paths)
        except ValueError as e: self.message(str(e),'error'); return []   # the rows already listed stay valid
        return [{'name':p['name'],'count':len(p['urls']),'search':p['search']} for p in self._lists]
    def _chosen(self,picks,folder):
        """[(playlist, name, its folder)] for the ticked rows, the name as typed or the playlist's own."""
        out=[]
        for p in picks:
            playlist=self._lists[int(p['index'])]; name=str(p.get('name') or '').strip() or playlist['name']
            out.append((playlist,name,Path(folder)/sources_mod.folder_name(name)))
        return out
    @Slot(int,str,str,str,str,str,result='QVariantMap')
    def playlistStatus(self,index,name,folder,kind,fmt,quality):
        """What is already saved of one listed playlist, in the folder it would go to and the format chosen."""
        try:
            playlist=self._lists[index]; target=Path(folder)/sources_mod.folder_name(name.strip() or playlist['name'])
            return sources_mod.status(target,playlist,downloader.archive_name(kind,fmt,quality))
        except (IndexError,OSError,ValueError): return {'compared':False,'saved':0,'new':0,'removed':0}
    def _queued(self,ids):
        """Jobs added while others still wait join them, so the page keeps following everything it queued."""
        previous=[j['id'] for j in self.manager.jobs if j['id'] in self._batches['Download'] and j['status'] not in FINAL]
        self._batches['Download']=(self._batches['Download'] if previous else [])+ids
    @Slot('QVariantList',str,result='QVariantList')
    def staleSongs(self,picks,folder):
        """Per ticked playlist already downloaded here, the songs no longer in it, for the user to confirm."""
        try: rows=[{'name':n,'songs':[f.name for _,f in sources_mod.stale(t,p)]} for p,n,t in self._chosen(picks,folder)]
        except (OSError,LookupError,ValueError): return []
        return [r for r in rows if r['songs']]
    @Slot('QVariantList',str,str,str,str,bool,'QVariantMap',bool,result=bool)
    def downloadPlaylists(self,picks,folder,kind,fmt,quality,dedupe,adjust=None,prune=False):
        """One job per ticked playlist, into a folder named after it, with that name as the album."""
        try:
            if self._busy or not self.readyDownload: raise ValueError('Set up yt-dlp, FFmpeg and FFprobe in Engines first.')
            chosen=self._chosen(picks,folder)
            if not chosen: raise ValueError('Tick at least one playlist.')
            names=[n for _,n,_ in chosen]
            if len({sources_mod.folder_name(n).lower() for n in names})<len(names): raise ValueError('Two playlists would share a folder. Rename one of them.')
            adjust={k:v for k,v in dict(adjust or {}).items() if v not in (None,'',False,0)}
            cache=self.root/'cache'/'playlists'; cache.mkdir(parents=True,exist_ok=True)
            jobs=[]
            removed=0
            for p,name,target in chosen:
                target.mkdir(parents=True,exist_ok=True)
                # To the Trash, so a song removed by mistake can be put back.
                if prune: removed+=sources_mod.prune(target,sources_mod.stale(target,p),lambda f:QFile.moveToTrash(str(f)))
                text='\n'.join(p['urls'])+'\n'
                # Named by content, so a retry or the same playlist queued again reuses one file.
                batch=cache/(hashlib.sha1(text.encode()).hexdigest()+'.txt'); batch.write_text(text,encoding='utf-8')
                payload=dict(url='',folder=str(target),kind=kind,fmt=fmt,quality=quality,dedupe=dedupe,adjust=adjust,batch=str(batch),album=name,search=p['search'],count=len(p['urls']))
                downloader.command(self.tools,**{k:v for k,v in payload.items() if k!='count'})
                jobs.append((name,payload))
            profile=f'{fmt.upper()} · {quality if quality!="Best" else "best quality"}'+adjust_label(adjust)
            self._queued([self.manager.add('Download',n,pl,profile)['id'] for n,pl in jobs])
            gone=f' {removed} song{"s" if removed>1 else ""} moved to the Trash.' if removed else ''
            self.publish(); self.message(f'{len(jobs)} playlist{"s" if len(jobs)>1 else ""} added to the queue.'+gone,'success'); return True
        except Exception as e: self.message(str(e),'error'); return False
    # ---- library ----------------------------------------------------------
    @Property('QVariantList',notify=libraryChanged)
    def libraryRows(self): return self._library
    @Slot()
    def refreshLibrary(self):
        # shortcut: reads the folders on the GUI thread (file names only, no media); move to a thread if libraries get huge.
        try: self._library=library.scan(self.settings.folder)
        except OSError as e: self._library=[]; self.message('Could not read the download folder: '+str(e),'error')
        self.libraryChanged.emit()
    @Slot(str)
    def repairFolder(self,path):
        """Fetch again the songs of a folder whose file is gone, in the format each was saved in."""
        try:
            if self._busy or not self.readyDownload: raise ValueError('Set up yt-dlp, FFmpeg and FFprobe in Engines first.')
            folder=Path(path); found=library.check(folder)['missing']
            if not found: self.message('Nothing is missing in this folder.','success'); return
            cache=self.root/'cache'/'playlists'; cache.mkdir(parents=True,exist_ok=True)
            extras={k:True for k,v in self.downloadExtras.items() if v}; ids=[]
            for archive,missing in found.items():
                kind,fmt,quality=library.profile(archive)
                text=''.join(f'https://www.youtube.com/watch?v={v}\n' for v in missing)
                batch=cache/(hashlib.sha1(text.encode()).hexdigest()+'.txt'); batch.write_text(text,encoding='utf-8')
                # shortcut: the album is the folder's name, which may differ from the playlist's (characters Windows refuses).
                # without the archive, the songs are fetched again while staying recorded: a failed repair loses nothing.
                payload=dict(url='',folder=str(folder),kind=kind,fmt=fmt,quality=quality,dedupe=False,adjust=extras,batch=str(batch),album=folder.name if folder!=Path(self.settings.folder) else None,search=False,count=len(missing))
                downloader.command(self.tools,**{k:v for k,v in payload.items() if k!='count'})
                ids.append(self.manager.add('Download',(folder.name or 'Download folder')+' · repair',payload,f'{fmt.upper()} · {len(missing)} missing')['id'])
            self._queued(ids); self.publish(); self.message(f'{sum(map(len,found.values()))} missing song(s) queued again.','success')
        except Exception as e: self.message(str(e),'error')

    # ---- music player -----------------------------------------------------
    def _known(self):
        try: return dict(json.loads(self.settings.get('player/known','{}')))
        except (ValueError,TypeError): return {}
    @Property('QVariantList',notify=playersChanged)
    def players(self):
        known=self._known()
        return sorted(({**d,'known':bool(d['id']) and d['id'] in known} for d in self._players),key=lambda d:not d['known'])
    @Property('QVariantMap',notify=playersChanged)
    def playerOptions(self):
        o={k:self.settings.get('player/'+k,v) for k,v in PLAYER_DEFAULTS.items()}
        return {'auto':o['auto']=='true','plain':o['plain']=='true','style':o['style'],'mirror':o['mirror']=='true'}
    @Slot()
    def refreshPlayers(self):
        try: self._players=device.drives()
        except Exception as e: self._players=[]; self.message('Could not list the drives: '+str(e),'error')
        self.playersChanged.emit()
    @Slot(str,'QVariant')
    def setPlayerOption(self,name,value):
        if name in PLAYER_DEFAULTS:
            self.settings.set('player/'+name,value if name=='style' else 'true' if value else 'false'); self.playersChanged.emit()
    @Slot(str,result='QVariantList')
    def playerRemovals(self,path):
        """What a mirror would delete on that player, as paths inside it, for the user to confirm."""
        try: return [f.relative_to(path).as_posix() for f in device.plan(self.settings.folder,path,self.playerOptions['plain'],self.playerOptions['style'])[2]]
        except OSError: return []
    @Slot(str,bool)
    def sendToPlayer(self,path,mirror=False): self._send(next((d for d in self._players if d['path']==path),None),mirror)
    def _send(self,drive,mirror=False):
        if not drive or not Path(drive['path']).is_dir(): self.message('That player is no longer plugged in.','error'); return
        if any(j['kind']=='Send' and j['status'] not in FINAL for j in self.manager.jobs): return
        o=self.playerOptions
        payload=dict(library=self.settings.folder,device=drive['path'],id=drive['id'],label=drive['label'],plain=o['plain'],style=o['style'],mirror=mirror)
        self.manager.add('Send','To '+drive['label'],payload,'Music player'+(' · plain names' if o['plain'] else '')+(' · mirror' if mirror else ''))
        self.publish(); self.message('Sending your music to '+drive['label']+'.','success')
    def _after(self,finished):
        """A good send makes the drive a known player; downloads that brought new files go to a known player plugged in."""
        for job in finished:
            if job['kind']=='Send' and job['status']=='Completed' and job['payload'].get('id'):
                known=self._known()
                if job['payload']['id'] not in known:
                    known[job['payload']['id']]=job['payload']['label']; self.settings.set('player/known',json.dumps(known)); self.playersChanged.emit()
        if any(j['kind']=='Download' for j in finished): self.refreshLibrary()
        fresh=any(j['kind']=='Download' and j['status']=='Completed' and j.get('output') for j in finished)
        pending=any(j['kind']=='Download' and j['status'] not in FINAL for j in self.manager.jobs)
        if fresh and not pending and self.playerOptions['auto']:
            self.refreshPlayers()
            drive=next((d for d in self.players if d['known']),None)
            if drive: self._send(drive)
    @Slot(str)
    def cancel(self,ident):
        job=self.manager.cancel(ident)
        if job: self.history.save(job); self.historyChanged.emit()
        self.publish()
    @Slot(str)
    def retry(self,ident):
        if self._busy: return
        job=next((j for j in self.manager.jobs if j['id']==ident and j['status'] in ('Failed','Cancelled')),None)
        if job:
            new=self.manager.add(job['kind'],job['title'],dict(job['payload']),job.get('profile',''))
            self._batches[job['kind']]=[new['id']]; self.publish(); self.message('Task queued again.','success')
    @Slot(str,result=str)
    def logs(self,ident):
        job=next((j for j in self.manager.jobs if j['id']==ident),None)
        return '\n'.join(job['logs']) if job else ''
    @Slot(str)
    def openOutput(self,path):
        p=Path(path)
        if path and p.exists(): QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
        else: self.message('That file or folder no longer exists.','error')
    @Slot(str)
    def revealOutput(self,path):
        p=Path(path)
        if not path or not p.exists(): self.message('That file no longer exists.','error'); return
        try:
            if os.name=='nt' and p.is_file(): subprocess.Popen(['explorer','/select,',str(p)])
            elif sys.platform=='darwin': subprocess.Popen(['open','-R',str(p)])
            else: QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.parent if p.is_file() else p)))
        except OSError: QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.parent)))
    @Slot()
    def openData(self): self.openOutput(str(self.root))
    @Slot()
    def clearHistory(self): self.history.clear(); self.historyChanged.emit()
    @Slot(str)
    def removeHistory(self,ident): self.history.remove(ident); self.historyChanged.emit()
    @Slot()
    def clearFinished(self):
        self.manager.jobs[:]=[j for j in self.manager.jobs if j['status'] not in FINAL]; self.publish()

    # ---- engines -----------------------------------------------------------
    def _change_tool_folder(self,path):
        if not self.canChangeTools: self.message('Finish current tasks before changing engines.','error'); return
        try:
            self.settings.set_tool_folder(path); self.bin=self.settings.tool_folder; self._updates={}; self.updatesChanged.emit()
            self._resolve(); self.clearPreview(); self.message('Engine folder selected. Nothing was moved or deleted.','success')
        except Exception as e: self.message(str(e),'error')
    @Slot(QUrl)
    def setToolFolder(self,url):
        if url.isLocalFile() and Path(url.toLocalFile()).is_dir(): self._change_tool_folder(url.toLocalFile())
    @Slot()
    def resetToolFolder(self): self._change_tool_folder(self.root/'tools')
    @Slot(bool)
    def setUseSystemTools(self,enabled):
        for bundle in dependencies.BUNDLES: self.setEngineSource(bundle,'system' if enabled else 'portable')
    @Slot(str,str)
    def setEngineSource(self,bundle,source):
        if not self.canChangeTools or bundle not in dependencies.BUNDLES or source not in ('portable','system'): return
        try:
            self.settings.set('engineSource/'+bundle,source); self._resolve(); self.clearPreview()
        except Exception as e: self.message(str(e),'error')
    @Slot()
    def openTools(self):
        Path(self.bin).mkdir(parents=True,exist_ok=True); self.openOutput(str(self.bin))
    @Slot('QVariantList',bool)
    def installSelected(self,names,update):
        if not self.canChangeTools: self.message('Finish current tasks before changing engines.','error'); return
        selected=tuple(str(n) for n in names)
        if not selected: self.message('Select at least one engine.','error'); return
        root=self.bin
        self._busy=True; self._setup_log=[]; self._setup_progress=-1.0; self._setup_bundle=''; self._setup_steps={}
        self.toolsChanged.emit(); self.setupChanged.emit(); self.message('Checking upstream releases…','progress')
        def progress(bundle,done,total): self.dep_events.put(('progress',(bundle,done,total)))
        def step(bundle,state,detail=''): self.dep_events.put(('step',(bundle,state,detail)))
        def work():
            try: errors=dependencies.install(root,update,lambda s:self.dep_events.put(('message',s)),selected,progress,step)
            except Exception as e: errors=[dependencies.friendly_error(e)]
            self.dep_events.put(('done',errors))
        threading.Thread(target=work,daemon=True).start()
    @Slot('QVariantMap')
    def applySetup(self,choices):
        """First-run plan: per engine 'system' (use the copy found), 'portable' (keep Minload's copy), 'download', or 'skip'."""
        if not self.canChangeTools: self.message('Finish current tasks before changing engines.','error'); return
        downloads=[]
        try:
            for bundle in dependencies.BUNDLES:
                choice=str(choices.get(bundle,'skip'))
                self.settings.set('engineSource/'+bundle,'system' if choice=='system' else 'portable')
                if choice=='download': downloads+=list(dependencies.BUNDLES[bundle])
        except Exception as e: self.message(str(e),'error'); return
        self._resolve(); self.clearPreview()
        if downloads: self.installSelected(downloads,False)
        else:
            self._setup_steps={}; self.setupChanged.emit()
            self.message('Engines selected. Nothing was downloaded.','success')
    @Slot()
    def checkUpdates(self):
        if self._checking: return
        self._checking=True; self.updatesChanged.emit()
        current={}
        for bundle,names in dependencies.BUNDLES.items():
            lead=names[0]
            current[bundle]={'version':self._versions.get(lead,''),'portable':bool(self.tools.get(lead)) and self.tools.get(lead)==dependencies._local(self.bin,lead)}
        root=self.bin
        def work():
            try: result=dependencies.check_updates(root,current)
            except Exception as e: result={'error':str(e)}
            self.dep_events.put(('updates',result))
        threading.Thread(target=work,daemon=True).start()
    @Slot()
    def refresh(self): self._resolve()

    def tick(self):
        while True:
            try: kind,value=self.dep_events.get_nowait()
            except queue.Empty: break
            if kind=='message':
                self.message(value,'progress'); self._setup_log=(self._setup_log+[value])[-60:] if not value.startswith('Downloading ') or ':' not in value else self._setup_log
                self.setupChanged.emit()
            elif kind=='istage':
                gen,text=value
                if gen==self._gen['remote'] and 'remote' in self._running: self._stage=text; self.previewChanged.emit()
            elif kind=='progress':
                bundle,done,total=value
                self._setup_bundle=bundle; self._setup_progress=(done*100/total) if total else -1.0
                s=dict(self._setup_steps.get(bundle,{})); s.update(done=done/1048576,total=total/1048576)
                self._setup_steps=dict(self._setup_steps,**{bundle:s}); self.setupChanged.emit()
            elif kind=='step':
                bundle,state,detail=value
                s=dict(self._setup_steps.get(bundle,{'done':0,'total':0})); s.update(state=state,detail=detail)
                self._setup_steps=dict(self._setup_steps,**{bundle:s}); self.setupChanged.emit()
            elif kind=='versions':
                probe,out,cache=value; self._version_cache.update(cache); self._save_versions()
                if probe==self._probe_id: self._versions=out; self.toolsChanged.emit(); self.versionsChanged.emit()
            elif kind=='updates':
                self._checking=False
                if 'error' in value and len(value)==1: self.message('Could not check for updates: '+value['error'],'error')
                else:
                    self._updates=value; n=sum(1 for v in value.values() if v.get('state')=='available')
                    self.message(f'{n} update{"s" if n!=1 else ""} available.' if n else 'Installed engines are up to date.','success' if not n else 'info')
                self.updatesChanged.emit(); self.toolsChanged.emit()
            elif kind=='inspect':
                generation,which,result,error=value
                self._inspection_workers=max(0,self._inspection_workers-1)
                if generation!=self._gen[which]: self.toolsChanged.emit(); continue
                self._running.discard(which); self._errors[which]=error
                if not error:
                    if which=='remote': self._preview=result
                    else: self._local=result
                self.previewChanged.emit()
            else:
                self._busy=False; self._setup_progress=-1.0; self._setup_bundle=''
                self._updates={}; self.updatesChanged.emit()
                self._resolve()
                if value: self.message('; '.join(value),'error')
                else: self.message('Selected engines are installed and verified.','success')
                self._setup_log=(self._setup_log+(value or ['Finished.']))[-60:]; self.setupChanged.emit()
        changed,finished=self.manager.tick(self.tools,self._busy)
        for job in finished: self.history.save(job)
        if finished: self.historyChanged.emit(); self._after(finished)
        if changed: self.publish()
