"""Offline evaluation of a candidate model on user-provided PCM recordings."""
import argparse
import wave
import numpy as np
from .advanced.voice_commands import load
from .advanced.wake_word_manager import WakeGate
from .wake_word import custom_path,validate_custom


def detects(model,filename,threshold):
    model.reset()
    gate = WakeGate(threshold,2)
    with wave.open(filename,"rb") as audio:
        if (audio.getnchannels(),audio.getframerate(),audio.getsampwidth())!=(1,16000,2):
            raise ValueError("Expected mono 16 kHz 16-bit PCM WAV")
        if audio.getnframes()<16000:
            raise ValueError("Provide at least one second of audio")
        while block:=audio.readframes(1280):
            samples = np.frombuffer(block.ljust(2560,b"\0"),dtype="<i2")
            if gate.accept(float(max(model.predict(samples).values()))):
                return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positive",nargs="+",required=True)
    parser.add_argument("--negative",nargs="+",required=True)
    args = parser.parse_args()
    settings = load()["wake_word"]
    model,digest = validate_custom(custom_path(settings))
    for expected,files in ((True,args.positive),(False,args.negative)):
        for filename in files:
            if detects(model,filename,settings["confidence_threshold"])!=expected:
                raise SystemExit("Validation failed on "+filename)
    print("Supplied clips passed. validated_sha256 =",digest)


if __name__=="__main__":
    main()
