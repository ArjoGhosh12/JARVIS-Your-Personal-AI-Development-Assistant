
import uuid

from core.productivity.database import (
    productivity_db,
    load_productivity_settings,
    utc_now
)


NOTIFICATION_SCHEMA = """

CREATE TABLE IF NOT EXISTS notification_queue (

    id TEXT PRIMARY KEY,

    reminder_id TEXT NOT NULL,

    occurrence_at TEXT NOT NULL,

    title TEXT NOT NULL,

    message TEXT NOT NULL,

    priority TEXT NOT NULL DEFAULT 'normal',

    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN (
            'pending',
            'acknowledged'
        )),

    created_at TEXT NOT NULL,

    acknowledged_at TEXT,

    UNIQUE(reminder_id, occurrence_at),

    FOREIGN KEY(reminder_id)
        REFERENCES reminders(id)
        ON DELETE CASCADE

);

"""


class NotificationManager:

    def __init__(self, database=None):

        self.db = database or productivity_db

        self.settings = load_productivity_settings()

        self.config = self.settings.get(
            "notification_queue", {}
        )

    def initialize(self):

        self.db.execute(NOTIFICATION_SCHEMA)

        self.db.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_notification_queue_status
            ON notification_queue(status, created_at)
            """
        )

    # ======================================================
    # CREATE NOTIFICATION INSIDE EXISTING TRANSACTION
    # ======================================================

    def enqueue_in_transaction(
        self,
        connection,
        reminder
    ):

        if not self.config.get("enabled", True):

            raise RuntimeError(
                "Notification queue is disabled."
            )

        existing = connection.execute(
            """
            SELECT id
            FROM notification_queue
            WHERE reminder_id = ?
              AND occurrence_at = ?
            """,
            (
                reminder["id"],
                reminder["scheduled_at"]
            )
        ).fetchone()

        if existing:

            return {
                "success": True,
                "duplicate": True,
                "notification_id": existing["id"]
            }

        pending = connection.execute(
            """
            SELECT COUNT(*)
            FROM notification_queue
            WHERE status = 'pending'
            """
        ).fetchone()[0]

        if pending >= self.config.get(
            "maximum_pending_notifications",
            1000
        ):

            raise RuntimeError(
                "Notification queue is full."
            )

        notification_id = str(uuid.uuid4())

        title = reminder["title"]

        description = reminder.get(
            "description", ""
        )

        message = f"Reminder: {title}"

        if description:

            message += f". {description}"

        message = message[:self.config.get(
            "maximum_message_characters",
            2500
        )]

        now = utc_now()

        connection.execute(
            """
            INSERT INTO notification_queue (
                id,
                reminder_id,
                occurrence_at,
                title,
                message,
                priority,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                notification_id,
                reminder["id"],
                reminder["scheduled_at"],
                title,
                message,
                reminder["priority"],
                "pending",
                now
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
                reminder["id"],
                "persistent_queue",
                "queued",
                message,
                now
            )
        )

        return {
            "success": True,
            "duplicate": False,
            "notification_id": notification_id
        }

    # ======================================================
    # LIST PENDING NOTIFICATIONS
    # ======================================================

    def list_pending(self, limit=20):

        self.initialize()

        limit = max(
            1,
            min(int(limit), 100)
        )

        notifications = self.db.fetch_all(
            """
            SELECT *
            FROM notification_queue
            WHERE status = 'pending'
            ORDER BY
                CASE priority
                    WHEN 'urgent' THEN 1
                    WHEN 'high' THEN 2
                    WHEN 'normal' THEN 3
                    ELSE 4
                END,
                created_at ASC
            LIMIT ?
            """,
            (limit,)
        )

        return {
            "success": True,
            "total_results": len(notifications),
            "notifications": notifications
        }

    # ======================================================
    # ACKNOWLEDGE NOTIFICATION
    # ======================================================

    def acknowledge(self, notification_id):

        self.initialize()

        result = self.db.execute(
            """
            UPDATE notification_queue
            SET status = 'acknowledged',
                acknowledged_at = ?
            WHERE id = ?
              AND status = 'pending'
            """,
            (
                utc_now(),
                notification_id
            )
        )

        return {
            "success": result["rowcount"] == 1,
            "notification_id": notification_id
        }

    # ======================================================
    # NOTIFICATION HISTORY
    # ======================================================

    def history(self, limit=50):

        limit = max(
            1,
            min(int(limit), 200)
        )

        records = self.db.fetch_all(
            """
            SELECT *
            FROM notification_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )

        return {
            "success": True,
            "total_results": len(records),
            "history": records
        }

    def statistics(self):

        self.initialize()

        rows = self.db.fetch_all(
            """
            SELECT status, COUNT(*) AS total
            FROM notification_queue
            GROUP BY status
            """
        )

        return {
            "success": True,
            "notifications": {
                row["status"]: row["total"]
                for row in rows
            }
        }


notification_manager = NotificationManager()
