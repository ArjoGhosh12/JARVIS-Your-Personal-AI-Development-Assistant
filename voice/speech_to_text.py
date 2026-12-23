
import numpy as np
import sounddevice as sd

from faster_whisper import WhisperModel


SAMPLE_RATE = 16000
MODEL_SIZE = "small"

print("Initializing JARVIS speech engine...")

model = WhisperModel(
    MODEL_SIZE,
    device="cpu",
    compute_type="int8",
    cpu_threads=4
)

print("Speech engine ready.")


def record_audio(duration=6):
    print("Listening...")

    audio = sd.rec(
        int(duration * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    return audio.flatten()


def transcribe(audio):

    segments, info = model.transcribe(
        audio,
        language="en",
        beam_size=5,
        temperature=0.0,
        vad_filter=True,
        vad_parameters={
            "min_silence_duration_ms": 500
        },
        condition_on_previous_text=False,
        initial_prompt=(
            "Jarvis, Arjo, VS Code, GitHub, Python, "
            "FastAPI, Docker, Chrome, Windows, "
            "FloodWatch, VisionDrive, PowerShell, "
            "machine learning, terminal."
        )
    )

    text = " ".join(
        segment.text.strip()
        for segment in segments
    ).strip()

    return text


def listen(duration=6):

    audio = record_audio(duration)

    if np.max(np.abs(audio)) < 0.005:
        return ""

    return transcribe(audio)


if __name__ == "__main__":

    print("\nJARVIS Voice Recognition Test")
    print("Press Ctrl+C to exit.\n")

    try:
        while True:

            input("Press Enter to speak...")

            text = listen()

            if text:
                print(f"You said: {text}\n")
            else:
                print("No speech detected.\n")

    except KeyboardInterrupt:
        print("\nSpeech engine stopped.")
