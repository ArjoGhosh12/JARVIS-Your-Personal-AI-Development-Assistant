from concurrent.futures import Future
from queue import Empty, Queue
from threading import Thread, Lock
import time
import psutil
from voice.speech_to_text import transcribe


class Transcriber:
    def __init__(self, data, options, infer=transcribe):
        self.data, self.options, self.infer = data, options, infer
        self.jobs = Queue(1)
        self.lock = Lock()
        self.epoch = 0
        self.busy = False
        self.closed = False
        self.resume = 0
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def reset(self):
        with self.lock:
            self.epoch += 1
            self.data["preview"] = ""

    def preview(self, audio):
        with self.lock:
            if (self.closed or self.busy or not self.options["streaming_preview"]
                    or time.monotonic() < self.resume or psutil.cpu_percent() > 75):
                return False
            self.busy = True
            self.jobs.put_nowait((self.epoch, audio, None))
            return True

    def final(self, audio):
        self.reset()
        result = Future()
        with self.lock:
            if self.closed:
                raise RuntimeError("Transcriber closed")
            # There is one final producer. Drop a queued draft before dispatch.
            try:
                queued = self.jobs.get_nowait()
            except Empty:
                pass
            else:
                if queued[2] is not None:
                    self.jobs.put_nowait(queued)
                    raise RuntimeError("Final transcription already queued")
            self.jobs.put_nowait((self.epoch, audio, result))
            self.busy = True
        return result.result(timeout=90)

    def run(self):
        while True:
            try:
                job = self.jobs.get(timeout=.25)
            except Empty:
                if self.closed:
                    return
                continue
            if job is None:
                return
            epoch, audio, result = job
            start = time.monotonic()
            try:
                text = self.infer(audio, self.options["beam_size"] if result else 1,
                                  self.options["contextual_vocabulary"],
                                  self.data if result else None)
                elapsed = time.monotonic()-start
                with self.lock:
                    if result:
                        self.data["latency_ms"] = round(elapsed*1000)
                        result.set_result(text)
                    elif self.epoch == epoch:
                        self.data["preview"] = text[-180:]
                    if elapsed > (3 if result else 1):
                        self.resume = time.monotonic()+60
            except Exception as exc:
                if result:
                    result.set_exception(exc)
            finally:
                with self.lock:
                    self.busy = not self.jobs.empty()
                del audio, job, result

    def close(self):
        with self.lock:
            self.closed = True
        self.thread.join(5)
