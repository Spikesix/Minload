"""One active job at a time; GUI receives events and never blocks on a child."""
import os, threading, queue, uuid, tempfile, shutil, time
from pathlib import Path
from . import downloader, converter, device
from .process_manager import ProcessManager, Cancelled
from .metadata import friendly

def clock(seconds):
    try: n=max(0,int(seconds))
    except (TypeError,ValueError,OverflowError): return ''
    h,rem=divmod(n,3600); m,sec=divmod(rem,60)
    return f'{h}:{m:02}:{sec:02}' if h else f'{m}:{sec:02}'

class TaskManager:
    def __init__(self):
        self.jobs=[]; self.events=queue.Queue(); self.runner=None; self.active=None; self.thread=None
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
            if job['status']=='Cancelling' and event.get('status') not in ('Completed','Failed','Cancelled'): event.pop('status',None)
            job.update(event)
            if job['status'] in ('Completed','Failed','Cancelled'):
                finished.append(job); self.active=None; self.runner=None
        if not blocked and self.active is None:
            job=next((x for x in self.jobs if x['status']=='Queued'),None)
            if job:
                self.active=job; self.runner=ProcessManager(); job['status']='Starting'; changed=True
                self.thread=threading.Thread(target=self._work,args=(job.copy(),dict(tools),self.runner),daemon=True); self.thread.start()
        return changed,finished
    def _work(self, job, tools, runner):
        payload=job['payload']; outputs=[]; temp=None; work=None; job_logs=[]
        def emit(**kw):
            if 'log' in kw: job_logs.append(kw['log']); del job_logs[:-80]
            self.events.put((job['id'],kw))
        try:
            if job['kind']=='Download':
                args=downloader.command(tools,**{k:v for k,v in payload.items() if k!='count'})
                # Whatever a stopped job left half-done is dropped, so it is fetched again rather than taken as saved.
                if payload.get('folder'): work=Path(payload['folder']).expanduser().resolve()/downloader.WORK; shutil.rmtree(work,ignore_errors=True)
                state={'part':0,'parts':1,'stage':'','skipped':0,'errors':0}
                total=payload.get('count') or 0
                def counted(): return f"{min(total,len(outputs)+state['skipped']+state['errors']+1)} of {total}" if total else ''   # the song in progress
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
                    if 'skipped' in e: state['skipped']+=1; stage(e['stage']); emit(log=line); return
                    if line.startswith('ERROR:'): state['errors']+=1
                    if 'title' in e:
                        if job['title']==payload.get('url') and e['title']: job['title']=e['title']; emit(title=e['title'])
                    elif 'file' in e:
                        if isinstance(e['file'],str): outputs.append(e['file']); emit(output=e['file'])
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
                        emit(status=e['phase'],progress=overall,partProgress=p,detail='  ·  '.join(x for x in (counted(),speed,eta) if x),speed=speed,eta=eta,size=size)
                    else:
                        text=downloader.stage_of(line)
                        if text and not state['part'] and downloader.stage_rank(text)>=downloader.stage_rank(state['stage']): stage(text)
                        emit(log=line)
                emit(status='Starting',progress=-1,stage='Starting yt-dlp' if not payload.get('info_json') else 'Using the preview, starting yt-dlp')
                try: runner.run(args,on_line)
                except Cancelled: raise
                except RuntimeError:
                    # A saved playlist with dead links still counts as done when the rest arrived or was already there.
                    if payload.get('batch') is not None and (outputs or state['skipped']): pass
                    elif not payload.get('info_json') or outputs: raise
                    else:
                        # The saved preview may have expired (stream links are short-lived); read the link again once.
                        retry=dict(payload); retry.pop('info_json',None); state.update(part=0,parts=1,stage='')
                        emit(stage='Reading the link again',progress=-1,log='Saved preview was refused; reading the link again.')
                        runner.run(downloader.command(tools,**retry),on_line)
                missed=f" · {state['errors']} could not be saved" if state['errors'] else ''
                emit(status='Completed',progress=100,detail=((f'{len(outputs)} file saved' if len(outputs)==1 else f'{len(outputs)} files saved') if outputs else 'Nothing new: already in this folder')+missed,output=outputs[-1] if outputs else '',speed='',eta='',stage='Saved' if outputs else 'Already in this folder')
            elif job['kind']=='Send':
                emit(status='Copying',progress=-1,stage='Comparing with the player')
                def step(done,total,name): emit(progress=done*100/max(1,total),stage=f'Copying {done+1} of {total}',detail=name)
                try: n,gone=device.send(payload['library'],payload['device'],payload.get('plain',False),payload.get('style','backslash'),step,runner.cancelled,payload.get('mirror',False))
                except InterruptedError: raise Cancelled() from None
                said=[f'{n} song{"s" if n!=1 else ""} copied' if n else '',f'{gone} removed' if gone else '']
                emit(status='Completed',progress=100,detail=' · '.join(x for x in said if x) or 'The player was already up to date',output=str(Path(payload['device'])/device.MUSIC),stage='Saved')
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
                try: os.link(staged,target)
                except OSError:
                    with staged.open('rb') as src, target.open('xb') as dst:
                        try: shutil.copyfileobj(src,dst)
                        except Exception:
                            dst.close(); target.unlink(missing_ok=True); raise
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
            if temp: shutil.rmtree(temp,ignore_errors=True)
            if work: shutil.rmtree(work,ignore_errors=True)
