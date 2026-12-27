
import uuid

from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from core.productivity.database import (
    productivity_db,
    load_productivity_settings,
    utc_now
)

from core.productivity.datetime_parser import (
    datetime_parser
)


class TaskManager:

    PRIORITIES = {
        "low",
        "normal",
        "high",
        "urgent"
    }

    STATUSES = {
        "pending",
        "in_progress",
        "completed",
        "cancelled"
    }

    PRIORITY_ORDER = """
        CASE priority
            WHEN 'urgent' THEN 1
            WHEN 'high' THEN 2
            WHEN 'normal' THEN 3
            ELSE 4
        END
    """

    def __init__(self, database=None):

        self.db = database or productivity_db

        self.settings = load_productivity_settings()

        self.config = self.settings.get("tasks", {})

        self.timezone = ZoneInfo(
            self.settings.get(
                "timezone", "Asia/Kolkata"
            )
        )

    # ======================================================
    # VALIDATION
    # ======================================================

    def validate_text(
        self,
        value,
        field,
        maximum,
        required=False
    ):

        if not isinstance(value, str):
            raise ValueError(f"{field} must be text.")

        value = value.strip()

        if required and not value:
            raise ValueError(f"{field} cannot be empty.")

        if len(value) > maximum:
            raise ValueError(f"{field} is too long.")

        return value

    def normalize_deadline(self, value):

        if value is None:
            return None

        if isinstance(value, str):

            try:

                value = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )

            except ValueError:

                parsed = datetime_parser.parse(value)

                if not parsed["success"]:
                    raise ValueError(parsed["error"])

                value = datetime.fromisoformat(
                    parsed["scheduled_at"]
                )

        if not isinstance(value, datetime):
            raise ValueError("Invalid task deadline.")

        if value.tzinfo is None:

            value = value.replace(
                tzinfo=self.timezone
            )

        return value.astimezone(
            timezone.utc
        ).isoformat(
            timespec="microseconds"
        )

    def validate_priority(self, priority):

        priority = str(priority).casefold().strip()

        if priority not in self.PRIORITIES:
            raise ValueError("Invalid task priority.")

        return priority

    # ======================================================
    # CREATE TASK
    # ======================================================

    def create_task(
        self,
        title,
        description="",
        project="",
        priority=None,
        due_at=None
    ):

        try:

            if not self.settings.get("enabled", True):
                raise ValueError("Productivity is disabled.")

            if not self.config.get("enabled", True):
                raise ValueError("Task management is disabled.")

            title = self.validate_text(
                title,
                "Title",
                self.config.get(
                    "maximum_title_characters", 200
                ),
                required=True
            )

            description = self.validate_text(
                description,
                "Description",
                self.config.get(
                    "maximum_description_characters", 4000
                )
            )

            project = self.validate_text(
                project,
                "Project",
                self.config.get(
                    "maximum_project_characters", 150
                )
            )

            priority = self.validate_priority(
                priority
                or self.config.get(
                    "default_priority", "normal"
                )
            )

            due_at = self.normalize_deadline(due_at)

            now = utc_now()

            if due_at and due_at <= now:
                raise ValueError(
                    "Task deadline must be in the future."
                )

            task_id = str(uuid.uuid4())

            with self.db.transaction(
                write=True
            ) as connection:

                active = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM tasks
                    WHERE status IN (
                        'pending', 'in_progress'
                    )
                    """
                ).fetchone()[0]

                if active >= self.config.get(
                    "maximum_pending_tasks", 1000
                ):

                    raise ValueError(
                        "Maximum active tasks reached."
                    )

                connection.execute(
                    """
                    INSERT INTO tasks (
                        id,
                        title,
                        description,
                        project,
                        priority,
                        status,
                        due_at,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        task_id,
                        title,
                        description,
                        project,
                        priority,
                        "pending",
                        due_at,
                        now,
                        now
                    )
                )

            return {
                "success": True,
                "task_id": task_id,
                "title": title,
                "project": project,
                "priority": priority,
                "due_at": due_at,
                "message": "Task created successfully."
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ======================================================
    # RETRIEVE TASK
    # ======================================================

    def get_task(self, task_id):

        task = self.db.fetch_one(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )

        if task is None:

            return {
                "success": False,
                "error": "Task not found."
            }

        task["overdue"] = self.is_overdue(task)

        return {
            "success": True,
            "task": task
        }

    def is_overdue(self, task):

        return bool(
            task.get("due_at")
            and task["status"] in {
                "pending", "in_progress"
            }
            and task["due_at"] < utc_now()
        )

    # ======================================================
    # LIST TASKS
    # ======================================================

    def list_tasks(
        self,
        status="active",
        project=None,
        priority=None,
        limit=50
    ):

        conditions = []

        parameters = []

        if status == "active":

            conditions.append(
                "status IN ('pending', 'in_progress')"
            )

        elif status is not None:

            if status not in self.STATUSES:

                return {
                    "success": False,
                    "error": "Invalid task status."
                }

            conditions.append("status = ?")

            parameters.append(status)

        if project is not None:

            conditions.append(
                "project = ? COLLATE NOCASE"
            )

            parameters.append(project.strip())

        if priority is not None:

            if priority not in self.PRIORITIES:

                return {
                    "success": False,
                    "error": "Invalid task priority."
                }

            conditions.append("priority = ?")

            parameters.append(priority)

        where = (
            "WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        limit = max(1, min(int(limit), 500))

        parameters.append(limit)

        tasks = self.db.fetch_all(
            f"""
            SELECT *
            FROM tasks
            {where}
            ORDER BY
                {self.PRIORITY_ORDER},
                due_at IS NULL,
                due_at ASC,
                created_at ASC
            LIMIT ?
            """,
            tuple(parameters)
        )

        for task in tasks:

            task["overdue"] = self.is_overdue(task)

        return {
            "success": True,
            "total_results": len(tasks),
            "tasks": tasks
        }

    # ======================================================
    # SEARCH TASKS
    # ======================================================

    def search_tasks(self, query, limit=30):

        query = str(query).strip()

        if not query:

            return {
                "success": False,
                "error": "Search query cannot be empty."
            }

        if len(query) > 500:

            return {
                "success": False,
                "error": "Search query is too long."
            }

        query = (
            query.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )

        pattern = f"%{query}%"

        tasks = self.db.fetch_all(
            f"""
            SELECT *
            FROM tasks
            WHERE title LIKE ? ESCAPE '\\'
               OR description LIKE ? ESCAPE '\\'
               OR project LIKE ? ESCAPE '\\'
            ORDER BY
                {self.PRIORITY_ORDER},
                created_at DESC
            LIMIT ?
            """,
            (
                pattern,
                pattern,
                pattern,
                max(1, min(int(limit), 100))
            )
        )

        return {
            "success": True,
            "total_results": len(tasks),
            "tasks": tasks
        }

    # ======================================================
    # UPDATE TASK
    # ======================================================

    def update_task(
        self,
        task_id,
        title=None,
        description=None,
        project=None,
        priority=None,
        due_at=None,
        clear_deadline=False
    ):

        try:

            fields = {}

            if title is not None:

                fields["title"] = self.validate_text(
                    title,
                    "Title",
                    self.config.get(
                        "maximum_title_characters", 200
                    ),
                    required=True
                )

            if description is not None:

                fields["description"] = self.validate_text(
                    description,
                    "Description",
                    self.config.get(
                        "maximum_description_characters",
                        4000
                    )
                )

            if project is not None:

                fields["project"] = self.validate_text(
                    project,
                    "Project",
                    self.config.get(
                        "maximum_project_characters", 150
                    )
                )

            if priority is not None:

                fields["priority"] = (
                    self.validate_priority(priority)
                )

            if clear_deadline and due_at is not None:

                raise ValueError(
                    "Cannot set and clear a deadline together."
                )

            if clear_deadline:

                fields["due_at"] = None

            elif due_at is not None:

                deadline = self.normalize_deadline(
                    due_at
                )

                if deadline <= utc_now():

                    raise ValueError(
                        "New deadline must be in the future."
                    )

                fields["due_at"] = deadline

            if not fields:

                raise ValueError(
                    "No task changes provided."
                )

            fields["updated_at"] = utc_now()

            assignments = ", ".join(
                f"{key} = ?"
                for key in fields
            )

            from .task_reminders import TaskReminderManager
            links = TaskReminderManager(self.db)
            links.initialize()
            with self.db.transaction(write=True) as conn:
                changed = conn.execute(
                    f"UPDATE tasks SET {assignments} WHERE id=? AND status IN ('pending','in_progress')",
                    (*fields.values(), task_id))
                if not changed.rowcount:
                    raise ValueError("Active task not found.")
                links.sync_pending(conn, task_id, "due_at" in fields)

            return self.get_task(task_id)

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ======================================================
    # TASK STATUS TRANSITIONS
    # ======================================================

    def change_status(self, task_id, status):

        if status in ("completed", "cancelled"):
            from .task_reminders import TaskReminderManager
            result = TaskReminderManager(self.db).close_task(task_id, status)
            return {**result, "task_id": task_id, "status": status, "message": (
                f"Task marked as {status}." if result["success"] else "Task transition not allowed."
            )}

        transitions = {
            "pending": {"in_progress"},
            "in_progress": {"pending"}
        }

        if status not in transitions:

            return {
                "success": False,
                "error": "Invalid task status."
            }

        allowed = transitions[status]

        placeholders = ",".join(
            "?" for _ in allowed
        )

        now = utc_now()

        completed_at = (
            now if status == "completed" else None
        )

        result = self.db.execute(
            f"""
            UPDATE tasks
            SET status = ?,
                completed_at = ?,
                updated_at = ?
            WHERE id = ?
              AND status IN ({placeholders})
            """,
            (
                status,
                completed_at,
                now,
                task_id,
                *allowed
            )
        )

        return {
            "success": result["rowcount"] == 1,
            "task_id": task_id,
            "status": status,
            "message": (
                f"Task marked as {status}."
                if result["rowcount"] == 1
                else "Task transition not allowed."
            )
        }

    def start_task(self, task_id):

        return self.change_status(
            task_id, "in_progress"
        )

    def pause_task(self, task_id):

        return self.change_status(
            task_id, "pending"
        )

    def complete_task(self, task_id):

        return self.change_status(
            task_id, "completed"
        )

    def cancel_task(self, task_id):

        return self.change_status(
            task_id, "cancelled"
        )

    # ======================================================
    # OVERDUE TASKS
    # ======================================================

    def get_overdue_tasks(self, limit=100):

        tasks = self.db.fetch_all(
            f"""
            SELECT *
            FROM tasks
            WHERE status IN (
                'pending', 'in_progress'
            )
              AND due_at IS NOT NULL
              AND due_at < ?
            ORDER BY
                {self.PRIORITY_ORDER},
                due_at ASC
            LIMIT ?
            """,
            (
                utc_now(),
                max(1, min(int(limit), 500))
            )
        )

        return {
            "success": True,
            "total_results": len(tasks),
            "tasks": tasks
        }

    # ======================================================
    # TODAY'S TASKS
    # ======================================================

    def get_today_tasks(self):

        now = datetime.now(self.timezone)

        start = now.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        end = start + timedelta(days=1)

        tasks = self.db.fetch_all(
            f"""
            SELECT *
            FROM tasks
            WHERE status IN (
                'pending', 'in_progress'
            )
              AND due_at >= ?
              AND due_at < ?
            ORDER BY
                {self.PRIORITY_ORDER},
                due_at ASC
            """,
            (
                self.normalize_deadline(start),
                self.normalize_deadline(end)
            )
        )

        return {
            "success": True,
            "date": now.date().isoformat(),
            "total_results": len(tasks),
            "tasks": tasks
        }

    # ======================================================
    # UPCOMING TASKS
    # ======================================================

    def get_upcoming_tasks(self, days=7):

        days = max(1, min(int(days), 365))

        now = datetime.now(timezone.utc)

        end = now + timedelta(days=days)

        tasks = self.db.fetch_all(
            f"""
            SELECT *
            FROM tasks
            WHERE status IN (
                'pending', 'in_progress'
            )
              AND due_at >= ?
              AND due_at <= ?
            ORDER BY
                due_at ASC,
                {self.PRIORITY_ORDER}
            """,
            (
                self.normalize_deadline(now),
                self.normalize_deadline(end)
            )
        )

        return {
            "success": True,
            "days": days,
            "total_results": len(tasks),
            "tasks": tasks
        }


task_manager = TaskManager()
