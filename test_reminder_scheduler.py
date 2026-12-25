
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from core.productivity.database import (
    ProductivityDatabase,
    load_productivity_settings
)

from core.productivity.reminder_manager import (
    ReminderManager
)

from core.productivity.notification_manager import (
    NotificationManager
)

from core.productivity.recurrence_manager import (
    RecurrenceManager
)

from core.productivity.reminder_scheduler import (
    ReminderScheduler
)


class TestReminderScheduler(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.db = ProductivityDatabase(
            Path(self.temp.name) / "scheduler.db"
        )

        self.settings = load_productivity_settings()

        self.settings["scheduler"]["enabled"] = True

        self.settings["scheduler"][
            "poll_interval_seconds"
        ] = 1

        self.reminders = ReminderManager(self.db)

        self.notifications = NotificationManager(
            self.db
        )

        self.recurrence = RecurrenceManager(self.db)

        self.scheduler = ReminderScheduler(
            self.db,
            settings=self.settings
        )

        self.scheduler.initialize()

    def tearDown(self):

        self.scheduler.stop()

        self.temp.cleanup()

    def make_due(self):

        result = self.reminders.remind_in(
            "Test reminder",
            10
        )

        self.assertTrue(
            result["success"],
            result.get("error")
        )

        reminder_id = result["reminder_id"]

        past = (
            datetime.now(timezone.utc)
            - timedelta(seconds=10)
        ).isoformat(timespec="microseconds")

        self.db.execute(
            """
            UPDATE reminders
            SET scheduled_at = ?
            WHERE id = ?
            """,
            (past, reminder_id)
        )

        return reminder_id

    def test_queue_initialization(self):

        result = self.notifications.list_pending()

        self.assertEqual(
            result["total_results"], 0
        )

    def test_due_reminder_delivery(self):

        reminder_id = self.make_due()

        result = self.scheduler.run_once()

        self.assertTrue(result["success"])

        self.assertEqual(result["queued"], 1)

        stored = self.reminders.get_reminder(
            reminder_id
        )

        self.assertEqual(
            stored["reminder"]["status"],
            "delivered"
        )

    def test_future_reminder_not_delivered(self):

        self.reminders.remind_in(
            "Future reminder",
            30
        )

        result = self.scheduler.run_once()

        self.assertEqual(result["queued"], 0)

    def test_notification_content(self):

        self.make_due()

        self.scheduler.run_once()

        result = self.notifications.list_pending()

        self.assertEqual(
            result["total_results"], 1
        )

        self.assertIn(
            "Test reminder",
            result["notifications"][0]["message"]
        )

    def test_no_duplicate_delivery(self):

        self.make_due()

        self.scheduler.run_once()

        self.scheduler.run_once()

        result = self.notifications.list_pending()

        self.assertEqual(
            result["total_results"], 1
        )

    def test_notification_acknowledgement(self):

        self.make_due()

        self.scheduler.run_once()

        pending = self.notifications.list_pending()

        notification_id = pending[
            "notifications"
        ][0]["id"]

        result = self.notifications.acknowledge(
            notification_id
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            self.notifications.list_pending()[
                "total_results"
            ],
            0
        )

    def test_notification_history(self):

        self.make_due()

        self.scheduler.run_once()

        result = self.notifications.history()

        self.assertEqual(
            result["total_results"], 1
        )

        self.assertEqual(
            result["history"][0]["status"],
            "queued"
        )

    def test_cancelled_reminder(self):

        reminder_id = self.make_due()

        self.reminders.cancel_reminder(
            reminder_id
        )

        result = self.scheduler.run_once()

        self.assertEqual(result["queued"], 0)

    def test_recurring_reminder_creation(self):

        result = (
            self.recurrence.create_recurring_reminder(
                "Daily review",
                "every day at 7 am"
            )
        )

        self.assertTrue(
            result["success"],
            result.get("error")
        )

        self.assertEqual(
            result["recurrence"]["frequency"],
            "daily"
        )

    def test_recurring_reminder_rescheduled(self):

        result = (
            self.recurrence.create_recurring_reminder(
                "Daily review",
                "every day at 7 am"
            )
        )

        self.assertTrue(result["success"])

        reminder_id = result["reminder_id"]

        past = (
            datetime.now(timezone.utc)
            - timedelta(minutes=1)
        ).isoformat(timespec="microseconds")

        self.db.execute(
            """
            UPDATE reminders
            SET scheduled_at = ?
            WHERE id = ?
            """,
            (past, reminder_id)
        )

        result = self.scheduler.run_once()

        self.assertEqual(result["queued"], 1)

        stored = self.reminders.get_reminder(
            reminder_id
        )["reminder"]

        self.assertEqual(
            stored["status"],
            "pending"
        )

        self.assertGreater(
            datetime.fromisoformat(
                stored["scheduled_at"]
            ),
            datetime.now(timezone.utc)
        )

    def test_scheduler_start_stop(self):

        result = self.scheduler.start()

        self.assertTrue(result["success"])

        self.assertTrue(
            self.scheduler.status()["running"]
        )

        result = self.scheduler.stop()

        self.assertTrue(result["success"])

        self.assertFalse(
            self.scheduler.status()["running"]
        )

    def test_duplicate_scheduler_start(self):

        self.scheduler.start()

        first = self.scheduler.thread

        self.scheduler.start()

        self.assertIs(
            first,
            self.scheduler.thread
        )

    def test_persistent_notification(self):

        self.make_due()

        self.scheduler.run_once()

        reopened = ProductivityDatabase(
            self.db.path
        )

        manager = NotificationManager(
            reopened
        )

        self.assertEqual(
            manager.list_pending()["total_results"],
            1
        )

    def test_missed_reminder_recovery(self):

        self.make_due()

        reopened = ReminderScheduler(
            ProductivityDatabase(self.db.path),
            settings=self.settings
        )

        result = reopened.run_once()

        self.assertEqual(result["queued"], 1)

    def test_failed_delivery_retry(self):

        reminder_id = self.make_due()

        with patch.object(
            self.scheduler.notifications,
            "enqueue_in_transaction",
            side_effect=RuntimeError("Test failure")
        ):

            result = self.scheduler.run_once()

        self.assertEqual(result["failures"], 1)

        stored = self.reminders.get_reminder(
            reminder_id
        )["reminder"]

        self.assertEqual(stored["status"], "pending")

        self.assertEqual(stored["delivery_attempts"], 1)

        self.db.execute(
            """
            UPDATE reminders
            SET last_attempt_at = NULL
            WHERE id = ?
            """,
            (reminder_id,)
        )

        result = self.scheduler.run_once()

        self.assertEqual(result["queued"], 1)

    def test_maximum_attempts(self):

        reminder_id = self.make_due()

        with patch.object(
            self.scheduler.notifications,
            "enqueue_in_transaction",
            side_effect=RuntimeError("Test failure")
        ):

            for _ in range(
                self.scheduler.max_attempts
            ):

                self.db.execute(
                    """
                    UPDATE reminders
                    SET last_attempt_at = NULL
                    WHERE id = ?
                    """,
                    (reminder_id,)
                )

                self.scheduler.run_once()

        stored = self.reminders.get_reminder(
            reminder_id
        )["reminder"]

        self.assertEqual(stored["status"], "failed")

    def test_concurrent_claim(self):

        reminder_id = self.make_due()

        other = ReminderScheduler(
            ProductivityDatabase(self.db.path),
            settings=self.settings
        )

        other.initialize()

        with ThreadPoolExecutor(
            max_workers=2
        ) as executor:

            first = executor.submit(
                self.scheduler.process_reminder,
                reminder_id
            )

            second = executor.submit(
                other.process_reminder,
                reminder_id
            )

            first.result()

            second.result()

        self.assertEqual(
            self.notifications.list_pending()[
                "total_results"
            ],
            1
        )

    def test_stale_processing_recovery(self):

        reminder_id = self.make_due()

        self.db.execute(
            """
            UPDATE reminders
            SET status = 'processing',
                last_attempt_at = ?
            WHERE id = ?
            """,
            (
                "2000-01-01T00:00:00.000000+00:00",
                reminder_id
            )
        )

        result = self.scheduler.run_once()

        self.assertEqual(result["recovered"], 1)

        self.assertEqual(result["queued"], 1)

    def test_database_integrity(self):

        self.make_due()

        self.scheduler.run_once()

        result = self.db.integrity_check()

        self.assertTrue(result["success"])


if __name__ == "__main__":

    unittest.main(verbosity=2)
