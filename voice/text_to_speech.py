
import asyncio
import os
import subprocess
import threading
import tempfile
import time
from pathlib import Path
from voice.speech_formatter import format_for_speech
import edge_tts
import pygame


class TextToSpeech:
    _playback = threading.Lock()

    def __init__(self):

        self.voice = "en-GB-RyanNeural"
        self.rate = "+5%"
        self.pitch = "-8Hz"
        self.volume = "+0%"

        self.offline = True

    async def generate_audio(self, text, output_path):

        communicate = edge_tts.Communicate(
            text=text,
            voice=self.voice,
            rate=self.rate,
            pitch=self.pitch,
            volume=self.volume
        )

        await communicate.save(str(output_path))

    def speak(self, text, cancel=None, status=None):
        with self._playback:
            if cancel is None:
                return self._play(text)
            return self._play(text, cancel, status)

    async def synthesize(self, text, path, cancel):
        task = asyncio.create_task(self.generate_audio(text, path))
        deadline = time.monotonic()+25
        while not task.done():
            if cancel.is_set() or time.monotonic() > deadline:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                raise TimeoutError()
            await asyncio.sleep(.015)
        await task

    def _play(self, text, cancel=None, status=None):
        cancel = cancel or threading.Event()
        if status is None:
            def status(mode, start=None, terminate=None):
                if start:
                    start()
                return True
        text = format_for_speech(text)
        if not text or cancel.is_set():
            return False
        try:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "response.mp3"
                asyncio.run(self.synthesize(text, path, cancel))
                if cancel.is_set():
                    return False
                if not pygame.mixer.get_init():
                    pygame.mixer.init()
                music = pygame.mixer.music
                music.load(str(path))
                stopped = False
                lock = threading.Lock()

                def stop_music():
                    nonlocal stopped
                    with lock:
                        if not stopped:
                            music.stop()
                            stopped = True

                try:
                    if cancel.is_set() or not status("Edge TTS online", music.play, stop_music):
                        return False
                    while music.get_busy():
                        if cancel.wait(.015):
                            return False
                    return True
                finally:
                    stop_music()
                    music.unload()
        except Exception:
            if not self.offline or os.name != "nt" or cancel.is_set():
                return False
        return self._windows(text, cancel, status)

    def speak_private(self, text, cancel, status):
        with self._playback:
            return self._windows(format_for_speech(text), cancel, status)

    def _windows(self, text, cancel, status):
        if os.name != "nt" or cancel.is_set() or not text:
            return False
        script = ("$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Speech;"
                  "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
                  f"$s.Rate={round(int(self.rate[:-1])/10)};"
                  "[Console]::InputEncoding=[Text.Encoding]::UTF8;"
                  "$s.Speak([Console]::In.ReadToEnd()); $s.Dispose()")
        # Only this dedicated child blocks in Speak. Register termination before
        # sending any text, including during a potentially blocking stdin write.
        with subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive",
                               "-Command", script], stdin=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            if not status("Local speech", None, proc.kill):
                proc.kill()
                return False
            payload = text.encode()
            deadline = time.monotonic()+180
            while not cancel.is_set() and time.monotonic() < deadline:
                try:
                    proc.communicate(payload, timeout=.025)
                    return proc.returncode == 0
                except subprocess.TimeoutExpired:
                    payload = None
            proc.kill()
            return False


if __name__ == "__main__":

    tts = TextToSpeech()

    tts.speak(
        "Good evening, sir. "
        "All systems are operational. "
        "How may I assist you today?"
    )
