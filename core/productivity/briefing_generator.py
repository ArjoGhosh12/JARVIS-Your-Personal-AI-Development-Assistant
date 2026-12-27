from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
from threading import BoundedSemaphore
from zoneinfo import ZoneInfo

import psutil
from core.live_information import get_weather, get_weather_forecast
from core.internet_search import search_news
from core.developer.process_monitor import monitor_services, system_resources
from .database import productivity_db, BASE_DIR
from .task_manager import TaskManager
from .task_analytics import TaskAnalytics
from .reminder_manager import ReminderManager
from .briefing_settings import settings

_pool = ThreadPoolExecutor(6, thread_name_prefix="briefing-source")
_slots = BoundedSemaphore(12)


def utc_clock():
    return datetime.now(timezone.utc)


def health():
    result = system_resources()
    for key, read in (("disk_percent", lambda: psutil.disk_usage(BASE_DIR).percent),
                      ("battery_percent", lambda: psutil.sensors_battery().percent)):
        try:
            result[key] = read()
        except (AttributeError, OSError, NotImplementedError):
            result[key] = None
    return result


def projects():
    return [{k: service[k] for k in ("name", "running", "port_open", "cpu_percent", "memory_mb")}
            for service in monitor_services()]


def news(config):
    result = search_news(" OR ".join(config.news_topics)[:500])
    items = [{k: row.get(k) for k in ("title", "source", "published", "url")}
             for row in result.get("results", []) if row.get("title") and row.get("url")]
    if not items:
        raise ValueError("News unavailable")
    return items[:config.maximum_news_items]


class DailyBriefingGenerator:
    def __init__(self, db=productivity_db, clock=utc_clock):
        self.db = db
        self.clock = clock

    def tasks(self, now):
        manager = TaskManager(self.db)
        # list_tasks is capped at 500. Include every active deadline.
        rows = manager.db.fetch_all(f"""
            SELECT id,title,due_at,priority,status,project FROM tasks
            WHERE status IN ('pending','in_progress')
            ORDER BY {manager.PRIORITY_ORDER}, due_at IS NULL, due_at, id""")
        today, overdue, upcoming, important = [], [], [], []
        for row in rows:
            if row["priority"] in ("urgent", "high"):
                important.append(row)
            if row["due_at"]:
                due = datetime.fromisoformat(row["due_at"]).astimezone(now.tzinfo)
                row["due_at"] = due.isoformat()
                if due.date() == now.date():
                    today.append(row)
                if due < now:
                    overdue.append(row)
                elif due <= now + timedelta(days=7):
                    upcoming.append(row)
        ordered = {t["id"]: t for t in overdue + important + today}
        return dict(pending=len(rows), today=today, overdue=overdue, important=important,
                    upcoming=sorted(upcoming, key=lambda t: t["due_at"]),
                    priorities=list(ordered.values()), highest=rows[0] if rows else None)

    def reminders(self, now):
        manager = ReminderManager(self.db)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        rows = manager.db.fetch_all("""
            SELECT id,title,priority,scheduled_at,status FROM reminders
            WHERE scheduled_at>=? AND scheduled_at<? AND status!='cancelled'
            ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1
                WHEN 'normal' THEN 2 ELSE 3 END, scheduled_at""",
            (manager.normalize_datetime(start), manager.normalize_datetime(start + timedelta(days=1))))
        for row in rows:
            row["scheduled_at"] = datetime.fromisoformat(row["scheduled_at"]).astimezone(now.tzinfo).isoformat()
        return rows

    def generate(self, config=None):
        c = config or settings()
        now = self.clock().astimezone(ZoneInfo(c.timezone))
        part = "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"
        data = dict(local_date=now.date().isoformat(), generated_at=now.isoformat(),
                    timezone=c.timezone, greeting=f"Good {part}, sir.", sources={})
        sources = data["sources"]
        futures = {}
        city = c.weather_location
        for key, enabled, func, args in (
            ("weather", c.include_weather, get_weather, (city,)),
            ("forecast", c.include_weather, get_weather_forecast, (city,)),
            ("news", c.include_news, news, (c,)),
            ("system", c.include_system_status, health, ()),
            ("projects", c.include_project_status, projects, ()),
        ):
            if not enabled:
                continue
            sources[key] = {"status": "unavailable", "timestamp": now.isoformat()}
            if (key == "news" and not c.news_topics) or (key in ("weather", "forecast") and not city):
                continue
            if _slots.acquire(False):
                future = _pool.submit(func, *args)
                future.add_done_callback(lambda _: _slots.release())
                futures[future] = key

        def collect(key, read):
            try:
                value = read()
                if isinstance(value, dict) and not value.get("success", True):
                    raise ValueError()
                if key == "weather" and any(value.get(k) is None for k in ("city", "condition", "temperature")):
                    raise ValueError()
                if key == "forecast" and not value.get("forecast"):
                    raise ValueError()
                if key == "statistics" and "tasks" in sources and sources["tasks"].get("data"):
                    value["overdue"] = len(sources["tasks"]["data"]["overdue"])
                sources[key] = {"status": "available", "data": value}
            except Exception:
                sources[key] = {"status": "unavailable"}
            sources[key]["timestamp"] = self.clock().astimezone(now.tzinfo).isoformat()

        if c.include_tasks:
            collect("tasks", lambda: self.tasks(now))
            collect("statistics", lambda: TaskAnalytics(self.db).statistics())
        if c.include_reminders:
            collect("reminders", lambda: self.reminders(now))
        for future in wait(futures, timeout=12).done:
            collect(futures[future], future.result)
        for future in futures:
            future.cancel()
        return data
