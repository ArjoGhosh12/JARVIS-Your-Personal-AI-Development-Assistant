
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone, timedelta

from core.productivity.database import (
    ProductivityDatabase
)

from core.productivity.task_manager import (
    TaskManager
)

from core.productivity.task_analytics import (
    TaskAnalytics
)

from core.productivity.task_reminders import (
    TaskReminderManager
)


class TestTaskManager(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.db = ProductivityDatabase(
            Path(self.temp.name) / "tasks.db"
        )

        self.tasks = TaskManager(self.db)

        self.analytics = TaskAnalytics(self.db)

        self.reminders = TaskReminderManager(self.db)

        self.db.initialize()

    def tearDown(self):

        self.temp.cleanup()

    def create_sample(self):

        result = self.tasks.create_task(
            title="Complete FloodWatch backend",
            project="FloodWatch",
            priority="high",
            due_at="in two hours"
        )

        self.assertTrue(
            result["success"],
            result.get("error")
        )

        return result["task_id"]

    def test_create_task(self):

        task_id = self.create_sample()

        self.assertTrue(task_id)

    def test_get_task(self):

        task_id = self.create_sample()

        result = self.tasks.get_task(task_id)

        self.assertEqual(
            result["task"]["project"],
            "FloodWatch"
        )

    def test_invalid_title(self):

        result = self.tasks.create_task("")

        self.assertFalse(result["success"])

    def test_invalid_priority(self):

        result = self.tasks.create_task(
            "Test task",
            priority="invalid"
        )

        self.assertFalse(result["success"])

    def test_past_deadline(self):

        result = self.tasks.create_task(
            "Test task",
            due_at=datetime.now(timezone.utc)
            - timedelta(days=1)
        )

        self.assertFalse(result["success"])

    def test_natural_language_deadline(self):

        task_id = self.create_sample()

        task = self.tasks.get_task(
            task_id
        )["task"]

        self.assertIsNotNone(task["due_at"])

    def test_list_tasks(self):

        self.create_sample()

        self.assertEqual(
            self.tasks.list_tasks()["total_results"],
            1
        )

    def test_project_filter(self):

        self.create_sample()

        self.tasks.create_task(
            "Implement scheduler",
            project="JARVIS"
        )

        result = self.tasks.list_tasks(
            project="FloodWatch"
        )

        self.assertEqual(
            result["total_results"], 1
        )

    def test_search_tasks(self):

        self.create_sample()

        result = self.tasks.search_tasks(
            "backend"
        )

        self.assertEqual(
            result["total_results"], 1
        )

    def test_start_task(self):

        task_id = self.create_sample()

        result = self.tasks.start_task(task_id)

        self.assertTrue(result["success"])

        self.assertEqual(
            result["status"], "in_progress"
        )

    def test_pause_task(self):

        task_id = self.create_sample()

        self.tasks.start_task(task_id)

        result = self.tasks.pause_task(task_id)

        self.assertTrue(result["success"])

        self.assertEqual(
            result["status"], "pending"
        )

    def test_complete_task(self):

        task_id = self.create_sample()

        result = self.tasks.complete_task(task_id)

        self.assertTrue(result["success"])

        task = self.tasks.get_task(
            task_id
        )["task"]

        self.assertIsNotNone(
            task["completed_at"]
        )

    def test_cancel_task(self):

        task_id = self.create_sample()

        result = self.tasks.cancel_task(task_id)

        self.assertTrue(result["success"])

    def test_update_task(self):

        task_id = self.create_sample()

        result = self.tasks.update_task(
            task_id,
            priority="urgent"
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["task"]["priority"], "urgent"
        )

    def test_clear_deadline(self):

        task_id = self.create_sample()

        result = self.tasks.update_task(
            task_id,
            clear_deadline=True
        )

        self.assertTrue(result["success"])

        self.assertIsNone(
            result["task"]["due_at"]
        )

    def test_overdue_tasks(self):

        task_id = self.create_sample()

        self.db.execute(
            """
            UPDATE tasks
            SET due_at = ?
            WHERE id = ?
            """,
            (
                (
                    datetime.now(timezone.utc)
                    - timedelta(hours=1)
                ).isoformat(
                    timespec="microseconds"
                ),
                task_id
            )
        )

        result = self.tasks.get_overdue_tasks()

        self.assertEqual(
            result["total_results"], 1
        )

    def test_task_statistics(self):

        task_id = self.create_sample()

        self.tasks.complete_task(task_id)

        result = self.analytics.statistics()

        self.assertEqual(
            result["completed"], 1
        )

        self.assertEqual(
            result["completion_rate"], 100.0
        )

    def test_project_statistics(self):

        self.create_sample()

        result = self.analytics.project_statistics()

        self.assertEqual(
            result["total_projects"], 1
        )

    def test_productivity_report(self):

        task_id = self.create_sample()

        self.tasks.complete_task(task_id)

        result = self.analytics.productivity_report()

        self.assertEqual(
            result["tasks_completed"], 1
        )

    def test_create_deadline_reminder(self):

        task_id = self.create_sample()

        result = (
            self.reminders.create_deadline_reminder(
                task_id,
                minutes_before=30
            )
        )

        self.assertTrue(
            result["success"],
            result.get("error")
        )

    def test_duplicate_deadline_reminder(self):

        task_id = self.create_sample()

        self.reminders.create_deadline_reminder(
            task_id, 30
        )

        result = (
            self.reminders.create_deadline_reminder(
                task_id, 30
            )
        )

        self.assertFalse(result["success"])

    def test_complete_cancels_reminder(self):

        task_id = self.create_sample()

        reminder = (
            self.reminders.create_deadline_reminder(
                task_id, 30
            )
        )

        self.assertTrue(reminder["success"])

        result = self.reminders.close_task(
            task_id,
            "completed"
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["cancelled_reminders"], 1
        )

    def test_database_integrity(self):

        task_id = self.create_sample()

        self.reminders.create_deadline_reminder(
            task_id, 30
        )

        result = self.db.integrity_check()

        self.assertTrue(result["success"])


if __name__ == "__main__":

    unittest.main(verbosity=2)
