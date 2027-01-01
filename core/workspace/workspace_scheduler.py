import ctypes
import json
import os
import sqlite3
import threading
import time
from collections import deque
from pathlib import Path

import psutil
from core.project_manager import configured_projects
from core.developer.discovery import load_settings
from .database import BASE, connect, settings
from .drive_monitor import locations, config, allowed
from core.filesystem.filesystem_index import Index, permitted
from core.filesystem.filesystem_scanner import visit
from .filesystem_watcher import Watcher
from .project_reconciler import Registry
from .activity_tracker import Activity
from .workspace_tools import Tools


class Workspace(Registry, Activity, Tools):
    def __init__(self, cfg=None, manual=None):
        self.live = cfg is None
        self.cfg = cfg or settings()
        self.manual = configured_projects() if manual is None else manual
        self.discovery = self.cfg["discovery"]
        self.roots = []
        self.watcher = Watcher(self.cfg["filesystem_monitor"])
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.refresh = threading.Event()
        self.thread = self.db = self.mutex = None
        self.paused = False
        self.status = "stopped"
        self.metrics = {}
        self.failures = self.visited = 0
        self.full_scan = False
        self.fs = config()
        if self.live:
            self.discovery["discover_fixed_drives"] = self.fs["drive_discovery"]["automatic"]
            self.watcher.cfg.update(self.fs["monitoring"])
            perf = self.fs["performance"]
            self.cfg["performance"].update(maximum_cpu_percent=perf["target_cpu_percent"],
                                            maximum_memory_mb=perf["target_memory_mb"])
        self.index = self.task = None
        self.targets = deque(maxlen=64)
        self.reset = None
        self.errors = deque(maxlen=40)
        self.drive_check = 0
        self.interval = self.fs["scanning"]["reconciliation_interval_hours"]*3600
        self.queue = deque()
        self.hints = deque(maxlen=32)
        self.verify_at = self.due = self.next_sample = 0
        self.confirm = {}

    def initialize(self):
        if not self.thread or not self.thread.is_alive():
            self.stop_event.clear()
        self.roots = locations(self.discovery,self.manual)
        self.db = connect(BASE/self.cfg["database_path"])
        opts = dict(self.db.execute("SELECT key,value FROM options"))
        self.paused = opts.get("paused")=="1"
        self.days = int(opts.get("days",self.cfg["privacy"]["raw_activity_retention_days"]))
        if "learning" in opts:
            self.cfg["behaviour_learning"]["enabled"] = opts["learning"]=="1"
        self.custom_exclusions = set(json.loads(opts.get("exclude","[]")))
        self.excluded = {str(Path(x)).casefold() for x in self.discovery["excluded_directories"]+
                         load_settings()["excluded_directories"]} | self.custom_exclusions
        with self.db:
            self.prune(time.time())
        self.excluded -= {"datasets","weights","data","models","dataset","checkpoints"}
        self.excluded.update(str(Path(x)).casefold() for x in self.fs["exclusions"]["user_defined_paths"]+
                             self.fs["exclusions"]["directory_names"])
        self.excluded.add(str(BASE/"storage").casefold())
        self.excluded.update(self.custom_exclusions)
        self.watcher.accept = lambda p: permitted(p,self.excluded)
        path = BASE/self.fs["database_path"] if self.live else Path(self.cfg["database_path"]).with_suffix(".files.sqlite")
        self.excluded.update(str(path).casefold()+suffix for suffix in ("","-wal","-shm","-journal"))
        self.index = self.queue = Index(path)
        state = dict(self.index.db.execute("SELECT * FROM state"))
        self.due = 0 if state.get("running") else self.index.last+self.interval
        self.drive_check = 0
        self.task = None
        self.full_scan = False
        self.overflow_due = 0

    def drives(self):
        idx = self.index
        db = idx.db
        self.roots = locations(self.discovery,self.manual)
        active = set()
        for root in self.roots:
            try:
                if not allowed(root,self.excluded) or not root.is_dir():
                    continue
                drive = str(root.stat().st_dev)
            except OSError:
                continue
            active.add(root)
            prev = db.execute("SELECT drive,online FROM volumes WHERE root=?",(str(root),)).fetchone()
            if not prev or tuple(prev)!=(drive,1):
                if prev:
                    idx.mark(root,"offline")
                idx.schedule(root,True)
                db.execute("INSERT OR REPLACE INTO volumes VALUES(?,?,1)",(str(root),drive))
            self.watcher.add(root)
        for root, in db.execute("SELECT root FROM volumes WHERE online").fetchall():
            if Path(root) not in active:
                db.execute("UPDATE volumes SET online=0 WHERE root=?",(root,))
                idx.mark(Path(root),"offline")
        for root in set(self.watcher.handles)-active:
            self.watcher.remove(root)
        self.drive_check = time.monotonic()+self.fs["drive_discovery"]["refresh_interval_seconds"]
        return active

    def batch(self,count=12):
        if (self.paused and not self.reset) or not self.discovery["enabled"] or not self.fs["enabled"]:
            return
        idx = self.index
        now = time.monotonic()
        with idx.db:
            if self.reset:
                action,self.reset = self.reset,None
                self.task = None
                self.full_scan = False
                for table in ("todo","entries","state","volumes"):
                    idx.db.execute("DELETE FROM "+table)
                idx.last = self.due = 0
                self.watcher.recent.clear()
                self.errors.clear()
                if action=="delete_index":
                    self.change("pause")
                    return
            if not self.full_scan and (self.refresh.is_set() or time.time()>=self.due):
                self.refresh.clear()
                self.task = None
                idx.db.execute("DELETE FROM todo")
                self.started = time.time()
                self.visited = 0
                idx.generation = time.time_ns()
                idx.db.execute("INSERT OR REPLACE INTO state VALUES('running',1)")
                self.full_scan = True
                self.scan_roots = self.drives()
                self.failed_root = False
                for root in self.scan_roots:
                    idx.schedule(root,True)
            elif now>=self.drive_check:
                self.drives()
            while self.hints:
                idx.schedule(self.hints.popleft(),False,priority=True)
            while self.targets:
                idx.schedule(self.targets.popleft(),True,priority=True)
            for p in self.watcher.poll():
                idx.schedule(p,False)
                if p.name.lower()=="src":
                    idx.schedule(p.parent,False)
            if self.watcher.dirty and not self.full_scan and now>=self.overflow_due:
                while self.watcher.dirty:
                    idx.schedule(self.watcher.dirty.pop(),True)
                self.overflow_due = now+60
            for _ in range(count):
                if self.paused or self.stop_event.is_set():
                    return
                if self.task is None:
                    item = idx.pop()
                    if not item:
                        break
                    self.focus,deep = item
                    self.task = visit(self,self.focus,deep)
                try:
                    next(self.task)
                    return
                except StopIteration:
                    self.visited += 1
                except OSError as exc:
                    if self.focus in self.roots:
                        self.failed_root = True
                    if not isinstance(exc,FileNotFoundError):
                        self.failures += 1
                        self.errors.appendleft((str(self.focus),type(exc).__name__))
                        idx.mark(self.focus,"inaccessible")
                self.task = None
                if time.monotonic()-now>.1:
                    break
            if not self.queue and self.task is None and not self.paused:
                if self.full_scan or now>=self.verify_at:
                    self.reconcile()
                    self.verify_at = now+30
                if self.full_scan:
                    if self.scan_roots and not self.failed_root and all(r.is_dir() for r in self.scan_roots):
                        idx.finish(self.started)
                        self.due = idx.last+self.interval
                    else:
                        self.due = time.time()+60
                    self.full_scan = False

    def limited(self):
        cfg = self.cfg["performance"]
        battery = psutil.sensors_battery()
        # Charge incremental working set to this worker, not resident speech/model memory.
        rss = psutil.Process().memory_info().rss
        if not hasattr(self,"baseline"):
            self.baseline = rss
        if not hasattr(self,"process"):
            self.process = psutil.Process()
        self.metrics = dict(process_cpu=self.process.cpu_percent(),cpu=psutil.cpu_percent(),rss_mb=round(rss/1048576,1),
                            growth_mb=round(max(0,rss-self.baseline)/1048576,1),
                            battery=battery.percent if battery else None)
        return (self.metrics["cpu"]>cfg["maximum_cpu_percent"] or
                self.metrics["growth_mb"]>cfg["maximum_memory_mb"] or
                bool(cfg["pause_on_low_battery"] and battery and not battery.power_plugged
                     and battery.percent<=cfg["low_battery_threshold"]))

    def run(self):
        if os.name=="nt" and self.cfg["performance"]["background_priority"]:
            ctypes.windll.kernel32.SetThreadPriority(-2,-1)
        check = 0
        limited = False
        while not self.stop_event.is_set():
            began = time.monotonic()
            cpu_start = time.thread_time()
            try:
                if self.db is None:
                    with self.lock:
                        self.initialize()
                now = time.monotonic()
                if now>=check:
                    limited = self.limited()
                    check = now+5
                from hud.state import hud_state
                voice = hud_state.notification_snapshot(None)["status"] in {"LISTENING","SPEECH DETECTED","PROCESSING","THINKING","SPEAKING","TRANSCRIBING"}
                if (self.paused and not self.reset) or voice:
                    self.status = "paused" if self.paused else "throttled"
                    self.current = None
                    if self.paused:
                        self.watcher.close()
                        self.refresh.set()
                else:
                    self.status = "scanning" if self.full_scan or self.task or self.queue else "monitoring"
                    if now>=self.next_sample:
                        with self.lock,self.db:
                            self.sample()
                        self.next_sample = now+self.cfg["activity_tracking"]["sample_interval_seconds"]
                    self.batch(4 if limited else 32)
            except Exception as exc:
                if isinstance(exc,sqlite3.Error):
                    with self.lock:
                        if self.db is not None:
                            self.db.close()
                            if self.index is not None:
                                self.index.db.close()
                            self.db = None
                        self.refresh.set()
                self.failures += 1
                self.status = "retrying: "+type(exc).__name__
                self.current = None
                self.stop_event.wait(5)
            # Pace this thread by its measured CPU time, independent of speech/model threads.
            busy = self.db is not None and (self.queue or self.task) and not self.paused
            target = max(1,self.cfg["performance"]["maximum_cpu_percent"])
            cost = (time.thread_time()-cpu_start)*100/target
            delay = min(2,cost-(time.monotonic()-began)) if busy else 0
            delay = max(.5 if limited or not busy else .04,delay)
            self.stop_event.wait(delay)

    def start(self):
        with self.lock:
            if not self.cfg["enabled"] or self.thread and self.thread.is_alive():
                return
            if os.name=="nt":
                k = ctypes.WinDLL("kernel32",use_last_error=True)
                k.CreateMutexW.restype = ctypes.c_void_p
                name = "Local\\OrionWorkspace62"
                if not self.live:
                    import hashlib
                    name += hashlib.sha256(str(self.cfg["database_path"]).casefold().encode()).hexdigest()
                handle = k.CreateMutexW(None,False,name)
                if not handle or ctypes.get_last_error()==183:
                    if handle:
                        k.CloseHandle(ctypes.c_void_p(handle))
                    self.status = "unavailable"
                    return
                self.mutex = ctypes.c_void_p(handle)
            self.stop_event.clear()
            self.thread = threading.Thread(target=self.run,name="workspace",daemon=True)
            self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join()
        with self.lock:
            self.watcher.close()
            if self.db is not None:
                self.db.close()
                self.db = None
            self.task = None
            if self.index is not None:
                self.index.db.close()
                self.index = None
            if self.mutex:
                ctypes.windll.kernel32.CloseHandle(self.mutex)
                self.mutex = None
            self.current = None
            self.status = "stopped"


workspace = Workspace()

