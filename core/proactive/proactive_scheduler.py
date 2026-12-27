import json
import time
from itertools import islice
from threading import Event, Lock, RLock, Thread
from core.productivity.notification_delivery import delivery
from . import developer_monitor as dev
from . import productivity_monitor, system_monitor
from .action_manager import Approvals
from .action_policy import diagnostic
from .behaviour_analyzer import aggregate
from .context_manager import foreground
from .database import Database, ROOT, defaults
from .delivery import Alerts
from .event_bus import EventBus
from .event_engine import Engine


class Scheduler:
    def __init__(self, path=None, clock=time.time, transport=delivery):
        self.cfg = defaults()
        self.clock = clock
        self.db = Database(path or ROOT/self.cfg["database_path"])
        self.engine = Engine(self.db,self.cfg,clock)
        self.alerts = Alerts(self.engine,transport)
        self.approvals = Approvals()
        self.gate = RLock()
        self.pending = {}
        self.bus = EventBus()
        self.lifecycle = Lock()
        self.scan = RLock()
        self.stop_event = Event()
        self.wake = Event()
        self.worker = None
        self.ready = False
        self.errors = {}
        self.system = system_monitor.System()
        self.metrics = {}
        self.projects = {}
        self.context = {}
        self.next_dev = 0
        self.focus = None

    def initialize(self):
        self.db.initialize()
        for row in self.db.rows("SELECT * FROM settings"):
            self.apply(row["key"],json.loads(row["value"]))
        self.engine.clean()
        self.ready = True

    def apply(self,key,value):
        if key == "tracking":
            self.cfg["behaviour_intelligence"].update(enabled=value,store_application_usage=value)
        elif key == "retention_days":
            self.cfg["behaviour_intelligence"][key] = value
        else:
            self.cfg[key] = value

    def configure(self, **values):
        with self.scan:
            with self.db.transaction(True) as c:
                c.executemany("INSERT OR REPLACE INTO settings VALUES(?,?)",
                              [(k,json.dumps(v)) for k,v in values.items()])
                if values.get("enabled") is False:
                    c.execute("UPDATE events SET status='resolved',resolved_at=? WHERE status='open'",(self.clock(),))
            for k,v in values.items():
                self.apply(k,v)
            if not self.cfg["enabled"]:
                self.metrics, self.context, self.projects = {}, {}, {}
                self.system = system_monitor.System()
            self.next_dev = 0
            self.engine.clean()
            aggregate(self.db,self.cfg["behaviour_intelligence"],{},self.clock())
            self.wake.set()
            return True

    def erase(self):
        with self.scan, self.db.transaction(True) as c:
            c.execute("DELETE FROM usage")
        return True

    def authorize(self, action, args):
        handlers = {"configure":self.configure,"erase_usage":self.erase,"recheck":self.recheck}
        if not self.gate.acquire(blocking=False):
            return False
        try:
            if self.pending or not self.ready:
                return False
            if action not in ("configure","erase_usage") and not any(
                    r["id"] == args.get("nid") for r in self.engine.active()):
                return False
            return self.approvals.run(action,args,handlers.get(action,
                lambda nid: self.engine.decide(nid,action)))
        finally:
            self.gate.release()

    def monitor(self, name, fn, ttl):
        try:
            result = diagnostic(name,fn)
            if result is not None:
                limit = self.cfg["maximum_events_per_cycle"]
                if not self.bus.publish(name,islice(result,limit),ttl):
                    raise RuntimeError("Event queue full")
                self.bus.drain(self.engine.reconcile)
            self.errors.pop(name,None)
            return True
        except Exception as exc:
            self.errors[name] = type(exc).__name__
            return False

    def observe(self):
        data = system_monitor.sample()
        self.metrics = dict(data,timestamp=self.clock())
        if all(data.get(k) is None for k in ("cpu","ram","disk","battery")):
            raise RuntimeError("Telemetry unavailable")
        return self.system.inspect(data,self.cfg["system_monitor"],self.clock(),self.cfg["monitor_interval_seconds"])

    def discover(self):
        self.projects = dev.registered()

    def activity(self):
        self.context = foreground(self.projects,self.cfg["context_awareness"])
        aggregate(self.db,self.cfg["behaviour_intelligence"],self.context,self.clock())

    def run_source(self, name):
        cfg = self.cfg
        d = cfg["developer_monitor"]
        p = cfg["productivity_monitor"]
        failures = set()
        funcs = {
            "system":self.observe,
            "git":lambda:dev.changes(self.projects, failures),
            "services":lambda:dev.services(self.projects,d,clock=self.clock,failures=failures),
            "tasks":lambda:productivity_monitor.tasks(p,self.clock(),cfg["maximum_events_per_cycle"])
        }
        interval = cfg["monitor_interval_seconds"]
        if name in ("git","services"):
            interval = max(interval,d["poll_interval_seconds"])
        success = self.monitor(name,funcs[name],3*interval)
        if failures:
            self.errors[name] = f"{len(failures)} checks unavailable"
            return False
        return success

    def recheck(self,nid):
        with self.scan:
            row = next((r for r in self.engine.active() if r["id"]==nid),None)
            if not row or not self.engine.decide(nid,"approved"):
                return False
            source = row["source"]
            ok = True
            if source in ("git","services"):
                ok = self.monitor("projects",self.discover,0) and row["evidence"]["project"] in self.projects
            ok = ok and self.run_source(source)
            if row["source"] == "system" and self.metrics.get(row["type"]) is None:
                ok = False
            with self.db.transaction(True) as c:
                c.execute("UPDATE events SET decision=? WHERE id=?",
                          ("reviewed" if ok else "failed",nid))
            return ok

    def cycle(self):
        with self.scan:
            cfg = self.cfg
            self.engine.clean()
            if not cfg["enabled"]:
                aggregate(self.db,cfg["behaviour_intelligence"],{},self.clock())
                return
            if cfg["system_monitor"]["enabled"]:
                self.run_source("system")
            if cfg["productivity_monitor"]["enabled"]:
                self.run_source("tasks")
            d = cfg["developer_monitor"]
            if self.clock() >= self.next_dev:
                self.next_dev = self.clock()+d["poll_interval_seconds"]
                if d["enabled"] and self.monitor("projects",self.discover,0):
                    if d["monitor_git"]:
                        self.run_source("git")
                    if not self.stop_event.is_set():
                        self.run_source("services")
            self.monitor("context",self.activity,0)

    def loop(self):
        while not self.stop_event.is_set():
            self.wake.clear()
            try:
                if not self.ready:
                    self.initialize()
                self.cycle()
                self.errors.pop("scheduler",None)
            except Exception as exc:
                self.errors["scheduler"] = type(exc).__name__
            if not self.stop_event.is_set():
                self.wake.wait(max(5,self.cfg["monitor_interval_seconds"]))

    def start(self):
        with self.lifecycle:
            if self.worker and self.worker.is_alive():
                return False
            self.stop_event.clear()
            self.worker = Thread(target=self.loop,name="proactive",daemon=True)
            self.worker.start()
            return True

    def stop(self):
        with self.lifecycle:
            self.stop_event.set()
            self.wake.set()
            if self.worker:
                self.worker.join(35)
            self.ready = False


scheduler = Scheduler()
