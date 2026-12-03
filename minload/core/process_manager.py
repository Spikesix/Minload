"""Streaming child process runner with cooperative cancellation and tree termination."""
import os
import signal
import subprocess
import threading


class Cancelled(Exception):
    pass


class ProcessManager:
    def __init__(self):
        self.cancelled = threading.Event()
        self.lock = threading.Lock()
        self.process = None
        self.job = None
        self.stop_thread = None

    def cancel(self):
        self.cancelled.set()
        with self.lock:
            if self.job is not None:
                self.job.terminate()
            elif self.process is not None and self.stop_thread is None:
                self.stop_thread = threading.Thread(target=self._terminate_group, args=(self.process,), daemon=True)
                self.stop_thread.start()

    @staticmethod
    def _terminate_group(process):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    @staticmethod
    def _write_input(stream, lines):
        try:
            with stream:
                stream.writelines(line + '\n' for line in lines)
        except (BrokenPipeError, OSError):
            pass  # The engine exited or was cancelled before it consumed the whole list.

    def run(self, args, on_line, input_lines=()):
        options = dict(stdin=subprocess.PIPE if input_lines else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding='utf-8', errors='replace', bufsize=1)
        with self.lock:
            if self.cancelled.is_set():
                raise Cancelled()
            if os.name == 'nt':
                from .windows_job import Job
                self.job = Job()
                try:
                    self.process = self.job.start(args, **options)
                except BaseException:
                    self.job.close()
                    self.job = None
                    raise
            else:
                self.process = subprocess.Popen(args, start_new_session=True, **options)
            process = self.process
        writer = None
        try:
            if input_lines:
                writer = threading.Thread(target=self._write_input, args=(process.stdin, input_lines), daemon=True)
                writer.start()
            with process.stdout:
                for line in process.stdout:
                    on_line(line.rstrip('\r\n'))
            code = process.wait()
            if self.cancelled.is_set():
                raise Cancelled()
            if code:
                raise RuntimeError(f'Engine exited with code {code}. See the engine log.')
        finally:
            with self.lock:
                job, stopping = self.job, self.stop_thread
                self.job = self.process = self.stop_thread = None
            if job is not None:
                job.close()
            elif stopping is not None:
                stopping.join()
            elif process.poll() is None:
                self._terminate_group(process)
            process.wait()
            if writer is not None:
                writer.join()
