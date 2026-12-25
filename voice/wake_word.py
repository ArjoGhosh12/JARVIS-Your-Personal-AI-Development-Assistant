
import queue
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
import openwakeword

from openwakeword.model import Model
from openwakeword.utils import download_models


class WakeWordDetector:

    def __init__(self, threshold=0.4, device=None):

        self.threshold = threshold
        self.device = device

        self.sample_rate = 16000
        self.block_size = 1280

        print("[WAKE] Initializing wake-word detector...")

        self.ensure_models()

        self.model = Model(
            wakeword_models=["hey_jarvis"],
            inference_framework="onnx"
        )

        print("[WAKE] Wake-word detector ready.")

    # ======================================================
    # MODEL VERIFICATION
    # ======================================================

    def ensure_models(self):

        model_dir = (
            Path(openwakeword.__file__).parent
            / "resources"
            / "models"
        )

        required_models = [
            "hey_jarvis_v0.1.onnx",
            "embedding_model.onnx",
            "melspectrogram.onnx"
        ]

        missing = [
            name for name in required_models
            if not (model_dir / name).is_file()
        ]

        if missing:

            print("[WAKE] Missing models:", missing)
            print("[WAKE] Downloading required models...")

            download_models()

        missing = [
            name for name in required_models
            if not (model_dir / name).is_file()
        ]

        if missing:

            raise FileNotFoundError(
                f"Wake-word models still missing: {missing}"
            )

        print("[WAKE] All required models available.")

    # ======================================================
    # WAKE-WORD DETECTION
    # ======================================================

    def wait_for_wake_word(self, interrupt=None):

        audio_queue = queue.Queue(maxsize=20)

        self.model.reset()

        def callback(indata, frames, time_info, status):

            if status:
                print(f"[MIC] {status}")

            try:

                audio_queue.put_nowait(
                    indata.copy().flatten()
                )

            except queue.Full:

                pass

        print("[WAKE] Waiting for 'Hey Jarvis'...")

        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=self.block_size,
            device=self.device,
            callback=callback
        ):

            last_report = 0.0
            while True:

                try:

                    if interrupt and interrupt():
                        return False
                    audio = audio_queue.get(timeout=0.25 if interrupt else 5)

                except queue.Empty:

                    if interrupt:
                        continue
                    print("[WAKE] No microphone data received.")
                    continue

                predictions = self.model.predict(audio)

                confidence = max(
                    predictions.values(),
                    default=0.0
                )

                rms = np.sqrt(
                    np.mean(
                        audio.astype(np.float32) ** 2
                    )
                )

                if time.monotonic() - last_report >= 5:
                    print(f"[WAKE] Confidence: {confidence:.3f} | MIC: {rms:.1f}", flush=True)
                    last_report = time.monotonic()

                if confidence >= self.threshold:

                    print("\n[WAKE] Hey Jarvis detected!")

                    return True


# ==========================================================
# INDEPENDENT TEST
# ==========================================================

if __name__ == "__main__":

    detector = WakeWordDetector(
        threshold=0.4
    )

    detector.wait_for_wake_word()
