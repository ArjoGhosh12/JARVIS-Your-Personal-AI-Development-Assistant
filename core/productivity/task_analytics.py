
from datetime import datetime, timezone, timedelta

from core.productivity.database import (
    productivity_db,
    utc_now
)


class TaskAnalytics:

    def __init__(self, database=None):

        self.db = database or productivity_db

    # ======================================================
    # OVERALL STATISTICS
    # ======================================================

    def statistics(self):

        with self.db.transaction() as connection:

            rows = connection.execute(
                """
                SELECT status, COUNT(*) AS total
                FROM tasks
                GROUP BY status
                """
            ).fetchall()

            counts = {
                row["status"]: row["total"]
                for row in rows
            }

            pending = counts.get("pending", 0)

            in_progress = counts.get(
                "in_progress", 0
            )

            completed = counts.get("completed", 0)

            cancelled = counts.get("cancelled", 0)

            overdue = connection.execute(
                """
                SELECT COUNT(*)
                FROM tasks
                WHERE status IN (
                    'pending', 'in_progress'
                )
                  AND due_at IS NOT NULL
                  AND due_at < ?
                """,
                (utc_now(),)
            ).fetchone()[0]

            priority_rows = connection.execute(
                """
                SELECT priority, COUNT(*) AS total
                FROM tasks
                WHERE status IN (
                    'pending', 'in_progress'
                )
                GROUP BY priority
                """
            ).fetchall()

        total = sum(counts.values())

        actionable = total - cancelled

        completion_rate = (
            completed / actionable * 100
            if actionable
            else 0.0
        )

        return {
            "success": True,
            "total_tasks": total,
            "pending": pending,
            "in_progress": in_progress,
            "completed": completed,
            "cancelled": cancelled,
            "active": pending + in_progress,
            "overdue": overdue,
            "completion_rate": round(
                completion_rate, 2
            ),
            "active_priorities": {
                row["priority"]: row["total"]
                for row in priority_rows
            }
        }

    # ======================================================
    # PROJECT ANALYTICS
    # ======================================================

    def project_statistics(self):

        rows = self.db.fetch_all(
            """
            SELECT
                COALESCE(
                    NULLIF(project, ''),
                    'General'
                ) AS project,

                COUNT(*) AS total_tasks,

                SUM(
                    CASE WHEN status = 'completed'
                    THEN 1 ELSE 0 END
                ) AS completed,

                SUM(
                    CASE WHEN status IN (
                        'pending', 'in_progress'
                    )
                    THEN 1 ELSE 0 END
                ) AS active,

                SUM(
                    CASE WHEN status = 'cancelled'
                    THEN 1 ELSE 0 END
                ) AS cancelled,

                SUM(
                    CASE WHEN status IN (
                        'pending', 'in_progress'
                    )
                    AND due_at IS NOT NULL
                    AND due_at < ?
                    THEN 1 ELSE 0 END
                ) AS overdue

            FROM tasks

            GROUP BY
                COALESCE(
                    NULLIF(project, ''),
                    'General'
                ) COLLATE NOCASE

            ORDER BY active DESC, project ASC
            """,
            (utc_now(),)
        )

        for row in rows:

            denominator = (
                row["total_tasks"] - row["cancelled"]
            )

            row["completion_rate"] = round(
                row["completed"] / denominator * 100,
                2
            ) if denominator else 0.0

        return {
            "success": True,
            "total_projects": len(rows),
            "projects": rows
        }

    # ======================================================
    # RECENT PRODUCTIVITY
    # ======================================================

    def productivity_report(self, days=7):

        days = max(1, min(int(days), 365))

        now = datetime.now(timezone.utc)

        start = (
            now - timedelta(days=days)
        ).isoformat(timespec="microseconds")

        end = now.isoformat(
            timespec="microseconds"
        )

        with self.db.transaction() as connection:

            created = connection.execute(
                """
                SELECT COUNT(*)
                FROM tasks
                WHERE created_at >= ?
                  AND created_at <= ?
                """,
                (start, end)
            ).fetchone()[0]

            completed = connection.execute(
                """
                SELECT COUNT(*)
                FROM tasks
                WHERE status = 'completed'
                  AND completed_at >= ?
                  AND completed_at <= ?
                """,
                (start, end)
            ).fetchone()[0]

            completion_times = connection.execute(
                """
                SELECT created_at, completed_at
                FROM tasks
                WHERE status = 'completed'
                  AND completed_at >= ?
                  AND completed_at <= ?
                """,
                (start, end)
            ).fetchall()

        durations = []

        for row in completion_times:

            created_at = datetime.fromisoformat(
                row["created_at"]
            )

            completed_at = datetime.fromisoformat(
                row["completed_at"]
            )

            duration = (
                completed_at - created_at
            ).total_seconds() / 3600

            if duration >= 0:
                durations.append(duration)

        average = (
            sum(durations) / len(durations)
            if durations
            else None
        )

        return {
            "success": True,
            "period_days": days,
            "tasks_created": created,
            "tasks_completed": completed,
            "net_task_inflow": created - completed,
            "average_completion_hours": (
                round(average, 2)
                if average is not None
                else None
            ),
            "average_completed_per_day": round(
                completed / days, 2
            )
        }


task_analytics = TaskAnalytics()
