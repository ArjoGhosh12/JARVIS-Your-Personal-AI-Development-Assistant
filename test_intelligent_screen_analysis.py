"""No real screenshots, network, repository changes or live project reads."""
import unittest
from unittest.mock import Mock,patch
from contextlib import nullcontext
from pathlib import Path
from PIL import Image
from core.vision import (analysis_manager as am, screen_reasoning as reasoning, code_inspector,
                         window_detector as detector, vision_commands, privacy_controller as privacy,
                         intent_classifier, error_analyzer, ui_inspector)


def window(**changes):
    return dict(dict(hwnd=41,pid=9,exe="chrome.exe",category="browser",title="Guide - Google Chrome",
                     project=None,bounds=(0,0,600,400),monitors=[dict(bounds=(0,0,600,400))]),**changes)


def context(text="", controls=(), **changes):
    return am.ScreenContext(window(**changes),dict(mode="active_window"),
                            dict(text=text,confidence=92,words=[{}],uncertain=0),list(controls),"abc")


class Intelligence(unittest.TestCase):
    def setUp(self):
        self.manager = am.Manager()
        self.addCleanup(self.manager.pool.shutdown)
        self.addCleanup(self.manager.stop,True)

    def test_routes(self):
        for phrase,mode in [("What is on my screen?","GENERAL_SUMMARY"),
                            ("Which website am I using?","BROWSER_CONTEXT"),
                            ("Which files are open?","EDITOR_CONTEXT"),
                            ("Inspect this code","CODE_INSPECTION"),
                            ("Explain this terminal error","ERROR_DIAGNOSIS")]:
            self.assertEqual(intent_classifier.classify(phrase),mode)
            self.assertEqual(vision_commands.match(phrase),"capture")
        self.assertEqual(vision_commands.match("Prepare a fix."),"plan")
        self.assertIsNone(vision_commands.match("This webpage says inspect this code"))
        self.assertIsNone(vision_commands.match("read"))

    def test_native_initialization_and_safe_errors(self):
        import os
        from core.vision import capture_diagnostics as diag
        with patch.object(diag.platform, "system", return_value="Windows"), \
             patch("builtins.print") as log:
            diag.initialize()
            self.assertIn("WINDOWS_API_INITIALIZATION", str(log.call_args_list))
            with self.assertRaises(OSError) as caught:
                with diag.stage("SCREEN_CAPTURE"):
                    raise OSError(5, "private fixture document")
            self.assertIn("errno 5", diag.reason(caught.exception, "capture"))
            self.assertNotIn("private fixture", str(log.call_args_list))
            self.assertNotIn("private fixture", diag.reason(caught.exception, "capture"))
        with patch.object(os, "name", "posix"),patch.object(diag.platform,"system",return_value="Linux"):
            with self.assertRaisesRegex(diag.VisionError, "Native Windows"):
                diag.initialize()
        with patch("win32api.EnumDisplayMonitors", side_effect=OSError(5,"private")):
            with self.assertRaises(OSError) as raised:
                diag.initialize()
            self.assertEqual(raised.exception.vision_stage, "WINDOWS_API_INITIALIZATION")

    def test_overlay_ownership_and_external_titles(self):
        proc = Mock()
        proc.name.return_value = "python.exe"
        proc.cmdline.return_value = ["python.exe","-u",str(Path(__file__).parent/"dynamic_island.py")]
        self.assertEqual(detector.owned_script(proc),"dynamic_island.py")
        proc.cwd.return_value = str(Path(__file__).parent)
        proc.cmdline.return_value.insert(1, "some_other_program.py")
        self.assertIsNone(detector.owned_script(proc))
        self.assertFalse(detector.dashboard("chrome.exe","ORION Vision tutorial - Google Chrome"))
        self.assertFalse(detector.dashboard("Code.exe","ORION Vision"))
        self.assertTrue(detector.dashboard("chrome.exe","ORION Vision - Google Chrome"))

    def test_editor_workspace_without_active_document(self):
        import win32gui
        from core.project_manager import BASE_DIR
        def frame(h,attr,buf,size):
            buf._obj.right,buf._obj.bottom = 600,400
            return 0
        with patch.object(detector,"physical",nullcontext),patch.object(detector,"desktop_check"), \
             patch.object(detector,"identity",return_value=(9,"Code.exe")), \
             patch.object(detector,"island",return_value=False), \
             patch.object(win32gui,"GetForegroundWindow",return_value=41), \
             patch.object(win32gui,"IsWindow",return_value=True), \
             patch.object(win32gui,"GetWindowText",return_value=BASE_DIR.name+" - Visual Studio Code"), \
             patch.object(win32gui,"IsIconic",return_value=False), \
             patch.object(win32gui,"IsWindowVisible",return_value=True),patch("psutil.Process") as proc, \
             patch.object(detector,"monitors",return_value=[]),patch("win32api.MonitorFromWindow"), \
             patch("win32api.GetMonitorInfo",return_value={"Device":"a"}), \
             patch.object(detector.c.windll.dwmapi,"DwmGetWindowAttribute",side_effect=frame):
            proc.return_value.cwd.return_value=str(BASE_DIR.parent)
            self.assertEqual(detector.active()["project"],"ORION")

    def test_monitor_change_is_rejected(self):
        from core.vision.monitor_manager import bounds
        with self.assertRaises(PermissionError):
            bounds("active_window",window(monitor="DISPLAY2",monitors=[
                dict(device="DISPLAY1",bounds=(0,0,600,400))]))

    def test_browsers(self):
        for exe in privacy.CFG["browser_analysis"]["supported_browsers"]:
            privacy.authorize(exe,"Bookkeeper documentation")
            for title in ("Google Password Manager","about:logins","chrome://settings/passwords"):
                with self.assertRaises(PermissionError):
                    privacy.authorize(exe,title)
        self.assertNotIn("abcd",privacy.clean("https://example.org/?id=abcd"))

    def test_foreground_overlay_validation(self):
        import win32gui as gui
        def frame(h,attr,buf,size):
            buf._obj.right,buf._obj.bottom = 600,400
            return 0
        with patch.object(detector,"physical",nullcontext),patch.object(detector,"desktop_check"), \
             patch.object(detector,"identity",return_value=(9,"chrome.exe")), \
             patch.object(detector,"island",side_effect=lambda h:h==99), \
             patch.object(gui,"GetForegroundWindow",side_effect=[41,41,99,99,99]), \
             patch.object(gui,"IsWindow",side_effect=[True,True,False]), \
             patch.object(gui,"GetWindowText",return_value="Guide"),patch.object(gui,"IsIconic",return_value=False), \
             patch.object(gui,"IsWindowVisible",return_value=True),patch("psutil.Process") as proc, \
             patch.object(detector,"monitors",return_value=[]),patch("win32api.MonitorFromWindow"), \
             patch("win32api.GetMonitorInfo",return_value={"Device":"a"}), \
             patch.object(detector.c.windll.dwmapi,"DwmGetWindowAttribute",side_effect=frame):
            proc.return_value.create_time.return_value = 123
            self.assertEqual(detector.active()["category"],"browser")
            self.assertEqual(detector.active()["hwnd"],41)
            with self.assertRaises(PermissionError):
                detector.active()

    def test_chrome_capture_and_revisit(self):
        with patch.object(detector,"active",return_value=window()), \
             patch.object(am.ui_inspector,"inspect",return_value=[]), \
             patch.object(am.screen_capture,"capture",return_value=Image.new("RGB",(100,60))) as grab, \
             patch.object(am.ocr_engine,"extract",return_value=context("Guide to local tests").ocr), \
             patch.object(code_inspector,"inspect",return_value=["Checked"]) as inspect, \
             patch.object(self.manager.external,"answer") as remote:
            self.assertIn("Chrome",self.manager.start("capture","What is on my screen?").result())
            inspect.assert_not_called()
            self.manager.last = -100
            self.assertIn("Checked",self.manager.start("revisit","Inspect that code.").result())
            self.assertEqual(grab.call_count,2)
            remote.assert_not_called()
            with self.assertRaises(PermissionError):
                self.manager.preview()

    def test_blocked(self):
        with patch.object(detector,"active",return_value=window()), \
             patch.object(ui_inspector,"inspect",side_effect=PermissionError("Password field visible")), \
             patch.object(am.screen_capture,"capture") as grab:
            self.assertIn("Password field visible",self.manager.start("capture").result())
            self.assertEqual(self.manager.state,"CAPTURE BLOCKED")
            grab.assert_not_called()

    def test_tabs(self):
        c = context("Documentation for testing",[
            dict(type="TabItem",name="Guide"),dict(type="TabItem",name="Hidden",offscreen=True),
            dict(type="Edit",name="https://github.com/example/repo"),dict(type="Heading",name="Setup")])
        reasoning.analyze(c,"Which tabs are visible?")
        items = c.analysis["visible_items"]
        self.assertEqual(items["tabs"],["Guide"])
        self.assertEqual(items["repository"],"example/repo")
        self.assertEqual(items["active_tab"],"Guide")

    def test_editor(self):
        c = context("def build():\n    pass\nTERMINAL",[dict(type="TreeItem",name="test.py")],
                    exe="Code.exe",category="editor",title="app.py - demo - Visual Studio Code")
        answer = reasoning.analyze(c,"Which files are open?")
        self.assertIn("app.py",answer)
        self.assertIn("test.py",answer)
        self.assertTrue(c.analysis["visible_items"]["terminal"])

    def test_explorer(self):
        c = context("notes.txt  12 KB  12/01/2026\nsrc  File folder",
                    [dict(type="ListItem",name="notes.txt",selected=True),dict(type="ListItem",name="src")],
                    category="explorer",exe="explorer.exe",title="Documents")
        with patch("os.scandir",side_effect=AssertionError):
            reasoning.analyze(c,"Which folder is open?")
        items = c.analysis["visible_items"]
        self.assertEqual(items["selected"],["notes.txt"])
        self.assertEqual(items["extensions"],[".txt"])
        self.assertEqual(items["folders"],["src"])

    def test_source_read_only(self):
        c = context("src/app.py",category="editor",project="Demo",title="app.py - Demo")
        with patch("core.engineering.execution_policy.root_for",return_value=Path.cwd()), \
             patch("core.engineering.execution_policy.read",return_value=b"raise RuntimeError()\nprint(missing)") as read, \
             patch("core.engineering.repository_analyzer.semantic",return_value=[]), \
             patch("subprocess.Popen",side_effect=AssertionError),patch.object(Path,"write_text",side_effect=AssertionError):
            self.assertIn("missing",reasoning.analyze(c,"Inspect this code"))
            read.assert_called_once_with(Path.cwd(),"src/app.py")
            c.ocr["text"]="app.py"
            reasoning.analyze(c,"Inspect this code")
            self.assertEqual(read.call_count,1)

    def test_diagnosis(self):
        for message in ["TypeError: bad input","ReferenceError: missing","error TS2322","cannot find symbol",
                        "undefined reference","CUDA error","CommandNotFoundException","fatal: merge conflict",
                        "Cannot connect to the Docker daemon","HTTP 404"]:
            self.assertTrue(error_analyzer.evidence(message)[1])
        self.assertIn("type mismatch",reasoning.analyze(context("app.py:23\nTypeError: bad input"),
                                                       "Explain this terminal error"))

    def test_expired(self):
        self.manager.context.put(context())
        self.manager.context.clear()
        with patch.object(am.screen_capture,"capture") as grab:
            self.assertIn("fresh",self.manager.start("revisit","Inspect that code").result())
            grab.assert_not_called()

    def test_changed_error_cannot_launch_engineering(self):
        c = context("TypeError: first",category="editor",exe="Code.exe",project="Demo")
        self.manager.context.put(c)
        agent = Mock()
        with patch.object(detector,"active",return_value=c.window),patch.object(ui_inspector,"inspect",return_value=[]), \
             patch.object(am.screen_capture,"capture",return_value=Image.new("RGB",(80,40))), \
             patch.object(am.ocr_engine,"extract",return_value=context("TypeError: different").ocr):
            self.assertIn("cannot confirm",self.manager.start("plan","Prepare a fix",agent=agent).result())
            agent.create.assert_not_called()

    def test_no_implicit_action(self):
        with self.assertRaises(PermissionError):
            self.manager.start("unknown")

    def test_nonexecuting_checks(self):
        checks = list(code_inspector.python_checks("def f(i: int):\n    pass\nf('x')\nf()\n",True))
        self.assertTrue(any("type mismatch" in s for s in checks))
        self.assertTrue(any("argument count" in s for s in checks))
        self.assertIn("Confirmed",next(code_inspector.python_checks("if :",True)))
        self.assertNotIn("line",next(code_inspector.python_checks("if :",False)))
