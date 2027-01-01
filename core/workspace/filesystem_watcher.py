"""One outstanding overlapped ReadDirectoryChangesW per eligible root."""
import ctypes
import os
import time
from collections import deque

if os.name == "nt":
    import pywintypes
    import win32file
    import win32event


class Watcher:
    def __init__(self, cfg):
        self.cfg = cfg
        self.handles = {}
        self.pending = {}
        self.dirty = set()
        self.recent = deque(maxlen=40)
        self.dropped = self.failed = 0
        self.accept = lambda p: True

    def arm(self, path, handle):
        ov = pywintypes.OVERLAPPED()
        ov.hEvent = win32event.CreateEvent(None, True, False, None)
        buf = win32file.AllocateReadBuffer(32768)
        win32file.ReadDirectoryChangesW(handle, buf, True, 27, ov)
        self.handles[path] = handle, ov, buf

    def add(self, path):
        if os.name != "nt" or not self.cfg["enabled"] or path in self.handles:
            return
        try:
            handle = win32file.CreateFile(str(path), 1, 7, None, 3, 0x42000000, None)
            self.arm(path, handle)
        except pywintypes.error:
            self.failed += 1

    def enqueue(self, path):
        if path not in self.pending and len(self.pending) >= self.cfg["maximum_pending_events"]:
            self.dropped += 1
            self.dirty.update(root for root in self.handles if path.is_relative_to(root))
            return
        self.pending.setdefault(path,time.monotonic()+self.cfg["debounce_seconds"])

    def remove(self, root):
        handle, ov, buf = self.handles.pop(root)
        try:
            ctypes.windll.kernel32.CancelIoEx(ctypes.c_void_p(int(handle)), None)
            win32file.GetOverlappedResult(handle,ov,True)
        except pywintypes.error:
            pass
        handle.Close()

    def poll(self):
        for root,(h,ov,buf) in list(self.handles.items()):
            if win32event.WaitForSingleObject(ov.hEvent,0):
                continue
            try:
                size = win32file.GetOverlappedResult(h, ov, False)
                self.arm(root,h)
                if not size:
                    self.dirty.add(root)
                    self.dropped += 1
                    continue
                for action,name in win32file.FILE_NOTIFY_INFORMATION(buf,size):
                    path = root/name
                    if self.accept(path):
                        self.enqueue(path.parent)
                        self.recent.appendleft((time.time(),("unknown","created","deleted","modified","from","to")[action],str(path)))
            except (pywintypes.error, OSError, ValueError, IndexError):
                self.dirty.add(root)
                self.failed += 1
                self.remove(root)
        for p,t in list(self.pending.items()):
            if t <= time.monotonic():
                del self.pending[p]
                yield p

    def close(self):
        for root in list(self.handles):
            self.remove(root)
        self.pending.clear()
        self.dirty.clear()

