from pathlib import Path
import hashlib
import math
import numpy as np
from collections import deque
from core.identity import ROOT, WAKE
from voice.advanced.voice_commands import load

import openwakeword

from openwakeword.model import Model


def custom_path(settings):
    return ROOT / settings["custom_model"]


def validate_custom(path):
    if path.suffix.lower()!=".onnx" or not path.is_file():
        raise ValueError("Expected a trained ONNX wake model")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    installed = Path(openwakeword.__file__).parent/"resources"/"models"
    if any(hashlib.sha256(p.read_bytes()).hexdigest()==digest for p in installed.glob("*.onnx")):
        raise ValueError("Bundled models cannot be relabeled as a custom wake phrase")
    model = Model(wakeword_models=[str(path)],inference_framework="onnx")
    for _ in range(25):
        scores = model.predict(np.zeros(1280,dtype=np.int16))
        if len(scores)!=1 or not all(math.isfinite(float(s)) and 0<=float(s)<=1 for s in scores.values()):
            raise ValueError("Expected one wake-word probability")
    model.reset()
    return model,digest


def select(settings):
    if settings["model"]=="custom":
        try:
            path = custom_path(settings)
            if hashlib.sha256(path.read_bytes()).hexdigest()!=settings.get("validated_sha256"):
                raise ValueError("Custom wake model is unvalidated or changed")
            model,digest = validate_custom(path)
            if digest==settings["validated_sha256"]:
                return model,WAKE
        except Exception as exc:
            print("[WAKE] Custom model unavailable:",type(exc).__name__)
    elif settings["model"] != "windows_phrase":
        raise ValueError("Unsupported wake model selection")
    return OrionPhrase(), WAKE


class OrionPhrase:
    """Offline Windows grammar on short, completed utterances from the shared mic."""
    def __init__(self):
        from voice.advanced.interruption_manager import WindowsGrammar
        # Alternate pronunciations of Orion. Keep similar names as competing choices.
        self.accepted = [WAKE,"Hey oh Ryan","Hey uh Ryan","Hey a Ryan"]
        self.grammar = WindowsGrammar(self.accepted + [
            "Hey Ryan","Hey Brian","Hey Iron","Orion","Hey Jarvis","Good morning","hello"])
        self.reset()

    def reset(self):
        self.blocks = deque(maxlen=32)
        self.silence = self.voiced = 0

    def feed(self, block, rms, threshold):
        self.blocks.append(block)
        if rms >= threshold:
            self.voiced += 1
            self.silence = 0
            return False
        if not self.voiced:
            while len(self.blocks)>3:
                self.blocks.popleft()
            return False
        self.silence += 1
        if self.silence < 4:
            return False
        try:
            if not 4 <= self.voiced <= 24 or len(self.blocks)==32:
                return False
            phrase, confidence = self.grammar.recognize(np.concatenate(self.blocks).tobytes())
            return phrase in self.accepted and .80 <= confidence <= 1
        finally:
            self.reset()


class WakeWordDetector:

    def __init__(self, threshold=0.4, device=None):

        self.threshold = threshold
        self.device = device

        self.sample_rate = 16000
        self.block_size = 1280

        print("[WAKE] Initializing wake-word detector...")

        self.model, self.phrase = select(load()["wake_word"])
        print("[WAKE] Loaded", type(self.model).__name__, "for", self.phrase)

    def detect(self, audio, source, gate, interrupt=False, sustained=True):
        if isinstance(self.model, OrionPhrase):
            import time
            hit = self.model.feed(audio, source.data["rms"], source.noise.threshold)
            source.data["wake_score"] = float(hit)
            if hit and time.monotonic() >= gate.until:
                gate.until = time.monotonic() + gate.cooldown
                return True
            return False
        score = float(max(self.model.predict(audio).values(), default=0))
        source.data["wake_score"] = score
        return sustained and gate.accept(score, interrupt)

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
                if self.detect(audio, source, gate):
                    return True
            return False
        finally:
            if owned:
                source.close()

    def close(self):
        if isinstance(self.model, OrionPhrase):
            self.model.grammar.close()


if __name__ == "__main__":
    WakeWordDetector().wait_for_wake_word()
