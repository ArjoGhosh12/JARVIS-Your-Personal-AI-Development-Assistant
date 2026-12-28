
from voice.wake_word import WakeWordDetector
from core import identity as brand
from voice.audio_recorder import AudioRecorder
from voice.speech_to_text import transcribe


class OrionListener:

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

        print("\n"+brand.NAME+" ACTIVATED")

        audio = self.recorder.record()

        if audio is None:
            return None

        print("Transcribing command...")

        text = transcribe(audio)

        return text.strip() if text else None

    def run(self):

        print("\n" + "=" * 50)
        print(brand.DISPLAY+" VOICE ENGINE")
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

                print("\n"+brand.NAME+" shutting down.")
                break

            except Exception as error:

                print(f"Voice engine error: {error}")


if __name__ == "__main__":

    orion = OrionListener()
    orion.run()
