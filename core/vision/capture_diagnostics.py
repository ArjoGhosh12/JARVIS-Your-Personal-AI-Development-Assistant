"""Structured vision telemetry. Never serialize a title, prompt, OCR or exception text."""
from contextlib import contextmanager
import json
import os
import platform
import re
import time


class VisionError(RuntimeError):
    """Only fixed, developer-authored explanations are safe to speak."""


def failure_fields(exc):
    fields = {}
    while exc is not None:
        fields["exception"] = getattr(exc, "worker_exception", type(exc).__name__)
        for attr in ("winerror", "errno", "hresult", "returncode"):
            code = getattr(exc, attr, None)
            if isinstance(code, int):
                fields[attr] = code
        if isinstance(exc, ModuleNotFoundError) and exc.name in (
                "win32gui","win32api","win32process","psutil","pywinauto","mss","PIL"):
            fields["dependency"] = exc.name
        exc = exc.__cause__
    return fields


@contextmanager
def stage(name):
    start = time.monotonic()
    event = dict(stage=name, status="ok")
    try:
        yield
    except Exception as exc:
        if not hasattr(exc, "vision_stage"):
            exc.vision_stage = name
        event.update(status="failed", **failure_fields(exc))
        raise
    finally:
        event["elapsed_ms"] = round(1000 * (time.monotonic() - start))
        print("[VISION] " + json.dumps(event), flush=True)


def initialize():
    with stage("VISION_INITIALIZATION"):
        with stage("PLATFORM_DETECTION"):
            if os.name != "nt" and platform.system() != "Windows":
                raise VisionError("Native Windows is required for window capture.")
        with stage("WINDOWS_API_INITIALIZATION"):
            import ctypes
            import win32api, win32gui, win32process, psutil, mss
            ctypes.WinDLL("user32")
            ctypes.WinDLL("dwmapi")
            psutil.Process().create_time()
            if not win32api.EnumDisplayMonitors():
                raise VisionError("Windows reported no connected displays.")


def reason(exc, stage):
    if isinstance(exc, PermissionError) and exc.errno is None and re.fullmatch(
            r"[a-zA-Z .,-]{3,110}", str(exc)):
        return str(exc)
    label = getattr(exc, "vision_stage", stage).replace("_", " ").lower()
    fields = failure_fields(exc)
    detail = ", ".join(str(value) if key == "exception" else f"{key} {value}"
                       for key,value in fields.items())
    if isinstance(exc, VisionError):
        return f"{exc} ({detail})"
    if isinstance(exc, TimeoutError):
        return "Analysis timed out during " + label
    return f"{label.capitalize()} failed ({detail})."
