from core import identity as brand
import sys
import time
import subprocess
import traceback
from pathlib import Path
from desktop.process_manager import ProcessManager
from desktop.session_lock import SessionLock
from core.hud_client import hud

BASE_DIR = Path(__file__).resolve().parent
QT_PYTHON = Path.home() / "miniconda3/envs/orion/python.exe"
MAX_RESTARTS = 3

def main():
    lock = SessionLock(r"Local\ArjoOrionSupervisor")
    if not lock.acquired:
        lock.close()
        print(f"[{brand.NAME}] Already running.")
        return
    manager = ProcessManager()
    island = None
    owns = False
    retries = 0
    monitor = True
    try:
        if Path(sys.executable).resolve() != QT_PYTHON.resolve():
            raise RuntimeError("Use the Conda orion interpreter.")
        subprocess.run([sys.executable, "-c",
                        "from PySide6.QtWidgets import QApplication"], check=True)
        if manager.backend_ready():
            raise RuntimeError(f"An unmanaged backend is running. Close old {brand.NAME} processes first.")
        owns = True
        while True:
            manager.start_backend(supervised=True)
            hud.status("INITIALIZING", "Starting voice engine...")
            manager.start_voice_engine()
            island = subprocess.Popen([sys.executable, "-u", str(BASE_DIR / "dynamic_island.py")],
                                      cwd=str(BASE_DIR))
            retries, monitor = 0, True
            while island.poll() is None:
                code = manager.backend.poll()
                if code == 75:
                    # Only recycle processes owned by this supervisor.
                    manager.stop_process(island)
                    island = None
                    manager.stop_all()
                    break
                if code is not None:
                    raise RuntimeError("Backend exited unexpectedly.")
                voice = manager.voice_engine
                if monitor and voice is not None and voice.poll() is not None:
                    code = voice.returncode
                    print(f"[VOICE] Exit code: {code}", flush=True)
                    if code == 0:
                        hud.status("OFFLINE", "Voice engine shut down.")
                        return
                    if retries >= MAX_RESTARTS:
                        hud.status("OFFLINE", "Voice failed. Check logs/island.log.")
                        monitor = False
                    else:
                        retries += 1
                        hud.status("INITIALIZING", f"Restarting voice ({retries}/{MAX_RESTARTS})")
                        time.sleep(3)
                        if island.poll() is None:
                            manager.start_voice_engine()
                time.sleep(0.5)
            else:
                return
    except Exception:
        traceback.print_exc()
    finally:
        if island is not None:
            manager.stop_process(island)
        if owns:
            manager.stop_all()
        lock.close()

if __name__ == "__main__":
    main()
