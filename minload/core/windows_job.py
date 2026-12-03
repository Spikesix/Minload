"""Windows process containment for yt-dlp and its child tools."""
import ctypes
from ctypes import wintypes
import subprocess
import time

# CREATE_SUSPENDED lets us attach the child before it can start FFmpeg.
CREATE_SUSPENDED = 0x00000004
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
TH32CS_SNAPTHREAD = 0x00000004
THREAD_SUSPEND_RESUME = 0x0002
PROCESS_SET_QUOTA_AND_TERMINATE = 0x0101
INVALID_HANDLE = ctypes.c_void_p(-1).value

kernel = ctypes.WinDLL('kernel32', use_last_error=True)


def api(name, result, *arguments):
    function = getattr(kernel, name)
    function.restype = result
    function.argtypes = arguments
    return function


HANDLE, DWORD, BOOL = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
PVOID = ctypes.c_void_p
create_job = api('CreateJobObjectW', HANDLE, PVOID, wintypes.LPCWSTR)
set_job = api('SetInformationJobObject', BOOL, HANDLE, ctypes.c_int, PVOID, DWORD)
query_job = api('QueryInformationJobObject', BOOL, HANDLE, ctypes.c_int, PVOID, DWORD, PVOID)
assign_job = api('AssignProcessToJobObject', BOOL, HANDLE, HANDLE)
kill_job = api('TerminateJobObject', BOOL, HANDLE, wintypes.UINT)
close_handle = api('CloseHandle', BOOL, HANDLE)
open_process = api('OpenProcess', HANDLE, DWORD, BOOL, DWORD)
snapshot_threads = api('CreateToolhelp32Snapshot', HANDLE, DWORD, DWORD)
thread_first = api('Thread32First', BOOL, HANDLE, PVOID)
thread_next = api('Thread32Next', BOOL, HANDLE, PVOID)
open_thread = api('OpenThread', HANDLE, DWORD, BOOL, DWORD)
resume_thread = api('ResumeThread', DWORD, HANDLE)


class BasicLimits(ctypes.Structure):
    _fields_ = [('user_process_time', ctypes.c_longlong), ('user_job_time', ctypes.c_longlong),
                ('flags', DWORD), ('min_working_set', ctypes.c_size_t), ('max_working_set', ctypes.c_size_t),
                ('active_process_limit', DWORD), ('affinity', ctypes.c_size_t), ('priority', DWORD),
                ('scheduling_class', DWORD)]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [('basic', BasicLimits), ('io_counters', ctypes.c_ulonglong * 6),
                ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process_memory', ctypes.c_size_t), ('peak_job_memory', ctypes.c_size_t)]


class Accounting(ctypes.Structure):
    _fields_ = [('times', ctypes.c_longlong * 4), ('page_faults', DWORD), ('total', DWORD),
                ('active', DWORD), ('terminated', DWORD)]


class ThreadEntry(ctypes.Structure):
    _fields_ = [('size', DWORD), ('usage', DWORD), ('thread_id', DWORD), ('process_id', DWORD),
                ('priority', wintypes.LONG), ('delta_priority', wintypes.LONG), ('flags', DWORD)]


def resume(pid):
    snapshot = snapshot_threads(TH32CS_SNAPTHREAD, 0)
    if snapshot == INVALID_HANDLE:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        entry = ThreadEntry()
        entry.size = ctypes.sizeof(entry)
        found = thread_first(snapshot, ctypes.byref(entry))
        while found:
            if entry.process_id == pid:
                thread = open_thread(THREAD_SUSPEND_RESUME, False, entry.thread_id)
                if not thread:
                    raise ctypes.WinError(ctypes.get_last_error())
                try:
                    if resume_thread(thread) == 0xffffffff:
                        raise ctypes.WinError(ctypes.get_last_error())
                    return
                finally:
                    close_handle(thread)
            found = thread_next(snapshot, ctypes.byref(entry))
        raise OSError('Could not find the suspended engine thread.')
    finally:
        close_handle(snapshot)


class Job:
    def __init__(self):
        self.handle = create_job(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = ExtendedLimits()
        limits.basic.flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not set_job(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            close_handle(self.handle)
            raise error

    def start(self, args, **kwargs):
        process = subprocess.Popen(args, creationflags=subprocess.CREATE_NO_WINDOW | CREATE_SUSPENDED, **kwargs)
        try:
            handle = open_process(PROCESS_SET_QUOTA_AND_TERMINATE, False, process.pid)
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                if not assign_job(self.handle, handle):
                    raise ctypes.WinError(ctypes.get_last_error())
            finally:
                close_handle(handle)
            resume(process.pid)
            return process
        except BaseException:
            process.kill()
            process.wait()
            process.stdout.close()
            raise

    def terminate(self):
        kill_job(self.handle, 1)

    def close(self):
        self.terminate()
        deadline = time.monotonic() + 2
        accounting = Accounting()
        while query_job(self.handle, 1, ctypes.byref(accounting), ctypes.sizeof(accounting), None):
            if not accounting.active or time.monotonic() >= deadline:
                break
            time.sleep(.025)
        close_handle(self.handle)
