"""Offline contracts with no service startup or live captures."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch
import sqlite3
from pathlib import Path

import orion as backend
from core.tool_router import TOOL_GROUPS, select_tools
from core.tool_validation import audit, parse_calls
from core.vision import vision_commands


def completion(calls=None):
    return NS(choices=[NS(message=NS(content="answer", tool_calls=calls))])


class ProviderFailure(Exception):
    body = {"error":{"code":"tool_use_failed","failed_generation":'{"name":"tool.exec"}'}}


class BackendContracts(TestCase):
    def test_local_only(self):
        phrases = ("What is on my screen?|Look at my screen|Can you see my screen?|Summarize my screen|"
                   "What am I looking at?|What application am I using?|What website am I using?|"
                   "Which tabs are visible?|Which files are open?|What files are visible?|"
                   "Explain this code|Inspect this code|Check this code for errors|Explain this terminal error|"
                   "What is causing this error?|Summarize this webpage|Analyze this document|"
                   "Refresh your screen context|Could you please inspect my code for me?")
        with patch.object(backend,"verify_memory_access") as auth, \
             patch.object(backend.vision_tools,"handle",return_value="fixture") as handle, \
             patch.object(backend,"groq_completion") as groq:
            for text in phrases.split("|"):
                text = "Hey Orion, " + text
                with self.subTest(text=text):
                    self.assertTrue(vision_commands.match(text))
                    self.assertEqual({t["function"]["name"] for t in select_tools(text,backend.TOOLS)},
                                     TOOL_GROUPS["vision"])
                    self.assertTrue(backend.chat(backend.Chat(text=text), NS(headers={}))["private"])
            self.assertEqual(handle.call_count, len(phrases.split("|")))
            self.assertEqual(auth.call_count, handle.call_count)
            groq.assert_not_called()

    def test_spoken_screen_details(self):
        from core.vision.analysis_manager import Manager
        from core.vision import analysis_manager as am
        from PIL import Image
        manager = Manager()
        self.addCleanup(manager.pool.shutdown)
        self.addCleanup(manager.stop, True)
        window = dict(hwnd=123, exe="chrome.exe", title="Local Guide - Google Chrome",
                      category="browser", project=None)
        with patch.object(backend.app.state, "vision", manager), patch.object(backend, "verify_memory_access"), \
             patch.object(backend, "groq_completion", side_effect=AssertionError), \
             patch.object(am.window_detector, "active", return_value=window), \
             patch.object(am.ui_inspector, "inspect", return_value=[]), \
             patch.object(am.screen_capture, "capture", return_value=Image.new("RGB",(80,40))) as grab, \
             patch.object(am.ocr_engine, "extract", return_value=dict(text="Local Guide",confidence=90,words=[])):
            for text in ("Hey Orion, can you check what is there on my screen?",
                         "What is there on my screen?", "Tell me what I am looking at.",
                         "What am I doing right now?", "Get my screen details", "Hey Orion. Can you please give me the details of my screen?",
                         "Tell me what's happening on my screen right now", "What do you see on my screen?",
                         "Can you view my screen directly?", "Orion, what is going on on my screen?",
                         "What is going on my screen?", "What all can you see on my screen?"):
                manager.last = -100
                response = backend.chat(backend.Chat(text=text), NS(headers={"X-Orion-Voice":"1"}))
                self.assertIn("Chrome", response["reply"], (text,response))
                self.assertTrue(response["private"])
            self.assertEqual(grab.call_count,12)
            self.assertEqual(vision_commands.match("Do not look at my screen"),"clarify")
            self.assertIsNone(vision_commands.match("How do I adjust screen brightness?"))

    def test_voice_routing_and_silence(self):
        from main import Orion
        engine = Mock()
        engine.cfg = {"barge_in":{"stop_phrases":["stop"]}}
        engine.source.stream = None
        engine.assistant.ask.return_value = {"reply":"Local fixture", "private":True}
        command = "Hey Orion, can you check what is there on my screen?"
        Orion.process_command(engine, command)
        engine.assistant.ask.assert_called_once_with(command)
        engine.speak.assert_called_once_with("Local fixture", private=True)
        engine.session.expand.assert_not_called()
        engine.interrupted = False
        engine.running = True
        for empty in (None, ""):
            engine.listen.return_value = empty
            Orion.conversation(engine)
        engine.process_command.assert_not_called()

    def test_stacked_conda_bundle(self):
        import os
        import sys
        with patch.dict(os.environ, {"CONDA_PREFIX_2":r"C:\missing-env",
                                   "SSL_CERT_FILE":r"C:\missing-env\Library\ssl\cacert.pem"}), \
             patch.object(Path, "exists",return_value=False), patch.object(Path,"is_file",return_value=True):
            backend.repair_conda_certificate_path()
            self.assertEqual(Path(os.environ["SSL_CERT_FILE"]), Path(sys.prefix)/"Library/ssl/cacert.pem")
            os.environ["SSL_CERT_FILE"] = "custom.pem"
            backend.repair_conda_certificate_path()
            self.assertEqual(os.environ["SSL_CERT_FILE"],"custom.pem")

    def test_registry(self):
        contracts = audit(backend.TOOLS,backend.FUNCS,TOOL_GROUPS,backend.RISKY)
        self.assertEqual(len(contracts),len(backend.TOOLS))
        self.assertFalse(backend.execute_tool("tool.exec",{})["success"])
        self.assertFalse(contracts["open_app"].is_valid({"name":1}))
        self.assertFalse(contracts["open_app"].is_valid({"name":"x","extra":1}))
        with self.assertRaises(ValueError):
            parse_calls([NS(id="bad",function=NS(name="tool.exec",arguments="{}"))],set(),contracts,set())

    def test_request_modes(self):
        with patch.object(backend.client.chat.completions,"create",return_value=completion()) as api:
            backend.groq_completion([{"role":"user","content":"hello"}],[])
            self.assertFalse({"tools","tool_choice"} & api.call_args.kwargs.keys())
            backend.groq_completion([{"role":"user","content":"hello"}],backend.TOOLS[:1])
            self.assertEqual(api.call_args.kwargs["tool_choice"],"auto")
            self.assertEqual(api.call_args.kwargs["tools"],backend.TOOLS[:1])

    def test_provider_retry(self):
        with patch.object(backend.client.chat.completions,"create",
                          side_effect=[ProviderFailure(),completion()]) as api:
            backend.groq_completion([{"role":"user","content":"hello"}],backend.TOOLS[:1])
            self.assertEqual(api.call_count,2)
            self.assertNotEqual(api.call_args_list[0].kwargs["messages"],api.call_args.kwargs["messages"])
            self.assertNotIn("failed_generation",str(api.call_args))

    def test_failure_after_execution(self):
        call = NS(id="one",type="function",function=NS(name="media",arguments='{"action":"mute"}'))
        history = []
        with patch.object(backend,"history",history),patch.object(backend,"pending",{}), \
             patch.object(backend,"local_command",return_value=None), \
             patch.object(backend.memory_context_builder,"build_user_message",side_effect=lambda x:x), \
             patch.object(backend,"execute_tool",return_value={"success":True}) as run, \
             patch.object(backend.client.chat.completions,"create",
                          side_effect=[completion([call]),ProviderFailure(),ProviderFailure()]) as api:
            answer = backend.chat(backend.Chat(text="mute volume please"),NS(headers={}))
            self.assertIn("output",answer)
            run.assert_called_once_with("media",{"action":"mute"})
            self.assertEqual(api.call_count,3)
            for attempt in api.call_args_list[1:]:
                self.assertNotIn("tools",attempt.kwargs)
                messages = attempt.kwargs["messages"]
                self.assertEqual(messages[-2]["tool_calls"][0]["id"],messages[-1]["tool_call_id"])
                self.assertNotIn("failed_generation",str(messages))
            self.assertEqual([m["role"] for m in history],["user","assistant"])

    def test_storage_paths(self):
        for name in ("engineering","memory","proactive","productivity"):
            db = Path(__file__).parent/"storage"/f"orion_{name}.db"
            if db.exists():
                conn = sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)
                try:
                    self.assertEqual(conn.execute("pragma integrity_check").fetchall(),[("ok",)])
                    self.assertGreater(conn.execute("select count(*) from sqlite_master where type='table'").fetchone()[0],0)
                finally:
                    conn.close()
