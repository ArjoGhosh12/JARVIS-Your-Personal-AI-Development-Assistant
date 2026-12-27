import numpy as np


def levels(block):
    x = block.astype(np.float32) / 32768
    peak = float(np.max(np.abs(x)))
    return float(np.sqrt(np.mean(x*x))), peak, peak >= .999
