import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from core.workspace.database import settings
from core.workspace.workspace_scheduler import Workspace
from core.workspace import workspace_commands as voice, workspace_api
from core.filesystem.filesystem_search import search, stats


class Filesystem(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root = base/"Tree"
        self.root.mkdir()
        cfg = settings()
        cfg["database_path"] = str(base/"test.db")
        cfg["discovery"].update(standard_locations=False,discover_fixed_drives=False,
                                additional_directories=[str(self.root)],deletion_grace_period_seconds=0)
        cfg["filesystem_monitor"].update(debounce_seconds=0)
        self.ws = Workspace(cfg,{})
        self.ws.initialize()
        self.addCleanup(self.ws.stop)

    def put(self,name,body=""):
        path = self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(body)
        return path

    def drain(self):
        w = self.ws
        for _ in range(500):
            w.batch(16)
            if not w.queue and w.task is None and not w.full_scan:
                return
        self.fail("scan never drained")

    def scan(self):
        self.ws.refresh.set()
        self.drain()

    def ask(self,text):
        return voice.handle(voice.match("Orion, "+text+"?"),self.ws)

    def test_siblings_monorepo_clones_and_depth(self):
        self.put("a/package.json",'{"scripts":{"build":"next"}}')
        self.put("a/ui/next.config.ts")
        p = self.put("ivy-portfolio/package.json",'{"dependencies":{"next":"15"}}')
        self.put("z/"+"deep/"*16+"main.cu")
        self.put("lab/example.ipynb")
        for n in ("one","two"):
            self.put(n+"/copy/.git/config","url=same")
        self.scan()
        projs = list(self.ws.projects())
        self.assertEqual(len(projs),7)
        self.assertEqual(len({r["id"] for r in projs}),7)
        self.assertIn(str(p.parent), self.ask("find my personal portfolio website"))
        self.assertEqual(len(search(self.ws,"Next.js projects")),2)
        self.assertIn("main.cu",self.ask("find all my CUDA files"))
        self.assertIn("example.ipynb",self.ask("find all Jupyter notebooks"))
        self.assertEqual(len(search(self.ws,"copy projects")),2)

    def test_wide_folder_and_restore(self):
        for i in range(1030):
            self.put(f"{i}.txt")
        self.put("z/Cargo.toml")
        self.scan()
        self.assertEqual(stats(self.ws)["files"],1031)
        self.ws.stop()
        self.ws.initialize()
        self.assertGreater(self.ws.due,time.time())
        self.assertAlmostEqual(self.ws.due-self.ws.index.last,43200)
        self.assertEqual(len(search(self.ws,"",str(self.root),1000)),31)
        self.assertTrue(search(self.ws,"Rust projects"))

    def test_incremental_and_move(self):
        w = self.ws
        f = self.put("old/sub/a.py")
        self.put("old/requirements.txt")
        self.scan()
        pid = next(w.projects())["id"]
        self.put("new.txt")
        w.watcher.enqueue(self.root)
        self.drain()
        self.assertTrue(search(w,"new.txt"))
        (self.root/"new.txt").unlink()
        f.write_text("abc")
        w.watcher.enqueue(f.parent)
        w.watcher.enqueue(self.root)
        self.drain()
        self.assertFalse(search(w,"new.txt"))
        self.assertEqual(search(w,".py")[0]["size"],3)
        (self.root/"group").mkdir()
        dest = (self.root/"old").rename(self.root/"group"/"changed")
        w.watcher.enqueue(self.root)
        self.drain()
        self.assertEqual(search(w,".py")[0]["path"],str(dest/"sub"/"a.py"))
        self.assertEqual(next(w.projects())["id"],pid)

    def test_interruption_and_catchup(self):
        w = self.ws
        self.put("a/b/c/go.mod")
        self.scan()
        last = w.index.last
        w.refresh.set()
        w.batch(1)
        self.assertTrue(w.full_scan)
        w.stop()
        w.initialize()
        self.assertEqual(w.index.last,last)
        self.assertEqual(w.due,0)
        self.drain()
        with w.index.db:
            w.index.db.execute("UPDATE state SET v=v-43201 WHERE k='last'")
        w.stop()
        w.initialize()
        self.assertLess(w.due,time.time())
        self.drain()
        self.assertGreater(w.index.last,last)

    def test_permissions_offline(self):
        w = self.ws
        self.put("app/setup.py")
        self.scan()
        original = os.scandir
        def deny(path):
            if path == self.root/"app":
                raise PermissionError()
            return original(path)
        with patch("os.scandir",deny):
            self.scan()
        self.assertTrue(w.errors)
        self.assertFalse(next(w.projects())["missing"])
        w.watcher.close()
        self.root.rename(self.root.parent/"gone")
        self.scan()
        self.assertFalse(stats(w)["drives"][0]["online"])
        self.assertEqual(w.index.db.execute("SELECT count(*) FROM entries WHERE status='deleted'").fetchone()[0],0)

    def test_privacy_and_index_deletion(self):
        w = self.ws
        for name in (".env",".ssh/private","node_modules/a/package.json","build/file.cu","credentials/pass","id_rsa"):
            self.put(name)
        f = self.put("resume.pdf","hidden body")
        self.scan()
        self.assertEqual(stats(w)["files"],1)
        self.assertFalse(search(w,"hidden body"))
        self.assertTrue(search(w,"resumee"))
        w.change("delete_index",confirm=True)
        w.batch()
        self.assertTrue(w.paused)
        self.assertTrue(f.exists())
        self.assertEqual(stats(w)["files"],0)

    def test_targeted_discovery(self):
        from core.filesystem.filesystem_context import locate
        self.put("studio/notes.txt")
        self.scan()
        self.put("studio/next.config.mjs")
        self.assertEqual(locate("studio project",self.ws),[str(self.root/"studio")])
        self.drain()
        self.assertEqual(len(search(self.ws,"Next.js projects")),1)

    def test_drive_types(self):
        from core.workspace.drive_monitor import types
        options = dict(include_fixed_drives=True,include_removable_drives=False,include_network_drives=False)
        self.assertEqual(types(options),{3})
        options.update(include_network_drives=True,include_removable_drives=True)
        self.assertEqual(types(options),{2,3,4})

    def test_file_move(self):
        f = self.put("before/sample.py")
        self.put("after/readme.md")
        self.scan()
        fid = search(self.ws,"sample")[0]["fid"]
        g = f.rename(self.root/"after"/"moved.py")
        for parent in (f.parent,g.parent):
            self.ws.watcher.enqueue(parent)
        self.drain()
        row = search(self.ws,"moved")[0]
        self.assertEqual(row["fid"],fid)
        self.assertEqual(row["path"],str(g))
        self.assertFalse(search(self.ws,"sample"))

    def test_overflow(self):
        w = self.ws
        self.scan()
        w.watcher.cfg["maximum_pending_events"]=1
        w.watcher.enqueue(self.root/"a")
        w.watcher.enqueue(self.root/"b")
        if os.name=="nt":
            self.assertIn(self.root,w.watcher.dirty)
        self.put("b/pkg/Makefile")
        if os.name!="nt":
            w.watcher.dirty.add(self.root)
        self.drain()
        self.assertEqual(len(list(w.projects())),1)

    def test_search(self):
        self.put("papers/GPU architecture.pdf")
        self.put("models/net.onnx")
        self.put("code/setup.py")
        self.scan()
        self.assertIn("GPU architecture",self.ask("find all PDF files related to GPU architecture"))
        self.assertIn("models",self.ask("find folders containing machine learning models"))
        self.assertIn("code",self.ask("where is my latest Python project"))
        self.assertIn("setup.py",self.ask("what files did I create today"))
        self.ws.index.fts=False
        self.assertEqual(len(search(self.ws,"architecture")),1)
        self.assertIn("3 files",self.ask("how many files have you indexed"))

    def test_authorized_text(self):
        from core.filesystem.filesystem_search import contains
        f = self.put("notes.txt","Test phrase")
        self.scan()
        row = search(self.ws,"notes")[0]
        self.assertTrue(contains(self.ws,row["id"],str(f),"phrase"))
        self.assertFalse(search(self.ws,"phrase"))
        with self.assertRaises(ValueError):
            contains(self.ws,row["id"],str(self.root/"other.txt"),"phrase")
        self.ws.change("exclude",str(f))
        with self.assertRaises(ValueError):
            contains(self.ws,row["id"],str(f),"phrase")

    def test_auth(self):
        app = FastAPI()
        app.include_router(workspace_api.router)
        key = "x"*36
        with patch.dict(os.environ,ORION_MEMORY_KEY=key), patch.object(workspace_api,"workspace",self.ws):
            client=TestClient(app,client=("127.0.0.1",3456))
            url="/api/workspace/files"
            self.assertEqual(client.get(url).status_code,401)
            client.headers["X-Memory-Key"]=key
            self.assertEqual(client.get(url).status_code,200)
            self.assertEqual(client.post("/api/workspace",json={"action":"delete_index"}).status_code,400)
            self.assertEqual(client.post("/api/workspace",json={"action":"target","value":str(self.root.parent)}).status_code,400)

    def test_modified_projects_and_learning(self):
        w = self.ws
        self.put("code/pyproject.toml")
        file = self.put("code/example.py")
        self.scan()
        self.assertIn("code",self.ask("which projects have I recently modified"))
        project = next(w.projects())["id"]
        with w.db:
            w.observe((project,"code",0),time.time()-20)
            w.observe((project,"code",0),time.time())
        file.write_text("changed")
        os.utime(file,(time.time(),time.time()+1))
        w.watcher.enqueue(file.parent)
        self.drain()
        self.assertEqual(w.db.execute("SELECT json_extract(info,'$.source_edit') FROM sessions").fetchone()[0],1)

    def test_restart_auth_and_duplicate(self):
        from types import SimpleNamespace
        app = FastAPI()
        app.include_router(workspace_api.router)
        key = "x"*36
        with patch.dict(os.environ,ORION_MEMORY_KEY=key):
            client = TestClient(app,client=("127.0.0.1",3456))
            url = "/api/workspace/restart"
            self.assertEqual(client.post(url).status_code,401)
            client.headers["X-Memory-Key"] = key
            self.assertEqual(client.post(url).status_code,409)
            server = app.state.restart_server = SimpleNamespace(should_exit=False)
            result = client.post(url)
            self.assertEqual(result.status_code,202)
            self.assertEqual(result.json()["instance"],os.getpid())
            self.assertTrue(server.should_exit)
            self.assertEqual(client.post(url).status_code,409)

    def test_supervisor_restart(self):
        import start_island as island
        from unittest.mock import Mock
        manager = Mock()
        manager.backend_ready.return_value = False
        manager.backend.poll.return_value = 75
        first,second = Mock(),Mock()
        first.poll.return_value = None
        second.poll.return_value = 0
        with patch.object(island,"QT_PYTHON",Path(island.sys.executable).resolve()), \
             patch.object(island,"ProcessManager",return_value=manager), \
             patch.object(island,"SessionLock"), patch.object(island,"hud"), \
             patch.object(island.subprocess,"run"), \
             patch.object(island.subprocess,"Popen",side_effect=[first,second]):
            island.main()
        self.assertEqual(manager.start_backend.call_count,2)
        manager.start_backend.assert_called_with(supervised=True)
        self.assertEqual(manager.start_voice_engine.call_count,2)
        manager.stop_process.assert_any_call(first)
        self.assertEqual(manager.stop_all.call_count,2)

    def test_voice_yields(self):
        from hud.state import hud_state
        w = self.ws
        with patch.object(hud_state,"notification_snapshot",return_value={"status":"LISTENING"}):
            w.start()
            for _ in range(30):
                if w.status=="throttled":
                    break
                time.sleep(.02)
            self.assertEqual(w.status,"throttled")
            self.assertFalse(w.visited)
            self.assertEqual(self.ask("scan my laptop"),"Scan queued.")
            w.stop()

    @unittest.skipUnless(os.name=="nt","Windows reparse points")
    def test_junction(self):
        import _winapi
        _winapi.CreateJunction(str(self.root),str(self.root/"cycle"))
        self.scan()
        self.assertEqual(stats(self.ws)["directories"],1)

