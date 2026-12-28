from core import identity as brand
import sys
import time
import subprocess
from pathlib import Path
import webview
from desktop.process_manager import ProcessManager, BASE_URL
from desktop.session_lock import SessionLock

BASE_DIR = Path(__file__).resolve().parent

def main():
    lock = SessionLock(r"Local\ArjoOrionDashboard")
    if not lock.acquired:
        lock.close()
        return
    try:
        manager = ProcessManager()
        if not manager.backend_ready():
            logs = BASE_DIR / "logs"
            logs.mkdir(exist_ok=True)
            with (logs / "island.log").open("a", encoding="utf-8") as log:
                subprocess.Popen([sys.executable, "-u", str(BASE_DIR / "start_island.py")],
                                 cwd=str(BASE_DIR), stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            deadline = time.monotonic() + 45
            while not manager.backend_ready():
                if time.monotonic() >= deadline:
                    raise RuntimeError("Backend unavailable. See logs/island.log.")
                time.sleep(0.5)
        webview.create_window(brand.TITLE, BASE_URL,
                              width=1280, height=850, min_size=(850, 600),
                              background_color="#02080e")
        webview.start(gui="edgechromium", debug=False, icon=str(brand.ICON))
    finally:
        lock.close()

if __name__ == "__main__":
    main()
