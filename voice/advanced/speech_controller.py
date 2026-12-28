from concurrent.futures import Future
from itertools import count
from queue import PriorityQueue, Empty, Full
from threading import Event, Thread, Lock
from uuid import uuid4
from time import monotonic


class Playback(Future):
    """One submission is a complete response, including all synthesis chunks."""
    def __init__(self):
        super().__init__()
        self.token = uuid4().hex
        self.stopped = Event()
        self.terminate = None
        self.started_at = None
        self.requested_at = None
        self.set_running_or_notify_cancel()


class SpeechController:
    def __init__(self, engine, data):
        self.engine, self.data = engine, data
        self.queue = PriorityQueue(8)
        self.sequence = count()
        self.guard = Lock()
        self.closed = False
        self.active = None
        self.cancelled = Event()
        self.worker = Thread(target=self.run, daemon=True)
        self.worker.start()

    def submit(self, text, priority=5, private=False):
        result = Playback()
        with self.guard:
            if not self.closed:
                try:
                    self.queue.put_nowait((priority, next(self.sequence), text, result, private))
                    return result
                except Full:
                    pass
        result.set_result(False)
        return result

    def stop(self, token=None):
        with self.guard:
            job = self.active
            if not job or (token is not None and token != job.token) or job.stopped.is_set():
                return False
            job.requested_at = monotonic()
            job.stopped.set()
            if job.terminate:
                try:
                    job.terminate()
                except Exception as error:
                    print("[STOP] Output stop failed", type(error).__name__)
            print("[STOP] Cancellation requested", job.token[:8], self.data.get("playback"))
            self.data.update(state="INTERRUPTED", playback="stopping", play_id="",
                             message="Playback stopped")
            return True

    def run(self):
        while True:
            _, _, text, job, private = self.queue.get()
            if job is None:
                return
            with self.guard:
                if self.closed:
                    job.stopped.set()
                else:
                    self.active = job
                    self.cancelled = job.stopped
                    self.data.update(play_id=job.token, playback="generating", state="SPEAKING")
            ok = False
            try:
                if not job.stopped.is_set():
                    play = self.engine.speak_private if private else self.engine.speak
                    ok = play(text, job.stopped,
                              lambda *args, owner=job: self.start_playback(owner, *args))
            except Exception as error:
                print("[SPEECH]", type(error).__name__)
            finally:
                with self.guard:
                    self.active = None
                    self.data.update(play_id="", playback="idle")
                    success = bool(ok and not job.stopped.is_set())
                if job.requested_at is not None:
                    print("[STOP] Playback terminated", job.token[:8],
                          "request_to_cleanup_ms=%.1f" % ((monotonic()-job.requested_at)*1000))
                job.set_result(success)
                del text, job

    def start_playback(self, job, mode, start=None, terminate=None):
        # Serialize the last cancellation check with the actual mixer start.
        with self.guard:
            if self.closed or self.active is not job or job.stopped.is_set():
                return False
            if start:
                start()
            job.terminate = terminate
            job.started_at = monotonic()
            self.data["playback"] = mode
            return True

    def close(self):
        pending = []
        with self.guard:
            if self.closed:
                return
            self.closed = True
            if self.active:
                self.active.stopped.set()
            while True:
                try:
                    pending.append(self.queue.get_nowait()[3])
                except Empty:
                    break
            self.queue.put_nowait((0, 0, None, None, False))
        for job in pending:
            job.stopped.set()
            job.set_result(False)
        self.worker.join(5)
