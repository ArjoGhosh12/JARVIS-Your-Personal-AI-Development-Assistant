from collections import deque
import math
import numpy as np


def record(source, timeout, silence, maximum, preroll, preview=None, threshold=None, cancelled=None):
    """80 ms blocks. Require sustained onset, then use a lower release gate."""
    ring = deque(maxlen=max(4, math.ceil(preroll / .08)+3))
    frames = []
    hits = quiet = 0
    data = source.data
    data.update(duration=0, active=False)
    for i in range(math.ceil((timeout + maximum) / .08)):
        if cancelled and cancelled():
            return None
        block = source.read()
        gate = threshold or source.noise.threshold
        rms = data["rms"]
        if not frames:
            ring.append(block)
            hits = hits + 1 if rms >= gate else 0
            if hits < 3:
                source.noise.observe(rms)
                if (i+1)*.08 >= timeout:
                    return None
                continue
            frames.extend(ring)
            data["state"] = "SPEECH DETECTED"
        else:
            frames.append(block)
        quiet = quiet + 1 if rms < gate * .65 else 0
        data.update(active=not quiet, duration=len(frames)*.08)
        if quiet*.08 >= silence:
            data["active"] = False
            return np.concatenate(frames).astype(np.float32) / 32768
        if len(frames)*.08 >= maximum:
            data.update(active=False, truncated=True)
            return None  # Never dispatch a cut-off instruction.
        if preview and not quiet and len(frames) % 32 == 0:
            preview(np.concatenate(frames[-32:]).astype(np.float32) / 32768)
