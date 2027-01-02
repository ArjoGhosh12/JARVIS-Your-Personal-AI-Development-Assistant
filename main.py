from core import identity as brand
import sys

# Enable Unicode-safe console and log output.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(
        encoding="utf-8",
        errors="replace"
    )

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(
        encoding="utf-8",
        errors="replace"
    )
import os
import _thread
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import keyboard
import sounddevice as sd
import time
from datetime import datetime
from voice.advanced.audio_stream import AudioStream
from voice.advanced.audio_telemetry import Telemetry
from voice.advanced.conversation_manager import Conversation
from voice.advanced.interruption_manager import StopDetector, allowed, words
from voice.advanced.speech_controller import SpeechController
from voice.advanced.streaming_transcriber import Transcriber
from voice.advanced.voice_commands import PATH, clean, load, local
from voice.advanced.wake_word_manager import WakeGate
from voice.speech_to_text import load_model
from voice.wake_word import WakeWordDetector
from voice.audio_recorder import AudioRecorder
from voice.text_to_speech import TextToSpeech
from core.approval import request_approval, spoken_decision
from voice.advanced.voice_activity_detector import record as record_decision
from core.proactive.proactive_commands import COMMANDS, match as proactive_match
from core.assistant import OrionAssistant
from core.hud_client import hud
from core.productivity.notification_client import StandbyAnnouncements


class Orion:

    def __init__(self):

        hud.status(
            "INITIALIZING",
            "Initializing neural systems..."
        )

        cfg = self.cfg = load()
        self.data = {"state": "INITIALIZING"}
        self.device_override = os.getenv("ORION_MIC_DEVICE", "").strip()
        device = int(self.device_override) if self.device_override else cfg["audio"]["input_device"]
        self.source = AudioStream(device, self.data)
        self.session = Conversation(dict(cfg["conversation"],managed_session=True))
        wake = cfg["wake_word"]
        self.gate = WakeGate(wake["confidence_threshold"], wake["cooldown_seconds"])
        self.wake_word = WakeWordDetector(self.gate.threshold)
        self.data["wake_phrase"] = self.wake_word.phrase
        vad = cfg["vad"]
        self.recorder = AudioRecorder(threshold=None if vad["adaptive_threshold"] else .005,
                                      silence_duration=vad["silence_duration_seconds"],
                                      max_duration=vad["maximum_recording_seconds"])
        options = cfg["speech_recognition"].copy()
        if options.get("mode") == "eco":
            options.update(cpu_threads=2, beam_size=1, streaming_preview=False)
        load_model(options["cpu_threads"])
        self.engine = TextToSpeech()
        for field in ("voice", "pitch", "volume", "rate"):
            setattr(self.engine, field, cfg["speech"][field])
        self.engine.offline = cfg["speech"]["offline_fallback"]
        self.assistant = OrionAssistant()
        self.assistant.voice = True
        self.transcriber = Transcriber(self.data, options)
        self.controller = SpeechController(self.engine, self.data)
        self.detector = None
        self.hotkey = None
        self.telemetry = None
        if cfg["telemetry"]["enabled"]:
            self.telemetry = Telemetry(self.data, self.assistant.memory_key,
                                       cfg["telemetry"], self.controller.stop)
        self.running = True
        self.interrupted = False
        self.next_check = 0
        self.device_mtime = 0

    def status(self, state, message=""):
        self.data.update(state=state, message=message[:400])
        hud.status(state, "Voice approval required" if state == "AWAITING APPROVAL" else "")

    def monitor_speech(self, job, text, options, frames):
        # SAPI stays on one worker. Never read PortAudio or wait on the GUI here.
        try:
            if self.detector is None:
                self.detector = StopDetector(options)
            self.detector.begin(text)
            while not job.done() and not job.stopped.is_set():
                try:
                    block, rms, threshold, captured, started = frames.popleft()
                except IndexError:
                    job.stopped.wait(.005)
                    continue
                self.detector.playback_position(started, captured)
                if self.detector.feed(block, rms, threshold):
                    if self.controller.stop(job.token):
                        print("[STOP] Voice detected", job.token[:8],
                              "last_frame_to_stop_ms=%.1f" % ((time.monotonic()-captured)*1000))
                    break
        except Exception as error:
            print("[STOP] Detector unavailable:", type(error).__name__)
        finally:
            if self.detector:
                self.detector.begin("")

    def speak(self, text, priority=5, private=False):
        self.data.update(active=False, waveform=[], rms=0, peak=0, clipping=False)
        self.status("SPEAKING", text)
        future = self.controller.submit(text, priority, private)
        options = self.cfg["barge_in"]
        monitor = allowed(self.cfg, text) and self.source.stream is not None
        wake_only = options["require_wake_word"]
        self.source.frames.clear()
        if monitor:
            try:
                if wake_only:
                    self.wake_word.model.reset()
                    self.gate.hits = 0
                else:
                    if not hasattr(self, "stop_worker"):
                        self.stop_worker = ThreadPoolExecutor(1, thread_name_prefix="speech-stop")
                    frames = deque(maxlen=12)
                    self.stop_worker.submit(self.monitor_speech, future, text, options, frames)
            except Exception as error:
                print("[STOP] Detector unavailable:", type(error).__name__)
                monitor = False
        voiced = 0
        while not future.done():
            if not monitor or future.stopped.is_set():
                time.sleep(.01)
                continue
            try:
                block = self.source.read()
                if self.data.get("play_id") != future.token:
                    continue
                rms = self.data["rms"]
                threshold = self.source.noise.threshold
                if wake_only:
                    voiced = voiced + 80 if rms >= threshold else 0
                    detected = self.wake_word.detect(
                        block, self.source, self.gate, interrupt=True,
                        sustained=voiced >= options["minimum_speech_duration_ms"])
                else:
                    frames.append((block, rms, threshold, time.monotonic(), future.started_at))
                    continue
                if detected:
                    self.controller.stop(future.token)
            except Exception as error:
                print("[STOP] Monitor unavailable:", type(error).__name__)
                monitor = False
        success = future.result()
        if future.stopped.is_set():
            self.interrupted = True
            self.session.interrupt()
            self.source.frames.clear()
            self.status("INTERRUPTED", "Playback stopped")
        else:
            time.sleep(.16)
            self.source.frames.clear()
        return success

    def resume(self):
        options = self.cfg["barge_in"]
        self.interrupted = False
        if not options["resume_listening_after_interrupt"]:
            self.session.end()
            return False
        self.session.resume()
        return True

    def greet(self):
        hour = datetime.now().hour
        self.speak(brand.greeting(hour))

    def listen(self):
        self.data.update(final="", preview="", truncated=False, duration=0)
        if self.session.phase not in ("initial", "resuming"):
            self.source.frames.clear()
        self.status("LISTENING", "Listening to your command...")
        self.recorder.speech_timeout = (
            self.cfg["conversation"]["follow_up_timeout_seconds"]
            if self.session.phase in ("followup", "resuming") else self.cfg["vad"]["speech_timeout_seconds"])
        audio = self.recorder.record(self.source, self.transcriber.preview,
                                     self.cfg["audio"]["pre_buffer_seconds"])
        if audio is None:
            return None
        self.status("TRANSCRIBING", "Processing speech...")
        text = self.transcriber.final(audio)
        self.data["final"] = text[:400]
        return text

    def listen_for_decision(self, cancelled):
        self.source.frames.clear()
        self.data.update(truncated=False, avg_logprob=None, preview="", final="")
        self.status("AWAITING APPROVAL", "Say approved or not approved · Ctrl+Shift+Y / N")
        try:
            audio = record_decision(self.source, timeout=8, silence=1.1, maximum=5,
                                    preroll=.5, threshold=self.recorder.threshold, cancelled=cancelled)
            if audio is None or cancelled() or self.data["truncated"]:
                return ""
            text = self.transcriber.final(audio)
            confidence = self.data.get("avg_logprob")
            if cancelled() or confidence is None or confidence < -.7:
                return ""
            return text
        finally:
            self.source.frames.clear()
            self.data.update(active=False, duration=0)

    def engineering_decision(self, token):
        self.telemetry.last_prompt = token

        def ended():
            return (self.telemetry.prompt != token or
                    time.monotonic()-self.telemetry.prompt_at > 1.5)

        try:
            if ended():
                return
            played = self.speak("Engineering authorization. Respond now.", private=True)
            if not played or self.interrupted or ended():
                return
            text = self.listen_for_decision(ended)
            answer = spoken_decision(text)
            if answer is not None and not ended():
                self.assistant.session.post(
                    self.assistant.base_url+"/api/voice/engineering-decision",
                    headers={"X-Memory-Key": self.assistant.memory_key},
                    json={"token":token,"phrase":"approved" if answer else "not approved"},
                    allow_redirects=False, timeout=2)
        except Exception:
            hud.log("Engineering voice input unavailable. Use keyboard shortcuts.")

    def process_command(self, command):
        self.status("THINKING", "Analyzing your request...")
        cmd = clean(command)
        phrases = {words(p) for p in self.cfg["barge_in"]["stop_phrases"]}
        if words(cmd) not in {"stop screen analysis", "orion stop screen analysis"} and (
                words(command) in phrases or words(cmd) in phrases):
            self.controller.stop()
            return ""
        if spoken_decision(cmd) is not None:
            return ""
        from core.vision.vision_commands import match as vision_match
        if vision_match(command):
            self.session.dialogue.clear()
            from core.vision.vision_tools import ask_voice
            reply = ask_voice(self, command, vision_match(command))
            if reply is None:
                self.session.interrupt()
                self.interrupted = True
                self.status("INTERRUPTED", "Screen analysis stopped")
                return ""
            self.speak(reply, private=True)
            return "Private screen request handled."
        from core.engineering.engineering_commands import match as engineering_match
        if engineering_match(command):
            response = self.assistant.ask(command)
            reply = response.get("reply", "Engineering unavailable.")
            self.speak(reply, private=True)
            return reply
        from core.context.session_context import RESET, CANCEL
        if cmd in RESET | CANCEL:
            self.session.end()
            self.session.phase = "initial"
            response = self.assistant.ask(command)
            reply = response.get("reply","Unable to reset the conversation.")
            self.speak(reply,private=True)
            return reply
        reply = local(cmd, self)
        if reply is not None:
            self.session.dialogue.clear()
        if reply is None:
            reply = self.session.resolve(cmd)
        if reply is not None:
            if reply:
                record = self.assistant.local_turn(command,reply)
                self.speak(reply, private=True)
                if self.interrupted and record:
                    self.assistant.interrupted(record)
            return reply
        if proactive_match(command) in (COMMANDS[5], COMMANDS[6], COMMANDS[8]):
            self.speak("After the prompt, press Control Shift Y to approve or Control Shift N to reject.")
            if self.interrupted:
                return ""
            self.status("AWAITING APPROVAL", "Local intelligence change")
        request = self.session.expand(command, cmd)
        context = self.session.context(cmd)
        response = self.assistant.ask(request, context=context) if context else self.assistant.ask(request)
        self.session.remember(request, response)
        reply = response.get("reply", "Unable to complete the request.")
        self.speak(reply, private=response.get("private", False))
        if self.interrupted and response.get("request_id"):
            self.assistant.interrupted(response["request_id"])
        if self.interrupted and self.session.dialogue:
            self.session.dialogue[-1]["interrupted"] = True

        if "confirm" in response:

            confirmation = response["confirm"]

            if not self.interrupted:
                played = self.speak(
                    "Authorization required. Say approved or not approved. "
                    "You can also use Control Shift Y or Control Shift N. Respond now."
                )
            if self.interrupted:
                # Never leave a hidden approval or play the next prompt.
                try:
                    self.assistant.reject(confirmation["id"])
                except Exception:
                    hud.log("Interrupted approval could not be rejected. Await expiry.")
                return ""

            self.status(
                "AWAITING APPROVAL",
                confirmation["what"]
            )

            hud.log("Authorization required")


            try:
                approved = request_approval(timeout=30, listen=self.listen_for_decision if played else None)
            except Exception as error:
                hud.log(f"Approval input failed: {error}")
                approved = False

            if approved:

                self.status(
                    "EXECUTING",
                    "Executing approved operation..."
                )

                result = self.assistant.confirm(
                    confirmation["id"]
                )

                self.speak(
                    result.get("reply", "Completed."), private=result.get("private",False)
                )

            else:

                try:
                    result = self.assistant.reject(confirmation["id"])
                except Exception as error:
                    hud.log(f"Cancellation failed: {error}")
                    self.speak(
                        "I couldn't confirm cancellation. The request may "
                        "remain pending until it expires."
                    )
                else:
                    self.speak(result["reply"])

            return ""
        return reply

    def conversation(self):
        if self.interrupted:
            if not self.resume():
                return
        else:
            self.session.wake()
        while self.running:
            self.interrupted = False
            command = self.listen()
            if not command:
                return
            cmd = clean(command)
            if cmd in {verb+" "+name.lower() for verb in ("shutdown","exit","terminate","close") for name in brand.ALIASES}:
                self.speak("Shutting down. Goodbye, sir.")
                self.running = False
                return
            if cmd in {"go to sleep", "standby", "go to standby", "stop listening",
                       "goodbye", "cancel", "cancel conversation", "end conversation"}:
                if cmd in {"cancel","cancel conversation","end conversation"}:
                    self.assistant.ask("clear conversation context" if cmd=="end conversation" else "cancel that")
                self.speak("Entering standby mode.")
                if self.interrupted and self.resume():
                    continue
                return
            reply = self.process_command(command)
            if self.interrupted:
                if not self.resume():
                    return
                continue
            self.session.complete(reply or "Please specify the operation.", command)
            if self.session.phase == "standby":
                return

    def check(self, announcements):
        if time.monotonic() >= self.next_check:
            self.next_check = time.monotonic()+3
            if not self.device_override and PATH.stat().st_mtime_ns != self.device_mtime:
                self.device_mtime = PATH.stat().st_mtime_ns
                device = load()["audio"]["input_device"]
                if device != self.source.device:
                    self.source.device = device
                    self.source.close()
                    raise OSError("Device changed")
        return bool(self.telemetry and self.telemetry.pending_prompt()) or announcements.ready()

    def run(self):
        announcements = StandbyAnnouncements(lambda text: self.speak(text, 10))
        try:
            shortcut = self.cfg["barge_in"]["stop_hotkey"]
            if shortcut:
                try:
                    self.hotkey = keyboard.add_hotkey(shortcut, self.controller.stop)
                except Exception:
                    print("[STOP] Global shortcut unavailable")
            greeted = False
            while self.running:
                try:
                    if self.source.stream is None:
                        self.check(announcements)
                        self.source.open()
                        if self.cfg["audio"]["automatic_calibration"]:
                            self.status("INITIALIZING", "Calibrating microphone")
                            self.source.calibrate(self.cfg["audio"]["calibration_seconds"])
                    if not greeted:
                        greeted = True
                        self.greet()
                        if self.interrupted:
                            self.conversation()
                            continue
                    self.source.frames.clear()
                    self.status("STANDBY", "Awaiting wake word...")
                    if not self.interrupted and not self.wake_word.wait_for_wake_word(
                            lambda: self.check(announcements), self.source, self.gate):
                        token = self.telemetry.pending_prompt() if self.telemetry else ""
                        if token:
                            self.engineering_decision(token)
                            if self.interrupted:
                                self.conversation()
                            continue
                        announcements.play()
                        if not self.interrupted:
                            continue
                    self.conversation()
                except Exception as error:
                    print("[VOICE]", type(error).__name__, flush=True)
                    self.source.close()
                    self.status("MICROPHONE UNAVAILABLE" if isinstance(error, (OSError, sd.PortAudioError))
                                else "OFFLINE", "Retrying voice engine")
                    time.sleep(1)
                finally:
                    self.session.end()
                    self.transcriber.reset()
                    self.data.update(final="", message="", active=False, duration=0)
                    self.interrupted = False
        except KeyboardInterrupt:
            pass
        finally:
            self.running = False
            self.controller.close()
            self.wake_word.close()
            if self.hotkey:
                keyboard.remove_hotkey(self.hotkey)
            if hasattr(self, "stop_worker"):
                self.stop_worker.shutdown()
            if self.detector:
                self.detector.close()
            self.source.close()
            self.status("OFFLINE")
            if self.telemetry:
                self.telemetry.close()
            self.transcriber.close()
            announcements.close()


def watch_supervisor():
    # Use the raw descriptor so a daemon never holds the buffered stdin lock.
    try:
        os.read(sys.stdin.fileno(), 1)
    finally:
        _thread.interrupt_main()


if __name__ == "__main__":
    from desktop.session_lock import SessionLock
    owner = SessionLock(r"Local\ArjoOrionVoice")
    try:
        if owner.acquired:
            if "--supervised" in sys.argv:
                threading.Thread(target=watch_supervisor, daemon=True).start()
            Orion().run()
    finally:
        owner.close()
