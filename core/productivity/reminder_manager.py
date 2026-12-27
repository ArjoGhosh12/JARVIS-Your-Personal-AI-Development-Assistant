
import uuid

from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from core.productivity.database import (
    productivity_db,
    load_productivity_settings,
    utc_now
)


class ReminderManager:

    PRIORITIES = {
        "low",
        "normal",
        "high",
        "urgent"
    }

    STATUSES = {
        "pending",
        "processing",
        "delivered",
        "completed",
        "cancelled",
        "failed"
    }

    def __init__(self, database=None):

        self.db = (
            database
            if database is not None
            else productivity_db
        )

        self.settings = load_productivity_settings()

        self.config = self.settings["reminders"]

        self.timezone = ZoneInfo(
            self.settings["timezone"]
        )

    # ======================================================
    # VALIDATION
    # ======================================================

    def validate_title(self, title):

        if not isinstance(title, str):

            raise ValueError(
                "Reminder title must be a string."
            )

        title = title.strip()

        if not title:

            raise ValueError(
                "Reminder title cannot be empty."
            )

        if len(title) > self.config.get(
            "maximum_title_characters",
            200
        ):

            raise ValueError(
                "Reminder title is too long."
            )

        return title

    def validate_description(self, description):

        if not isinstance(description, str):

            raise ValueError(
                "Description must be a string."
            )

        description = description.strip()

        if len(description) > self.config.get(
            "maximum_description_characters",
            2000
        ):

            raise ValueError(
                "Reminder description is too long."
            )

        return description

    def normalize_datetime(self, value):

        if isinstance(value, str):

            value = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

        if not isinstance(value, datetime):

            raise ValueError(
                "Invalid reminder date and time."
            )

        if value.tzinfo is None or value.utcoffset() is None:

            value = value.replace(
                tzinfo=self.timezone
            )

        return value.astimezone(
            timezone.utc
        ).isoformat(
            timespec="microseconds"
        )

    # ======================================================
    # CREATE REMINDER
    # ======================================================

    def create_reminder(
        self,
        title,
        scheduled_at,
        description="",
        priority="normal"
    ):

        try:

            if not self.settings.get("enabled", True):

                raise ValueError(
                    "Productivity engine is disabled."
                )

            if not self.config.get("enabled", True):

                raise ValueError(
                    "Reminders are disabled."
                )

            title = self.validate_title(title)

            description = self.validate_description(
                description
            )

            priority = str(priority).casefold()

            if priority not in self.PRIORITIES:

                raise ValueError(
                    "Invalid reminder priority."
                )

            scheduled_at = self.normalize_datetime(
                scheduled_at
            )

            now = utc_now()

            if scheduled_at <= now:

                raise ValueError(
                    "Reminder must be scheduled in the future."
                )

            reminder_id = str(uuid.uuid4())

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

                if pending >= self.config.get(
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
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        reminder_id,
                        title,
                        description,
                        scheduled_at,
                        self.settings["timezone"],
                        priority,
                        "pending",
                        now,
                        now
                    )
                )

            local_time = datetime.fromisoformat(
                scheduled_at
            ).astimezone(self.timezone)

            return {

                "success": True,

                "reminder_id": reminder_id,

                "title": title,

                "scheduled_at": scheduled_at,

                "local_time": local_time.isoformat(),

                "priority": priority,

                "message": "Reminder created successfully."
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ======================================================
    # RELATIVE REMINDER
    # ======================================================

    def remind_in(
        self,
        title,
        minutes,
        description="",
        priority="normal"
    ):

        try:

            minutes = float(minutes)

            if not 0 < minutes <= 525600:

                raise ValueError(
                    "Reminder duration must be positive "
                    "and no longer than one year."
                )

            scheduled_at = (
                datetime.now(timezone.utc)
                + timedelta(minutes=minutes)
            )

            return self.create_reminder(
                title=title,
                scheduled_at=scheduled_at,
                description=description,
                priority=priority
            )

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ======================================================
    # GET REMINDER
    # ======================================================

    def get_reminder(self, reminder_id):

        reminder = self.db.fetch_one(
            """
            SELECT *
            FROM reminders
            WHERE id = ?
            """,
            (reminder_id,)
        )

        if not reminder:

            return {
                "success": False,
                "error": "Reminder not found."
            }

        return {
            "success": True,
            "reminder": reminder
        }

    # ======================================================
    # LIST REMINDERS
    # ======================================================

    def list_reminders(
        self,
        status="pending",
        limit=50
    ):

        limit = max(
            1,
            min(int(limit), 500)
        )

        if status is not None:

            if status not in self.STATUSES:

                return {
                    "success": False,
                    "error": "Invalid reminder status."
                }

            reminders = self.db.fetch_all(
                """
                SELECT *
                FROM reminders
                WHERE status = ?
                ORDER BY scheduled_at ASC, id ASC
                LIMIT ?
                """,
                (status, limit)
            )

        else:

            reminders = self.db.fetch_all(
                """
                SELECT *
                FROM reminders
                ORDER BY scheduled_at ASC, id ASC
                LIMIT ?
                """,
                (limit,)
            )

        return {
            "success": True,
            "total_results": len(reminders),
            "reminders": reminders
        }

    # ======================================================
    # TODAY'S REMINDERS
    # ======================================================

    def get_today_reminders(self):

        local_now = datetime.now(
            self.timezone
        )

        start = local_now.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        end = start + timedelta(days=1)

        reminders = self.db.fetch_all(
            """
            SELECT *
            FROM reminders
            WHERE scheduled_at >= ?
              AND scheduled_at < ?
              AND status != 'cancelled'
            ORDER BY scheduled_at ASC
            """,
            (
                self.normalize_datetime(start),
                self.normalize_datetime(end)
            )
        )

        return {
            "success": True,
            "date": local_now.date().isoformat(),
            "total_results": len(reminders),
            "reminders": reminders
        }

    # ======================================================
    # DUE REMINDERS
    # ======================================================

    def get_due_reminders(self, limit=20):

        limit = max(
            1,
            min(int(limit), 100)
        )

        reminders = self.db.fetch_all(
            """
            SELECT *
            FROM reminders
            WHERE status = 'pending'
              AND scheduled_at <= ?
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
            (utc_now(), limit)
        )

        return {
            "success": True,
            "total_results": len(reminders),
            "reminders": reminders
        }

    # ======================================================
    # CANCEL REMINDER
    # ======================================================

    def edit_pending(self, reminder_id, title, description, priority, scheduled_at=None):
        from .task_reminders import TaskReminderManager
        TaskReminderManager(self.db).initialize()
        title = self.validate_title(title)
        description = self.validate_description(description)
        if priority not in self.PRIORITIES:
            raise ValueError("Invalid priority.")
        stamp = self.normalize_datetime(scheduled_at) if scheduled_at else None
        with self.db.transaction(write=True) as conn:
            now = utc_now()
            if stamp and stamp <= now:
                raise ValueError("Choose a future reminder time.")
            if conn.execute("SELECT 1 FROM task_reminders WHERE reminder_id=?", (reminder_id,)).fetchone():
                raise ValueError("Edit the linked task instead.")
            if not conn.execute("""UPDATE reminders SET title=?,description=?,priority=?,updated_at=?,
                    scheduled_at=coalesce(?,scheduled_at),
                    delivery_attempts=CASE WHEN ? IS NULL THEN delivery_attempts ELSE 0 END,
                    last_attempt_at=CASE WHEN ? IS NULL THEN last_attempt_at ELSE NULL END
                    WHERE status='pending' AND id=?""",
                    (title, description, priority, now, stamp, stamp, stamp, reminder_id)).rowcount:
                raise ValueError("Pending reminder not found.")
        return {"success": True}

    def cancel_reminder(self, reminder_id):

        result = self.db.execute(
            """
            UPDATE reminders
            SET status = 'cancelled',
                updated_at = ?
            WHERE id = ?
              AND status = 'pending'
            """,
            (utc_now(), reminder_id)
        )

        return {
            "success": result["rowcount"] == 1,
            "reminder_id": reminder_id,
            "message": (
                "Reminder cancelled."
                if result["rowcount"] == 1
                else "No cancellable reminder found."
            )
        }

    # ======================================================
    # COMPLETE REMINDER
    # ======================================================

    def complete_reminder(self, reminder_id):

        now = utc_now()

        result = self.db.execute(
            """
            UPDATE reminders
            SET status = 'completed',
                completed_at = ?,
                updated_at = ?
            WHERE id = ?
              AND status IN (
                  'pending',
                  'delivered'
              )
            """,
            (now, now, reminder_id)
        )

        return {
            "success": result["rowcount"] == 1,
            "reminder_id": reminder_id,
            "message": (
                "Reminder completed."
                if result["rowcount"] == 1
                else "Reminder cannot be completed."
            )
        }

    # ======================================================
    # RESCHEDULE REMINDER
    # ======================================================

    def reschedule_reminder(
        self,
        reminder_id,
        scheduled_at
    ):

        try:

            scheduled_at = self.normalize_datetime(
                scheduled_at
            )

            now = utc_now()

            if scheduled_at <= now:

                raise ValueError(
                    "New reminder time must be in the future."
                )

            result = self.db.execute(
                """
                UPDATE reminders
                SET scheduled_at = ?,
                    updated_at = ?,
                    delivery_attempts = 0,
                    last_attempt_at = NULL
                WHERE id = ?
                  AND status = 'pending'
                """,
                (
                    scheduled_at,
                    now,
                    reminder_id
                )
            )

            return {
                "success": result["rowcount"] == 1,
                "reminder_id": reminder_id,
                "scheduled_at": scheduled_at
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }


reminder_manager = ReminderManager()
