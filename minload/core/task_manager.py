"""One active job at a time; GUI receives events and never blocks on a child."""
import os, threading, queue, uuid, tempfile, shutil, time
from pathlib import Path
from contextlib import ExitStack
from . import download_staging, downloader, converter, sources
from .process_manager import ProcessManager, Cancelled
from .metadata import friendly

FINAL = ("Completed", "Failed", "Cancelled")


def clock(seconds):
    try: n=max(0,int(seconds))
    except (TypeError,ValueError,OverflowError): return ''
    h,rem=divmod(n,3600); m,sec=divmod(rem,60)
    return f'{h}:{m:02}:{sec:02}' if h else f'{m}:{sec:02}'

class TaskManager:
    def __init__(self):
        self.jobs=[]; self.events=queue.Queue(); self.runner=None; self.active=None; self.thread=None; self.result=None
    def add(self, kind, title, payload, profile=''):
        source=payload.get('url') or payload.get('source') or ''
        job={'id':uuid.uuid4().hex,'kind':kind,'title':title,'payload':payload,'status':'Queued','progress':0,'detail':'','output':'','logs':[],
             'profile':profile,'source':source,'created':time.time(),'speed':'','eta':'','size':'','stage':'Waiting','part':0,'parts':0}
        self.jobs.append(job); return job
    def cancel(self, ident):
        for job in self.jobs:
            if job['id']==ident:
                if job['status']=='Queued': job['status']='Cancelled'; return job
                if job is self.active and self.runner:
                    job['status']='Cancelling'; self.runner.cancel()
        return None
    def tick(self, tools, blocked=False):
        finished=[]; changed=False
        while True:
            try: ident, event = self.events.get_nowait()
            except queue.Empty: break
            job=next(j for j in self.jobs if j['id']==ident); changed=True
            if 'log' in event:
                job['logs'].append(event.pop('log')); job['logs']=job['logs'][-500:]
            if event.get('status') in FINAL:
                self.result = event
            else:
                if job['status']=='Cancelling': event.pop('status', None)
                job.update(event)
        if self.result is not None and not self.thread.is_alive():
            self.thread.join()
            self.active.update(self.result)
            finished.append(self.active)
            self.active = self.runner = self.thread = self.result = None
            changed = True
        if not blocked and self.active is None:
            job=next((x for x in self.jobs if x['status']=='Queued'),None)
            if job:
                self.active=job; self.runner=ProcessManager(); job['status']='Starting'; changed=True
                self.thread=threading.Thread(target=self._work,args=(job.copy(),dict(tools),self.runner),daemon=True); self.thread.start()
        return changed,finished
    def _work(self, job, tools, runner):
        payload=job['payload']; outputs=[]; temp=None; job_logs=[]
        resources = ExitStack()
        def emit(**kw):
            if 'log' in kw: job_logs.append(kw['log']); del job_logs[:-80]
            self.events.put((job['id'],kw))
        try:
            if job['kind']=='Download':
                options = dict(payload)
                links = options.pop('links', ())
                playlist_root = options.pop('playlist_root', None)
                options.pop('playlist_key', None)
                folder = Path(payload['folder']).expanduser().resolve()
                if playlist_root:
                    folder = sources.target_folder(playlist_root, payload['album'])
                    options['folder'] = str(folder)
                if links:
                    options['batch'] = '-'
                downloader.command(tools, **options)
                if playlist_root:
                    folder.mkdir(exist_ok=True)
                    folder = sources.target_folder(playlist_root, payload['album'])
                emit(stage='Waiting for the output folder')
                resources.enter_context(download_staging.output_lock(folder, runner.cancelled))
                archive = folder / downloader.archive_name(payload['kind'], payload['fmt'], payload['quality'])
                staged = None
                cover = bool((payload.get('adjust') or {}).get('coverFile'))

                def close_stage(path, identity):
                    if not download_staging.discard(path, identity):
                        emit(log='Could not remove the private work folder: ' + str(path))

                def prepare(options):
                    nonlocal staged, record_archive
                    def command(path):
                        return downloader.command(tools, **options, staging=path)
                    staged = download_staging.create_stage(folder, command)
                    resources.callback(close_stage, staged, download_staging.stamp(staged))
                    args = command(staged)
                    record_archive = '--download-archive' in args
                    if record_archive:
                        download_staging.seed_archive(archive, staged / '.a')
                    return args

                record_archive = False
                args = prepare(options)
                state={'part':0,'parts':1,'stage':'','skipped':0,'collisions':0,'errors':0}
                def stage(text):
                    if text and text!=state['stage']: state['stage']=text; emit(stage=text)
                def on_line(line):
                    e=downloader.parse_line(line)
                    if 'parts' in e or 'part_start' in e:
                        if 'parts' in e: state['parts']=max(1,e['parts']); state['part']=0
                        if 'part_start' in e:
                            state['part']=min(state['part']+1,max(state['parts'],state['part']+1)); state['parts']=max(state['parts'],state['part'])
                            kinds=['video','audio'] if state['parts']==2 and payload.get('kind')=='Video' else []
                            label=('Downloading '+kinds[state['part']-1]) if kinds else 'Downloading'
                            stage(label+(f" · part {state['part']} of {state['parts']}" if state['parts']>1 else ''))
                            emit(part=state['part'],parts=state['parts'])
                        if 'stage' in e: stage(e['stage'])
                        emit(log=e.get('log',line)); return
                    if 'skipped' in e:
                        state['skipped'] += 1
                        stage(e['stage']); emit(log=line); return
                    if line.startswith('ERROR:'):
                        state['errors'] += 1
                    if 'title' in e:
                        if links:
                            state.update(part=0, parts=1)
                        if job['title']==payload.get('url') and e['title']: job['title']=e['title']; emit(title=e['title'])
                    elif 'file' in e:
                        receipt = e['file']
                        if not isinstance(receipt, dict):
                            raise RuntimeError('yt-dlp did not report a finished file.')
                        if runner.cancelled.is_set():
                            raise Cancelled()
                        try:
                            target, notes = download_staging.publish_download(receipt, staged, folder, payload['fmt'], cover)
                        except FileExistsError:
                            state['collisions'] += 1
                            emit(log='Kept an existing file in the output folder.')
                            return
                        outputs.append(str(target))
                        emit(output=str(target))
                        for note in notes:
                            emit(log=note)
                        if record_archive:
                            download_staging.append_archive(archive, receipt.get('extractor_key'), receipt.get('id'))
                    elif e.get('phase')=='Processing':
                        if e.get('stage'): stage(e['stage'])
                        emit(status='Processing',progress=-1,speed='',size='',eta='')
                    elif e:
                        if not state['part']: state['part']=1; stage('Downloading')
                        speed=f"{e['speed']/1048576:.1f} MB/s" if isinstance(e.get('speed'),(int,float)) else ''
                        eta=clock(e['eta'])+' left' if isinstance(e.get('eta'),(int,float)) else ''
                        if eta and state['parts']>1: eta+=' in this part'
                        size=''
                        if isinstance(e.get('total'),(int,float)) and e['total']>0:
                            size=f"{e.get('done',0)/1048576:.1f} of {e['total']/1048576:.1f} MB"
                        p=e['progress']
                        overall=((state['part']-1)+p/100)/max(1,state['parts'])*100 if p>=0 else -1
                        position = ''
                        if links:
                            done = len(outputs) + state['skipped'] + state['collisions']
                            position = f'{len(outputs)} of {len(links)} saved'
                            if overall >= 0:
                                overall = min(100, (100 * done + min(overall, 100)) / len(links))
                        emit(status=e['phase'],progress=overall,partProgress=p,detail='  ·  '.join(x for x in (position,speed,eta) if x),speed=speed,eta=eta,size=size)
                    else:
                        text=downloader.stage_of(line)
                        if text and not state['part'] and downloader.stage_rank(text)>=downloader.stage_rank(state['stage']): stage(text)
                        emit(log=line)
                emit(status='Starting',progress=-1,stage='Starting yt-dlp' if not payload.get('info_json') else 'Using the preview, starting yt-dlp')
                engine_error = None
                try:
                    runner.run(args, on_line, input_lines=links)
                except RuntimeError as error:
                    if links:
                        engine_error = error
                    elif not options.get('info_json') or outputs:
                        raise
                    else:
                        # Saved preview URLs may have expired. Restart in fresh staging.
                        retry = dict(options)
                        retry.pop('info_json')
                        state.update(part=0, parts=1, stage='', skipped=0, collisions=0, errors=0)
                        emit(stage='Reading the link again', progress=-1, log='Saved preview was refused; reading the link again.')
                        runner.run(prepare(retry), on_line)
                if links:
                    remaining = max(0, len(links) - len(outputs) - state['skipped'] - state['collisions'])
                    if remaining or engine_error or state['errors'] or state['collisions']:
                        parts = [f'{len(outputs)} saved']
                        if state['skipped']:
                            parts.append(f"{state['skipped']} already archived")
                        if state['collisions']:
                            parts.append(f"{state['collisions']} name conflict(s)")
                        if remaining:
                            parts.append(f'{remaining} could not be saved')
                        if (engine_error or state['errors']) and not remaining:
                            parts.append('The engine reported an error')
                        emit(status='Failed', detail=' · '.join(parts), output=outputs[-1] if outputs else '',
                             log=str(engine_error) if engine_error else 'The playlist did not finish cleanly.')
                        return
                elif state['errors']:
                    raise RuntimeError('yt-dlp reported a failed download or postprocessing step.')
                if not outputs and not state['skipped']:
                    if state['collisions']:
                        raise RuntimeError('An existing file has the same name. It was kept and the download was not archived.')
                    raise RuntimeError('No completed download was produced.')
                detail = (f'{len(outputs)} file{"s" if len(outputs) != 1 else ""} saved' if outputs
                          else 'Nothing new: already in this folder')
                if links and outputs and state['skipped']:
                    detail += f" · {state['skipped']} already archived"
                if state['collisions']:
                    detail += f" · {state['collisions']} existing file(s) kept"
                emit(status='Completed', progress=100, detail=detail, output=outputs[-1] if outputs else '',
                     speed='', eta='', stage='Saved' if outputs else 'Already in this folder')
            else:
                target=converter.destination(payload['source'],payload['folder'],payload['fmt'])
                adjust=payload.get('adjust') or {}
                temp=Path(tempfile.mkdtemp(prefix='.minload-',dir=target.parent)); staged=temp/target.name
                emit(status='Analyzing',progress=-1,stage='Reading the file')
                try: info=converter.probe(tools,payload['source'])
                except Exception: info=None
                # Checked before anything is written: a bad trim or size says why instead of failing mid-way.
                args,notes,seconds=converter.plan(tools,payload['source'],staged,adjust,info)
                for note in notes: emit(log='Note: '+note)
                started=time.monotonic()
                def on_line(line):
                    if line.startswith('speed='):
                        try:
                            x=float(line.split('=',1)[1].strip().rstrip('x'))
                            emit(speed=f'{x:.1f}× real time' if x<10 else f'{x:.0f}× real time')
                        except ValueError: pass
                        return
                    p=converter.progress(line,seconds)
                    if p is not None:
                        elapsed=time.monotonic()-started
                        eta=clock(elapsed*(100-p)/p)+' left' if p>2 else ''
                        emit(progress=p,eta=eta,detail=eta)
                    elif '=' not in line: emit(log=line)
                copying='-c:v' in args and args[args.index('-c:v')+1]=='copy' or payload['fmt'] in converter.AUDIO_FORMATS and '-c:a' in args and args[args.index('-c:a')+1]=='copy'
                emit(status='Converting',progress=0 if seconds else -1,stage=('Copying into ' if copying else 'Encoding to ')+payload['fmt'].upper())
                runner.run(args,on_line)
                # Publish without replacing an existing file, even if another app created it.
                if not staged.is_file(): raise RuntimeError('No conversion output was produced.')
                if runner.cancelled.is_set(): raise Cancelled()
                download_staging.publish_file(staged, target)
                emit(status='Completed',progress=100,detail='File saved'+(' · '+notes[0] if notes else ''),output=str(target),eta='',stage='Saved')
        except Cancelled:
            # A playlist may have saved some items before the stop; say so instead of claiming nothing arrived.
            kept=[o for o in outputs if Path(o).is_file()]
            if kept: emit(status='Cancelled',detail=f'Stopped. {len(kept)} file{"s" if len(kept)>1 else ""} already saved',output=kept[-1],stage='Stopped')
            else: emit(status='Cancelled',detail='Nothing was saved')
        except Exception as e:
            reason=next((l for l in reversed(job_logs) if l.startswith('ERROR')),'') or str(e)
            emit(status='Failed',detail=friendly(reason),log=str(e))
        finally:
            resources.close()
            if temp: shutil.rmtree(temp,ignore_errors=True)
