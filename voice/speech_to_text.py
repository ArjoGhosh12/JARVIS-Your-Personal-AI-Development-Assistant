import threading
import numpy as np
from voice.advanced.contextual_vocabulary import PROMPT

SAMPLE_RATE = 16000
MODEL_SIZE = "small"
model = None
_lock = threading.Lock()


def load_model(threads=4):
    global model
    with _lock:
        if model is None:
            from faster_whisper import WhisperModel
            model = WhisperModel(MODEL_SIZE, device="cpu", compute_type="int8",
                                 cpu_threads=threads)
    return model


def record_audio(duration=6):
    from voice.advanced.audio_stream import AudioStream
    source = AudioStream()
    try:
        return np.concatenate([source.read() for _ in range(
            max(1, min(750, round(duration/.08))))]).astype(np.float32)/32768
    finally:
        source.close()


def transcribe(audio, beam=5, vocabulary=True, metrics=None):
    segments, _ = load_model().transcribe(
        audio, language="en", beam_size=beam, temperature=0.0,
        vad_filter=True, vad_parameters={"min_silence_duration_ms": 500},
        condition_on_previous_text=False, initial_prompt=PROMPT if vocabulary else None)
    parts = list(segments)
    if metrics is not None:
        metrics.update(avg_logprob=sum(s.avg_logprob for s in parts)/len(parts)
                       if parts else None)
    return " ".join(s.text.strip() for s in parts).strip()


def listen(duration=6):

    audio = record_audio(duration)

    if np.max(np.abs(audio)) < 0.005:
        return ""

    return transcribe(audio)


if __name__ == "__main__":

    from core.identity import NAME
    print("\n"+NAME+" Voice Recognition Test")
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
