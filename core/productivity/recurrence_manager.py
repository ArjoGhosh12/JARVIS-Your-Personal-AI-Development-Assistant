
import json
import uuid

from datetime import datetime, timezone

from core.productivity.database import (
    productivity_db,
    load_productivity_settings,
    utc_now
)

from core.productivity.reminder_manager import (
    ReminderManager
)

from core.productivity.recurrence_parser import (
    recurrence_parser
)


class RecurrenceManager:

    def __init__(self, database=None):

        self.db = database or productivity_db

        self.settings = load_productivity_settings()

        self.reminders = ReminderManager(
            database=self.db
        )

        self.parser = recurrence_parser

    # ======================================================
    # CREATE RECURRING REMINDER
    # ======================================================

    def create_recurring_reminder(
        self,
        title,
        expression,
        description="",
        priority="normal"
    ):

        try:

            if not self.settings.get("enabled", True):

                raise ValueError(
                    "Productivity engine is disabled."
                )

            config = self.settings["reminders"]

            if not config.get("enabled", True):

                raise ValueError(
                    "Reminders are disabled."
                )

            title = self.reminders.validate_title(
                title
            )

            description = (
                self.reminders.validate_description(
                    description
                )
            )

            priority = str(priority).casefold()

            if priority not in self.reminders.PRIORITIES:

                raise ValueError(
                    "Invalid reminder priority."
                )

            parsed = self.parser.parse(expression)

            if not parsed["success"]:

                return parsed

            reminder_id = str(uuid.uuid4())

            now = utc_now()

            rule = parsed["rule"]

            scheduled_at = parsed[
                "next_scheduled_at"
            ]

            with self.db.transaction(
                write=True
            ) as connection:

                pending = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM reminders
                    WHERE status IN (
                        'pending',
                        'processing'
                    )
                    """
                ).fetchone()[0]

                if pending >= config.get(
                    "maximum_pending_reminders",
                    500
                ):

                    raise ValueError(
                        "Maximum pending reminders reached."
                    )

                connection.execute(
                    """
                    INSERT INTO reminders (
                        id,
                        title,
                        description,
                        scheduled_at,
                        timezone,
                        priority,
                        status,
                        recurrence,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        reminder_id,
                        title,
                        description,
                        scheduled_at,
                        rule["timezone"],
                        priority,
                        "pending",
                        json.dumps(rule),
                        now,
                        now
                    )
                )

            return {

                "success": True,

                "reminder_id": reminder_id,

                "title": title,

                "recurrence": rule,

                "description": parsed["description"],

                "scheduled_at": scheduled_at,

                "local_time": parsed["next_local_time"],

                "message": "Recurring reminder created."
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ======================================================
    # CALCULATE NEXT SCHEDULE
    # ======================================================

    def calculate_next_schedule(
        self,
        reminder,
        after=None
    ):

        raw_rule = reminder.get("recurrence")

        if not raw_rule:

            return None

        rule = json.loads(raw_rule)

        scheduled = datetime.fromisoformat(
            reminder["scheduled_at"]
        )

        if after is None:

            after = datetime.now(timezone.utc)

        reference = max(
            scheduled,
            after
        )

        next_time = self.parser.next_occurrence(
            rule,
            after=reference
        )

        return next_time.astimezone(
            timezone.utc
        ).isoformat(
            timespec="microseconds"
        )

    # ======================================================
    # LIST RECURRING REMINDERS
    # ======================================================

    def list_recurring_reminders(self):

        reminders = self.db.fetch_all(
            """
            SELECT *
            FROM reminders
            WHERE recurrence IS NOT NULL
              AND status IN (
                  'pending',
                  'processing'
              )
            ORDER BY scheduled_at ASC
            """
        )

        for reminder in reminders:

            reminder["recurrence"] = json.loads(
                reminder["recurrence"]
            )

        return {
            "success": True,
            "total_results": len(reminders),
            "reminders": reminders
        }


recurrence_manager = RecurrenceManager()
