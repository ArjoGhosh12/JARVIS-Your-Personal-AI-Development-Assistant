import os
import sys
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from core.proactive import proactive_api as api, proactive_commands as commands
from core.proactive import developer_monitor as dev, system_monitor as system
from core.proactive.action_manager import Approvals
from core.proactive.behaviour_analyzer import aggregate
from core.proactive.context_manager import foreground
from core.proactive.event_bus import EventBus
from core.proactive.proactive_scheduler import Scheduler
from core.proactive.productivity_monitor import tasks
from core.productivity.database import ProductivityDatabase
from core.productivity import productivity_api


class Intelligence(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"intel.db"
        self.now = datetime(2026,1,2,12).timestamp()
        self.s = s = Scheduler(self.path,lambda:self.now)
        s.initialize()
        s.approvals = Approvals(lambda:True)
        self.engine = s.engine
        self.alerts = s.alerts

    def emit(self, kind="cpu", key="a"):
        self.engine.reconcile("system",[(kind,key,{"percent":94})],5000)
        return self.engine.active()[0]["id"]

    def test_thresholds(self):
        cfg = self.s.cfg["system_monitor"]
        monitor = system.System()
        def read(t,cpu):
            return monitor.inspect(dict(cpu=cpu),cfg,t,30)
        with patch.object(system.psutil,"process_iter",return_value=[]):
            self.assertFalse(read(0,97))
            self.assertFalse(read(30,65))
            self.assertFalse(read(60,99))
            self.assertTrue(read(120,99))
            self.assertTrue(read(150,82))
            self.assertFalse(read(180,79))
            data = dict(battery=12,charging=False,ram=96,disk=95)
            monitor.inspect(data,cfg,200,30)
            self.assertEqual(len(monitor.inspect(data,cfg,260,30)),3)

    def test_metrics_fallback(self):
        with patch.object(system.hud_state,"telemetry",side_effect=OSError),patch.object(
                system,"psutil") as ps:
            ps.cpu_percent.return_value=30
            ps.disk_usage.side_effect=OSError
            ps.sensors_battery.return_value=None
            result = system.sample()
            self.assertEqual(result["cpu"],30)
            self.assertIsNone(result["disk"])
            self.assertIsNone(result["battery"])

    def test_persistence(self):
        nid=self.emit()
        self.assertEqual(nid,self.emit())
        other=Scheduler(self.path,lambda:self.now)
        other.initialize()
        row=other.engine.active()[0]
        self.assertEqual(row["id"],nid)
        self.assertEqual(row["evidence"]["percent"],94)
        self.engine.reconcile("system",[],60)
        self.assertFalse(other.engine.active())
        self.now+=86400*31
        self.engine.clean()
        self.assertFalse(self.s.db.rows("SELECT * FROM events"))

    def test_cooldown_and_rate(self):
        self.s.cfg["recommendations"]["maximum_notifications_per_hour"]=2
        self.emit()
        self.assertTrue(self.alerts.claim("voice","a"))
        self.engine.reconcile("system",[],60)
        self.emit()
        self.assertIsNone(self.alerts.claim("voice","a"))
        self.now+=901
        self.assertTrue(self.alerts.claim("voice","a"))
        self.emit("ram")
        self.assertIsNone(self.alerts.claim("voice","a"))
        self.now+=3601
        self.assertTrue(self.alerts.claim("voice","b"))

    def test_quiet_and_receipt(self):
        self.now=datetime(2026,1,2,23,45).timestamp()
        nid=self.emit()
        self.assertFalse(self.alerts.claim("visual","a"))
        self.s.cfg["quiet_hours"]["enabled"]=False
        item=self.alerts.claim("visual","a")
        self.assertFalse(self.alerts.report(nid,"visual","b",item["token"],True))
        self.assertTrue(self.alerts.report(nid,"visual","a",item["token"],True))
        self.assertEqual(self.alerts.active("visual")["visual_delivery_status"],"displayed")
        self.assertTrue(self.engine.decide(nid,"snooze"))
        self.assertFalse(self.alerts.active("visual"))
        self.now+=901
        self.assertTrue(self.alerts.claim("visual","b"))

    def test_context(self):
        gui=Mock()
        win=Mock()
        win.GetWindowThreadProcessId.return_value=(1,4)
        with patch.dict(sys.modules,win32gui=gui,win32process=win),patch(
                "core.proactive.context_manager.psutil.Process") as proc:
            proc.return_value.name.return_value="Code.exe"
            proc.return_value.cwd.return_value=str(self.path.parent)
            ctx=foreground({"project":self.path.parent},self.s.cfg["context_awareness"])
            gui.GetWindowText.assert_not_called()
            self.assertEqual(ctx,dict(project="project",application="Code.exe"))
        cfg=self.s.cfg["behaviour_intelligence"]
        aggregate(self.s.db,cfg,ctx,self.now)
        self.assertFalse(self.s.db.rows("SELECT * FROM usage"))
        self.s.configure(tracking=True)
        aggregate(self.s.db,cfg,ctx,self.now)
        self.assertEqual(len(self.s.db.rows("SELECT * FROM usage")),2)
        self.s.erase()
        self.assertFalse(self.s.db.rows("SELECT * FROM usage"))

    @patch.object(dev,"recent_log",return_value=True)
    def test_development(self, recent):
        manager=Mock(lock=threading.Lock())
        manager.processes={"p/api":{"process":Mock(),"port":80}}
        manager.processes["p/api"]["process"].poll.return_value=1
        manager.load_config.return_value={"p":{"api":{},"web":{"enabled":True,"port":5000}},
                                          "other":{"api":{"enabled":True,"port":81}}}
        manager.port_is_open.return_value=False
        rows=list(dev.services({"p":self.path},self.s.cfg["developer_monitor"],manager,
                               lambda *args:{"errors_detected":3,"recent_logs":["secret"]}))
        self.assertEqual({r[0] for r in rows},{"server","service","errors"})
        self.assertNotIn("secret",str(rows))
        manager.port_is_open.assert_called_once_with(5000)
        (self.path.parent/".git").mkdir()
        with patch.object(dev,"tracked_changes",return_value=True):
            self.assertEqual(list(dev.changes({"p":self.path.parent}))[0][0],"git")

    def test_git_failure_isolation(self):
        projects = {}
        for project in ("one","two"):
            projects[project]=self.path.parent/project
            (projects[project]/".git").mkdir(parents=True)
        self.s.projects=projects
        with patch.object(dev,"tracked_changes",side_effect=[OSError(),True]):
            self.assertFalse(self.s.run_source("git"))
        self.assertEqual(self.engine.active()[0]["evidence"]["project"],"two")
        with patch.object(dev,"tracked_changes",return_value=False):
            self.assertTrue(self.s.run_source("git"))
        self.assertFalse(self.engine.active())

    def test_tasks(self):
        db=ProductivityDatabase(self.path.with_name("tasks.db"))
        for i in (-100,100,4000):
            stamp=datetime.fromtimestamp(self.now+i,timezone.utc).isoformat()
            db.execute("INSERT INTO tasks(id,title,due_at,created_at,updated_at) VALUES(?,?,?,?,?)",
                       (str(i),"Test",stamp,stamp,stamp))
        self.assertEqual([r[0] for r in tasks(self.s.cfg["productivity_monitor"],self.now,20,db)],
                         ["overdue","deadline"])

    def test_approval(self):
        nid=self.emit()
        self.s.metrics={"cpu":50}
        with patch.object(self.s,"run_source",return_value=True) as run:
            self.assertFalse(self.s.authorize("shell",{}))
            self.assertTrue(self.s.authorize("recheck",dict(nid=nid)))
            self.assertFalse(self.s.authorize("recheck",dict(nid=nid)))
            run.assert_called_once_with("system")
        clock=Mock(side_effect=[0,31])
        self.assertFalse(Approvals(lambda:True,clock).run("configure",{},self.fail))

    def test_lifecycle(self):
        reached=threading.Event()
        with patch.object(self.s,"cycle",side_effect=reached.set):
            self.assertTrue(self.s.start())
            self.assertFalse(self.s.start())
            self.assertTrue(reached.wait(2))
            self.s.stop()
            self.assertFalse(self.s.worker.is_alive())
        bus=EventBus(1)
        self.assertTrue(bus.publish("system",[],30))
        self.assertFalse(bus.publish("git",[],30))
        self.assertFalse(self.s.monitor("tasks",Mock(side_effect=OSError),30))
        self.assertTrue(self.s.monitor("tasks",lambda:[],30))
        self.assertNotIn("tasks",self.s.errors)

    def test_api(self):
        app=FastAPI()
        app.include_router(api.router)
        key="x"*40
        path="/api/productivity/proactive"
        with patch.object(api,"scheduler",self.s),patch.dict(os.environ,JARVIS_MEMORY_KEY=key):
            client=TestClient(app,client=("127.0.0.1",1234))
            self.assertEqual(client.get(path).status_code,401)
            client.headers["X-Memory-Key"]=key
            nid=self.emit()
            self.assertEqual(client.get(path).json()["recommendations"][0]["id"],nid)
            self.assertEqual(client.post(path+"/config",json={"tracking":"yes"}).status_code,422)
            self.assertEqual(client.post(path+"/recommendations/"+nid+"/reject").status_code,200)
            self.assertEqual(client.post(path+"/recommendations/"+nid+"/reject").status_code,409)

    def test_voice(self):
        for cmd in commands.COMMANDS:
            self.assertEqual(commands.match("Jarvis, "+cmd+"?"),cmd)
        self.assertIsNone(commands.match("show my tasks"))
        self.emit()
        self.assertIn("CPU",commands.handle(commands.COMMANDS[0],self.s))
        self.assertIn("dismissed",commands.handle(commands.COMMANDS[-1],self.s))

    def test_standby(self):
        self.emit()
        with patch.object(productivity_api,"next_briefing",return_value=None) as briefing, patch.object(
                productivity_api,"proactive",self.s),patch.object(
                productivity_api,"delivery") as transport,patch.object(
                productivity_api.hud_state,"notification_snapshot",return_value={"status":"LISTENING"}):
            transport.claim.return_value=None
            transport.active.return_value=None
            self.assertIsNone(productivity_api.next_notification("voice","a"))
            item=productivity_api.next_notification("visual","a")
            self.assertEqual(item["type"],"proactive")
            briefing.return_value={"type":"daily_briefing"}
            self.assertEqual(productivity_api.next_notification("visual")["type"],"daily_briefing")
            self.s.approvals.prompt=lambda:False
            with self.assertRaises(api.HTTPException):
                productivity_api.acknowledge_notification(item["notification_id"])
            self.assertTrue(self.engine.active())
            self.s.approvals.prompt=lambda:True
            self.assertTrue(productivity_api.acknowledge_notification(item["notification_id"])["success"])
