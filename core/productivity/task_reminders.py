
import uuid

from datetime import datetime, timezone, timedelta

from core.productivity.database import (
    productivity_db,
    load_productivity_settings,
    utc_now
)


class TaskReminderManager:

    def __init__(self, database=None):

        self.db = database or productivity_db

        self.settings = load_productivity_settings()

        self.config = self.settings.get("tasks", {})

    def initialize(self):

        self.db.execute(
            """
            CREATE TABLE IF NOT EXISTS task_reminders (

                task_id TEXT NOT NULL,

                reminder_id TEXT NOT NULL UNIQUE,

                minutes_before INTEGER NOT NULL
                    CHECK(minutes_before >= 0),

                created_at TEXT NOT NULL,

                PRIMARY KEY(task_id, minutes_before),

                FOREIGN KEY(task_id)
                    REFERENCES tasks(id)
                    ON DELETE CASCADE,

                FOREIGN KEY(reminder_id)
                    REFERENCES reminders(id)
                    ON DELETE CASCADE

            )
            """
        )

    # ======================================================
    # CREATE DEADLINE REMINDER
    # ======================================================

    def create_deadline_reminder(
        self,
        task_id,
        minutes_before=None
    ):

        try:

            if not self.settings.get("enabled", True):

                raise ValueError(
                    "Productivity engine is disabled."
                )

            reminder_config = self.settings["reminders"]

            if not reminder_config.get("enabled", True):

                raise ValueError(
                    "Reminders are disabled."
                )

            self.initialize()

            if minutes_before is None:

                minutes_before = self.config.get(
                    "default_deadline_reminder_minutes",
                    30
                )

            minutes_before = int(minutes_before)

            if not 0 <= minutes_before <= 10080:

                raise ValueError(
                    "Reminder lead time must be between "
                    "zero minutes and seven days."
                )

            with self.db.transaction(
                write=True
            ) as connection:

                row = connection.execute(
                    """
                    SELECT *
                    FROM tasks
                    WHERE id = ?
                      AND status IN (
                          'pending', 'in_progress'
                      )
                    """,
                    (task_id,)
                ).fetchone()

                if not row:

                    raise ValueError(
                        "Active task not found."
                    )

                task = dict(row)

                if not task["due_at"]:

                    raise ValueError(
                        "Task has no deadline."
                    )

                existing = connection.execute(
                    """
                    SELECT r.id, r.status
                    FROM task_reminders tr
                    JOIN reminders r
                      ON r.id = tr.reminder_id
                    WHERE tr.task_id = ?
                      AND tr.minutes_before = ?
                    """,
                    (task_id, minutes_before)
                ).fetchone()

                if existing and existing["status"] in ("cancelled", "delivered", "completed", "failed"):
                    connection.execute("DELETE FROM task_reminders WHERE reminder_id=?", (existing["id"],))
                elif existing:

                    return {
                        "success": False,
                        "error": (
                            "A reminder already exists "
                            "for this lead time."
                        ),
                        "reminder_id": existing["id"],
                        "status": existing["status"]
                    }

                deadline = datetime.fromisoformat(
                    task["due_at"]
                )

                scheduled = deadline - timedelta(
                    minutes=minutes_before
                )

                now = utc_now()

                scheduled_at = scheduled.astimezone(
                    timezone.utc
                ).isoformat(
                    timespec="microseconds"
                )

                if scheduled_at <= now:

                    raise ValueError(
                        "Deadline reminder time has passed."
                    )

                pending = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM reminders
                    WHERE status IN (
                        'pending', 'processing'
                    )
                    """
                ).fetchone()[0]

                if pending >= reminder_config.get(
                    "maximum_pending_reminders", 500
                ):

                    raise ValueError(
                        "Maximum pending reminders reached."
                    )

                reminder_id = str(uuid.uuid4())

                title = (
                    f"Task deadline: {task['title']}"
                )[:reminder_config.get(
                    "maximum_title_characters", 200
                )]

                description = (
                    f"Project: "
                    f"{task['project'] or 'General'}. "
                    f"Deadline is approaching."
                )[:reminder_config.get(
                    "maximum_description_characters", 2000
                )]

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
                        task["priority"],
                        "pending",
                        now,
                        now
                    )
                )

                connection.execute(
                    """
                    INSERT INTO task_reminders (
                        task_id,
                        reminder_id,
                        minutes_before,
                        created_at
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        task_id,
                        reminder_id,
                        minutes_before,
                        now
                    )
                )

            return {
                "success": True,
                "task_id": task_id,
                "reminder_id": reminder_id,
                "scheduled_at": scheduled_at,
                "minutes_before": minutes_before
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ======================================================
    # LIST TASK REMINDERS
    # ======================================================

    def sync_pending(self, conn, task_id, move):
        task = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        now = utc_now()
        config = self.settings["reminders"]
        for row in conn.execute("""
            SELECT r.*, tr.minutes_before FROM reminders r JOIN task_reminders tr
            ON tr.reminder_id=r.id WHERE tr.task_id=? AND r.status='pending'
        """, (task_id,)):
            if not task["due_at"]:
                conn.execute("UPDATE reminders SET status='cancelled', updated_at=? WHERE id=?", (now, row["id"]))
                continue
            stamp = row["scheduled_at"]
            if move:
                stamp = (datetime.fromisoformat(task["due_at"]) -
                         timedelta(minutes=row["minutes_before"])).isoformat(timespec="microseconds")
                if stamp <= now:
                    raise ValueError("Cancel the linked reminder first or choose a later deadline.")
                conn.execute("UPDATE reminders SET delivery_attempts=0,last_attempt_at=NULL WHERE id=?",
                             (row["id"],))
            conn.execute("""UPDATE reminders SET scheduled_at=?,title=?,description=?,priority=?,updated_at=?
                            WHERE id=?""", (stamp, ("Task deadline: " + task["title"])[:config["maximum_title_characters"]],
                            f"Project: {task['project'] or 'General'}. Deadline is approaching."[:config["maximum_description_characters"]],
                            task["priority"], now, row["id"]))

    def list_task_reminders(self, task_id):

        self.initialize()

        reminders = self.db.fetch_all(
            """
            SELECT
                r.*,
                tr.minutes_before
            FROM task_reminders tr
            JOIN reminders r
              ON r.id = tr.reminder_id
            WHERE tr.task_id = ?
            ORDER BY r.scheduled_at ASC
            """,
            (task_id,)
        )

        return {
            "success": True,
            "total_results": len(reminders),
            "reminders": reminders
        }

    # ======================================================
    # COMPLETE OR CANCEL TASK AND ITS REMINDERS
    # ======================================================

    def close_task(self, task_id, status="completed"):

        if status not in {
            "completed", "cancelled"
        }:

            return {
                "success": False,
                "error": "Invalid closing status."
            }

        self.initialize()

        now = utc_now()

        with self.db.transaction(
            write=True
        ) as connection:

            result = connection.execute(
                """
                UPDATE tasks
                SET status = ?,
                    completed_at = ?,
                    updated_at = ?
                WHERE id = ?
                  AND status IN (
                      'pending', 'in_progress'
                  )
                """,
                (
                    status,
                    now if status == "completed" else None,
                    now,
                    task_id
                )
            )

            if result.rowcount != 1:

                return {
                    "success": False,
                    "error": "Active task not found."
                }

            cancelled = connection.execute(
                """
                UPDATE reminders
                SET status = 'cancelled',
                    updated_at = ?
                WHERE status = 'pending'
                  AND id IN (
                      SELECT reminder_id
                      FROM task_reminders
                      WHERE task_id = ?
                  )
                """,
                (now, task_id)
            )

            cancelled_count = cancelled.rowcount

        return {
            "success": True,
            "task_id": task_id,
            "status": status,
            "cancelled_reminders": cancelled_count
        }


task_reminder_manager = TaskReminderManager()
