
import threading

from datetime import datetime, timezone

from core.memory.database import (
    load_memory_settings
)

from core.memory.memory_maintenance import (
    memory_maintenance
)


class MemoryScheduler:

    def __init__(
        self,
        maintenance=None,
        settings=None
    ):

        self.maintenance = (
            maintenance
            if maintenance is not None
            else memory_maintenance
        )

        self.settings = (
            settings
            if settings is not None
            else load_memory_settings()
        )

        config = self.settings.get(
            "maintenance",
            {}
        )

        self.interval_seconds = max(
            60,
            int(
                config.get(
                    "interval_minutes",
                    60
                )
            ) * 60
        )

        self.enabled = config.get(
            "enabled",
            True
        )

        self.run_on_startup = config.get(
            "run_on_startup",
            False
        )

        self.stop_event = threading.Event()

        self.lock = threading.RLock()

        self.thread = None

        self.last_run = None

        self.last_error = None

        self.total_runs = 0

    # ==================================================
    # EXECUTE MAINTENANCE
    # ==================================================

    def execute_maintenance(self):

        try:

            print(
                "[MEMORY] Starting scheduled maintenance",
                flush=True
            )

            report = self.maintenance.run(
                dry_run=False
            )

            with self.lock:

                self.last_run = datetime.now(
                    timezone.utc
                ).isoformat()

                self.total_runs += 1

                self.last_error = (

                    None

                    if report["success"]

                    else str(
                        report.get(
                            "errors",
                            report.get("error")
                        )
                    )
                )

            print(
                "[MEMORY] Maintenance completed: "
                f"{report['success']}",
                flush=True
            )

        except Exception as error:

            with self.lock:

                self.last_error = str(error)

            print(
                f"[MEMORY] Maintenance failed: {error}",
                flush=True
            )

    # ==================================================
    # BACKGROUND LOOP
    # ==================================================

    def worker(self):

        if (
            self.run_on_startup
            and not self.stop_event.is_set()
        ):

            self.execute_maintenance()

        while not self.stop_event.wait(
            self.interval_seconds
        ):

            self.execute_maintenance()

    # ==================================================
    # START SCHEDULER
    # ==================================================

    def start(self):

        if not self.enabled or not self.settings.get(
            "enabled",
            True
        ):

            return {
                "success": False,
                "error": "Memory scheduler disabled."
            }

        with self.lock:

            if (
                self.thread is not None
                and self.thread.is_alive()
            ):

                return {
                    "success": True,
                    "message": "Scheduler already running."
                }

            self.stop_event.clear()

            self.thread = threading.Thread(
                target=self.worker,
                name="JarvisMemoryScheduler",
                daemon=True
            )

            self.thread.start()

        return {
            "success": True,
            "interval_seconds": self.interval_seconds
        }

    # ==================================================
    # STOP SCHEDULER
    # ==================================================

    def stop(self, timeout=10):

        with self.lock:

            self.stop_event.set()

            thread = self.thread

        if (
            thread is not None
            and thread is not threading.current_thread()
        ):

            thread.join(
                timeout=timeout
            )

        running = bool(
            thread is not None
            and thread.is_alive()
        )

        return {
            "success": not running,
            "running": running,
            "message": (

                "Waiting for active maintenance."

                if running

                else "Memory scheduler stopped."
            )
        }

    # ==================================================
    # SCHEDULER STATUS
    # ==================================================

    def status(self):

        with self.lock:

            return {
                "success": True,

                "enabled": self.enabled,

                "running": bool(
                    self.thread is not None
                    and self.thread.is_alive()
                ),

                "interval_minutes": (
                    self.interval_seconds / 60
                ),

                "total_runs": self.total_runs,

                "last_run": self.last_run,

                "last_error": self.last_error
            }


memory_scheduler = MemoryScheduler()
