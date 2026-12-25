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
import traceback
import sounddevice as sd
from datetime import datetime
import traceback
import sounddevice as sd
from voice.wake_word import WakeWordDetector
from voice.audio_recorder import AudioRecorder
from voice.speech_to_text import transcribe
from voice.text_to_speech import TextToSpeech
from voice.text_normalizer import normalize_text
from core.approval import request_approval
from core.assistant import JarvisAssistant
from core.hud_client import hud
from core.productivity.notification_client import StandbyAnnouncements


class Jarvis:

    def __init__(self):

        hud.status(
            "INITIALIZING",
            "Initializing neural systems..."
        )

        device = os.getenv("JARVIS_MIC_DEVICE", "").strip()
        if device:
            sd.default.device = (int(device), sd.default.device[1])
        sd.check_input_settings(samplerate=16000, channels=1, dtype="int16")
        print("[MIC]", sd.query_devices(kind="input"), flush=True)

        self.wake_word = WakeWordDetector(
            threshold=0.30
        )

        self.recorder = AudioRecorder(
            threshold=0.005,
            silence_duration=2.5,
            max_duration=60,
            speech_timeout=30
        )

        self.tts = TextToSpeech()
        self.assistant = JarvisAssistant()

        self.running = True

        self.sleep_commands = {
            "go to sleep",
            "standby",
            "go to standby",
            "stop listening",
            "goodbye"
        }

        self.exit_commands = {
            "shutdown jarvis",
            "exit jarvis",
            "terminate jarvis",
            "close jarvis"
        }

        hud.log("Voice engine initialized")
        hud.log("Whisper model loaded")
        hud.log("AI backend connected")

    def speak(self, text):

        hud.status("SPEAKING", text)

        hud.assistant(text)

        self.tts.speak(text)

    def greet(self):

        now = datetime.now().astimezone()
        hour = now.hour

        if 5 <= hour < 12:
            greeting = "Good morning"

        elif 12 <= hour < 17:
            greeting = "Good afternoon"

        elif 17 <= hour < 21:
            greeting = "Good evening"

        else:
            greeting = "Hello"

        message = (
            f"{greeting}, sir. "
            "All systems are operational. "
            "JARVIS is at your service."
        )

        print(f"[SYSTEM] Local time: {now.strftime('%I:%M %p')}")

        hud.assistant(message)

        hud.status("SPEAKING", message)

        self.tts.speak(message)

        hud.status(
            "STANDBY",
            "Awaiting your instructions, sir."
        )

    def listen(self):

        hud.status(
            "LISTENING",
            "Listening to your command..."
        )

        audio = self.recorder.record()

        if audio is None:
            return None

        hud.status(
            "TRANSCRIBING",
            "Processing speech..."
        )

        text = transcribe(audio)

        if not text:
            return None

        text = normalize_text(text)

        print(f"YOU: {text}")

        hud.user(text)

        return text

    def process_command(self, command):

        hud.status(
            "THINKING",
            "Analyzing your request..."
        )

        hud.log(f"Received command: {command}")

        try:

            response = self.assistant.ask(command)

        except Exception as error:

            print(
                f"[ASSISTANT ERROR] {error}",
                flush=True
            )

            hud.status(
                "STANDBY",
                "Assistant request failed."
            )

            self.tts.speak(
                "I encountered a processing error, sir. "
                "Please try again."
            )

            return

        reply = response.get(
            "reply",
            "Unable to complete the request."
        )

        self.speak(reply)

        if "confirm" in response:

            confirmation = response["confirm"]

            self.speak(
            "Authorization required. "
            "Press Control Shift Y to approve, "
            "or Control Shift N to reject."
            )

            hud.status(
                "AWAITING APPROVAL",
                confirmation["what"]
            )

            hud.log("Authorization required")

            print("\nAPPROVAL REQUIRED")
            print(confirmation["what"])

            try:
                approved = request_approval(timeout=30)
            except Exception as error:
                hud.log(f"Approval input failed: {error}")
                approved = False

            if approved:

                hud.status(
                    "EXECUTING",
                    "Executing approved operation..."
                )

                result = self.assistant.confirm(
                    confirmation["id"]
                )

                print(result.get("output", ""))

                self.speak(
                    result.get("reply", "Completed.")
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

    def conversation(self):

        while self.running:

            command = self.listen()

            if not command:

                hud.status("STANDBY", "No speech detected. Awaiting wake word.")
                return

            clean = (
                command.lower()
                .strip()
                .rstrip(".!?")
            )

            if clean in self.exit_commands:

                self.speak(
                    "Shutting down. Goodbye, sir."
                )

                self.running = False
                return

            if clean in self.sleep_commands:

                self.speak(
                    "Entering standby mode."
                )

                return

            self.process_command(command)

    def run(self):
        announcements = StandbyAnnouncements(self.tts.speak)

        try:

            self.greet()

            while self.running:

                hud.status(
                    "STANDBY",
                    "Awaiting wake word..."
                )

                if not self.wake_word.wait_for_wake_word(interrupt=announcements.ready):
                    announcements.play()
                    continue

                hud.log("Wake word detected")

                hud.status("LISTENING", "Wake word detected. Speak now.")
                print("[VOICE] Wake word detected. Speak now.", flush=True)

                self.conversation()

        except KeyboardInterrupt:

            print("JARVIS terminated.")

        except Exception as error:

            hud.log(f"System error: {error}")
            traceback.print_exc()
            raise

        finally:
            announcements.close()
            hud.status(
                "OFFLINE",
                "Voice engine disconnected."
            )


if __name__ == "__main__":

    Jarvis().run()
