import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from core.workspace.database import settings
from core.workspace.workspace_scheduler import Workspace
from core.workspace import workspace_api, workspace_commands, project_registry
from core.project_manager import find_project


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"projects"
        self.root.mkdir()
        cfg = settings()
        cfg["database_path"] = str(self.root.parent/"test.db")
        cfg["discovery"].update(standard_locations=False,discover_fixed_drives=False,
                                additional_directories=[str(self.root)],deletion_grace_period_seconds=0)
        cfg["behaviour_learning"]["minimum_observations"] = 4
        self.ws = Workspace(cfg,{})
        self.ws.initialize()
        self.addCleanup(self.ws.stop)
        self.app = self.root/"demo"
        self.app.mkdir()
        (self.app/"requirements.txt").write_text("fastapi\ntorch\nopencv-python")
        self.scan()

    def scan(self):
        self.ws.refresh.set()
        self.ws.batch()
        while self.ws.queue:
            self.ws.batch()
        self.projects = list(self.ws.projects())

    def test_discovery_and_tools(self):
        self.scan()
        self.assertEqual(len(self.projects),1)
        self.assertIn("FastAPI",self.projects[0]["frameworks"])
        self.assertIn("OpenCV",self.projects[0]["frameworks"])
        with patch.object(project_registry,"settings",return_value=self.ws.cfg):
            self.assertEqual(Path(find_project("demo")[1]["path"]),self.app)
        self.assertEqual(workspace_commands.match("Orion, which projects use FastAPI?"),"use fastapi")
        self.assertEqual(workspace_commands.handle("use fastapi",self.ws),"demo")

    def test_move_rename_and_archival(self):
        pid = self.projects[0]["id"]
        new = self.app.rename(self.root/"renamed")
        self.scan()
        self.assertEqual(self.projects[0]["id"],pid)
        folder = self.root/"group"
        folder.mkdir()
        new = new.rename(folder/"moved")
        self.scan()
        self.assertEqual(self.projects[0]["id"],pid)
        self.assertTrue(self.projects[0]["stale"])
        (new/"requirements.txt").unlink()
        new.rmdir()
        self.scan()
        self.assertEqual(len(self.projects),1)
        self.scan()
        self.assertFalse(self.projects)
        self.assertEqual(self.ws.db.execute("SELECT count(*) FROM projects").fetchone()[0],1)

    def test_monorepo_and_exclusions(self):
        for name in ("node_modules",".ssh","AppData","venv","packages2","nested"):
            p = self.app/name
            p.mkdir()
            (p/"package.json").write_text('{"dependencies":{"react":"1"}}')
        self.scan()
        self.assertEqual(len(self.projects),3)
        self.assertEqual(sum("React" in p["frameworks"] for p in self.projects),2)
        self.ws.change("exclude",str(self.app/"nested"))
        self.assertEqual(len(list(self.ws.projects())),2)

    def test_unavailable(self):
        with patch("core.workspace.project_reconciler.absent",side_effect=PermissionError):
            self.ws.reconcile()
        self.ws.watcher.close()
        self.root.rename(self.root.parent/"offline")
        self.scan()
        self.scan()
        self.assertFalse(self.projects[0]["missing"])

    def test_debounce_pause_budget(self):
        w = self.ws.watcher
        for _ in range(50):
            w.enqueue(self.app)
        self.assertEqual(len(w.pending),1)
        self.ws.change("pause")
        self.ws.batch()
        self.assertTrue(self.ws.paused)
        self.ws.change("resume")
        self.assertFalse(self.ws.paused)
        with patch("psutil.cpu_percent",return_value=99):
            self.assertTrue(self.ws.limited())
        with patch("psutil.cpu_percent",return_value=0), patch("psutil.sensors_battery",return_value=Mock(percent=1,power_plugged=False)):
            self.assertTrue(self.ws.limited())

    def test_learning_graph_and_idle(self):
        w = self.ws
        pid = self.projects[0]["id"]
        with patch("core.workspace.activity_tracker.foreground",return_value=(pid,"code",600)):
            w.sample()
        self.assertIsNone(w.current)
        with w.db:
            for i in range(5):
                t = time.time()-500+i*80
                w.observe((pid,"code",0),t)
                w.observe((pid,"code",30),t+30)
                w.observe((pid,"code",0),t+60)
                w.observe(None,t+61)
        data = w.snapshot()
        self.assertEqual(data["projects"][0]["seconds"],150)
        self.assertTrue(data["recommendations"])
        self.assertTrue(any(p["value"]=="Python" for p in data["patterns"]))
        w.change("correct","Python","language",confirm=True,replacement="Rust")
        w.stop()
        w.initialize()
        self.assertTrue(any(e["target"]=="Rust" for e in w.snapshot()["graph"]))
        self.assertTrue(any(e["relation"]=="PROJECT_HAS_SESSION" for e in w.snapshot()["graph"]))
        with self.assertRaises(ValueError):
            w.change("clear")
        workspace_commands.handle("clear",w)
        workspace_commands.handle("confirm",w)
        self.assertFalse(w.snapshot()["timeline"])

    @unittest.skipUnless(os.name=="nt","Windows notifications")
    def test_real_notifications(self):
        self.ws.watcher.cfg["debounce_seconds"] = 0
        self.assertIn(self.root,self.ws.watcher.handles)
        p = self.root/"instant"
        p.mkdir()
        (p/"Cargo.toml").write_text("[package]")
        for _ in range(20):
            self.ws.batch()
            if len(list(self.ws.projects()))==2:
                break
            time.sleep(.05)
        self.assertEqual(len(list(self.ws.projects())),2)
        self.assertFalse(self.ws.refresh.is_set())

    def test_registered_service_and_index(self):
        w = self.ws
        w.manual = {"known":{"path":str(self.app)}}
        with w.db:
            w.db.execute("UPDATE projects SET registered='known'")
        new = self.app.rename(self.root/"after")
        self.scan()
        with patch.object(project_registry,"settings",return_value=w.cfg):
            from core.developer.discovery import workspace_root
            from core.developer.git_manager import resolve_project
            self.assertEqual(workspace_root("known"),new)
            self.assertEqual(resolve_project("known"),new)
            service = {"known":{"api":{"cwd":str(self.app/"sub")}}}
            self.assertEqual(Path(project_registry.relocate(service)["known"]["api"]["cwd"]),new/"sub")
            self.assertTrue(project_registry.stale(new))
            project_registry.indexed(new)
            self.assertFalse(project_registry.stale(new))

    def test_editor_switch_and_solution(self):
        from core.vision.window_detector import editor_project
        self.assertEqual(editor_project("code.exe","demo - Visual Studio Code",{"one":self.app},[]),["one"])
        other = self.root/"another"
        other.mkdir()
        (other/"requirements.txt").write_text("fastapi")
        self.scan()
        a,b = [p["id"] for p in self.projects]
        self.assertNotEqual(a,b)
        with self.ws.db:
            self.ws.observe((a,"code",0),100)
            self.ws.observe((b,"code",0),110)
        self.assertTrue(any(e["relation"]=="PROJECT_RELATED_TO_PROJECT" for e in self.ws.snapshot()["graph"]))
        mid = "26b32e31-6c98-4d67-89a8-e12b7fd0bfdd"
        with patch("core.workspace.workspace_tools.memory",return_value={"id":mid}):
            self.ws.change("link",mid,"dependency",b)
        vision = Mock()
        vision.context.value.ocr = {"text":"ModuleNotFoundError"}
        vision.context.value.window = {"project":b}
        with patch("core.workspace.context_predictor.memory",return_value={"id":mid}):
            self.assertIn(mid,workspace_commands.handle("error",self.ws,vision))

    def test_voice_and_confirmation(self):
        ws = self.ws
        for phrase,command in workspace_commands.COMMANDS.items():
            self.assertEqual(workspace_commands.match("Orion, "+phrase+"?"),command)
        self.assertIsNone(workspace_commands.match("do not clear my development activity history"))
        self.assertIn("No current",workspace_commands.handle("confirm",ws))
        with ws.db:
            for i in range(5):
                t = time.time()-700+i*100
                ws.observe((self.projects[0]["id"],"code",0),t)
                ws.observe((self.projects[0]["id"],"code",1),t+25)
                ws.observe(None,t+30)
        self.assertIn("Python",workspace_commands.handle("language",ws))
        self.assertIn("Python",workspace_commands.handle("forget",ws))
        workspace_commands.handle("confirm_forget",ws)
        self.assertNotIn("Python",workspace_commands.handle("language",ws))
        ws.change("exclude",str(self.app))
        ws.stop()
        ws.initialize()
        self.assertFalse(list(ws.projects()))

    def test_retention_pause_and_single_worker(self):
        w = self.ws
        with self.assertRaises(ValueError):
            w.change("retention","1")
        w.change("retention","2",confirm=True)
        w.change("pause")
        w.stop()
        w.initialize()
        self.assertTrue(w.paused)
        self.assertEqual(w.days,2)
        w.start()
        worker = w.thread
        self.assertIsNotNone(worker)
        w.start()
        self.assertIs(w.thread,worker)
        w.stop()
        self.assertFalse(worker.is_alive())

    def test_clones_plain_folder_source_and_overflow(self):
        w = self.ws
        for folder in ("clone1","clone2","ordinary","source"):
            p = self.root/folder
            p.mkdir()
            if folder.startswith("clone"):
                (p/".git").mkdir()
                (p/".git/config").write_text("url = https://example.invalid/repo")
            if folder=="source":
                (p/"src").mkdir()
                (p/"tests").mkdir()
                (p/"src/main.cu").touch()
        self.scan()
        self.assertEqual(len(self.projects),4)
        self.assertEqual(len({p["id"] for p in self.projects}),4)
        self.assertTrue(any("CUDA" in p["languages"] for p in self.projects))
        w.watcher.cfg["maximum_pending_events"]=1
        w.watcher.enqueue(self.root)
        w.watcher.enqueue(self.app)
        self.assertEqual(w.watcher.dropped,1)

    def test_auth(self):
        app = FastAPI()
        app.include_router(workspace_api.router)
        key = "x"*36
        with patch.dict(os.environ,ORION_MEMORY_KEY=key),patch.object(workspace_api,"workspace",self.ws):
            client = TestClient(app,client=("127.0.0.1",3456))
            self.assertEqual(client.get("/api/workspace").status_code,401)
            client.headers["X-Memory-Key"]=key
            self.assertEqual(client.get("/api/workspace").status_code,200)
            self.assertEqual(client.post("/api/workspace",json={"action":"clear"}).status_code,400)
            self.assertEqual(client.post("/api/workspace",json={"action":"pause"}).status_code,200)


