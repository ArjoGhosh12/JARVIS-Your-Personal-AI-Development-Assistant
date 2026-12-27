"""Local dashboard projections. Delivery reads never acquire channel leases."""
from collections import Counter
from datetime import datetime, timedelta, time, timezone
import json
from zoneinfo import ZoneInfo

from .database import utc_now
from .task_analytics import TaskAnalytics
from .task_reminders import TaskReminderManager
from .notification_delivery import NotificationDeliveryManager
from .recurrence_manager import RecurrenceManager
from .recurrence_parser import recurrence_parser
from .briefing_settings import settings
from .briefing_scheduler import scheduler
from .reminder_scheduler import reminder_scheduler


class Dashboard:
    def __init__(self, db):
        self.db = db
        self.zone = ZoneInfo(db.settings["timezone"])
        self.delivery = NotificationDeliveryManager(db)
        self.delivery.initialize()
        TaskReminderManager(db).initialize()

    def overview(self):
        stats = TaskAnalytics(self.db)
        now = utc_now()
        counts = self.db.fetch_one("""
            SELECT (SELECT count(*) FROM reminders WHERE status='pending') reminders,
            (SELECT count(*) FROM notification_queue WHERE status='pending') notifications,
            (SELECT count(*) FROM tasks WHERE status IN ('pending','in_progress')
             AND due_at BETWEEN ? AND ?) deadlines
        """, (now, (datetime.fromisoformat(now)+timedelta(days=7)).isoformat(timespec="microseconds")))
        upcoming = self.db.fetch_all("""
            SELECT id,title,due_at stamp,'tasks' kind,priority FROM tasks
            WHERE status IN ('pending','in_progress') AND due_at>=?
            UNION ALL SELECT id,title,scheduled_at,'reminders',priority FROM reminders
            WHERE status='pending' AND scheduled_at>=? ORDER BY stamp LIMIT 10
        """, (now, now))
        return dict(counts=counts, tasks=stats.statistics(), projects=stats.project_statistics()["projects"],
                    upcoming=upcoming, scheduler=reminder_scheduler.status()["running"],
                    briefing=scheduler.status(), week=self.analytics(7)["daily"])

    def records(self, kind, q, status, priority, sort, offset, limit, item_id=None):
        table = "notification_queue" if kind == "notifications" else kind
        body = "message" if kind == "notifications" else "description"
        where = [f"(instr(lower(title),lower(?)) OR instr(lower({body}),lower(?))" +
                 (" OR instr(lower(project),lower(?)))" if kind == "tasks" else ")")]
        args = [q] * (3 if kind == "tasks" else 2)
        if item_id:
            where.append("id=?")
            args.append(item_id)
        if priority:
            where.append("priority=?")
            args.append(priority)
        if status == "active":
            where.append("status IN ('pending','in_progress')")
        elif status == "overdue" and kind == "tasks":
            where.append("status IN ('pending','in_progress') AND due_at<?")
            args.append(utc_now())
        elif status != "all":
            where.append("status=?")
            args.append(status)
        order = {"tasks": "due_at IS NULL,due_at", "reminders": "scheduled_at",
                 "notifications": "occurrence_at DESC"}[kind]
        if sort == "priority":
            order = "CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END," + order
        elif sort == "created":
            order = "created_at DESC"
        source = f" FROM {table} WHERE " + " AND ".join(where)
        fields = "*"
        if kind == "reminders":
            fields += ",(SELECT task_id FROM task_reminders WHERE reminder_id=reminders.id) task_id"
            fields += """,(SELECT id FROM notification_queue WHERE reminder_id=reminders.id
                         ORDER BY occurrence_at DESC LIMIT 1) last_notification"""
        with self.db.transaction() as conn:
            total = conn.execute("SELECT count(*)" + source, args).fetchone()[0]
            rows = [dict(r) for r in conn.execute("SELECT " + fields + source +
                    f" ORDER BY {order},id LIMIT ? OFFSET ?", (*args, limit, offset))]
            if kind == "reminders":
                for row in rows:
                    if row["recurrence"]:
                        row["repeat_description"] = recurrence_parser.describe(json.loads(row["recurrence"]))
            if kind == "notifications":
                now = utc_now()
                rows = [dict(self.delivery._status(conn, r["id"], now), occurrence_at=r["occurrence_at"])
                        for r in rows]
                for row in rows:
                    for channel in row["channels"].values():
                        channel.pop("owner", None)
        return dict(items=rows, total=total, limit=limit)

    def calendar(self, start, end):
        # Half-open local date interval, capped by the route.
        lo, hi = [datetime.combine(d, time.min, self.zone) for d in (start,end)]
        events = []

        def add(stamp, kind, row):
            local = stamp.astimezone(self.zone)
            if lo <= local < hi:
                events.append(dict(stamp=local.isoformat(), kind=kind, **{
                    k: row[k] for k in ("id","title","priority")}))

        bounds = tuple(d.astimezone(timezone.utc).isoformat(timespec="microseconds") for d in (lo,hi))
        for row in self.db.fetch_all("""SELECT * FROM tasks WHERE status!='cancelled'
                AND due_at>=? AND due_at<?""", bounds):
            add(datetime.fromisoformat(row["due_at"]), "tasks", row)
        manager = RecurrenceManager(self.db)
        for row in self.db.fetch_all("""SELECT * FROM reminders WHERE status='pending'
                AND scheduled_at<? AND (recurrence IS NOT NULL OR
                scheduled_at>=?)""", (bounds[1], bounds[0])):
            stamp = datetime.fromisoformat(row["scheduled_at"])
            for _ in range((end-start).days+2):
                if stamp >= hi:
                    break
                add(stamp, "reminders", row)
                if not row["recurrence"]:
                    break
                stamp = datetime.fromisoformat(manager.calculate_next_schedule(
                    row, max(stamp, lo-timedelta(microseconds=1))))
        for row in self.db.fetch_all("""SELECT * FROM notification_queue
                WHERE occurrence_at>=? AND occurrence_at<?""", bounds):
            add(datetime.fromisoformat(row["occurrence_at"]), "notifications", row)
        c = settings()
        if c.enabled:
            for i in range(-1,(end-start).days+1):
                add(datetime.combine(start+timedelta(days=i), time.fromisoformat(c.time), ZoneInfo(c.timezone)),
                    "briefing", dict(id="", title="Daily briefing", priority="normal"))
        return sorted(events, key=lambda e:e["stamp"])

    def analytics(self, days):
        now = datetime.now(self.zone)
        first = now.date()-timedelta(days=days-1)
        daily = {(first+timedelta(days=i)).isoformat(): dict(created=0, completed=0) for i in range(days)}
        projects, priorities, overdue, weeks = (Counter() for _ in range(4))
        hours = []
        eligible = done = 0
        for day in daily:
            weeks[datetime.fromisoformat(day).strftime("%G-W%V")] = 0
        for row in self.db.fetch_all("""SELECT created_at,completed_at,due_at,status,priority,project
                FROM tasks WHERE created_at>=? OR completed_at>=? OR status IN ('pending','in_progress')""",
                ((first-timedelta(days=1)).isoformat(),)*2):
            created = datetime.fromisoformat(row["created_at"])
            day = created.astimezone(self.zone).date().isoformat()
            if day in daily:
                daily[day]["created"] += 1
                eligible += row["status"] != "cancelled"
                done += row["status"] == "completed"
            if row["status"] in ("pending","in_progress"):
                priorities[row["priority"]] += 1
                if row["due_at"] and datetime.fromisoformat(row["due_at"]) < now:
                    overdue[row["project"] or "General"] += 1
            if row["completed_at"] and row["status"] == "completed":
                finished = datetime.fromisoformat(row["completed_at"]).astimezone(self.zone)
                key = finished.date().isoformat()
                if key in daily:
                    daily[key]["completed"] += 1
                    weeks[finished.strftime("%G-W%V")] += 1
                    projects[row["project"] or "General"] += 1
                    hours.append((finished.timestamp()-created.timestamp())/3600)
        return dict(daily=daily, weekly=weeks, projects=projects, priorities=priorities, overdue=overdue,
                    rate=round(100*done/eligible,1) if eligible else None,
                    hours=round(sum(hours)/len(hours),3) if hours else None)
