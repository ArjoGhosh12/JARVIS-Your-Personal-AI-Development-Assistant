import threading
import time
import requests
import psutil


class Telemetry:
    def __init__(self, data, key, options, stop):
        self.prompt = ""
        self.last_prompt = ""
        self.prompt_at = 0
        self.closed = threading.Event()
        self.thread = threading.Thread(target=self.run, args=(data, key, options, stop),
                                       daemon=True)
        self.thread.start()

    def run(self, data, key, options, stop):
        if not key or len(key) < 32:
            return
        process = psutil.Process()
        sample = 0
        with requests.Session() as session:
            session.trust_env = False
            session.headers["X-Memory-Key"] = key
            while not self.closed.is_set():
                if time.monotonic() >= sample:
                    data.update(cpu=psutil.cpu_percent(),
                                rss_mb=round(process.memory_info().rss/1048576, 1))
                    sample = time.monotonic()+2
                body = data.copy()
                if not options["waveform_enabled"]:
                    body.pop("waveform", None)
                delay = 1/options["maximum_updates_per_second"]
                if body["state"] in ("STANDBY", "OFFLINE"):
                    delay = max(.5, delay)
                try:
                    r = session.post("http://127.0.0.1:8765/api/voice/snapshot",
                                     json=body, timeout=.6, allow_redirects=False)
                    if r.status_code == 200:
                        reply = r.json()
                        self.prompt = reply.get("engineering_prompt", "")
                        self.prompt_at = time.monotonic()
                        if reply.get("stop"):
                            stop(body["play_id"])
                except (requests.RequestException, ValueError):
                    delay = 1
                self.closed.wait(delay)

    def pending_prompt(self):
        if self.prompt != self.last_prompt and time.monotonic()-self.prompt_at < 1.5:
            return self.prompt
        return ""

    def close(self):
        self.closed.set()
        self.thread.join(2)
