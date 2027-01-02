"""Exercise real routing, registry and index with isolated files and patched external effects."""
import os
from subprocess import Popen as real_popen
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch, Mock
from contextlib import ExitStack

import orion as backend
from core import project_manager as pm
from core.context import dialogue_manager as dm
from core.context.session_context import sessions, get_session, IDLE
from core.workspace import project_registry
from core.workspace.workspace_scheduler import Workspace
from core.workspace.database import settings
from core.developer.server_manager import server_manager


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        enter = self.stack.enter_context
        base = Path(enter(tempfile.TemporaryDirectory(dir=Path.cwd())))
        self.root = base/"projects"
        self.root.mkdir()
        self.app = self.project("luna-portfolio",'{"name":"night-studio","dependencies":{"next":"14"}}')
        self.other = self.project("River_Watch")
        self.settings = settings()
        self.settings["database_path"] = str(base/"test.db")
        self.settings["discovery"].update(standard_locations=False,discover_fixed_drives=False,
                                           additional_directories=[str(self.root)])
        self.ws = Workspace(self.settings,{})
        self.ws.initialize()
        self.stack.callback(self.ws.stop)
        self.scan()
        self.key = "k"*40
        enter(patch.dict(os.environ,ORION_MEMORY_KEY=self.key))
        enter(patch.object(backend,"workspace",self.ws))
        enter(patch.object(backend,"pending",{}))
        enter(patch.dict(sessions,{},clear=True))
        enter(patch.object(project_registry,"settings",return_value=self.settings))
        enter(patch.object(pm,"configured_projects",return_value={}))
        enter(patch.object(pm,"find_vscode",return_value="Code.exe"))
        enter(patch.object(dm,"default_app",return_value=""))
        self.pop = enter(patch.object(pm.subprocess,"Popen"))
        self.llm = enter(patch.object(backend,"groq_completion",side_effect=AssertionError("unexpected model call")))

    def project(self,name,data="{}"):
        folder = self.root/name
        folder.mkdir(parents=True)
        (folder/"package.json").write_text(data)
        return folder

    def scan(self):
        self.ws.refresh.set()
        self.ws.batch()
        while self.ws.full_scan or self.ws.queue or self.ws.task:
            self.ws.batch()

    def ask(self,text,sid="desktop",voice=True):
        headers = {"X-Memory-Key":self.key}
        if voice:
            headers["X-Orion-Voice"]="1"
        request = NS(headers=headers,client=NS(host="127.0.0.1"))
        return backend.chat(backend.Chat(text=text,session_id=sid),request)

    def opened(self,folder):
        self.assertEqual(self.pop.call_args.args[0],["Code.exe","--new-window",str(folder)])
        self.llm.assert_not_called()

    def test_direct(self):
        result = self.ask("Open personal portfolio website in VS Code.")
        self.assertIn("Opened",result["reply"])
        self.assertTrue(result["private"])
        self.opened(self.app)

    def test_wake_dashboard_and_fragment(self):
        self.assertEqual(self.ask("Open my project in VS Code.")["reply"],"Which project?")
        self.assertEqual(sessions["desktop"].pending.unresolved,("project",))
        self.ask("Hey Orion, personal portfolio.",voice=False)
        self.opened(self.app)
        self.assertIsNone(sessions["desktop"].pending)

    def test_real_voice_transport_after_standby_and_interruption(self):
        from main import Orion
        from core.assistant import OrionAssistant
        from voice.advanced.conversation_manager import Conversation
        app = object.__new__(Orion)
        app.session = Conversation(dict(maximum_context_turns=6,follow_up_timeout_seconds=20,
                                        continuous_mode=True,managed_session=True))
        app.assistant = OrionAssistant()
        app.assistant.voice = True
        app.cfg = {"barge_in":{"stop_phrases":["stop"]}}
        app.status = app.speak = Mock()
        app.interrupted = False
        def request(url,**kwargs):
            self.assertEqual(kwargs["json"]["session_id"],"desktop")
            result = backend.chat(backend.Chat(**kwargs["json"]),
                                  NS(headers=kwargs["headers"],client=NS(host="127.0.0.1")))
            return NS(raise_for_status=lambda:None,json=lambda:result)
        with patch.object(app.assistant.session,"post",side_effect=request):
            app.session.wake()
            self.assertEqual(app.process_command("Open my project in VS Code"),"Which project?")
            app.session.interrupt()
            app.session.end()
            app.session.wake()
            app.process_command("Personal portfolio")
            self.opened(self.app)
            app.process_command("Open it")
            self.assertEqual(self.pop.call_count,2)
            app.process_command("New conversation")
            self.assertFalse(sessions["desktop"].projects)

    def test_history_private_separation(self):
        self.llm.side_effect = None
        self.llm.return_value.choices = [NS(message=NS(content="A cache holds recent values.",tool_calls=[]))]
        with patch.object(backend,"local_command",return_value=None), \
                patch.object(backend,"handle_memory_command",return_value=None), \
                patch.object(backend,"handle_productivity_command",return_value=None), \
                patch.object(backend.memory_context_builder,"build_user_message",side_effect=lambda s:s):
            self.ask("Explain caching")
            self.ask("Give an example",voice=False)
            params = self.llm.call_args.kwargs
            self.assertEqual(params["messages"][1]["content"],"Explain caching")
            self.assertFalse(params["tools"])
            self.ask("Open my portfolio in VS Code")
            self.ask("Tell me a joke")
            self.assertNotIn("portfolio",str(self.llm.call_args.kwargs["messages"]).lower().split("user")[-1])
            self.assertNotIn(str(self.app),str(self.llm.call_args.kwargs["messages"]))

    def test_stale_configured_alias(self):
        folder = self.project("Bright Blue Sky extended")
        self.scan()
        with patch.object(pm,"configured_projects",return_value={
                "skyward":dict(name="skyward",path=str(self.root/"Bright Blue Sky"))}):
            self.ask("Open skyward in VS Code")
            self.opened(folder)

    def test_unrelated_stale_and_missing_references(self):
        self.ask("Open my project in VS Code")
        self.ask("Find all my Next.js projects")
        self.assertIsNone(sessions["desktop"].pending)
        self.ask("Open that project in VS Code")
        self.opened(self.app)
        self.ask("Open no-such-entity in VS Code")
        self.assertIn("Which project",self.ask("Start its development server")["reply"])
        self.assertEqual(self.pop.call_count,1)

    def test_multiple_slots(self):
        self.ask("Open my project.")
        self.assertIn("application",self.ask("River watch")["reply"])
        self.ask("Visual Studio Code")
        self.opened(self.other)

    def test_ambiguity_other_and_previous(self):
        second = self.project("second-portfolio")
        self.scan()
        prompt = self.ask("Open my portfolio in VS Code")["reply"]
        self.assertIn("Which",prompt)
        self.pop.assert_not_called()
        self.ask("the first one")
        path = self.pop.call_args.args[0][-1]
        self.ask("No, the other project.")
        self.assertNotEqual(path,self.pop.call_args.args[0][-1])
        self.ask("Open the previous project in VS Code")
        self.assertEqual(path,self.pop.call_args.args[0][-1])
        self.assertEqual(self.pop.call_count,3)

    def test_correction_persistent_alias(self):
        self.ask("Open personal portfolio in V S Code.")
        self.ask("Actually, open river-watch instead.")
        self.opened(self.other)
        self.ask("Call this project mountain studio")
        self.ask("Clear current context")
        self.ask("Open mountain studio in VS Code")
        self.opened(self.other)
        self.assertEqual(self.pop.call_count,3)

    def test_cancel_and_expire(self):
        for cmd in ("Never mind","cancel that","new conversation"):
            self.ask("Open my project in VS Code")
            self.ask(cmd)
            self.assertIsNone(sessions["desktop"].pending)
        self.ask("Open my project in VS Code")
        sessions["desktop"].pending.expires = 0
        self.assertIsNone(get_session("desktop").pending)
        self.pop.assert_not_called()

    def test_unrelated_and_separate_sessions(self):
        self.ask("Open my project in VS Code")
        self.ask("Open river watch in VS Code","other")
        self.assertIsNotNone(sessions["desktop"].pending)
        self.ask("How many files have you indexed?")
        self.assertIsNone(sessions["desktop"].pending)
        sessions["other"].touched -= IDLE+1
        self.assertFalse(get_session("other").projects)
        self.assertEqual(self.pop.call_count,1)

    def test_metadata_technology_and_fuzzy(self):
        for q in ("night studio","the one using next.js","portfoliio"):
            self.ask("Open "+q+" in VS Code")
            self.opened(self.app)
        self.assertEqual(self.pop.call_count,3)

    def test_index_and_same_file(self):
        f = self.app/"guide.md"
        f.write_text("test")
        self.scan()
        self.ask("Find my guide.md")
        self.assertIn("Which project",self.ask("Start its development server")["reply"])
        self.pop.assert_not_called()
        self.ask("Open the same file in VS Code")
        self.opened(f)
        f.unlink()
        self.ask("Open the same file in VS Code")
        self.assertEqual(self.pop.call_count,1)

    def test_targeted_discovery(self):
        sibling = self.project("quiet-garden")
        self.ask("Open quiet garden in VS Code")
        self.opened(sibling)

    def test_yesterday(self):
        self.ask("Open the project I opened yesterday in VS Code")
        self.pop.assert_not_called()
        self.ask("Open river watch in VS Code")
        with self.ws.db:
            self.ws.db.execute("UPDATE events SET at=? WHERE kind='opened'",(time.time()-86400,))
        self.ask("Open the project I opened yesterday in VS Code")
        self.opened(self.other)
        self.assertEqual(self.pop.call_count,2)

    def test_service_and_verified_log(self):
        self.ask("Open my portfolio in VS Code")
        key = sessions["desktop"].projects[-1]
        self.stack.enter_context(patch.object(server_manager,"load_config",return_value={
            key:{"web":{"enabled":True,"url":"http://localhost:3210"}}}))
        start = self.stack.enter_context(patch.object(server_manager,"start",return_value={"success":True,"message":"Started"}))
        action = self.ask("Now start its development server.")
        start.assert_not_called()
        token = backend.Confirm(id=action["confirm"]["id"])
        self.assertEqual(backend.confirm(token)["reply"],"Started")
        backend.confirm(token)
        start.assert_called_once_with(key,"web")
        with patch.object(server_manager,"status",return_value=[dict(name=key+"/web",running=True,port_open=True)]), \
                patch("core.context.action_continuation.chrome",return_value={"success":True}) as browser:
            self.ask("Open it in Chrome")
            browser.assert_called_once()
        with patch.object(server_manager,"read_logs",return_value="SyntaxError: bad\nTypeError: invalid"):
            check = self.ask("Check the errors")
            report = backend.confirm(backend.Confirm(id=check["confirm"]["id"]))
        self.assertEqual(self.ask("What was the last tool result?")["reply"], report["reply"])
        self.assertIn("type mismatch",self.ask("Explain the second error")["reply"])
        with patch.object(server_manager,"status",return_value=[{"running":True,"name":key+"/web"}]), \
                patch.object(server_manager,"stop",return_value={"success":True,"message":"Stopped"}) as stop:
            action = self.ask("Stop the server")
            stop.assert_not_called()
            backend.confirm(backend.Confirm(id=action["confirm"]["id"]))
            stop.assert_called_once()
        self.llm.assert_not_called()

    def test_no_service_and_deleted_path(self):
        self.ask("Open my portfolio in VS Code")
        self.assertIn("No enabled",self.ask("Start its development server")["reply"])
        self.app.rename(self.root/"moved")
        self.ask("Open it in VS Code")
        self.assertEqual(self.pop.call_count,1)

    def test_ephemeral_service_approval(self):
        cli = self.app/"node_modules/next/dist/bin/next"
        cli.parent.mkdir(parents=True)
        cli.touch()
        package = self.app/"package.json"
        package.write_text('{"scripts":{"dev":"next dev"}}')
        self.ask("Open my portfolio in VS Code")
        with patch.object(server_manager,"port_is_open",return_value=False), \
                patch.object(server_manager,"processes",{}), \
                patch("core.developer.server_manager.shutil.which",return_value=str(Path(__file__).resolve())), \
                patch("core.developer.server_manager.LOG_DIR",self.root):
            prompt = self.ask("Start its development server")
            self.assertIn("executes local project code",prompt["reply"])
            self.assertEqual(self.pop.call_count,1)
            package.write_text('{"scripts":{"dev":"other"}}')
            self.assertIn("changed",backend.confirm(backend.Confirm(id=prompt["confirm"]["id"]))["reply"])
            self.assertEqual(self.pop.call_count,1)
            package.write_text('{"scripts":{"dev":"next dev"}}')
            prompt = self.ask("Start its development server")
            self.pop.return_value.pid = os.getpid()
            with patch.object(server_manager,"inspect",return_value=dict(running=True,ready=True,url="http://127.0.0.1:4567")):
                result = backend.confirm(backend.Confirm(id=prompt["confirm"]["id"]))
            self.assertIn("Started",result["reply"])
            self.assertEqual(self.pop.call_count,2)
            self.assertIn("127.0.0.1",self.pop.call_args.args[0])
            self.assertFalse(self.pop.call_args.kwargs["shell"])

    def test_voice_server_endpoint(self):
        from fastapi.testclient import TestClient
        from main import Orion
        from core.assistant import OrionAssistant
        from voice.advanced.conversation_manager import Conversation
        from urllib.request import urlopen
        folder = self.app.rename(self.root/"arjo-portfolio")
        (folder/"package.json").unlink()
        (folder/"requirements.txt").write_text("fastapi")
        (folder/"main.py").write_text("from fastapi import FastAPI\napp = FastAPI()\n")
        self.scan()
        enter = self.stack.enter_context
        client = TestClient(backend.app,client=("127.0.0.1",51000))
        self.stack.callback(client.close)
        voice = object.__new__(Orion)
        voice.session = Conversation(dict(maximum_context_turns=6,follow_up_timeout_seconds=20,
                                          continuous_mode=True,managed_session=True))
        voice.assistant = OrionAssistant()
        voice.assistant.voice = True
        voice.cfg = {"barge_in":{"stop_phrases":["stop"]}}
        voice.status = Mock()
        voice.speak = Mock(return_value=True)
        voice.interrupted = False
        responses = []
        def post(url,timeout,allow_redirects=False,**kwargs):
            response = client.post(url,**kwargs)
            responses.append(response.json())
            return response
        enter(patch.object(voice.assistant.session,"post",side_effect=post))
        enter(patch("main.hud.log"))
        enter(patch("main.request_approval",return_value=True))
        explorer = enter(patch("os.startfile",create=True))
        browser = enter(patch("core.context.action_continuation.chrome",return_value={"success":True}))
        enter(patch.object(pm.subprocess,"Popen",real_popen))
        enter(patch.object(server_manager,"processes",{}))
        enter(patch("core.developer.server_manager.LOG_DIR",self.root))
        self.stack.callback(server_manager.stop_all)
        voice.session.wake()
        say = voice.process_command
        say("Open my personal portfolio folder.")
        explorer.assert_called_once_with(str(folder))
        state = sessions["desktop"]
        self.assertEqual(state.active_project["path"],str(folder))
        voice.session.interrupt()
        voice.session.end()
        voice.session.wake()
        say("For Arjo Portfolio site, run its development server.")
        self.assertIn("Started",responses[-1]["reply"],responses)
        self.assertIn("uvicorn",responses[-2]["confirm"]["what"])
        service = state.services[state.service]
        self.assertTrue(service["ready"])
        with urlopen(service["url"]+"/openapi.json",timeout=3) as response:
            self.assertEqual(response.status,200)
        say("Start its server.")
        self.assertIn("already running",responses[-1]["reply"])
        self.assertEqual(len(server_manager.processes),1)
        say("Open it in Chrome.")
        self.assertEqual(browser.call_args.args[0]["url"],service["url"])
        say("Check for errors.")
        self.assertIn("recent log",responses[-1]["reply"])
        say("Restart the server.")
        self.assertIn("Started",responses[-1]["reply"])
        say("Stop the server.")
        self.assertFalse(server_manager.processes)
        self.assertFalse(state.services)
        self.assertEqual(len({r["request_id"] for r in responses}),len(responses))
        self.llm.assert_not_called()

    def test_no_phantom_wait(self):
        self.llm.side_effect = None
        self.llm.return_value.choices = [NS(message=NS(content="Please hold on. I'm waiting for the discovery results.",tool_calls=[]))]
        result = self.ask("Explain caching")
        self.assertIn("No tool ran",result["reply"])

    def test_git_approval_without_service(self):
        self.ask("Open my portfolio in VS Code")
        with patch.dict(backend.FUNCS,project_git_changes=Mock(return_value={"success":True,"output":"verified change"})):
            action = self.ask("Check my Git changes")
            result = backend.confirm(backend.Confirm(id=action["confirm"]["id"]))
            self.assertIn("verified change",result["reply"])

    def test_readiness_timeout_and_exit(self):
        import sys
        enter = self.stack.enter_context
        enter(patch.object(pm.subprocess,"Popen",real_popen))
        enter(patch.object(server_manager,"processes",{}))
        enter(patch("core.developer.server_manager.LOG_DIR",self.root))
        config = dict(enabled=True,cwd=str(self.app),port=None,url="http://localhost",
                      command=[sys.executable,"-c","import time; time.sleep(20)"])
        enter(patch.object(server_manager,"load_config",return_value={"temp":{"web":config}}))
        self.stack.callback(server_manager.stop_all)
        with patch.object(server_manager,"ready_timeout",.1):
            result = server_manager.start("temp","web")
            self.assertEqual(result["failure_code"],"readiness timeout")
            self.assertFalse(server_manager.processes)
        config["command"] = [sys.executable,"-c","raise SystemExit(9)"]
        result = server_manager.start("temp","web")
        self.assertFalse(result["success"])
        self.assertEqual(result["exit_code"],9)

    def test_local_phrasings(self):
        for cmd in ("Start its development server","Run this project","Run the development server of my portfolio",
                    "Open the development server","Launch the website locally","Start the frontend","Start the backend"):
            self.assertEqual(dm.parse(dm.clean(cmd))[0],"start",cmd)
        self.assertEqual(dm.parse("restart the server")[0],"restart")

    def test_model_folder_to_local_server(self):
        call = NS(id="tool1",function=NS(name="open_project_folder",arguments='{"name":"night studio"}'))
        self.llm.side_effect = [
            NS(choices=[NS(message=NS(content="Please hold on.",tool_calls=[call]))]),
            NS(choices=[NS(message=NS(content="Opened.",tool_calls=[]))])]
        with patch("os.startfile",create=True) as launch, patch.object(backend,"local_command",return_value=None):
            result = self.ask("Bring up the night studio project directory")
            launch.assert_called_once_with(str(self.app))
            self.assertEqual(result["reply"],"Opened.")
        self.assertEqual(self.llm.call_args.kwargs["messages"][-1]["tool_call_id"],"tool1")
        state = sessions["desktop"]
        self.assertEqual(state.active_project["path"],str(self.app))
        self.assertIn("No enabled",self.ask("Run this project")["reply"])
        self.assertEqual(self.llm.call_count,2)

    def test_contextual_qualifier_and_named_switch(self):
        self.ask("Open my portfolio in VS Code")
        with patch("core.context.project_resolver.targeted",side_effect=AssertionError):
            self.assertIn("luna-portfolio",self.ask("For stellar portfolio site, run its development server")["reply"])
            self.assertIn("River_Watch",self.ask("For River Watch, run its development server")["reply"])

    def test_manager_and_framework_preview(self):
        from core.developer.service_detector import package_manager
        self.ask("Open my portfolio in VS Code")
        key = sessions["desktop"].projects[-1]
        for manager in ("npm","pnpm","bun","yarn"):
            self.assertEqual(package_manager({"packageManager":manager+"@1"},self.app),manager)
        (self.app/"package.json").unlink()
        (self.app/"app.py").write_text("from flask import Flask\napp = Flask(__name__)")
        preview = server_manager.preview(key,self.app)
        self.assertIn("flask",preview["command"])
        self.assertIn("--no-reload",preview["command"])

    def test_pid_reuse_refuses_stop(self):
        process = Mock(pid=os.getpid())
        process.poll.return_value = None
        with patch.object(server_manager,"processes",{"temp/web":dict(process=process,created=-1)}), \
                patch.object(server_manager,"load_config",return_value={"temp":{"web":{}}}), \
                patch("core.developer.server_manager.psutil.Process") as owner:
            owner.return_value.create_time.return_value = 1
            self.assertFalse(server_manager.stop("temp","web")["success"])
            owner.return_value.terminate.assert_not_called()

    def test_exit_during_readiness_inspection_preserves_exit_code(self):
        import psutil
        process = Mock(pid=1234,returncode=None)
        process.poll.side_effect = [None,9]
        entry = dict(process=process,pid=1234,created=1,log_file="",started_at=time.time())
        with patch("core.developer.server_manager.psutil.Process",side_effect=psutil.NoSuchProcess(1234)):
            result = server_manager.inspect("temp/web",entry)
        self.assertFalse(result["running"])
        self.assertEqual(result["exit_code"],9)

    def test_unregistered_next_server_http(self):
        from fastapi.testclient import TestClient
        from core.context.project_resolver import verified_project
        folder = self.app
        (folder/"package.json").write_text('{"name":"studio","scripts":{"start:dev":"next dev"}}')
        cli = folder/"node_modules/next/dist/bin/next"
        cli.parent.mkdir(parents=True)
        cli.touch()
        enter = self.stack.enter_context
        client = TestClient(backend.app,base_url="http://127.0.0.1",client=("127.0.0.1",51001))
        self.stack.callback(client.close)
        def ask(text):
            r = client.post("/chat",headers={"X-Memory-Key":self.key,"X-Orion-Voice":"1"},
                            json={"text":text,"session_id":"desktop"})
            r.raise_for_status()
            return r.json()
        shell = enter(patch("os.startfile",create=True))
        enter(patch.object(server_manager,"processes",{}))
        enter(patch("core.developer.server_manager.LOG_DIR",self.root))
        self.pop.return_value.pid = os.getpid()
        self.pop.return_value.poll.return_value = None
        ask("Open my personal portfolio folder.")
        shell.assert_called_once_with(str(folder))
        active = sessions["desktop"].active_project
        self.assertEqual(active["path"],str(folder))
        for ref in (active["id"],active,folder):
            self.assertEqual(verified_project(ref)[0],active["key"])
        row = dict(name=active["key"]+"/local-dev",pid=os.getpid(),created=1,running=True,ready=True,
                   url="http://127.0.0.1:50123",port=50123,port_open=True)
        enter(patch.object(server_manager,"inspect",return_value=row))
        prompt = ask("Now for Arjo Portfolio site, run its development server.")
        self.assertIn("start:dev",prompt["confirm"]["what"])
        self.assertEqual(backend.pending[prompt["confirm"]["id"]]["preview"]["probe_path"],
                         "/_next/static/development/_buildManifest.js")
        self.pop.assert_not_called()
        result = client.post("/confirm",json={"id":prompt["confirm"]["id"]}).json()
        self.assertIn("Started",result["reply"])
        self.assertEqual(self.pop.call_args.kwargs["cwd"],str(folder))
        self.assertIn("start:dev",self.pop.call_args.args[0])
        self.assertEqual(sessions["desktop"].services[sessions["desktop"].service]["url"],row["url"])
        with patch("core.context.action_continuation.chrome",return_value={"success":True}) as chrome:
            ask("Open it in Chrome")
            self.assertEqual(chrome.call_args.args[0]["url"],row["url"])
        self.assertIn("already running",ask("Run the portfolio locally")["reply"])
        self.llm.assert_not_called()

    def test_model_start_project_uses_same_preview(self):
        cli = self.app/"node_modules/next/dist/bin/next"
        cli.parent.mkdir(parents=True)
        cli.touch()
        (self.app/"package.json").write_text('{"scripts":{"dev":"next dev"}}')
        call = NS(id="start",function=NS(name="start_project",arguments='{"name":"luna portfolio"}'))
        self.llm.side_effect = [NS(choices=[NS(message=NS(content="",tool_calls=[call]))])]
        r = self.ask("Bring the portfolio project server online")
        self.assertIn("next dev",r["confirm"]["what"])
        self.assertEqual(backend.pending[r["confirm"]["id"]]["preview"]["cwd"],str(self.app))
        self.pop.assert_not_called()

    def test_http_search_recall_isolation_and_reset(self):
        from fastapi.testclient import TestClient
        client = TestClient(backend.app,base_url="http://127.0.0.1",client=("127.0.0.1",59111))
        def ask(text,sid="desktop"):
            return client.post("/chat",headers={"X-Memory-Key":self.key,"X-Orion-Voice":"1"},
                               json={"text":text,"session_id":sid}).json()["reply"]
        self.assertIn(str(self.app),ask("Find my personal portfolio website"))
        self.assertEqual(sessions["desktop"].active_project["path"],str(self.app))
        self.assertIn("luna-portfolio",ask("Which project are we discussing?"))
        self.assertEqual(ask("What did I just ask you?"),"Which project are we discussing?")
        self.assertNotIn("luna-portfolio",ask("Which project are we discussing?","other"))
        self.assertEqual(len(sessions["desktop"].turns),3)
        diag = client.get("/api/workspace/conversation",headers={"X-Memory-Key":self.key}).json()
        self.assertEqual(diag["turns"],3)
        self.assertFalse(client.get("/api/workspace/conversation").is_success)
        ask("Clear the current conversation context")
        self.assertNotIn("luna-portfolio",ask("Which project are we discussing?"))
        self.assertIn(str(self.app),ask("Find my personal portfolio website"))
        self.llm.assert_not_called()

    def test_http_voice_interrupted_and_public_lookup(self):
        from fastapi.testclient import TestClient
        client = TestClient(backend.app,base_url="http://127.0.0.1",client=("127.0.0.1",59112))
        headers={"X-Memory-Key":self.key}
        def ask(text):
            return client.post("/chat",headers=headers,json={"text":text,"session_id":"desktop"}).json()
        self.llm.side_effect = None
        self.llm.return_value.choices = [NS(message=NS(content="A vertex shader transforms vertices.",tool_calls=[]))]
        first = ask("Explain vertex shading")
        ack = client.post("/api/voice/interrupted",headers=headers,
                          json={"session_id":"desktop","request_id":first["request_id"]})
        self.assertTrue(ack.is_success)
        ask("Explain that briefly")
        history = self.llm.call_args.kwargs["messages"]
        self.assertEqual(history[1]["content"],"Explain vertex shading")
        self.assertIn("[Playback interrupted]",history[2]["content"])
        with patch.object(backend,"handle_research_command",side_effect=lambda text:"Verified public research result" if "news" in text else None):
            ask("Summarize news about graphics")
            ask("Give me an example")
        self.assertIn("Verified public research result",[m["content"] for m in self.llm.call_args.kwargs["messages"]])

    def test_reminder_reference_needs_approval(self):
        rows = {"success":True,"reminders":[dict(id=str(i),title="Reminder "+str(i),
                scheduled_at="2027-01-05T10:00:00+00:00") for i in range(2)]}
        with patch("core.productivity.productivity_commands.list_productivity_reminders",return_value=rows), \
             patch("core.productivity.productivity_tools.list_productivity_reminders",return_value=rows), \
             patch("core.productivity.reminder_manager.reminder_manager.reschedule_reminder",return_value={"success":True}) as change:
            self.ask("Show my pending reminders")
            self.assertIn("Reminder 1",self.ask("What is the second one?")["reply"])
            proposal = self.ask("Reschedule it to tomorrow")
            change.assert_not_called()
            self.assertIn("Rescheduled",backend.confirm(backend.Confirm(id=proposal["confirm"]["id"]))["reply"])
            self.assertEqual(change.call_args.args[0],"1")

    def test_last_tool_result_survives_other_turns(self):
        self.ask("Open my portfolio in VS Code")
        self.assertIn("luna-portfolio", self.ask("What did the last tool return?")["reply"])
        found = self.ask("Find my personal portfolio website")["reply"]
        self.ask("Which project are we discussing?")
        self.assertEqual(self.ask("What was the last tool result?")["reply"], found)
        self.assertNotIn(found, self.ask("What was the last tool result?", "other")["reply"])
        self.llm.assert_not_called()

    def test_resolved_project_during_clarification(self):
        self.ask("Open my portfolio project")
        self.assertIn("luna-portfolio", self.ask("Which project are we discussing?")["reply"])
        self.assertIn("VS Code", self.ask("Continue")["reply"])
        self.ask("VS Code")
        self.opened(self.app)

    def test_pronoun_after_new_search_requires_a_selection(self):
        self.ask("Open river watch in VS Code")
        self.project("second-portfolio")
        self.scan()
        self.ask("Find my personal portfolio website")
        self.assertNotIn("River_Watch", self.ask("Which project are we discussing?")["reply"])
        prompt = self.ask("Open it in VS Code")["reply"]
        self.assertIn("luna-portfolio", prompt)
        self.assertIn("second-portfolio", prompt)
        self.assertEqual(self.pop.call_count, 1)
        self.ask("The second one")
        self.opened(self.root/"second-portfolio")

    def test_workspace_latest_project_becomes_conversational_target(self):
        found = Path(self.ask("Where is my latest project?")["reply"])
        self.assertIn(found.name, self.ask("What's the current project?")["reply"])
        self.ask("Open it in VS Code")
        self.opened(found)

    def test_recall_after_wake_uses_backend_even_with_empty_voice_history(self):
        from voice.advanced.conversation_manager import Conversation
        conversation = Conversation(dict(maximum_context_turns=6, follow_up_timeout_seconds=20,
                                         continuous_mode=True, managed_session=True))
        self.ask("Find my personal portfolio website")
        conversation.wake()
        self.assertIsNone(conversation.resolve("what was the result"))
        self.assertIn(str(self.app), self.ask("What was the result?")["reply"])
        self.llm.assert_not_called()

    def test_approval_recall_tracks_the_unfinished_request(self):
        self.ask("Open river watch in VS Code")
        prompt = self.ask("Show its git status")
        self.ask("Which project are we discussing?")
        resumed = self.ask("Continue")["reply"]
        self.assertIn(prompt["confirm"]["what"], resumed)
        cancelled = backend.reject(backend.Reject(id=prompt["confirm"]["id"]))["reply"]
        self.assertIn(cancelled, self.ask("Continue")["reply"])
        self.assertEqual(self.pop.call_count, 1)

    def test_expired_approval_is_no_longer_an_unfinished_request(self):
        self.ask("Open river watch in VS Code")
        prompt = self.ask("Show its git status")
        backend.pending[prompt["confirm"]["id"]]["expires_at"] = 0
        self.assertIn("expired", self.ask("Continue")["reply"].lower())
        self.assertFalse(backend.pending)

    def test_project_location_after_intervening_conversation(self):
        self.ask("Find my personal portfolio website")
        self.llm.side_effect = None
        self.llm.return_value.choices = [NS(message=NS(content="A cache saves repeated work.",tool_calls=[]))]
        self.ask("Explain caching")
        self.assertIn(str(self.app), self.ask("Where is that project located?")["reply"])
        self.assertEqual(self.llm.call_count, 1)

    def test_indexed_folder_search_can_resolve_a_verified_project(self):
        self.assertIn(str(self.app), self.ask("Find my portfolio folder")["reply"])
        self.assertIn(self.app.name, self.ask("Which project are we discussing?")["reply"])
        self.ask("Open it in VS Code")
        self.opened(self.app)

    def test_continue_after_slot_expires(self):
        self.ask("Open my project in VS Code")
        sessions["desktop"].pending.expires = 0
        self.assertIn("expired", self.ask("Continue")["reply"])
        self.pop.assert_not_called()

    def test_continue_public_conversation_after_private_recall(self):
        self.llm.side_effect = None
        self.llm.return_value.choices = [NS(message=NS(content="A cache saves repeated work.",tool_calls=[]))]
        self.ask("Explain caching")
        self.ask("What did I just ask?")
        self.ask("Continue")
        self.assertIn("Explain caching", [m["content"] for m in self.llm.call_args.kwargs["messages"][:-1]])
        self.assertEqual(self.llm.call_count, 2)

    def test_bounded(self):
        state = get_session("test")
        for i in range(100):
            state.record(str(i),dict(reply="sample",conversational=True))
        self.assertEqual(len(state.turns),30)
        self.assertTrue(state.summary)

