
from voice.wake_word import WakeWordDetector
from voice.audio_recorder import AudioRecorder
from voice.speech_to_text import transcribe


class JarvisListener:

    def __init__(self):

        self.wake_word = WakeWordDetector(
            threshold=0.5
        )

        self.recorder = AudioRecorder(
            threshold=0.011,
            silence_duration=1.1,
            max_duration=20
        )

    def listen(self):

        self.wake_word.wait_for_wake_word()

        print("\nJARVIS ACTIVATED")

        audio = self.recorder.record()

        if audio is None:
            return None

        print("Transcribing command...")

        text = transcribe(audio)

        return text.strip() if text else None

    def run(self):

        print("\n" + "=" * 50)
        print("       J.A.R.V.I.S. VOICE ENGINE")
        print("=" * 50)

        while True:

            try:

                command = self.listen()

                if not command:
                    print("No valid command detected.")
                    continue

                print(f"\nUSER: {command}")
                print("-" * 50)

            except KeyboardInterrupt:

                print("\nJARVIS shutting down.")
                break

            except Exception as error:

                print(f"Voice engine error: {error}")


if __name__ == "__main__":

    jarvis = JarvisListener()
    jarvis.run()
