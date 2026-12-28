from core import identity as brand
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from . import window_detector,ocr_engine
from .privacy_controller import CFG
from .intent_classifier import normalize


def ask_voice(engine, command, action):
    if action not in ("capture","revisit","plan") or engine.source.stream is None:
        return engine.assistant.ask(command).get("reply","Vision unavailable.")
    from voice.advanced.interruption_manager import StopDetector
    worker = ThreadPoolExecutor(1)
    result = worker.submit(engine.assistant.ask,command)
    detector = None
    interrupted = False
    try:
        detector = StopDetector(dict(engine.cfg["barge_in"],
            stop_phrases=["stop","stopped",brand.NAME.lower()+" stop",brand.NAME.lower()+" stopped",
                          brand.NAME.lower()+" stop screen analysis","stop screen analysis"],
            detection_window_ms=2400))
        detector.begin("")
        while not result.done():
            block = engine.source.read()
            if detector.feed(block,engine.data["rms"],engine.source.noise.threshold):
                interrupted = True
                engine.assistant.ask("stop screen analysis")
                break
    except Exception:
        pass
    finally:
        worker.shutdown(wait=False)
        if detector:
            detector.close()
    return None if interrupted else result.result().get("reply","Vision unavailable.")


def diagnostics(manager):
    return dict(tesseract=bool(ocr_engine.executable()),local="OCR + UI Automation",
                configured=bool(manager.external.configured()),verified=manager.external.destination(),
                timeout=CFG["performance"]["analysis_timeout_seconds"])


def handle(manager,action,text,agent):
    try:
        if action=="clarify":
            return "Do you want a summary of the active window or help with a display setting?"
        if action=="dashboard":
            webbrowser.open("http://127.0.0.1:8765/vision")
            return "Opening Vision."
        if action=="app":
            from .application_analyzer import APPS
            exe = window_detector.active()["exe"]
            return "Foreground application is "+APPS.get(exe.lower(),exe)
        if action=="diagnostics":
            info = diagnostics(manager)
            return f"Local OCR available: {info['tesseract']}. Verified external model: {bool(info['verified'])}."
        if action in ("clear","cancel"):
            return manager.stop(action=="clear")
        if action=="capture" and "refresh" in text.lower():
            action = "refresh"
        scope = {"mode":"primary"} if normalize(text) in (
            "capture primary monitor", "capture my monitor", "summarize my monitor",
            "what is on my monitor") else {"mode":"active_window"}
        return manager.start(action,text[:300],scope=scope,agent=agent).result(timeout=48)
    except TimeoutError:
        manager.stop()
        return "Vision timed out."
    except PermissionError as exc:
        from .capture_diagnostics import reason
        return reason(exc,"identifying application")
    except Exception as exc:
        if isinstance(exc, RuntimeError) and str(exc) == "Busy":
            return "Screen analysis is busy. Wait a moment before retrying."
        from .capture_diagnostics import reason
        return reason(exc,"starting screen analysis")
