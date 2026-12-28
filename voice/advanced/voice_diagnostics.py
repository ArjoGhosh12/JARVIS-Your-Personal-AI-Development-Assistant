import argparse
import sounddevice as sd
from .voice_commands import load, save


def summary(d):
    from core.identity import NAME
    warning = "Clipping detected during calibration. " if d.get("calibration_clipped") else ""
    return (f"{NAME} voice diagnostics. {warning}Microphone {d.get('quality','unknown')}. "
            f"Ambient level {d.get('ambient',0):.4f}. "
            f"Transcription {d.get('latency_ms',0)} milliseconds. "
            f"CPU {d.get('cpu',0)} percent. Memory {d.get('rss_mb',0)} megabytes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", help="numeric input ID or default")
    parser.add_argument("--mode", choices=("balanced", "eco"))
    parser.add_argument("--preview", action=argparse.BooleanOptionalAction)
    parser.add_argument("--stop-hotkey", help="e.g. ctrl+alt+x or off")
    parser.add_argument("--echo-suppression", action=argparse.BooleanOptionalAction)
    args = parser.parse_args()
    cfg = load()
    if args.stop_hotkey:
        cfg["barge_in"]["stop_hotkey"] = "" if args.stop_hotkey == "off" else args.stop_hotkey
    if args.echo_suppression is not None:
        cfg["barge_in"]["echo_suppression"] = args.echo_suppression
    if args.mode:
        cfg["speech_recognition"]["mode"] = args.mode
    if args.preview is not None:
        cfg["speech_recognition"]["streaming_preview"] = args.preview
    if args.device:
        device = None if args.device == "default" else int(args.device)
        sd.check_input_settings(device=device, channels=1, samplerate=16000, dtype="int16")
        cfg["audio"]["input_device"] = device
    if any(value is not None for value in vars(args).values()):
        save(cfg)
        print("Saved. Recognition changes apply at the next voice startup.")
    else:
        print(sd.query_devices())
