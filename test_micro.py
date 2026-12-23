
import sounddevice as sd
import numpy as np

SAMPLE_RATE = 16000

print("\nAvailable audio devices:")
print(sd.query_devices())

device = int(input("\nEnter microphone device ID: "))

print("\nSpeak normally into your microphone.")
print("Press Ctrl+C to stop.\n")


def callback(indata, frames, time_info, status):

    if status:
        print(status)

    audio = indata.astype(np.float32)

    rms = np.sqrt(np.mean(audio ** 2))
    peak = np.max(np.abs(audio))

    dbfs = 20 * np.log10(max(rms, 1e-10))

    bars = int(np.clip((dbfs + 60) / 60, 0, 1) * 40)

    meter = "█" * bars + "░" * (40 - bars)

    print(
        f"\r[{meter}] "
        f"RMS: {rms:.5f} | "
        f"Peak: {peak:.5f} | "
        f"dBFS: {dbfs:.1f}",
        end="",
        flush=True
    )


try:
    with sd.InputStream(
        device=device,
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=1280,
        callback=callback
    ):
        while True:
            sd.sleep(100)

except KeyboardInterrupt:
    print("\nMicrophone test completed.")

import sounddevice as sd
import numpy as np

SAMPLE_RATE = 16000

print("\nAvailable audio devices:")
print(sd.query_devices())

device = int(input("\nEnter microphone device ID: "))

print("\nSpeak normally into your microphone.")
print("Press Ctrl+C to stop.\n")


def callback(indata, frames, time_info, status):

    if status:
        print(status)

    audio = indata.astype(np.float32)

    rms = np.sqrt(np.mean(audio ** 2))
    peak = np.max(np.abs(audio))

    dbfs = 20 * np.log10(max(rms, 1e-10))

    bars = int(np.clip((dbfs + 60) / 60, 0, 1) * 40)

    meter = "█" * bars + "░" * (40 - bars)

    print(
        f"\r[{meter}] "
        f"RMS: {rms:.5f} | "
        f"Peak: {peak:.5f} | "
        f"dBFS: {dbfs:.1f}",
        end="",
        flush=True
    )


try:
    with sd.InputStream(
        device=device,
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=1280,
        callback=callback
    ):
        while True:
            sd.sleep(100)

except KeyboardInterrupt:
    print("\nMicrophone test completed.")
