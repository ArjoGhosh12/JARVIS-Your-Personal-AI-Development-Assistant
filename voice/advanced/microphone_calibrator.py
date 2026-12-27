from collections import deque
from statistics import median


class Calibration:
    def __init__(self):
        self.samples = deque(maxlen=125)
        self.floor = .002

    @property
    def threshold(self):
        return min(.08, max(.004, self.floor * 2.8))

    def observe(self, rms, force=False):
        if force or rms < self.threshold:
            self.samples.append(rms)
            self.floor = median(self.samples)
