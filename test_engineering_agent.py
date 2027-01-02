import os
import json
import time
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.engineering import command_runner, engineering_commands
from core.engineering.database import Store
from core.engineering.engineering_api import router_for, install
from core.engineering.execution_policy import CFG, read, target, root_for
from core.engineering.orchestrator import Agent
from core.engineering.task_planner import Plan


class VoiceApprovals(unittest.TestCase):
    def setUp(self):
        from core import approval
        self.approval = approval
        self.keys = {}
        self.enterContext(patch.object(approval.keyboard, "add_hotkey",
                                      side_effect=lambda key, callback: self.keys.setdefault(key, callback)))
        self.enterContext(patch.object(approval.keyboard, "remove_hotkey"))

    def test_exact_answers(self):
        for text, expected in [("Approved.", True), (" NOT  approved!", False),
                               ("not approved at all", None), ("unapproved", None),
                               ("approved or not approved", None), ("yes", None), ("", None)]:
            self.assertIs(self.approval.spoken_decision(text), expected)
        self.assertTrue(self.approval.request_approval(.3, listen=lambda done: "Approved."))
        self.assertFalse(self.approval.request_approval(.3, listen=lambda done: "Not approved."))

    def test_keyboard_fallback(self):
        def broken(done):
            self.keys["ctrl+shift+y"]()
            raise OSError()
        self.assertTrue(self.approval.request_approval(.3, listen=broken))
        self.keys.clear()
        def rejected(done):
            self.keys["ctrl+shift+n"]()
            return "approved"
        self.assertFalse(self.approval.request_approval(.3, listen=rejected))
        self.assertFalse(self.approval.request_approval(.01, listen=lambda done: "maybe"))

    def test_voice_without_global_keyboard(self):
        with patch.object(self.approval.keyboard, "add_hotkey", side_effect=OSError):
            self.assertTrue(self.approval.request_approval(.5, listen=lambda done:"approved"))

    def test_cancel_active_prompt(self):
        cancel = threading.Event()
        timer = threading.Timer(.05, cancel.set)
        timer.start()
        start = time.monotonic()
        self.assertFalse(self.approval.request_approval(3, engineering=True, cancel=cancel))
        self.assertLess(time.monotonic()-start, 1.5)
        self.assertEqual(self.approval.voice_prompt(), "")

    def test_authenticated_prompt(self):
        from voice.advanced.voice_api import router
        app = FastAPI()
        app.include_router(router)
        with patch.dict(os.environ,ORION_MEMORY_KEY="x"*40), TestClient(
                app,client=("127.0.0.1",1234)) as client:
            url = "/api/voice/engineering-decision"
            def respond(done):
                token = self.approval.voice_prompt()
                body = dict(token=token,phrase="not approved")
                codes = [client.post(url,json=body).status_code]
                client.headers["X-Memory-Key"]="x"*40
                codes.append(client.post(url,json=dict(body,token="0"*48)).status_code)
                codes.append(client.post(url,json=body).status_code)
                codes.append(client.post(url,json=dict(body,phrase="approved")).status_code)
                self.codes=codes
            self.assertFalse(self.approval.request_approval(2, listen=respond, engineering=True))
            self.assertEqual(self.codes,[401,409,200,409])
            self.assertEqual(self.approval.voice_prompt(),"")


class Engineering(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path.cwd()) if self._testMethodName in {
            "test_registry_defaults_and_ambiguity","test_voice"} else tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "repo"
        self.root.mkdir()
        self.store = Store(self.root.parent / "temp.db")
        self.prompt = Mock(return_value=True)
        self.model = Mock()
        self.agent = Agent(self.store, self.prompt, self.model)
        self.addCleanup(self.agent.pool.shutdown)
        projects = {"Fixture":{"path":str(self.root)}}
        self.enterContext(patch("core.engineering.execution_policy.load_projects",return_value=projects))
        self.enterContext(patch("core.engineering.repository_analyzer.semantic",return_value=[]))
        self.file = self.root/"app.py"
        self.file.write_bytes(b"value = 1\r\n")
        self.git("init","-q")
        self.git("add","app.py")
        self.git("-c","user.email=test@example.com","-c","user.name=Fixture","-c","commit.gpgsign=false",
                 "commit","-qm","fixture")
        self.data = {"changes":[dict(path="app.py",before="value = 1",after="value = 2")]}

    def git(self,*args):
        subprocess.run(["git","-c","core.hooksPath=NUL",*args],cwd=self.root,
                       check=True,capture_output=True)

    def start(self, scope=None):
        self.key = self.agent.create("Fixture","Change value to two",scope or ["app.py"])
        return self.wait()

    def wait(self):
        self.agent.future.result(timeout=25)
        return self.store.get(self.key)

    def act(self, op, **kwargs):
        self.agent.submit(self.key,op,**kwargs)
        return self.wait()

    def approve(self):
        return self.act("approve",token=self.store.get(self.key)["approval"]["id"])

    def preview(self):
        self.start()
        return self.act("patch",proposal=self.data)

    def test_lifecycle(self):
        task = self.start()
        self.assertEqual([e["state"] for e in task["events"]],
                         ["Created","Analyzing","Planning","Reviewing","Completed"])
        with self.assertRaises(ValueError):
            Plan.model_validate(dict(task["plan"],shell="echo"))
        self.assertEqual(self.act("analyze")["iterations"],2)

    def test_registry_defaults_and_ambiguity(self):
        from core import project_manager
        config = self.root.parent/"registry.json"
        config.write_text(json.dumps({"Fixture":{"path":str(self.root),"aliases":["shared"]},
                                      "Other":{"path":str(self.root.parent),"name":"Alternate","aliases":["shared"]}}))
        with patch.object(project_manager,"CONFIG_PATH",config), patch("core.workspace.project_registry.records",return_value=[]):
            self.assertEqual(project_manager.list_projects(),"Fixture, Alternate")
            self.assertEqual(project_manager.find_project("fixture")[1]["name"],"Fixture")
            with self.assertRaises(ValueError):
                project_manager.find_project("shared")
        self.assertEqual(engineering_commands.match("Hey Orion, analyze my Fixture project."),
                         "analyze my fixture project")

    def test_idle_expiry_and_pending_scope(self):
        task=self.preview()
        with self.assertRaises(ValueError):
            self.act("analyze")
        with patch("time.time",return_value=task["updated"]+301):
            self.assertEqual(self.agent.sessions()[0]["state"],"Failed")
        self.assertNotIn("approval",self.store.get(self.key))
        self.prompt.assert_not_called()

    def test_test_results_follow_file_version(self):
        (self.root/"test_fixture.py").write_text("import unittest")
        self.start()
        passed=dict(status="passed",stdout="",stderr="",exit_code=0,seconds=.1)
        with patch("core.engineering.test_runner.run",return_value=passed):
            self.act("test")
            self.assertEqual(self.approve()["test"]["status"],"passed")
            self.act("patch",proposal=self.data)
            self.assertEqual(self.approve()["test"]["status"],"unexecuted")
            self.act("test")
            self.approve()
            self.act("rollback")
            task=self.approve()
            self.assertEqual(task["test"]["status"],"unexecuted")
            self.assertEqual(len(task["reports"]),2)
            self.assertEqual(self.act("test")["state"],"Awaiting approval")

    def test_empty_and_failed_test_output(self):
        self.assertEqual(command_runner.verdict(0,"0 passed"),"unexecuted")
        self.assertEqual(command_runner.verdict(5,"unexpected crash"),"failed")
        self.assertEqual(command_runner.verdict(5,"no tests ran"),"unexecuted")
        self.assertEqual(command_runner.verdict(0,"Ran 0 tests\nOK (skipped=1)"),"skipped")
        with patch("subprocess.Popen") as spawn, self.assertRaises(TimeoutError):
            command_runner.run(self.root,command_runner.COMMANDS["unittest"],threading.Event(),0)
        spawn.assert_not_called()

    def test_runner_selection_ignores_mentions(self):
        (self.root/"test_example.py").write_text(
            '"""pytest django flask"""\nimport unittest\nclass TestExample(unittest.TestCase): pass')
        task = self.start()
        self.assertEqual(task["plan"]["commands"],[command_runner.COMMANDS["unittest"]])
        self.assertEqual(task["evidence"]["frameworks"],["unittest"])

    def test_missing_pytest(self):
        (self.root/"test_example.py").write_text("def test_example(): assert True")
        with patch("core.engineering.test_runner.find_spec",return_value=None):
            task = self.start()
            self.assertEqual(task["plan"]["commands"],[])
            self.assertIn("pytest availability",task["plan"]["strategy"])
        with patch("core.engineering.test_runner.find_spec",return_value=object()):
            task = self.act("analyze")
            self.assertEqual(task["plan"]["commands"],[command_runner.COMMANDS["pytest"]])

    def test_orion_regression_scope(self):
        from core.engineering.test_runner import proposed_runner
        from core.engineering.execution_policy import BASE_DIR
        runner = proposed_runner({"runners":["pytest","unittest"]},str(BASE_DIR))
        command = command_runner.COMMANDS[runner]
        self.assertIn("test_engineering_agent",command)
        self.assertNotIn("discover",command)
        with self.assertRaises(ValueError):
            command_runner.run(self.root,command,threading.Event(),5)

    def test_paths(self):
        for name in ["../a.py","C:/a.py","a\\b.py","x.py:foo","NUL.py",".env","id_rsa",
                     "secrets.py","node_modules/x.js","datasets/a.py","foo.bin","//host/x.py"]:
            with self.subTest(name=name),self.assertRaises(ValueError):
                target(self.root,name)
        with self.assertRaises(KeyError):
            root_for("unknown")
        self.file.write_bytes(b"API_KEY = '123'")
        with self.assertRaises(ValueError):
            read(self.root,"app.py")
        self.assertNotIn("app.py",self.start(["other.py"])["evidence"]["sample"])

    def test_junction(self):
        outside = self.root.parent/"outside"
        outside.mkdir()
        link = self.root/"linked"
        if os.name=="nt":
            subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",
                            "New-Item -ItemType Junction -Path linked -Target ../outside -ErrorAction Stop"],
                           check=True,cwd=self.root,capture_output=True)
        else:
            link.symlink_to(outside,target_is_directory=True)
        with self.assertRaises(ValueError):
            target(self.root,"linked/x.py")

    def test_apply_and_restore(self):
        task = self.preview()
        self.assertEqual(task["state"],"Awaiting approval")
        self.assertIn("+value = 2",task["patch"][0]["diff"])
        self.assertEqual(self.file.read_bytes(),b"value = 1\r\n")
        result = self.approve()
        self.assertEqual(result["state"],"Completed")
        self.assertEqual(result["checkpoint"][0]["status"],"applied")
        self.assertEqual(self.file.read_bytes(),b"value = 2\r\n")
        with self.assertRaises(ValueError):
            self.act("approve",token=task["approval"]["id"])
        self.act("rollback")
        self.assertEqual(self.approve()["state"],"Rolled back")
        self.assertEqual(self.file.read_bytes(),b"value = 1\r\n")

    def test_create(self):
        self.start(["new.py"])
        self.act("patch",proposal={"changes":[dict(path="new.py",before="",after="x=1")]})
        self.approve()
        self.assertEqual((self.root/"new.py").read_text(),"x=1")
        self.act("rollback")
        self.approve()
        self.assertFalse((self.root/"new.py").exists())

    def test_conflict(self):
        self.preview()
        self.approve()
        self.act("rollback")
        self.file.write_text("later")
        self.assertEqual(self.approve()["state"],"Failed")
        self.assertEqual(self.file.read_text(),"later")

    def test_rollback_staged(self):
        self.preview()
        self.approve()
        self.git("add","app.py")
        self.act("rollback")
        self.assertEqual(self.approve()["state"],"Failed")
        self.assertEqual(self.file.read_bytes(),b"value = 2\r\n")

    def test_replaced_file(self):
        self.preview()
        self.approve()
        other=self.root/"same.py"
        other.write_bytes(self.file.read_bytes())
        other.replace(self.file)
        self.act("rollback")
        self.assertEqual(self.approve()["state"],"Failed")
        self.assertEqual(self.file.read_bytes(),b"value = 2\r\n")

    def test_changed(self):
        self.preview()
        self.file.write_text("later")
        self.assertEqual(self.approve()["state"],"Failed")
        self.assertEqual(self.file.read_text(),"later")

    def test_dirty_and_staged(self):
        self.file.write_text("value = 1 # user")
        self.assertEqual(self.preview()["state"],"Failed")
        self.git("add","app.py")
        self.assertEqual(self.preview()["state"],"Failed")

    def test_scope(self):
        self.start()
        self.data["changes"][0]["path"]="other.py"
        self.assertEqual(self.act("patch",proposal=self.data)["state"],"Failed")

    def test_expiry_and_tamper(self):
        task = self.preview()
        task["approval"]["expires"]=0
        self.store.save(task)
        self.assertEqual(self.approve()["state"],"Failed")
        task = self.preview()
        task["patch"][0]["diff"]="forged"
        self.store.save(task)
        self.assertEqual(self.approve()["state"],"Failed")
        self.prompt.assert_not_called()

    def test_denied(self):
        self.preview()
        self.prompt.return_value=False
        self.assertEqual(self.approve()["state"],"Failed")
        self.assertEqual(self.file.read_bytes(),b"value = 1\r\n")

    def test_recovery(self):
        self.preview()
        other=Agent(self.store,self.prompt)
        self.addCleanup(other.pool.shutdown)
        task=self.store.get(self.key)
        self.assertEqual(task["state"],"Failed")
        self.assertNotIn("approval",task)
        self.prompt.assert_not_called()

    def test_model(self):
        self.start()
        self.assertEqual(self.act("generate")["state"],"Failed")
        with patch.dict(CFG["code_generation"],allow_external_model=True):
            self.model.generate.return_value=self.data
            task=self.act("generate")
            self.assertIn("app.py",task["disclosure"]["sources"])
            self.model.generate.assert_not_called()
            self.assertEqual(self.approve()["approval"]["action"],"apply")
            self.model.generate.assert_called_once_with(task["disclosure"])
            self.assertEqual(self.file.read_bytes(),b"value = 1\r\n")

    def test_runner(self):
        args=command_runner.COMMANDS["unittest"]
        stop=threading.Event()
        with self.assertRaises(ValueError):
            command_runner.run(self.root,["powershell","a; b"],stop,1)
        (self.root/"test_sample.py").write_text("import time\ntime.sleep(8)")
        self.assertEqual(command_runner.run(self.root,args,stop,.25)["status"],"timed-out")
        threading.Timer(.2,stop.set).start()
        self.assertEqual(command_runner.run(self.root,args,stop,4)["status"],"cancelled")
        self.assertEqual(command_runner.verdict(0,"Ran 1 test\nOK (skipped=1)"),"skipped")
        self.assertEqual(command_runner.verdict(1,""),"failed")

    def test_reporting(self):
        (self.root/"test_sample.py").write_text("import unittest\nclass T(unittest.TestCase):\n def test_it(self): pass")
        self.start()
        self.assertEqual(self.act("test")["test"]["status"],"unexecuted")
        result=self.approve()["test"]
        self.assertEqual(result["status"],"passed")
        self.assertEqual(result["exit_code"],0)

    def test_cancel(self):
        self.preview()
        self.agent.cancel(self.key)
        self.assertEqual(self.store.get(self.key)["state"],"Cancelled")
        self.assertIsNone(engineering_commands.match("stop speaking"))
        self.assertTrue(engineering_commands.match("Orion, cancel the current engineering task."))

    def test_auth(self):
        app=FastAPI()
        app.include_router(router_for(lambda:self.agent))
        key="k"*40
        with patch.dict(os.environ,ORION_MEMORY_KEY=key):
            client=TestClient(app,client=("127.0.0.1",1234))
            url="/api/engineering/sessions"
            self.assertEqual(client.get(url).status_code,401)
            self.assertEqual(client.get(url,headers={"X-Memory-Key":key}).status_code,200)
            self.assertEqual(client.post("/api/engineering/actions",json={"action":"approve"}).status_code,401)

    def test_dashboard(self):
        app=FastAPI()
        with patch("core.engineering.agent.create_agent",return_value=self.agent):
            install(app,Mock(),"fixture",threading.RLock(),{})
        key="x"*40
        with patch.dict(os.environ,ORION_MEMORY_KEY=key), patch(
                "core.engineering.engineering_api.load_projects",return_value={"Fixture":{}}), TestClient(
                app,client=("127.0.0.1",1234),headers={"X-Memory-Key":key}) as client:
            self.assertEqual(client.get("/engineering").status_code,200)
            self.assertEqual(client.get("/engineering/engineering.js").status_code,200)
            base="/api/engineering/"
            url=base+"actions"
            self.key=client.post(url,json=dict(action="create",project="Fixture",
                objective="Change value to two",scope=["app.py"])).json()["id"]
            self.wait()
            self.assertEqual(client.get(base+"sessions").json()["projects"],["Fixture"])
            detail=base+"sessions/"+self.key
            client.post(url,json=dict(id=self.key,action="patch",patch=self.data)).raise_for_status()
            self.wait()
            task=client.get(detail).json()
            self.assertNotIn("content",task["patch"][0])
            request=dict(id=self.key,action="approve",token=task["approval"]["id"])
            client.post(url,json=request).raise_for_status()
            self.wait()
            self.assertNotIn("backup",client.get(detail).json()["checkpoint"][0])
            self.assertEqual(client.post(url,json=request).status_code,409)
            self.assertEqual(client.get(base+"progress").json()["label"],"Completed")

    def test_voice(self):
        agent=Mock()
        agent.sessions.return_value=[]
        projects={"Fixture":{"name":"Fixture","path":str(self.root),"aliases":["my fixture"]},
                  "Other":{"name":"Other","path":str(self.root.parent)}}
        with patch("core.project_manager.configured_projects",return_value=projects), patch("core.workspace.project_registry.records",return_value=[]):
            cmd=engineering_commands.match("Orion, analyze my Fixture project.")
            engineering_commands.handle(cmd,agent)
            agent.create.assert_called_once_with("Fixture",cmd,[])
            self.assertIn("Which",engineering_commands.handle("inspect the backend architecture",agent))
            engineering_commands.handle("approve the engineering task",agent)
            agent.submit.assert_not_called()

    def test_atomic_failure(self):
        self.preview()
        with patch("core.engineering.file_editor.os.replace",side_effect=OSError):
            self.assertEqual(self.approve()["state"],"Failed")
        self.assertEqual(self.file.read_bytes(),b"value = 1\r\n")
        self.assertEqual({p.name for p in self.root.iterdir()},{".git","app.py"})
