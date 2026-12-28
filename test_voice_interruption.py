"""No audio devices, network services, Windows recognizer or Whisper required."""
import asyncio
from collections import deque
import threading
import time
import unittest
from unittest.mock import Mock, patch, AsyncMock
import numpy as np

from main import Orion
from voice.advanced.voice_commands import load, validate
from voice.advanced.conversation_manager import Conversation
from voice.advanced.interruption_manager import StopDetector
from voice.advanced.speech_controller import SpeechController
from voice.advanced import voice_api
from voice.text_to_speech import TextToSpeech
from core.productivity.notification_client import StandbyAnnouncements


class Interrupt(unittest.TestCase):
    def setUp(self):
        self.cfg = load()
        self.options = self.cfg["barge_in"]
        self.options.update(enabled=True, require_wake_word=False, echo_suppression=True,
                            resume_listening_after_interrupt=True, spoken_acknowledgement=False)
        self.grammar = Mock()
        self.detector = StopDetector(self.options, lambda phrases: self.grammar)
        self.grammar.recognize.return_value = ("Stop!", .98)
        self.started = threading.Event()
        self.data = {"state":"SPEAKING"}

    def controller(self, engine=None):
        def speak(text, event, status):
            status("playing")
            self.started.set()
            return not event.wait(2)
        ctl = SpeechController(engine or Mock(speak=Mock(side_effect=speak)), self.data)
        self.addCleanup(ctl.close)
        return ctl

    def app(self):
        self.started.clear()
        self.detector.cooldown = 0
        app = object.__new__(Orion)
        app.running = True
        app.cfg, app.data = self.cfg, self.data
        app.session = Conversation(self.cfg["conversation"])
        app.interrupted = False
        app.assistant, app.status = Mock(), Mock()
        app.controller = self.controller()
        app.detector = self.detector
        app.source = Mock(frames=deque())
        app.source.noise.threshold = .005
        def read():
            self.started.wait(1)
            time.sleep(.003)  # Let the independent keyword worker consume frames.
            rms = .04 if read.count < 4 else 0
            read.count += 1
            self.data["rms"] = rms
            return np.full(1280, int(rms*32768), np.int16)
        read.count = 0
        app.source.read.side_effect = read
        return app

    @patch("voice.advanced.audio_stream.sd.InputStream")
    def test_single_reader_and_no_quiet_endpoint(self, stream):
        app = self.app()
        block = np.tile(np.array([-1600, 1600], np.int16), 640)
        def continuous():
            self.started.wait(1)
            time.sleep(.004)
            self.data["rms"] = .049
            return block
        app.source.read.side_effect = continuous
        self.assertFalse(app.speak("A long response with many words before I mention stop."))
        self.assertTrue(app.interrupted)
        stream.assert_not_called()
        app.assistant.ask.assert_not_called()

    @patch("voice.text_to_speech.subprocess.Popen")
    def test_interrupt_offline_and_private(self, popen):
        engine = TextToSpeech()
        engine.generate_audio = AsyncMock(side_effect=OSError())
        ctl = self.controller(engine)
        for private in (False, True):
            self.started.clear()
            killed = threading.Event()
            proc = Mock(returncode=1)
            popen.return_value.__enter__.return_value = proc
            proc.kill.side_effect = killed.set
            def communicate(*args, **kwargs):
                self.started.set()
                killed.wait(2)
            proc.communicate.side_effect = communicate
            job = ctl.submit("local", private=private)
            self.assertTrue(self.started.wait(2))
            self.assertTrue(ctl.stop(job.token))
            self.assertTrue(killed.is_set())
            self.assertFalse(ctl.stop(job.token))
            self.assertFalse(job.result(1))
            proc.kill.assert_called_once()

    def test_voice_cancels_and_resumes(self):
        app = self.app()
        self.assertFalse(app.speak("Here is your report."))
        self.assertTrue(app.interrupted)
        self.assertEqual(app.session.phase, "interrupted")
        app.recorder, app.transcriber = Mock(), Mock()
        app.recorder.record.return_value = None
        app.conversation()
        self.assertEqual([call.args[0] for call in app.status.call_args_list],
                         ["SPEAKING","INTERRUPTED","LISTENING"])
        self.assertEqual(app.recorder.speech_timeout,
                         self.cfg["conversation"]["follow_up_timeout_seconds"])
        app.assistant.ask.assert_not_called()
        self.grammar.recognize.assert_called_once()

    def test_boundaries_confidence_and_feedback(self):
        for p in self.options["stop_phrases"]:
            self.detector.begin("Here is your report.")
            self.assertTrue(self.detector.matches(p.upper()+"!", .98))
            self.assertFalse(self.detector.matches(p, .2))
            self.detector.begin("The words are "+p+".")
            self.assertFalse(self.detector.matches(p, .99))
        self.detector.begin("Please stop speaking.")
        self.assertFalse(self.detector.matches("stop", .99))
        self.assertTrue(self.detector.matches("wait", .99))
        for other in ("stopwatch", "it stopped", "waiting", "please stop", "bus stop"):
            self.assertFalse(self.detector.matches(other, 1))

    def test_stopped_interrupts_playback(self):
        app = self.app()
        self.grammar.recognize.return_value = ("Stopped!", .98)
        self.assertFalse(app.speak("Here is your screen overview."))
        self.assertTrue(app.interrupted)
        app.assistant.ask.assert_not_called()

    def test_continuous_noise_is_bounded(self):
        block = np.full(1280, 4000, np.int16)
        for _ in range(200):
            self.detector.feed(block, .1, .005)
        self.grammar.recognize.assert_not_called()
        self.assertLessEqual(len(self.detector.ring), self.detector.ring.maxlen)

    def test_button_round_trip(self):
        from desktop.dynamic_island_widget import DynamicIsland
        app = self.controller()
        job = app.submit("one")
        self.assertTrue(self.started.wait(1))
        widget = Mock(voice=self.data.copy(), stopping_token=None)
        DynamicIsland.stop_voice(widget)
        DynamicIsland.stop_voice(widget)
        widget.voice_network.post.assert_called_once()
        widget.voice_request.assert_called_once_with("stop/"+job.token)
        async def relay():
            item = voice_api.Snapshot(**self.data)
            await voice_api.publish(item)
            await voice_api.stop(job.token)
            if (await voice_api.publish(item))["stop"]:
                app.stop(item.play_id)
        asyncio.run(relay())
        self.assertFalse(job.result(1))
        self.assertTrue(job.stopped.is_set())

    def test_race_and_stale_button(self):
        app = self.controller()
        first = app.submit("one")
        self.assertTrue(self.started.wait(1))
        self.started.clear()
        second = app.submit("other reminder")
        self.assertTrue(app.stop(first.token))
        self.assertFalse(app.stop(first.token))
        self.assertFalse(first.result(1))
        self.assertTrue(self.started.wait(1))
        self.assertFalse(app.stop(first.token))
        self.assertFalse(second.stopped.is_set())
        app.close()
        self.assertFalse(second.result(1))
        self.assertFalse(app.worker.is_alive())

    def test_completed_cannot_be_cancelled(self):
        app = self.controller(Mock(speak=Mock(return_value=True)))
        job = app.submit("one")
        self.assertTrue(job.result(1))
        self.assertFalse(app.stop(job.token))
        self.assertFalse(job.stopped.is_set())

    @patch("voice.text_to_speech.pygame")
    def test_abort_pending_synthesis(self, pygame):
        engine = TextToSpeech()
        async def synth(*args):
            self.started.set()
            await asyncio.sleep(10)
        engine.generate_audio = synth
        app = self.controller(engine)
        job = app.submit("one")
        self.assertTrue(self.started.wait(2))
        app.stop(job.token)
        self.assertFalse(job.result(1))
        pygame.mixer.music.play.assert_not_called()

    @patch("voice.text_to_speech.pygame")
    def test_cancel_during_load(self, pygame):
        engine = TextToSpeech()
        engine.generate_audio = AsyncMock()
        app = self.controller(engine)
        pygame.mixer.music.load.side_effect = lambda path: app.stop()
        self.assertFalse(app.submit("one").result(1))
        pygame.mixer.music.play.assert_not_called()
        pygame.mixer.music.unload.assert_called_once()

    @patch("voice.text_to_speech.pygame")
    def test_active_mixer_stopped(self, pygame):
        engine = TextToSpeech()
        engine.generate_audio = AsyncMock()
        music = pygame.mixer.music
        music.play.side_effect = self.started.set
        music.get_busy.return_value = True
        app = self.controller(engine)
        job = app.submit("one")
        self.assertTrue(self.started.wait(1))
        self.assertTrue(app.stop())
        self.assertFalse(job.result(1))
        music.stop.assert_called_once()
        music.unload.assert_called_once()

    def test_interrupted_notification_is_not_delivered(self):
        for kind in ("reminder", "daily_briefing", "proactive"):
            app = self.app()
            announcements = object.__new__(StandbyAnnouncements)
            announcements.speak = app.speak
            announcements.client = Mock()
            item = dict(type=kind, spoken="News", title="Read")
            announcements.client.claim.return_value = item
            announcements.play()
            announcements.client.report.assert_called_once_with(item, False)
            announcements.client.action.assert_not_called()
            self.assertTrue(app.interrupted)

    def test_interrupted_approval_does_not_play_remaining_prompt(self):
        app = self.app()
        app.assistant.ask.return_value = {"reply":"Review this", "confirm":{"id":"abc"}}
        app.process_command("run the task")
        app.assistant.reject.assert_called_once_with("abc")
        app.assistant.confirm.assert_not_called()
        app.controller.engine.speak.assert_called_once()

    def test_shortcut_validation(self):
        self.options["stop_hotkey"] = "ctrl+alt+x"
        validate(self.cfg)
        self.options["stop_hotkey"] = "ctrl+shift+y"
        with self.assertRaises(ValueError):
            validate(self.cfg)

    def test_stop_then_local_time_and_city(self):
        app = self.app()
        app.session.interrupt()
        app.interrupted = True
        app.listen = Mock(side_effect=["What time is it?", "London.", "And in Tokyo?", None])
        app.speak = Mock()
        app.assistant.ask.return_value = {"reply":"It is currently 10 AM in London, sir."}
        app.conversation()
        self.assertIn("The local time is", app.speak.call_args_list[0].args[0])
        self.assertEqual([c.args[0] for c in app.assistant.ask.call_args_list],
                         ["time in london", "time in tokyo"])

    def test_city_clarification_and_topic_reset(self):
        app = self.app()
        app.speak = Mock()
        app.listen = Mock(side_effect=["Could you check the time for me?", "Mumbai.",
                                       "Open VS Code", "London", None])
        app.assistant.ask.side_effect = [
            {"reply":"Which city would you like the current time for?"},
            {"reply":"It is currently 9 AM in Mumbai, sir."},
            {"reply":"Opening the editor."}, {"reply":"Hello."}]
        app.conversation()
        self.assertEqual([c.args[0] for c in app.assistant.ask.call_args_list],
                         ["Could you check the time for me?", "time in mumbai",
                          "Open VS Code", "London"])

    def test_location_context_expiry_and_interruption(self):
        session = Conversation(self.cfg["conversation"])
        session.wake()
        session.complete("Which city?", "Check the weather")
        self.assertEqual(session.expand("Paris", "paris"), "weather in paris")
        session.deadline = 0
        self.assertEqual(session.expand("Paris", "paris"), "Paris")
        session.interrupt()
        session.resume()
        self.assertEqual(session.expand("Paris", "paris"), "Paris")
