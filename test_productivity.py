
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone, timedelta

from core.productivity.database import (
    ProductivityDatabase
)

from core.productivity.reminder_manager import (
    ReminderManager
)


class TestProductivity(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.path = (
            Path(self.temp.name)
            / "test_productivity.db"
        )

        self.db = ProductivityDatabase(
            database_path=self.path
        )

        self.manager = ReminderManager(
            database=self.db
        )

        self.db.initialize()

    def tearDown(self):

        self.temp.cleanup()

    def create_sample(self):

        return self.manager.remind_in(
            title="Check FloodWatch model",
            minutes=30,
            priority="high"
        )

    def test_database_initialization(self):

        self.assertTrue(self.path.exists())

        stats = self.db.statistics()

        self.assertTrue(stats["success"])

        self.assertEqual(
            stats["tables"]["reminders"],
            0
        )

    def test_create_reminder(self):

        result = self.create_sample()

        self.assertTrue(result["success"])

        self.assertIn("reminder_id", result)

    def test_retrieve_reminder(self):

        created = self.create_sample()

        result = self.manager.get_reminder(
            created["reminder_id"]
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["reminder"]["title"],
            "Check FloodWatch model"
        )

    def test_list_reminders(self):

        self.create_sample()

        self.manager.remind_in(
            "Review CUDA implementation",
            60
        )

        result = self.manager.list_reminders()

        self.assertEqual(
            result["total_results"],
            2
        )

    def test_invalid_title(self):

        result = self.manager.remind_in(
            "",
            30
        )

        self.assertFalse(result["success"])

    def test_invalid_priority(self):

        result = self.manager.remind_in(
            "Test",
            30,
            priority="invalid"
        )

        self.assertFalse(result["success"])

    def test_past_reminder_rejected(self):

        past = (
            datetime.now(timezone.utc)
            - timedelta(minutes=5)
        )

        result = self.manager.create_reminder(
            "Past reminder",
            past
        )

        self.assertFalse(result["success"])

    def test_invalid_duration(self):

        result = self.manager.remind_in(
            "Invalid duration",
            -10
        )

        self.assertFalse(result["success"])

    def test_cancel_reminder(self):

        created = self.create_sample()

        reminder_id = created["reminder_id"]

        result = self.manager.cancel_reminder(
            reminder_id
        )

        self.assertTrue(result["success"])

        stored = self.manager.get_reminder(
            reminder_id
        )

        self.assertEqual(
            stored["reminder"]["status"],
            "cancelled"
        )

    def test_complete_reminder(self):

        created = self.create_sample()

        result = self.manager.complete_reminder(
            created["reminder_id"]
        )

        self.assertTrue(result["success"])

        stored = self.manager.get_reminder(
            created["reminder_id"]
        )

        self.assertEqual(
            stored["reminder"]["status"],
            "completed"
        )

    def test_reschedule_reminder(self):

        created = self.create_sample()

        new_time = (
            datetime.now(timezone.utc)
            + timedelta(hours=2)
        )

        result = self.manager.reschedule_reminder(
            created["reminder_id"],
            new_time
        )

        self.assertTrue(result["success"])

        stored = self.manager.get_reminder(
            created["reminder_id"]
        )

        self.assertEqual(
            stored["reminder"]["scheduled_at"],
            result["scheduled_at"]
        )

    def test_due_reminders(self):

        created = self.create_sample()

        past = (
            datetime.now(timezone.utc)
            - timedelta(seconds=5)
        ).isoformat(timespec="microseconds")

        self.db.execute(
            """
            UPDATE reminders
            SET scheduled_at = ?
            WHERE id = ?
            """,
            (
                past,
                created["reminder_id"]
            )
        )

        result = self.manager.get_due_reminders()

        self.assertEqual(
            result["total_results"],
            1
        )

    def test_future_reminders_not_due(self):

        self.create_sample()

        result = self.manager.get_due_reminders()

        self.assertEqual(
            result["total_results"],
            0
        )

    def test_persistence(self):

        created = self.create_sample()

        reopened_db = ProductivityDatabase(
            database_path=self.path
        )

        reopened_manager = ReminderManager(
            database=reopened_db
        )

        result = reopened_manager.get_reminder(
            created["reminder_id"]
        )

        self.assertTrue(result["success"])

    def test_database_integrity(self):

        self.create_sample()

        result = self.db.integrity_check()

        self.assertTrue(result["success"])


if __name__ == "__main__":

    unittest.main(verbosity=2)
