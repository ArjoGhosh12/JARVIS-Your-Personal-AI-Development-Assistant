"""Windows-only, in-memory synthetic latency probe. No physical audio I/O."""
import statistics
import threading
import time
from unittest.mock import AsyncMock, patch

import numpy as np
from .interruption_manager import StopDetector
from .speech_controller import SpeechController
from .voice_commands import load
from voice.text_to_speech import TextToSpeech


def synthesize_stop(fmt):
    # WindowsGrammar has already loaded the local System.Speech assembly.
    from System.Speech.Synthesis import SpeechSynthesizer
    from System.IO import MemoryStream
    synth = SpeechSynthesizer()
    stream = MemoryStream()
    try:
        synth.SetOutputToAudioStream(stream, fmt)
        synth.Speak("stop")
        synth.SetOutputToNull()
        pcm = np.frombuffer(bytes(stream.ToArray()), np.int16)
        onset = int(np.flatnonzero(np.abs(pcm.astype(np.int32)) > 450)[0])
        return np.pad(pcm, (1280, 0))[onset:]
    finally:
        synth.Dispose()
        stream.Dispose()


def main():
    detector = StopDetector(load()["barge_in"])
    engine = TextToSpeech()
    engine.generate_audio = AsyncMock()
    controller = SpeechController(engine, {})
    started = threading.Event()
    stops, samples = [], []
    try:
        audio = synthesize_stop(detector.grammar.fmt)
        with patch("voice.text_to_speech.pygame") as pygame:
            music = pygame.mixer.music
            music.play.side_effect = started.set
            music.get_busy.return_value = True
            music.stop.side_effect = lambda: stops.append(time.perf_counter())
            for offset in range(0, 80, 10):
                time.sleep(max(0, detector.cooldown-time.monotonic()+.01))
                started.clear()
                job = controller.submit("Here is the forecast")
                if not started.wait(2):
                    raise RuntimeError("Mock playback did not start")
                pcm = np.pad(audio, (offset*16, 3000))
                detector.begin("Here is the forecast")
                start = time.perf_counter()
                for j in range(0, len(pcm)-1280, 1280):
                    block = pcm[j:j+1280]
                    time.sleep(max(0, start+(j+1280)/16000-time.perf_counter()))
                    rms = float(np.sqrt(np.mean((block.astype(float)/32768)**2)))
                    if detector.feed(block, rms, .004):
                        controller.stop(job.token)
                        job.result(2)
                        samples.append(round(1000*(stops[-1]-start)-80-offset, 1))
                        break
                else:
                    print("Miss at offset", offset)
                    controller.stop(job.token)
                    job.result(2)
    finally:
        controller.close()
        detector.close()
    print("Synthetic onset to mock mixer stop (ms):", samples)
    if samples:
        print("Median (ms):", statistics.median(samples))
    if len(samples) != 8:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
