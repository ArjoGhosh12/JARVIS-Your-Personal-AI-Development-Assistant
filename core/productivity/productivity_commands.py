
from core import identity as brand
import re

from datetime import datetime
from zoneinfo import ZoneInfo

from core.productivity.database import (
    load_productivity_settings
)

from core.productivity.productivity_tools import (
    create_productivity_reminder,
    create_recurring_productivity_reminder,
    list_productivity_reminders,
    create_productivity_task,
    list_productivity_tasks,
    get_overdue_productivity_tasks,
    get_today_productivity_tasks,
    get_upcoming_productivity_tasks,
    get_productivity_statistics,
    get_productivity_report,
    get_reminder_scheduler_status
)


class ProductivityCommands:

    def __init__(self):

        self.settings = load_productivity_settings()

        self.config = self.settings.get(
            "integration", {}
        )

        self.timezone = ZoneInfo(
            self.settings.get(
                "timezone", "Asia/Kolkata"
            )
        )

        self.maximum_results = max(
            1,
            min(
                int(self.config.get(
                    "maximum_spoken_results", 5
                )),
                10
            )
        )

    # ======================================================
    # RESPONSE FORMATTERS
    # ======================================================

    def format_time(self, value):

        if not value:
            return "no deadline"

        try:

            return datetime.fromisoformat(
                value
            ).astimezone(
                self.timezone
            ).strftime(
                "%A, %d %B at %I:%M %p"
            )

        except (ValueError, TypeError):

            return str(value)

    def error_response(self, result):

        return (
            "Sir, I could not complete that operation. "
            + result.get("error", "Please try again.")
        )

    def format_reminder_created(self, result):

        if not result["success"]:
            return self.error_response(result)

        return (
            f"Certainly, sir. Reminder set for "
            f"{result['title']}, "
            f"on {self.format_time(result['scheduled_at'])}."
        )

    def format_task_created(self, result):

        if not result["success"]:
            return self.error_response(result)

        response = (
            f"Task added, sir. {result['title']}. "
            f"Priority: {result['priority']}."
        )

        if result.get("due_at"):

            response += (
                " Due "
                + self.format_time(result["due_at"])
                + "."
            )

        return response

    def format_reminders(self, result):

        if not result["success"]:
            return self.error_response(result)

        reminders = result.get("reminders", [])

        if not reminders:
            return "You have no pending reminders, sir."

        lines = [
            "Here are your upcoming reminders, sir."
        ]

        for index, reminder in enumerate(
            reminders[:self.maximum_results], 1
        ):

            lines.append(
                f"{index}. {reminder['title']}, "
                f"scheduled for "
                f"{self.format_time(reminder['scheduled_at'])}."
            )

        return "\n".join(lines)

    def format_tasks(self, result):

        if not result["success"]:
            return self.error_response(result)

        tasks = result.get("tasks", [])

        if not tasks:
            return "No matching tasks found, sir."

        lines = ["Here are your tasks, sir."]

        for index, task in enumerate(
            tasks[:self.maximum_results], 1
        ):

            line = (
                f"{index}. {task['title']}. "
                f"{task['priority']} priority."
            )

            if task.get("due_at"):

                line += (
                    f" Due "
                    f"{self.format_time(task['due_at'])}."
                )

            lines.append(line)

        if len(tasks) > self.maximum_results:

            lines.append(
                "Additional tasks are available."
            )

        return "\n".join(lines)

    # ======================================================
    # COMMAND PROCESSING
    # ======================================================

    def handle(self, text):

        if not self.settings.get("enabled", True):
            return None

        if not self.config.get("enabled", True):
            return None

        if not self.config.get("local_commands", True):
            return None

        text = text.strip()

        text = re.sub(
            brand.PREFIX,
            "",
            text,
            flags=re.IGNORECASE
        )

        text = text.rstrip(".?!")

        normalized = " ".join(
            text.casefold().split()
        )

        # --------------------------------------------------
        # RECURRING REMINDERS
        # --------------------------------------------------

        recurring = re.fullmatch(
            r"remind me (every .+?) to (.+)",
            text,
            flags=re.IGNORECASE
        )

        if recurring:

            expression, title = recurring.groups()

            result = (
                create_recurring_productivity_reminder(
                    title.strip(),
                    expression.strip()
                )
            )

            if not result["success"]:
                return self.error_response(result)

            return (
                f"Recurring reminder created, sir. "
                f"{title}. "
                f"Next occurrence is "
                f"{self.format_time(result['scheduled_at'])}."
            )

        # --------------------------------------------------
        # ONE-TIME REMINDERS
        # --------------------------------------------------

        reminder = re.fullmatch(
            r"remind me to (.+?) "
            r"((?:in|at|on|tomorrow|today|next)\b.*)",
            text,
            flags=re.IGNORECASE
        )

        if reminder:

            title, when = reminder.groups()

            result = create_productivity_reminder(
                title.strip(),
                when.strip()
            )

            return self.format_reminder_created(
                result
            )

        if normalized in {

            "show my reminders",
            "show my pending reminders",
            "list my reminders",
            "what are my reminders",
            "what are my upcoming reminders",
            "do i have any reminders"

        }:

            result = list_productivity_reminders()
            from core.context.session_context import current
            state = current.get()
            if state and result.get("success"):
                state.result("list_productivity_reminders","reminders",items=[
                    {k:r.get(k) for k in ("id","title","scheduled_at")}
                    for r in result.get("reminders",[])[:self.maximum_results]])
            return self.format_reminders(result)

        # --------------------------------------------------
        # TASK CREATION
        # --------------------------------------------------

        task_match = re.fullmatch(
            r"(?:add|create) (?:a )?"
            r"(?:(low|normal|high|urgent)[ -]priority )?"
            r"task(?: to| called)? (.+)",
            text,
            flags=re.IGNORECASE
        )

        if task_match:

            priority, title = task_match.groups()

            deadline = None

            deadline_match = re.fullmatch(
                r"(.+?) by (.+)",
                title,
                flags=re.IGNORECASE
            )

            if deadline_match:

                title, deadline = deadline_match.groups()

            result = create_productivity_task(
                title=title.strip(),
                priority=(
                    priority.casefold()
                    if priority else "normal"
                ),
                due_at=deadline
            )

            return self.format_task_created(result)

        # --------------------------------------------------
        # TASK RETRIEVAL
        # --------------------------------------------------

        if normalized in {

            "show my tasks",
            "show my pending tasks",
            "list my tasks",
            "what are my tasks",
            "what tasks do i have"

        }:

            return self.format_tasks(
                list_productivity_tasks()
            )

        if normalized in {

            "show my overdue tasks",
            "what are my overdue tasks",
            "do i have overdue tasks"

        }:

            return self.format_tasks(
                get_overdue_productivity_tasks()
            )

        if normalized in {

            "show today's tasks",
            "show my tasks for today",
            "what are my tasks for today",
            "what are today's tasks",
            "what should i do today"

        }:

            return self.format_tasks(
                get_today_productivity_tasks()
            )

        if normalized in {

            "show my upcoming tasks",
            "what are my upcoming tasks",
            "show my tasks for this week"

        }:

            return self.format_tasks(
                get_upcoming_productivity_tasks(7)
            )

        project_match = re.fullmatch(
            r"show my (.+?) tasks",
            text,
            flags=re.IGNORECASE
        )

        if project_match:

            project = project_match.group(1)

            if project.casefold() in {
                "low priority",
                "normal priority",
                "high priority",
                "urgent priority"
            }:

                priority = project.split()[0].casefold()

                return self.format_tasks(
                    list_productivity_tasks(
                        priority=priority
                    )
                )

            return self.format_tasks(
                list_productivity_tasks(
                    project=project
                )
            )

        # --------------------------------------------------
        # PRODUCTIVITY STATISTICS
        # --------------------------------------------------

        if normalized in {

            "show my productivity statistics",
            "how productive am i",
            "show my task statistics"

        }:

            result = get_productivity_statistics()

            if not result["success"]:
                return self.error_response(result)

            return (
                f"Sir, you have {result['active']} "
                f"active tasks, "
                f"{result['completed']} completed tasks, "
                f"and {result['overdue']} overdue tasks. "
                f"Your overall completion rate is "
                f"{result['completion_rate']} percent."
            )

        if normalized in {

            "give me my productivity report",
            "give me my weekly productivity report",
            "show my weekly productivity report",
            "show my monthly productivity report"

        }:

            days = (
                30 if "monthly" in normalized else 7
            )

            result = get_productivity_report(days)

            if not result["success"]:
                return self.error_response(result)

            return (
                f"Over the last {days} days, sir, "
                f"you created {result['tasks_created']} "
                f"tasks and completed "
                f"{result['tasks_completed']} tasks."
            )

        # --------------------------------------------------
        # SCHEDULER STATUS
        # --------------------------------------------------

        if normalized in {

            "is my reminder scheduler running",
            "is the reminder scheduler running",
            "show scheduler status",
            "check reminder scheduler"

        }:

            result = get_reminder_scheduler_status()

            if result["running"]:

                return (
                    "The reminder scheduler is operational, "
                    f"sir. It checks reminders every "
                    f"{result['interval_seconds']} seconds."
                )

            return (
                "The reminder scheduler is currently "
                "not running, sir."
            )

        return None


productivity_commands = ProductivityCommands()


def handle_productivity_command(text):

    return productivity_commands.handle(text)
