"""Local-only notification transport shared by the voice engine and Island."""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import requests
from dotenv import dotenv_values

from .database import BASE_DIR, load_productivity_settings


class NotificationClient:
    url = "http://127.0.0.1:8765/api/productivity/notifications"

    def __init__(self, channel):
        self.channel = channel
        self.owner = uuid4().hex
        self.session = requests.Session()
        self.session.trust_env = False
        key = os.getenv("JARVIS_MEMORY_KEY") or dotenv_values(BASE_DIR / ".env").get("JARVIS_MEMORY_KEY")
        if key and len(key) >= 32:
            self.session.headers["X-Memory-Key"] = key
        self.lock = threading.Lock()
        self.closed = threading.Event()
        self.interval = load_productivity_settings()["notification_delivery"]["poll_interval_seconds"]
        self.next_poll = 0
        self.delay = self.interval

    def _request(self, method, path, **kwargs):
        # Only receipts are safe to resubmit immediately with the same lease.
        attempts = 3 if "/delivery/" in path else 1
        wait = 40 if path.startswith("/intel-") and path.endswith(("/acknowledge", "/snooze")) else 1.2
        with self.lock:
            for attempt in range(attempts):
                if self.closed.is_set() or "X-Memory-Key" not in self.session.headers:
                    return None
                try:
                    response = self.session.request(method, self.url + path, timeout=(0.4, wait),
                                                    allow_redirects=False, **kwargs)
                    if response.status_code == 200:
                        return response.json()
                    if response.status_code < 500:
                        return None
                except (requests.RequestException, ValueError):
                    pass
                if attempt + 1 < attempts:
                    self.closed.wait(0.25 * 2 ** attempt)
        return None

    def poll(self):
        if time.monotonic() < self.next_poll:
            return None
        result = self._request("GET", "/active", params={"channel": self.channel})
        self.delay = self.interval if result is not None else min(30, self.delay * 2)
        self.next_poll = time.monotonic() + self.delay
        return result

    def claim(self):
        result = self._request("POST", "/claim", json=dict(channel=self.channel, owner=self.owner))
        return (result or {}).get("notification")

    def report(self, item, success):
        outcome = "success" if success else "failure"
        return self._request("POST", f"/{item['notification_id']}/delivery/{outcome}",
                             json=dict(channel=self.channel, owner=self.owner, token=item["token"]))

    def action(self, item, action):
        params = {"scheduled_at": item["scheduled_at"]} if action == "snooze" else {}
        return self._request("POST", f"/{item['notification_id']}/{action}", params=params)

    def close(self):
        self.closed.set()
        with self.lock:
            self.session.close()


class StandbyAnnouncements:
    """Probe asynchronously. Only claim on the voice thread after closing input."""
    def __init__(self, speak):
        self.speak = speak
        self.client = NotificationClient("voice")
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="standby")
        self.pending = None

    def ready(self):
        if self.pending is None:
            if time.monotonic() >= self.client.next_poll:
                self.pending = self.pool.submit(self.client.poll)
            return False
        if not self.pending.done():
            return False
        result = self.pending.result()
        self.pending = None
        return bool(result and result.get("notification") and
                    result.get("status") in ("STANDBY", "OFFLINE"))

    def play(self):
        item = self.client.claim()
        if not item:
            return
        try:
            if item.get("type") in ("daily_briefing","proactive"):
                success = self.speak(item["spoken"])
            else:
                success = self.speak("Sir, this is your scheduled reminder to " + item["title"] + ".")
        except Exception:
            success = False
        self.client.report(item, bool(success))

    def close(self):
        self.client.close()
        self.pool.shutdown(wait=True, cancel_futures=True)
