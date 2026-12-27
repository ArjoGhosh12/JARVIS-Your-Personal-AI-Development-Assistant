"""Synthetic voice conversations. No live LLM, microphone or database writes."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from contextlib import ExitStack
from main import Jarvis
from core.assistant import JarvisAssistant
from voice.advanced.conversation_manager import Conversation, CLARIFY


class VoiceDialogue(TestCase):
    def setUp(self):
        self.session = Conversation(dict(maximum_context_turns=6, continuous_mode=True,
                                         follow_up_timeout_seconds=20))
        self.session.wake()

    def answer(self, question, reply):
        self.session.remember(question, dict(reply=reply, conversational=True))
        self.session.complete(reply, question)

    def test_clarification_and_interrupted_explanation(self):
        app = object.__new__(Jarvis)
        app.running = True
        app.interrupted = False
        app.session = self.session
        app.status = Mock()
        app.cfg = {"barge_in": dict(stop_phrases=["stop"], resume_listening_after_interrupt=True,
                                   spoken_acknowledgement=False)}
        app.assistant = Mock()
        app.listen = Mock(side_effect=["Explain caching", "Web browsers", "Make it simpler", None])
        app.assistant.ask.side_effect = [dict(reply=t, conversational=True) for t in
                                         ["In what setting?", "A browser saves files.", "It reuses copies."]]
        def speak(text, **kwargs):
            if text == "A browser saves files.":
                self.session.interrupt()
                app.interrupted = True
        app.speak = speak
        app.conversation()
        calls = app.assistant.ask.call_args_list
        self.assertEqual(calls[1].kwargs["context"][0]["question"], "Explain caching")
        pairs = calls[2].kwargs["context"]
        self.assertEqual(len(pairs), 2)
        self.assertEqual(pairs[-1]["question"], "Web browsers")
        self.assertTrue(pairs[-1]["interrupted"])

    def test_bounds_and_lifecycle(self):
        for i in range(20):
            self.answer(str(i), "answer")
        self.assertEqual(len(self.session.context("why")), 6)
        for i in range(5):
            self.answer("q"*1000, "a"*2000)
        self.assertEqual(len(self.session.context("why")), 2)
        self.session.deadline = 0
        self.assertFalse(self.session.context("why"))
        self.answer("one", "answer")
        self.session.resolve("new topic")
        self.assertFalse(self.session.context("why"))
        self.answer("one", "answer")
        self.session.wake()
        self.assertFalse(self.session.context("why"))

    def test_privacy_and_actions(self):
        for response in [dict(reply="secret", private=True, conversational=True),
                         dict(reply="pending", confirm={"id":"x"}),
                         dict(reply="local"), dict(reply="error")]:
            self.answer("cars", "answer")
            self.session.remember("private", response)
            self.assertFalse(self.session.context("why"))
        self.answer("cars", "answer")
        self.assertTrue(self.session.context("list their advantages"))
        self.assertEqual(self.session.resolve("delete it"), CLARIFY)
        self.answer("cars", "answer")
        self.assertFalse(self.session.context("open chrome"))
        for request in ("What is the weather in Mumbai?", "Show me my projects",
                        "What is the server status?"):
            self.answer("cars", "answer")
            self.assertFalse(self.session.context(request.lower()))

    def test_transport_separation(self):
        client = object.__new__(JarvisAssistant)
        client.session = Mock()
        client.base_url, client.memory_key = "http://127.0.0.1", None
        pairs = [{"question":"one","answer":"two"}]
        for voice in [True, False]:
            client.voice = voice
            client.ask("three", context=pairs)
            payload = client.session.post.call_args.kwargs["json"]
            self.assertEqual("voice_context" in payload, voice)
            self.assertEqual(payload["text"], "three")

    def test_backend_chat_context_is_isolated_and_tool_free(self):
        import jarvis as backend
        with ExitStack() as stack:
            for name in ("handle_memory_command","handle_productivity_command","local_command",
                         "match_command","destination"):
                stack.enter_context(patch.object(backend, name, return_value=None))
            stack.enter_context(patch.object(backend, "pending", {}))
            history = stack.enter_context(patch.object(backend, "history",
                [{"role":"user", "content":"unrelated typed chat"}]))
            stack.enter_context(patch.object(backend.memory_context_builder,
                                             "build_user_message", side_effect=lambda x:x))
            llm = stack.enter_context(patch.object(backend, "groq_completion"))
            llm.return_value.choices = [SimpleNamespace(message=SimpleNamespace(
                tool_calls=[], content="Here is an example."))]
            request = backend.Chat(text="Give me an example", voice_context=[
                dict(question="Explain caching",answer="It saves copies.",interrupted=True)])
            response = backend.chat(request, SimpleNamespace(headers={"X-Jarvis-Voice":"1"}))
            self.assertTrue(response["conversational"])
            params = llm.call_args.kwargs
            self.assertFalse(params["tools"])
            messages = params["messages"]
            self.assertEqual([m["role"] for m in messages], ["system","user","assistant","user"])
            self.assertEqual(messages[1]["content"], "Explain caching")
            self.assertIn("interrupted", messages[2]["content"])
            self.assertEqual(messages[-1]["content"], request.text)
            self.assertEqual(len(history), 1)
