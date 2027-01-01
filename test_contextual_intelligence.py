"""Exercise real routing, registry and index with isolated files and patched external effects."""
import os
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
            backend.confirm(backend.Confirm(id=check["confirm"]["id"]))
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
            result = backend.confirm(backend.Confirm(id=prompt["confirm"]["id"]))
            self.assertIn("Started",result["reply"])
            self.assertEqual(self.pop.call_count,2)
            self.assertIn("127.0.0.1",self.pop.call_args.args[0])
            self.assertFalse(self.pop.call_args.kwargs["shell"])

    def test_bounded(self):
        state = get_session("test")
        for i in range(100):
            state.record(str(i),dict(reply="sample",conversational=True))
        self.assertEqual(len(state.turns),30)
        self.assertTrue(state.summary)

