
import threading

from datetime import datetime, timezone, timedelta

from core.productivity.database import (
    productivity_db,
    load_productivity_settings,
    utc_now
)

from core.productivity.notification_manager import (
    NotificationManager
)

from core.productivity.recurrence_manager import (
    RecurrenceManager
)


class ReminderScheduler:

    def __init__(
        self,
        database=None,
        settings=None
    ):

        self.db = database or productivity_db

        self.settings = (
            settings
            if settings is not None
            else load_productivity_settings()
        )

        self.config = self.settings.get(
            "scheduler", {}
        )

        self.notifications = NotificationManager(
            database=self.db
        )

        self.recurrence = RecurrenceManager(
            database=self.db
        )

        self.interval = max(
            1,
            int(self.config.get(
                "poll_interval_seconds", 5
            ))
        )

        self.max_attempts = max(
            1,
            int(self.config.get(
                "maximum_delivery_attempts", 3
            ))
        )

        self.retry_delay = max(
            1,
            int(self.config.get(
                "retry_delay_seconds", 15
            ))
        )

        self.batch_size = max(
            1,
            min(
                int(self.config.get("batch_size", 20)),
                100
            )
        )

        self.stop_event = threading.Event()

        self.lock = threading.RLock()

        self.cycle_lock = threading.Lock()

        self.thread = None

        self.total_cycles = 0

        self.total_queued = 0

        self.total_failures = 0

        self.last_run = None

        self.last_error = None

    # ======================================================
    # INITIALIZATION
    # ======================================================

    def initialize(self):

        self.db.initialize()

        self.notifications.initialize()

    # ======================================================
    # RECOVER STALE PROCESSING REMINDERS
    # ======================================================

    def recover_stale_reminders(self):

        timeout = max(
            30,
            int(self.config.get(
                "processing_timeout_seconds", 120
            ))
        )

        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(seconds=timeout)
        ).isoformat(timespec="microseconds")

        result = self.db.execute(
            """
            UPDATE reminders
            SET status = CASE
                    WHEN delivery_attempts >= ?
                    THEN 'failed'
                    ELSE 'pending'
                END,
                updated_at = ?
            WHERE status = 'processing'
              AND (
                  last_attempt_at IS NULL
                  OR last_attempt_at <= ?
              )
            """,
            (
                self.max_attempts,
                utc_now(),
                cutoff
            )
        )

        return result["rowcount"]

    # ======================================================
    # ATOMIC CLAIM AND QUEUE
    # ======================================================

    def process_reminder(self, reminder_id):

        try:

            with self.db.transaction(
                write=True
            ) as connection:

                now = utc_now()

                retry_cutoff = (
                    datetime.now(timezone.utc)
                    - timedelta(seconds=self.retry_delay)
                ).isoformat(timespec="microseconds")

                claimed = connection.execute(
                    """
                    UPDATE reminders
                    SET status = 'processing',
                        delivery_attempts =
                            delivery_attempts + 1,
                        last_attempt_at = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND status = 'pending'
                      AND scheduled_at <= ?
                      AND delivery_attempts < ?
                      AND (
                          last_attempt_at IS NULL
                          OR last_attempt_at <= ?
                      )
                    """,
                    (
                        now,
                        now,
                        reminder_id,
                        now,
                        self.max_attempts,
                        retry_cutoff
                    )
                )

                if claimed.rowcount != 1:

                    return {
                        "success": True,
                        "skipped": True
                    }

                reminder = dict(
                    connection.execute(
                        """
                        SELECT *
                        FROM reminders
                        WHERE id = ?
                        """,
                        (reminder_id,)
                    ).fetchone()
                )

                # Preserve the claim if notification creation
                # fails, but roll back partial delivery changes.
                connection.execute(
                    "SAVEPOINT notification_delivery"
                )

                try:

                    notification = (
                        self.notifications
                        .enqueue_in_transaction(
                            connection,
                            reminder
                        )
                    )

                    if reminder["recurrence"]:

                        next_schedule = (
                            self.recurrence
                            .calculate_next_schedule(
                                reminder
                            )
                        )

                        connection.execute(
                            """
                            UPDATE reminders
                            SET scheduled_at = ?,
                                status = 'pending',
                                delivery_attempts = 0,
                                last_attempt_at = NULL,
                                delivered_at = ?,
                                updated_at = ?
                            WHERE id = ?
                            """,
                            (
                                next_schedule,
                                now,
                                now,
                                reminder_id
                            )
                        )

                    else:

                        connection.execute(
                            """
                            UPDATE reminders
                            SET status = 'delivered',
                                delivered_at = ?,
                                updated_at = ?
                            WHERE id = ?
                            """,
                            (
                                now,
                                now,
                                reminder_id
                            )
                        )

                    connection.execute(
                        "RELEASE notification_delivery"
                    )

                    return {

                        "success": True,

                        "skipped": False,

                        "reminder_id": reminder_id,

                        "notification_id": notification[
                            "notification_id"
                        ],

                        "recurring": bool(
                            reminder["recurrence"]
                        )
                    }

                except Exception as error:

                    connection.execute(
                        "ROLLBACK TO notification_delivery"
                    )

                    connection.execute(
                        "RELEASE notification_delivery"
                    )

                    attempts = reminder[
                        "delivery_attempts"
                    ]

                    new_status = (
                        "failed"
                        if attempts >= self.max_attempts
                        else "pending"
                    )

                    connection.execute(
                        """
                        UPDATE reminders
                        SET status = ?,
                            updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            new_status,
                            utc_now(),
                            reminder_id
                        )
                    )

                    connection.execute(
                        """
                        INSERT INTO notification_history (
                            reminder_id,
                            channel,
                            status,
                            message,
                            created_at
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            reminder_id,
                            "persistent_queue",
                            "failed",
                            str(error)[:500],
                            utc_now()
                        )
                    )

                    return {
                        "success": False,
                        "reminder_id": reminder_id,
                        "attempts": attempts,
                        "status": new_status,
                        "error": str(error)
                    }

        except Exception as error:

            return {
                "success": False,
                "reminder_id": reminder_id,
                "error": str(error)
            }

    # ======================================================
    # EXECUTE ONE SCHEDULER CYCLE
    # ======================================================

    def run_once(self):

        if not self.settings.get("enabled", True):

            return {
                "success": False,
                "error": "Productivity engine disabled."
            }

        if not self.settings.get(
            "reminders", {}
        ).get("enabled", True):

            return {
                "success": False,
                "error": "Reminders disabled."
            }

        if not self.cycle_lock.acquire(
            blocking=False
        ):

            return {
                "success": True,
                "skipped": True,
                "message": "Cycle already running."
            }

        try:

            self.initialize()

            recovered = self.recover_stale_reminders()

            now = utc_now()

            retry_cutoff = (
                datetime.now(timezone.utc)
                - timedelta(seconds=self.retry_delay)
            ).isoformat(timespec="microseconds")

            due = self.db.fetch_all(
                """
                SELECT id
                FROM reminders
                WHERE status = 'pending'
                  AND scheduled_at <= ?
                  AND delivery_attempts < ?
                  AND (
                      last_attempt_at IS NULL
                      OR last_attempt_at <= ?
                  )
                ORDER BY
                    CASE priority
                        WHEN 'urgent' THEN 1
                        WHEN 'high' THEN 2
                        WHEN 'normal' THEN 3
                        ELSE 4
                    END,
                    scheduled_at ASC
                LIMIT ?
                """,
                (
                    now,
                    self.max_attempts,
                    retry_cutoff,
                    self.batch_size
                )
            )

            results = []

            for reminder in due:

                result = self.process_reminder(
                    reminder["id"]
                )

                results.append(result)

            queued = sum(
                1 for result in results
                if result.get("success")
                and not result.get("skipped")
            )

            failures = sum(
                1 for result in results
                if not result.get("success")
            )

            with self.lock:

                self.total_cycles += 1

                self.total_queued += queued

                self.total_failures += failures

                self.last_run = utc_now()

                self.last_error = next(
                    (
                        result.get("error")
                        for result in results
                        if not result.get("success")
                    ),
                    None
                )

            return {

                "success": failures == 0,

                "due_reminders": len(due),

                "queued": queued,

                "failures": failures,

                "recovered": recovered,

                "results": results
            }

        except Exception as error:

            with self.lock:

                self.last_error = str(error)

            return {
                "success": False,
                "error": str(error)
            }

        finally:

            self.cycle_lock.release()

    # ======================================================
    # BACKGROUND WORKER
    # ======================================================

    def worker(self):

        print("[SCHEDULER] Reminder scheduler active.")

        while not self.stop_event.is_set():

            result = self.run_once()

            if result.get("queued", 0):

                print(
                    "[SCHEDULER] Notifications queued:",
                    result["queued"]
                )

            if not result.get("success"):

                print(
                    "[SCHEDULER] Cycle error:",
                    result.get(
                        "error",
                        "One or more reminders failed."
                    )
                )

            self.stop_event.wait(
                self.interval
            )

        print("[SCHEDULER] Reminder scheduler stopped.")

    # ======================================================
    # START
    # ======================================================

    def start(self):

        with self.lock:

            if not self.settings.get("enabled", True):

                return {
                    "success": False,
                    "error": "Productivity engine disabled."
                }

            if not self.settings.get(
                "reminders", {}
            ).get("enabled", True):

                return {
                    "success": False,
                    "error": "Reminders disabled."
                }

            if not self.config.get("enabled", False):

                return {
                    "success": False,
                    "error": "Scheduler disabled in configuration."
                }

            if not self.config.get(
                "recover_missed_reminders", True
            ):

                return {
                    "success": False,
                    "error": (
                        "Disabling missed-reminder recovery "
                        "is not supported in this version."
                    )
                }

            if self.thread and self.thread.is_alive():

                return {
                    "success": True,
                    "message": "Scheduler already running."
                }

            self.initialize()

            self.stop_event.clear()

            self.thread = threading.Thread(
                target=self.worker,
                name="JarvisReminderScheduler",
                daemon=True
            )

            self.thread.start()

            return {
                "success": True,
                "interval_seconds": self.interval
            }

    # ======================================================
    # STOP
    # ======================================================

    def stop(self, timeout=None):

        if timeout is None:

            timeout = self.config.get(
                "shutdown_timeout_seconds", 10
            )

        with self.lock:

            self.stop_event.set()

            thread = self.thread

        if thread and thread.is_alive():

            thread.join(timeout=timeout)

        running = bool(
            thread and thread.is_alive()
        )

        return {
            "success": not running,
            "running": running
        }

    # ======================================================
    # STATUS
    # ======================================================

    def status(self):

        with self.lock:

            return {

                "success": True,

                "enabled": self.config.get(
                    "enabled", False
                ),

                "running": bool(
                    self.thread
                    and self.thread.is_alive()
                ),

                "interval_seconds": self.interval,

                "total_cycles": self.total_cycles,

                "total_queued": self.total_queued,

                "total_failures": self.total_failures,

                "last_run": self.last_run,

                "last_error": self.last_error
            }


reminder_scheduler = ReminderScheduler()
