
import time
import queue
import numpy as np
import sounddevice as sd

from collections import deque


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

    def record(self):

        audio_queue = queue.Queue()
        frames = []

        pre_buffer = deque(
            maxlen=int(
                0.5 * self.sample_rate / self.block_size
            )
        )

        speech_started = False
        last_speech = None
        speech_start_time = None

        def callback(indata, frames, time_info, status):
            audio_queue.put(indata.copy())

        print("Listening for your command...")

        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            blocksize=self.block_size,
            callback=callback
        ):

            start_time = time.monotonic()

            while True:

                now = time.monotonic()

                if not speech_started:
                    if now - start_time > self.speech_timeout:
                        print("No speech detected.")
                        break

                elif now - speech_start_time > self.max_duration:
                    break

                try:
                    block = audio_queue.get(timeout=0.2)
                except queue.Empty:
                    continue

                volume = np.sqrt(np.mean(block ** 2))

                if not speech_started:

                    pre_buffer.append(block)

                    if volume > self.threshold:

                        speech_started = True
                        speech_start_time = now
                        last_speech = now

                        frames.extend(pre_buffer)

                        print("Speech detected...")

                else:

                    frames.append(block)

                    if volume > self.threshold:
                        last_speech = now

                    elif now - last_speech >= self.silence_duration:
                        print("Speech completed.")
                        break

        if not speech_started or not frames:
            return None

        return np.concatenate(frames).flatten()


if __name__ == "__main__":

    recorder = AudioRecorder()

    audio = recorder.record()

    if audio is not None:
        print(
            f"Recorded {len(audio) / 16000:.2f} seconds."
        )
