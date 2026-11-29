"""Streaming child process runner with cooperative cancellation and tree termination."""
import os, signal, subprocess, threading

class Cancelled(Exception): pass

class ProcessManager:
    def __init__(self):
        self.cancelled = threading.Event()
        self.lock = threading.Lock()
        self.process = None
    def cancel(self):
        self.cancelled.set()
        with self.lock: p = self.process
        if p and p.poll() is None:
            threading.Thread(target=self._terminate,args=(p,),daemon=True).start()
    @staticmethod
    def _terminate(p):
        try:
            if os.name == 'nt':
                subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
                if p.poll() is None: p.kill()
            else:
                os.killpg(p.pid,signal.SIGTERM)
                try: p.wait(timeout=3)
                except subprocess.TimeoutExpired: os.killpg(p.pid,signal.SIGKILL)
        except (OSError,subprocess.TimeoutExpired):
            try: p.kill()
            except OSError: pass
    def run(self, args, on_line):
        if self.cancelled.is_set(): raise Cancelled()
        options = {'creationflags':subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
        with self.lock:
            if self.cancelled.is_set(): raise Cancelled()
            p = self.process = subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1,**options)
        try:
            with p.stdout:
                for line in p.stdout: on_line(line.rstrip('\r\n'))
            code = p.wait()
            if self.cancelled.is_set(): raise Cancelled()
            if code: raise RuntimeError(f'Engine exited with code {code}. See the engine log.')
        finally:
            if p.poll() is None: self._terminate(p); p.wait()
            with self.lock: self.process = None
