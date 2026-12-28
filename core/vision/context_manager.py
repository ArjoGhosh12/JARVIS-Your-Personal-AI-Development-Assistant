import threading
import time
from .privacy_controller import CFG


class Context:
    def __init__(self):
        self.value = None
        self.timer = None
        self.lock = threading.RLock()

    def clear(self, expected=None):
        with self.lock:
            if expected is None or self.value is expected:
                self.value = None
                if self.timer:
                    self.timer.cancel()
                    self.timer = None

    def put(self, value):
        with self.lock:
            self.clear()
            if CFG["screen_context"]["enabled"]:
                self.value = value
                lifetime = min(300,CFG["screen_context"]["maximum_context_age_seconds"])
                self.timer = threading.Timer(max(0,lifetime-(time.time()-value.timestamp)),
                                             self.clear,(value,))
                self.timer.daemon = True
                self.timer.start()
