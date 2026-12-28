"""Local ORION contracts. Do not start any supervisor, speech or application service."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock,patch
from fastapi.testclient import TestClient
from PIL import Image
from core import identity
from core.engineering import engineering_commands
from core.vision import vision_commands
from desktop.productivity import destination
from voice.advanced import voice_commands
from voice.advanced.interruption_manager import allowed
from voice import wake_word


class IdentityTests(TestCase):
    def test_windows_wake_fallback(self):
        import numpy as np
        with patch("voice.advanced.interruption_manager.WindowsGrammar") as grammar:
            detector = wake_word.OrionPhrase()
            recognize = grammar.return_value.recognize
            block = np.zeros(1280,dtype=np.int16)
            for _ in range(60):
                self.assertFalse(detector.feed(block,0,.01))
            recognize.assert_not_called()
            for phrase,score,expected in [("Hey Orion",.9,True),("Hey Ryan",.99,False),
                                          ("Hey Orion",.4,False),("Hey Jarvis",.99,False)]:
                recognize.return_value = (phrase,score)
                for rms in [.04]*9+[0]*3:
                    self.assertFalse(detector.feed(block,rms,.01))
                self.assertEqual(detector.feed(block,0,.01),expected)
                self.assertFalse(detector.blocks)

    def test_identity(self):
        cfg = identity.load()
        self.assertEqual(cfg["name"],"ORION")
        self.assertEqual(cfg["display_name"],"O.R.I.O.N.")
        self.assertEqual(cfg["full_name"],"Operational Reasoning and Intelligent Orchestration Network")
        self.assertEqual(cfg["wake_word"],"Hey Orion")
        self.assertNotIn("user_title",identity.public())
        self.assertTrue(cfg["branding"]["show_full_name"])

    def test_shell(self):
        page = (identity.ROOT/"index.html").read_text(encoding="utf8")
        for phrase in (identity.TITLE,identity.FULL.upper(),identity.TAGLINE,"PERCEIVE · REASON · ORCHESTRATE"):
            self.assertIn(phrase,page)
        self.assertIn('data-identity="full_name"',page)
        self.assertIn('class="orbits"',page)
        for name in ("memory","productivity","engineering","vision"):
            html = (identity.ROOT/"static"/name/"index.html").read_text(encoding="utf8")
            self.assertIn("/identity.js",html)
            self.assertIn(identity.DISPLAY,html)

    def test_icon(self):
        with Image.open(identity.ICON) as icon:
            self.assertTrue({(16,16),(32,32),(48,48),(256,256)} <= icon.ico.sizes())

    def test_voice(self):
        for hour,part in ((7,"morning"),(13,"afternoon"),(19,"evening"),(0,"Hello")):
            self.assertIn(part,identity.greeting(hour))
            self.assertIn("ORION online",identity.greeting(hour))
        self.assertIn(identity.FULL,voice_commands.local("who are you",None))
        cfg = voice_commands.load()
        cfg["barge_in"]["require_wake_word"] = True
        for alias in ("Hey Orion","Orion"):
            self.assertFalse(allowed(cfg,alias))

    def test_prefixes(self):
        for prefix in ("Orion","ORION","O.R.I.O.N.","Hey Orion"):
            with self.subTest(prefix=prefix):
                self.assertEqual(voice_commands.clean(prefix+", stop speaking."),"stop speaking")
                self.assertEqual(vision_commands.match(prefix+", inspect this code."),"capture")
                self.assertEqual(engineering_commands.match(prefix+", open engineering dashboard"),
                                 "open engineering dashboard")
                self.assertEqual(destination(prefix+", open my task manager"),"tasks")
        self.assertEqual(identity.strip_prefix("OrionTools status"),"OrionTools status")

    def test_wake_selection(self):
        cfg = voice_commands.load()["wake_word"]
        self.assertEqual(cfg["model"], "windows_phrase")
        with patch.object(wake_word, "OrionPhrase") as local, patch.object(wake_word, "Model") as remote:
            self.assertEqual(wake_word.select(cfg), (local.return_value, "Hey Orion"))
            self.assertEqual(wake_word.select(dict(cfg,model="custom",custom_model="absent.onnx"))[0], local.return_value)
            remote.assert_not_called()
            with self.assertRaises(ValueError):
                wake_word.select(dict(cfg, model="unknown"))

    def test_api(self):
        import orion
        # No lifespan: startup creates workers and scheduled jobs.
        client = TestClient(orion.app,base_url="http://127.0.0.1:8765",client=("127.0.0.1",50000))
        self.addCleanup(client.close)
        self.assertEqual(client.get("/api/identity").json(),identity.public())
        self.assertEqual(client.post("/api/identity").status_code,405)
        health = client.get("/health").json()
        self.assertTrue({"status","model","tools","developer_mode"}<=health.keys())
        self.assertEqual(health["assistant"],identity.NAME)
        for url in ("/","/identity.js","/identity.css","/favicon.ico","/vision","/memory","/productivity","/engineering"):
            self.assertEqual(client.get(url).status_code,200,url)
        for url in ("/api/vision/status","/api/engineering/progress","/api/voice/diagnostics"):
            self.assertIn(client.get(url).status_code,(401,503))
        self.assertIn(identity.FULL,orion.SYSTEM)

    def test_paths(self):
        for section in ("memory","productivity","proactive","engineering"):
            settings = identity.ROOT/"config"/(section+"_settings.json")
            self.assertEqual(json.loads(settings.read_text())["database_path"],"storage/orion_"+section+".db")
        for script,entry in (("start_island.bat","start_island.py"),("start_orion.bat","launcher.py")):
            source = (identity.ROOT/script).read_text()
            self.assertIn(entry,source)
            self.assertIn(r"envs\orion\python.exe",source)

    def test_dashboard_launcher(self):
        import launcher
        with patch.object(launcher,"SessionLock"),patch.object(launcher,"ProcessManager") as manager, \
             patch.object(launcher,"webview") as view,patch.object(launcher.subprocess,"Popen") as start:
            manager.return_value.backend_ready.return_value = True
            launcher.main()
            self.assertEqual(view.create_window.call_args.args[:2],(identity.TITLE,"http://127.0.0.1:8765"))
            self.assertEqual(view.start.call_args.kwargs["icon"],str(identity.ICON))
            start.assert_not_called()

    def test_live_wake_label_is_allowlisted_and_expires(self):
        import orion
        from voice.advanced import voice_api
        with patch.object(voice_api,"expires",float("inf")),patch.object(voice_api,"latest",{}) as snapshot:
            snapshot["wake_phrase"] = identity.WAKE
            self.assertEqual(orion.health()["wake_phrase"],identity.WAKE)
            snapshot["wake_phrase"] = "private content"
            self.assertIsNone(orion.health()["wake_phrase"])
            snapshot["wake_phrase"] = identity.WAKE
            voice_api.expires = 0
            self.assertIsNone(orion.health()["wake_phrase"])

    def test_private_dashboards_remain_excluded(self):
        from core.vision.window_detector import identity as identify
        import ctypes
        with patch("win32process.GetWindowThreadProcessId",return_value=(11,22)), \
             patch("win32gui.GetWindowText") as title,patch("psutil.Process") as process, \
             patch.object(ctypes,"WinDLL"):
            process.return_value.name.return_value="chrome.exe"
            for page in ("ORION · Vision","ORION · Engineering","ORION Vision",identity.TITLE):
                title.return_value = page
                with self.assertRaises(PermissionError):
                    identify(123)
            title.return_value = "Orion constellation - Google Chrome"
            self.assertEqual(identify(123),(22,"chrome.exe"))
