"""One reader on the voice thread. PortAudio only copies to a dropping ring."""
import time
from collections import deque
import sounddevice as sd
from .audio_processor import levels
from .microphone_calibrator import Calibration


class AudioStream:
    def __init__(self, device=None, metrics=None):
        self.device = device
        self.data = metrics if metrics is not None else {}
        self.stream = None
        self.frames = deque(maxlen=16)
        self.noise = Calibration()

    def open(self):
        self.close()
        self.noise = Calibration()
        info = sd.query_devices(self.device, "input")
        ring = self.frames = deque(maxlen=16)

        def callback(data, count, timing, status):
            ring.append((data[:, 0].copy(), bool(status) or len(ring) == ring.maxlen))

        self.stream = sd.InputStream(device=self.device, samplerate=16000,
                                     channels=1, dtype="int16", blocksize=1280,
                                     callback=callback)
        self.stream.start()
        self.data.update(device=info["name"], available=True)
        self.check = time.monotonic() + 4

    def read(self):
        if self.stream is None:
            self.open()
        end = time.monotonic() + 1
        while not self.frames:
            if not self.stream.active or time.monotonic() >= end:
                raise OSError("Microphone stalled")
            time.sleep(.005)
        if not self.stream.active:
            raise OSError("Input changed")
        if time.monotonic() > self.check:
            self.check = time.monotonic() + 4
            if sd.query_devices(self.device, "input")["name"] != self.data["device"]:
                raise OSError("Device changed")
        block, error = self.frames.popleft()
        if error and self.data.get("state") in ("LISTENING", "SPEECH DETECTED"):
            raise OSError("Audio discontinuity")
        rms, peak, clipped = levels(block)
        bars = (self.data.get("waveform", []) + [round(rms, 4)])[-37:]
        self.data.update(rms=rms, peak=peak, clipping=clipped, waveform=bars,
                         ambient=self.noise.floor, threshold=self.noise.threshold,
                         quality="clipping" if clipped else "silent" if peak < .0001
                         else "noisy" if self.noise.floor > .02 else "ok")
        return block

    def calibrate(self, seconds):
        self.noise = Calibration()
        self.data.update(calibration_peak=0, calibration_clipped=False)
        self.frames.clear()
        for _ in range(round(seconds / .08)):
            self.read()
            self.noise.observe(self.data["rms"], True)
            self.data["calibration_peak"] = max(self.data["calibration_peak"], self.data.get("peak", 0))
            self.data["calibration_clipped"] |= self.data.get("clipping", False)
        self.data.update(ambient=self.noise.floor, threshold=self.noise.threshold)

    def close(self):
        stream, self.stream = self.stream, None
        self.frames.clear()
        self.data.update(available=False, waveform=[], active=False, rms=0, peak=0)
        if stream is not None:
            try:
                stream.close()
            except sd.PortAudioError:
                pass
