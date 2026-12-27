from voice.advanced.audio_stream import AudioStream
from voice.advanced.voice_activity_detector import record


class AudioRecorder:

    def __init__(
        self,
        sample_rate=16000,
        threshold=0.011,
        silence_duration=1.1,
        max_duration=20,
        speech_timeout=8
    ):
        self.sample_rate = sample_rate
        self.threshold = threshold
        self.silence_duration = silence_duration
        self.max_duration = max_duration
        self.speech_timeout = speech_timeout
        self.block_size = 1024

    def record(self, source=None, preview=None, preroll=.5):
        owned = source is None
        source = source or AudioStream()
        try:
            return record(source, self.speech_timeout, self.silence_duration,
                          self.max_duration, preroll, preview, self.threshold)
        finally:
            if owned:
                source.close()


if __name__ == "__main__":

    recorder = AudioRecorder()

    audio = recorder.record()

    if audio is not None:
        print(
            f"Recorded {len(audio) / 16000:.2f} seconds."
        )
