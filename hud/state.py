
import datetime
import threading
import psutil

from pathlib import Path
from collections import deque


class HUDState:

    def __init__(self):

        self.status = "STANDBY"
        self.message = "All systems operational."
        self.conversations = deque(maxlen=50)
        self.logs = deque(maxlen=30)

        self.lock = threading.Lock()

        psutil.cpu_percent(interval=None)

    def update(self, status, message=""):

        with self.lock:

            self.status = status
            self.message = message

    def add_message(self, role, text):

        with self.lock:

            self.conversations.append({

                "role": role,
                "text": text,
                "time": datetime.datetime.now().strftime(
                    "%H:%M:%S"
                )

            })

    def add_log(self, message):

        with self.lock:

            self.logs.append({

                "message": message,
                "time": datetime.datetime.now().strftime(
                    "%H:%M:%S"
                )

            })

    def telemetry(self):

        memory = psutil.virtual_memory()

        battery = psutil.sensors_battery()

        disk = psutil.disk_usage(
            Path.home().anchor
        )

        frequency = psutil.cpu_freq()

        return {

            "cpu": psutil.cpu_percent(interval=None),

            "ram": memory.percent,

            "ram_used": round(
                memory.used / (1024 ** 3), 2
            ),

            "ram_total": round(
                memory.total / (1024 ** 3), 2
            ),

            "disk": disk.percent,

            "battery": (
                battery.percent if battery else None
            ),

            "charging": (
                battery.power_plugged
                if battery else False
            ),

            "frequency": (
                round(frequency.current / 1000, 2)
                if frequency else None
            ),

            "time": datetime.datetime.now().strftime(
                "%H:%M:%S"
            ),

            "date": datetime.datetime.now().strftime(
                "%A, %d %B %Y"
            )

        }

    def notification_snapshot(self, notification):
        # Only the authenticated desktop endpoint may include reminder content.
        with self.lock:
            return {"status": self.status, "notification": notification}

    def snapshot(self):

        with self.lock:

            data = {

                "status": self.status,
                "message": self.message,
                "conversations": list(
                    self.conversations
                ),
                "logs": list(self.logs)

            }

        data["telemetry"] = self.telemetry()

        return data


hud_state = HUDState()
