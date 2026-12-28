
from core import identity as brand
import sys
import time
import subprocess
import traceback

from pathlib import Path

from desktop.process_manager import ProcessManager


BASE_DIR = Path(__file__).resolve().parent

MAX_VOICE_RESTARTS = 3


def main():

    manager = ProcessManager()

    floating_process = None

    voice_restarts = 0

    try:

        print(f"[{brand.NAME}] Initializing systems...")

        manager.start_all()

        print(f"[{brand.NAME}] Starting floating assistant...")

        floating_process = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(BASE_DIR / "floating_orion.py")
            ],
            cwd=str(BASE_DIR)
        )

        print(f"[{brand.NAME}] All systems initialized.")

        while floating_process.poll() is None:

            voice_process = manager.voice_engine

            if voice_process is None:

                print("[WARNING] Voice engine unavailable.")
                break

            exit_code = voice_process.poll()

            if exit_code is not None:

                print(
                    f"[VOICE] Process exited: {exit_code}"
                )

                # Respect intentional shutdown.
                if exit_code == 0:

                    print("[VOICE] Normal shutdown.")
                    break

                if voice_restarts >= MAX_VOICE_RESTARTS:

                    print("[ERROR] Restart limit reached.")
                    break

                voice_restarts += 1

                print(
                    f"[VOICE] Restarting "
                    f"({voice_restarts}/{MAX_VOICE_RESTARTS})..."
                )

                time.sleep(3)

                manager.start_voice_engine()

            time.sleep(1)

        # Keep the floating interface available
        # if the voice engine stops.
        if floating_process.poll() is None:
            floating_process.wait()

    except KeyboardInterrupt:

        print(f"[{brand.NAME}] Shutting down...")

    except Exception:

        traceback.print_exc()

    finally:

        manager.stop_process(floating_process)

        manager.stop_all()

        print(f"[{brand.NAME}] Shutdown complete.")


if __name__ == "__main__":
    from desktop.session_lock import SessionLock
    owner = SessionLock(r"Local\ArjoOrionSupervisor")
    try:
        if owner.acquired:
            main()
    finally:
        owner.close()
