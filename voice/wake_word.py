from pathlib import Path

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

    def wait_for_wake_word(self, interrupt=None, source=None, gate=None):
        from voice.advanced.audio_stream import AudioStream
        from voice.advanced.wake_word_manager import WakeGate
        owned = source is None
        source = source or AudioStream(self.device)
        gate = gate or WakeGate(self.threshold, 2)
        self.model.reset()
        gate.hits = 0
        try:
            while not (interrupt and interrupt()):
                audio = source.read()
                source.noise.observe(source.data["rms"])
                score = float(max(self.model.predict(audio).values(), default=0))
                source.data["wake_score"] = score
                if gate.accept(score):
                    return True
            return False
        finally:
            if owned:
                source.close()


if __name__ == "__main__":
    WakeWordDetector().wait_for_wake_word()
