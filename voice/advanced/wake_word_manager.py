import time


class WakeGate:
    def __init__(self, threshold, cooldown):
        self.threshold = threshold
        self.cooldown = cooldown
        self.until = self.hits = 0

    def accept(self, score, interrupt=False):
        now = time.monotonic()
        limit = max(.8, self.threshold) if interrupt else self.threshold
        self.hits = self.hits + 1 if now >= self.until and score >= limit else 0
        if self.hits >= 2:
            self.hits = 0
            self.until = now + self.cooldown
            return True
        return False
