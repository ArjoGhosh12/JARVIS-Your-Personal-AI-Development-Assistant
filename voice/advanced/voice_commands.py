from core import identity as brand
import json
from datetime import datetime
import os
import re
import tempfile
from pathlib import Path

PATH = Path(__file__).resolve().parents[2]/"config"/"voice_settings.json"


def validate(cfg):
    barge = cfg["barge_in"]
    barge.setdefault("stop_hotkey", "")
    barge.setdefault("minimum_confidence", .84)
    phrases = barge["stop_phrases"]
    if (not isinstance(phrases, list) or not 1 <= len(phrases) <= 32
            or any(not isinstance(x, str) or not re.fullmatch(r"[A-Za-z][A-Za-z ']{0,47}", x)
                   for x in phrases)):
        raise ValueError("stop_phrases")
    shortcut = barge["stop_hotkey"]
    if not isinstance(shortcut, str) or (shortcut and (
            not re.fullmatch(r"(?:ctrl|alt|shift|windows)(?:\+(?:ctrl|alt|shift|windows))*\+[a-z0-9]", shortcut)
            or set(shortcut.split("+")) in ({"ctrl","shift","y"}, {"ctrl","shift","n"}))):
        raise ValueError("stop_hotkey")
    for section, fields in {
        "audio": {"calibration_seconds": (1, 10), "pre_buffer_seconds": (.16, 2)},
        "wake_word": {"confidence_threshold": (.1, 1), "cooldown_seconds": (.5, 15)},
        "vad": {"speech_timeout_seconds": (1, 60), "silence_duration_seconds": (.6, 5),
                "maximum_recording_seconds": (5, 90)},
        "conversation": {"follow_up_timeout_seconds": (1, 90), "maximum_context_turns": (1, 20)},
        "speech_recognition": {"cpu_threads": (1, 8), "beam_size": (1, 8)},
        "telemetry": {"maximum_updates_per_second": (1, 15)},
        "barge_in": {"minimum_speech_duration_ms": (80, 1000),
                     "detection_window_ms": (480, 2400), "cooldown_ms": (0, 5000),
                     "minimum_confidence": (.5, 1)}
    }.items():
        for key, (low, high) in fields.items():
            value = cfg[section][key]
            if type(value) not in (int, float) or not low <= value <= high:
                raise ValueError(key)
            if key in ("beam_size", "cpu_threads", "maximum_context_turns") and type(value) != int:
                raise ValueError(key)
    for section, keys in {"audio": ["automatic_calibration"], "conversation": ["continuous_mode"],
                          "speech_recognition": ["streaming_preview", "contextual_vocabulary"],
                          "speech": ["offline_fallback", "interruptible"],
                          "telemetry": ["enabled", "waveform_enabled"],
                          "barge_in": ["enabled", "listen_during_playback", "require_wake_word",
                                       "echo_suppression", "resume_listening_after_interrupt",
                                       "spoken_acknowledgement"]}.items():
        for key in keys:
            if type(cfg[section][key]) != bool:
                raise ValueError(key)
    if barge["minimum_speech_duration_ms"] > barge["detection_window_ms"]:
        raise ValueError("detection_window_ms")
    device = cfg["audio"]["input_device"]
    if device is not None and (type(device) != int or device < 0):
        raise ValueError("input_device")
    speech = cfg["speech"]
    if not re.fullmatch(r"[a-z]{2}-[A-Za-z]{2,4}-[A-Za-z0-9:-]+Neural", speech["voice"]):
        raise ValueError("voice")
    if not re.fullmatch(r"[+-][0-9]{1,3}Hz", speech["pitch"]):
        raise ValueError("pitch")
    if not re.fullmatch(r"[+-][0-9]{1,3}%", speech["volume"]):
        raise ValueError("volume")
    rate = speech["rate"]
    if not re.fullmatch(r"[+-][0-9]{1,2}%", rate) or abs(int(rate[:-1])) > 50:
        raise ValueError("rate")
    if cfg["speech_recognition"].get("mode","balanced") not in ("balanced","eco"):
        raise ValueError("mode")
    return cfg


def load():
    return validate(json.loads(PATH.read_text(encoding="utf-8-sig")))


def save(cfg):
    validate(cfg)
    with tempfile.NamedTemporaryFile("w", dir=PATH.parent, delete=False) as f:
        tmp = Path(f.name)
        json.dump(cfg, f, indent=4)
    try:
        os.replace(tmp, PATH)
    finally:
        tmp.unlink(missing_ok=True)


def clean(command):
    return re.sub(brand.PREFIX, "", " ".join(command.lower().split()).rstrip(".!?"))


def local(cmd, app):
    intro = brand.introduction(cmd)
    if intro:
        return intro
    if re.fullmatch(
            r"(?:please )?(?:(?:can|could|would) you )?"
            r"(?:(?:what(?: is|'s)?|tell me|give me) (?:the )?)?"
            r"(?:current |local )?time(?: is it)?(?: right now| now)?(?: please)?",
            cmd.replace("\u2019", "'")):
        clock = datetime.now().astimezone().strftime("%I:%M %p").lstrip("0")
        return f"The local time is {clock}, sir."
    if cmd == "stop speaking":
        app.controller.stop()
        return ""
    if cmd == "calibrate my microphone":
        app.status("INITIALIZING", "Calibrating microphone. Please stay quiet.")
        app.source.calibrate(app.cfg["audio"]["calibration_seconds"])
        return "Microphone calibrated."
    if cmd in ("check my microphone", "show voice diagnostics"):
        from .voice_diagnostics import summary
        return summary(app.data)
    if cmd in ("speak slower", "speak faster"):
        rate = int(app.engine.rate[:-1]) + (5 if cmd.endswith("faster") else -5)
        section, key, value = "speech", "rate", f"{max(-50,min(50,rate)):+d}%"
    elif cmd in ("enable continuous conversation", "disable continuous conversation"):
        section, key, value = "conversation", "continuous_mode", cmd.startswith("enable")
    elif cmd in ("enable interruption mode", "disable interruption mode"):
        section, key, value = "barge_in", "enabled", cmd.startswith("enable")
    else:
        return None
    cfg = load()
    cfg[section][key] = value
    save(cfg)
    app.cfg[section][key] = value
    app.engine.rate = app.cfg["speech"]["rate"]
    return "Voice setting saved."
