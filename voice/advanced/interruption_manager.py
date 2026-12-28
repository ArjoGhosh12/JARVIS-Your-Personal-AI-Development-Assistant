"""Playback-only phrase recognition on the existing 16 kHz microphone reader."""
from core import identity as brand
from collections import deque
from pathlib import Path
import math
import os
import re
import time
import numpy as np
from voice.speech_formatter import format_for_speech


def words(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("\u2019", "")))


def allowed(cfg, text):
    barge = cfg["barge_in"]
    return (barge["enabled"] and cfg["speech"]["interruptible"]
            and barge["listen_during_playback"]
            and not (barge["require_wake_word"] and brand.NAME.lower() in words(text).split()))


class WindowsGrammar:
    """Feed only finite PCM streams. Never attach SAPI to an input device."""
    def __init__(self, phrases):
        import clr
        assembly = Path(os.environ["WINDIR"])/"Microsoft.NET/assembly/GAC_MSIL/System.Speech"
        clr.AddReference(str(next(assembly.glob("*/System.Speech.dll"))))
        from System import Array, Byte, String
        from System.IO import MemoryStream
        from System.Speech.AudioFormat import SpeechAudioFormatInfo, AudioBitsPerSample, AudioChannel
        from System.Speech.Recognition import SpeechRecognitionEngine, Choices, GrammarBuilder, Grammar
        self.stream = lambda pcm: MemoryStream(Array[Byte](pcm))
        self.fmt = SpeechAudioFormatInfo(16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono)
        info = next(r for r in SpeechRecognitionEngine.InstalledRecognizers()
                    if r.Culture.Name == "en-US")
        self.engine = SpeechRecognitionEngine(info.Id)
        try:
            builder = GrammarBuilder()
            builder.Culture = info.Culture
            # Give the grammar competing hypotheses for common false positives.
            alternatives = ["stopwatch", "stopping", "waiting", "weightless",
                            "bus stop", "don't stop", "please stop", "stop listening"]
            builder.Append(Choices(Array[String](list(dict.fromkeys(phrases + alternatives)))))
            self.engine.LoadGrammar(Grammar(builder))
        except Exception:
            self.close()
            raise

    def recognize(self, pcm):
        # Padding supplies endpoint silence without waiting for it on the mic.
        stream = self.stream(bytes(3840) + pcm + bytes(12800))
        try:
            self.engine.SetInputToAudioStream(stream, self.fmt)
            result = self.engine.Recognize()
            return (result.Text, float(result.Confidence)) if result else ("", 0.)
        finally:
            self.engine.SetInputToNull()
            stream.Dispose()

    def close(self):
        self.engine.Dispose()


class StopDetector:
    def __init__(self, settings, grammar=WindowsGrammar):
        self.cfg = settings
        self.phrases = {words(p) for p in settings["stop_phrases"]}
        self.grammar = grammar(settings["stop_phrases"])
        self.ring = deque(maxlen=math.ceil(settings["detection_window_ms"]/80))
        self.cooldown = 0
        self.begin("")

    def begin(self, response):
        self.reference = " " + words(format_for_speech(response)) + " "
        self.response_tokens = self.reference.split()
        self.elapsed = None
        self.cooldown = 0
        self.levels = deque(maxlen=24)
        self.last_probe = 0
        self.ring.clear()
        self.voiced = 0

    def playback_position(self, started_at, captured):
        # Approximate spoken position, allowing for startup and variable pace.
        # This is a lexical echo guard, not acoustic echo cancellation.
        if started_at is None:
            self.reference = ""
            return
        self.elapsed = max(0, captured - started_at)
        tokens = self.response_tokens
        self.reference = " " + " ".join(tokens[max(0, int(self.elapsed*1.6)-5):
                                               int(self.elapsed*4)+5]) + " "

    def matches(self, text, confidence):
        phrase = words(text)
        if phrase not in self.phrases or not self.cfg["minimum_confidence"] <= confidence <= 1:
            return False
        if self.cfg["echo_suppression"]:
            # Suppress subphrases too, e.g. "stop" in "stop speaking".
            for target in self.phrases:
                if (" " + target + " " in self.reference and
                        (" " + target + " " in " " + phrase + " " or
                         " " + phrase + " " in " " + target + " ")):
                    return False
        return True

    def feed(self, block, rms, threshold):
        if time.monotonic() < self.cooldown:
            return False
        self.ring.append(block)
        # Track steady speaker bleed. A nearby voice can rise above it even
        # when the room never falls below the calibrated silence threshold.
        # Exclude the current second so a multiword command cannot raise its
        # own detection threshold.
        if self.cfg["echo_suppression"] and len(self.levels) == self.levels.maxlen:
            threshold = max(threshold, sorted(list(self.levels)[:12])[3]*1.45)
        self.levels.append(rms)
        active = rms >= threshold
        if active:
            self.voiced += 80
        # Probe ongoing speech with synthetic endpoint silence as well as
        # natural endpoints. Skip flat DC / constant-level input.
        if not self.voiced:
            return False
        duration = self.voiced
        if active:
            if duration < 320 or duration-self.last_probe < 160 or np.ptp(block) == 0:
                return False
            self.last_probe = duration
        else:
            self.voiced = self.last_probe = 0
        if duration < self.cfg["minimum_speech_duration_ms"]:
            return False
        samples = np.concatenate(list(self.ring)[-(duration//80+2):])
        peaks = np.flatnonzero(np.abs(samples.astype(np.int32)) > max(450, threshold*65536))
        if not peaks.size:
            return False
        start = max(0, peaks[0]-1280)
        end = peaks[-1]+801
        result = self.grammar.recognize(samples[start:end].tobytes())
        if self.matches(*result):
            self.cooldown = time.monotonic()+self.cfg["cooldown_ms"]/1000
            self.ring.clear()
            return True
        return False

    def close(self):
        self.ring.clear()
        self.grammar.close()
