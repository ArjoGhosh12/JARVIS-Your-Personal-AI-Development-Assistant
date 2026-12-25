
import asyncio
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

        pygame.mixer.init()

    async def generate_audio(self, text, output_path):

        communicate = edge_tts.Communicate(
            text=text,
            voice=self.voice,
            rate=self.rate,
            pitch=self.pitch,
            volume=self.volume
        )

        await communicate.save(str(output_path))

    def speak(self, text):
        with self._playback:
            return self._play(text)

    def _play(self, text):
        text = format_for_speech(text)
        if not text or not text.strip():
            return False

        print(f"JARVIS: {text}")

        with tempfile.TemporaryDirectory() as directory:

            audio_path = Path(directory) / "response.mp3"

            try:

                asyncio.run(
                    self.generate_audio(
                        text,
                        audio_path
                    )
                )

                pygame.mixer.music.load(
                    str(audio_path)
                )

                pygame.mixer.music.play()

                while pygame.mixer.music.get_busy():
                    time.sleep(0.05)
                return True

            except Exception as error:

                print(f"TTS error: {error}")
                return False

            finally:

                pygame.mixer.music.stop()
                pygame.mixer.music.unload()


if __name__ == "__main__":

    tts = TextToSpeech()

    tts.speak(
        "Good evening, sir. "
        "All systems are operational. "
        "How may I assist you today?"
    )
