import os
import tempfile
import time
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient
from voice.advanced import voice_commands as commands
from voice.advanced.audio_stream import AudioStream
from voice.advanced.voice_activity_detector import record
from voice.advanced.wake_word_manager import WakeGate
from voice.advanced.conversation_manager import Conversation
from voice.advanced.interruption_manager import allowed
from voice.advanced.speech_controller import SpeechController
from voice.advanced.streaming_transcriber import Transcriber
from voice.advanced.voice_api import router
from core.productivity.notification_client import StandbyAnnouncements


class Voice(unittest.TestCase):
    def setUp(self):
        self.cfg = commands.load()

    @patch("voice.advanced.audio_stream.sd")
    def test_ring_disconnect_and_reopen(self, sd):
        sd.query_devices.return_value = {"name":"mock"}
        source = AudioStream()
        source.open()
        cb = sd.InputStream.call_args.kwargs["callback"]
        for i in range(22):
            cb(np.full((1280,1), i, np.int16), 1280, None, False)
        self.assertEqual(source.read()[0], 6)
        source.stream.active = False
        with self.assertRaises(OSError):
            source.read()
        source.open()
        self.assertFalse(source.frames)
        source.close()
        self.assertFalse(source.data["available"])

    def test_calibration(self):
        source = AudioStream()
        source.data["rms"] = .01
        source.read = Mock()
        source.calibrate(1)
        self.assertAlmostEqual(source.noise.threshold, .028)
        source.data["rms"] = .99
        source.calibrate(1)
        self.assertLessEqual(source.noise.threshold, .08)

    def capture(self, samples):
        src = AudioStream()
        stream = iter(samples)

        def read():
            value = next(stream)
            src.data["rms"] = value
            return np.full(1280, int(value*32767), np.int16)
        src.read = read
        return record(src, 1, .8, 5, .4)

    def test_pause_preroll_and_end(self):
        audio = self.capture([0]*5+[.1]*5+[0]*8+[.1]*3+[0]*12)
        self.assertEqual(len(audio), 31*1280)
        self.assertEqual(audio[0], 0)

    def test_timeout_and_truncation(self):
        self.assertIsNone(self.capture([.1]+[0]*15))
        self.assertIsNone(self.capture([.1]*70))

    def test_cooldown(self):
        gate = WakeGate(.4, 2)
        self.assertFalse(gate.accept(.9))
        self.assertTrue(gate.accept(.9))
        self.assertFalse(gate.accept(.9))
        self.assertFalse(gate.accept(.9))

    @patch("voice.advanced.streaming_transcriber.psutil.cpu_percent", return_value=10)
    def test_preview_limits_and_final(self, cpu):
        release = threading.Event()
        opts = dict(self.cfg["speech_recognition"], streaming_preview=True)
        data = {}
        def infer(audio, *args):
            release.wait(2)
            return audio
        worker = Transcriber(data, opts, infer)
        self.addCleanup(worker.close)
        self.assertTrue(worker.preview("draft"))
        self.assertFalse(worker.preview("second"))
        self.assertEqual(worker.jobs.maxsize, 1)
        worker.reset()
        release.set()
        self.assertEqual(worker.final("final"), "final")
        self.assertEqual(data["preview"], "")
        cpu.return_value = 99
        self.assertFalse(worker.preview("draft"))

    def test_context(self):
        session = Conversation(self.cfg["conversation"])
        session.wake()
        session.complete("failed")
        self.assertEqual(session.resolve("repeat that"), "failed")
        self.assertIn("specify", session.resolve("do it again"))
        session.end()
        self.assertFalse(session.turns)
        session.wake()
        session.complete("old")
        session.deadline = 0
        self.assertNotEqual(session.resolve("repeat that"), "old")

    def test_speech_priority_stop_and_shutdown(self):
        started = threading.Event()
        events = []
        def speak(text, cancel, status):
            events.append(text)
            if text == "a":
                started.set()
                cancel.wait(2)
            events.append(text)
            return True
        controller = SpeechController(Mock(speak=speak), {})
        first = controller.submit("a")
        self.assertTrue(started.wait(1))
        last = controller.submit("b", 9)
        next_job = controller.submit("c", 1)
        controller.stop("stale")
        self.assertFalse(controller.cancelled.is_set())
        controller.stop()
        self.assertFalse(first.result(2))
        self.assertTrue(next_job.result(2))
        self.assertTrue(last.result(2))
        self.assertEqual(events, list("aaccbb"))
        controller.close()
        self.assertFalse(controller.worker.is_alive())

    def test_private_playback(self):
        engine = Mock()
        controller = SpeechController(engine, {})
        self.addCleanup(controller.close)
        self.assertTrue(controller.submit("test", private=True).result(2))
        engine.speak.assert_not_called()
        engine.speak_private.assert_called_once()

    def test_barge(self):
        self.cfg["barge_in"]["enabled"] = False
        self.assertFalse(allowed(self.cfg, "hello"))
        self.cfg["barge_in"]["enabled"] = True
        self.assertTrue(allowed(self.cfg, "Hey Jarvis"))
        self.cfg["barge_in"]["require_wake_word"] = True
        self.assertFalse(allowed(self.cfg, "Hey Jarvis"))
        self.assertTrue(allowed(self.cfg, "hello"))

    def test_delivery(self):
        for kind in ("daily_briefing", "proactive", "reminder"):
            obj = object.__new__(StandbyAnnouncements)
            obj.client = Mock()
            item = dict(type=kind, spoken="hello", title="call")
            obj.client.claim.return_value = item
            obj.speak = Mock(return_value=False)
            obj.play()
            obj.client.report.assert_called_once_with(item, False)

    def test_approval(self):
        import main
        app = object.__new__(main.Jarvis)
        app.cfg = self.cfg
        app.interrupted = False
        app.status = app.speak = Mock()
        app.session = Conversation(self.cfg["conversation"])
        app.assistant = Mock()
        app.assistant.reject.return_value = {"reply":"Cancelled"}
        app.assistant.ask.return_value = dict(reply="ok", confirm=dict(id="1", what="test"))
        with patch.object(main, "request_approval", return_value=False), patch.object(main, "hud"):
            app.process_command("test")
        app.assistant.reject.assert_called_once_with("1")
        app.assistant.confirm.assert_not_called()

    def test_authenticated_metrics(self):
        app = FastAPI()
        app.include_router(router)
        with patch.dict(os.environ, JARVIS_MEMORY_KEY="x"*32):
            c = TestClient(app, client=("127.0.0.1", 123))
            self.assertEqual(c.get("/api/voice/diagnostics").status_code, 401)
            c.headers.update({"X-Memory-Key":"x"*32})
            url = "/api/voice/snapshot"
            self.assertEqual(c.post(url,json=dict(state="x",audio=[1])).status_code,422)
            body = dict(state="SPEAKING",play_id="a")
            self.assertFalse(c.post(url,json=body).json()["stop"])
            self.assertEqual(c.post("/api/voice/stop/b").status_code,409)
            c.post("/api/voice/stop/a")
            self.assertTrue(c.post(url,json=body).json()["stop"])

    def test_local_voice_controls(self):
        app = Mock(cfg=self.cfg)
        app.engine.rate = "+5%"
        with tempfile.TemporaryDirectory() as folder, patch.object(commands,"PATH",Path(folder)/"cfg"):
            commands.save(self.cfg)
            for instruction in ("Jarvis, speak slower.", "enable interruption mode",
                                "disable continuous conversation"):
                commands.local(commands.clean(instruction), app)
            updated = commands.load()
            self.assertEqual(updated["speech"]["rate"], "+0%")
            self.assertTrue(updated["barge_in"]["enabled"])
            self.assertFalse(updated["conversation"]["continuous_mode"])
            app.assistant.ask.assert_not_called()

    def test_model_singleton(self):
        from voice import speech_to_text as stt
        with patch.object(stt, "model", None), patch.dict("sys.modules", faster_whisper=Mock()):
            self.assertIs(stt.load_model(), stt.load_model())
            self.assertEqual(stt.model.transcribe.call_count, 0)

    def test_privacy_settings(self):
        self.assertFalse(any(self.cfg["privacy"].values()))
        with tempfile.TemporaryDirectory() as folder, patch.object(commands,"PATH",Path(folder)/"cfg"):
            commands.save(self.cfg)
            self.cfg["audio"]["input_device"] = -2
            with self.assertRaises(ValueError):
                commands.save(self.cfg)
            self.assertIsNone(commands.load()["audio"]["input_device"])
