
import unittest

from unittest.mock import patch

from core.productivity.productivity_tools import (
    PRODUCTIVITY_TOOLS,
    PRODUCTIVITY_HANDLERS,
    PRODUCTIVITY_APPROVAL_TOOLS
)

from core.productivity.productivity_commands import (
    handle_productivity_command
)

from core.productivity.productivity_api import (
    router
)


MODULE = "core.productivity.productivity_commands"


class TestProductivityIntegration(unittest.TestCase):

    def test_tool_count(self):

        self.assertEqual(
            len(PRODUCTIVITY_TOOLS),
            21
        )

    def test_handler_count(self):

        self.assertEqual(
            len(PRODUCTIVITY_HANDLERS),
            21
        )

    def test_unique_tool_names(self):

        names = [
            tool["function"]["name"]
            for tool in PRODUCTIVITY_TOOLS
        ]

        self.assertEqual(
            len(names),
            len(set(names))
        )

    def test_all_tools_have_handlers(self):

        for tool in PRODUCTIVITY_TOOLS:

            name = tool["function"]["name"]

            self.assertIn(
                name,
                PRODUCTIVITY_HANDLERS
            )

            self.assertTrue(
                callable(
                    PRODUCTIVITY_HANDLERS[name]
                )
            )

    def test_approval_registration(self):

        self.assertEqual(
            PRODUCTIVITY_APPROVAL_TOOLS,
            set(PRODUCTIVITY_HANDLERS)
        )

    def test_api_routes(self):

        self.assertEqual(
            len(router.routes),
            17
        )
        paths = {route.path for route in router.routes}
        for suffix in ("active", "claim", "{notification_id}/delivery/{outcome}",
                       "{notification_id}/snooze", "{notification_id}/status",
                       "{notification_id}/acknowledge"):
            self.assertIn("/api/productivity/notifications/" + suffix, paths)

    def test_create_reminder_command(self):

        with patch(
            MODULE + ".create_productivity_reminder"
        ) as mock:

            mock.return_value = {

                "success": True,

                "title": "drink water",

                "scheduled_at":
                    "2027-01-01T10:00:00+00:00"

            }

            response = handle_productivity_command(
                "Remind me to drink water in 10 minutes"
            )

            mock.assert_called_once_with(
                "drink water",
                "in 10 minutes"
            )

            self.assertIn(
                "Reminder set",
                response
            )

    def test_recurring_reminder_command(self):

        with patch(
            MODULE
            + ".create_recurring_productivity_reminder"
        ) as mock:

            mock.return_value = {

                "success": True,

                "scheduled_at":
                    "2027-01-01T01:30:00+00:00"

            }

            response = handle_productivity_command(
                "Remind me every day at 7 am to exercise"
            )

            mock.assert_called_once_with(
                "exercise",
                "every day at 7 am"
            )

            self.assertIn(
                "Recurring reminder created",
                response
            )

    def test_list_reminders_command(self):

        with patch(
            MODULE + ".list_productivity_reminders"
        ) as mock:

            mock.return_value = {
                "success": True,
                "reminders": []
            }

            response = handle_productivity_command(
                "Show my pending reminders"
            )

            self.assertIn(
                "no pending reminders",
                response
            )

    def test_create_task_command(self):

        with patch(
            MODULE + ".create_productivity_task"
        ) as mock:

            mock.return_value = {

                "success": True,

                "title": "update README",

                "priority": "high",

                "due_at": None

            }

            response = handle_productivity_command(
                "Add a high-priority task to update README"
            )

            mock.assert_called_once_with(
                title="update README",
                priority="high",
                due_at=None
            )

            self.assertIn(
                "Task added",
                response
            )

    def test_project_tasks_command(self):

        with patch(
            MODULE + ".list_productivity_tasks"
        ) as mock:

            mock.return_value = {
                "success": True,
                "tasks": []
            }

            handle_productivity_command(
                "Show my FloodWatch tasks"
            )

            mock.assert_called_once_with(
                project="FloodWatch"
            )

    def test_overdue_tasks_command(self):

        with patch(
            MODULE + ".get_overdue_productivity_tasks"
        ) as mock:

            mock.return_value = {
                "success": True,
                "tasks": []
            }

            handle_productivity_command(
                "Show my overdue tasks"
            )

            mock.assert_called_once()

    def test_scheduler_status_command(self):

        with patch(
            MODULE + ".get_reminder_scheduler_status"
        ) as mock:

            mock.return_value = {

                "success": True,

                "running": True,

                "interval_seconds": 5

            }

            response = handle_productivity_command(
                "Is my reminder scheduler running?"
            )

            self.assertIn(
                "operational",
                response
            )

    def test_unrelated_command(self):

        result = handle_productivity_command(
            "Open Visual Studio Code"
        )

        self.assertIsNone(result)

    def test_failed_reminder(self):

        with patch(
            MODULE + ".create_productivity_reminder"
        ) as mock:

            mock.return_value = {

                "success": False,

                "error": "Invalid time"

            }

            response = handle_productivity_command(
                "Remind me to exercise at invalid time"
            )

            self.assertIn(
                "Invalid time",
                response
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
