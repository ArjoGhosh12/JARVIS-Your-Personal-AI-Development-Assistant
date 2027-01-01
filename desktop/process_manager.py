
from core import identity as brand
import subprocess
import sys
import time
import requests

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

BASE_URL = "http://127.0.0.1:8765"


class ProcessManager:

    def __init__(self):

        self.backend = None
        self.voice_engine = None

    def backend_ready(self):

        try:

            response = requests.get(
                f"{BASE_URL}/hud/state",
                timeout=1
            )

            return response.status_code == 200

        except requests.RequestException:

            return False

    def start_backend(self, *, supervised=False):

        if self.backend_ready():

            print("Backend already running.")
            return

        print(f"Starting {brand.NAME} backend...")

        self.backend = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(BASE_DIR / "orion.py"),
                *(["--island-supervised"] if supervised else [])
            ],
            cwd=str(BASE_DIR)
        )

        deadline = time.monotonic() + 30

        while time.monotonic() < deadline:

            if self.backend.poll() is not None:

                raise RuntimeError(
                    "Backend terminated unexpectedly."
                )

            if self.backend_ready():

                print("Backend operational.")
                return

            time.sleep(0.5)

        raise RuntimeError(
            "Backend startup timed out."
        )

    def start_voice_engine(self):

        if (
            self.voice_engine is not None
            and self.voice_engine.poll() is None
        ):
            return

        print("Starting voice engine...")

        self.voice_engine = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(BASE_DIR / "main.py"), "--supervised"
            ],
            stdin=subprocess.PIPE,
            cwd=str(BASE_DIR)
        )

    def start_all(self):

        self.start_backend()
        self.start_voice_engine()

    def stop_process(self, process):

        if process and process.poll() is None:

            process.terminate()

            try:

                process.wait(timeout=5)

            except subprocess.TimeoutExpired:

                process.kill()
                process.wait()

    def stop_voice_engine(self):

        voice = self.voice_engine
        if voice is not None and voice.poll() is None and voice.stdin:
            try:
                voice.stdin.close()  # EOF requests a cooperative shutdown.
                voice.wait(timeout=6)
            except (OSError, subprocess.TimeoutExpired):
                pass
        self.stop_process(voice)

        self.voice_engine = None

        try:

            requests.post(
                f"{BASE_URL}/hud/update",
                json={
                    "status": "OFFLINE",
                    "message": "Voice engine stopped."
                },
                timeout=1
            )

        except requests.RequestException:

            pass

    def stop_all(self):

        print(f"Shutting down {brand.NAME}...")

        self.stop_voice_engine()
        self.stop_process(self.backend)

        self.backend = None

        print(brand.NAME+" systems terminated.")
