"""Automatic generation is leased separately from playback and display."""
from datetime import datetime, time
import logging
from threading import Event, Lock, Thread
from zoneinfo import ZoneInfo

from .database import productivity_db
from .briefing_formatter import dashboard, spoken
from .briefing_generator import DailyBriefingGenerator, utc_clock
from .briefing_history import BriefingHistory
from .briefing_settings import settings


class BriefingScheduler:
    def __init__(self, db=productivity_db, clock=utc_clock, config=settings):
        self.history = BriefingHistory(db)
        self.generator = DailyBriefingGenerator(db, clock)
        self.clock = clock
        self.config = config
        self.started = clock()
        self.stop_event = Event()
        self.lock = Lock()
        self.thread = None

    def now(self, c):
        return self.clock().astimezone(ZoneInfo(c.timezone))

    def generate(self, mode="daily", trigger="manual", token=None, config=None):
        c = config or self.config()
        view = dashboard(self.generator.generate(c))
        summary = spoken(view, c, mode)
        if token and (self.stop_event.is_set() or self.config() != c):
            # Recheck after network I/O so a disable or time change takes effect immediately.
            self.history.db.execute(
                "DELETE FROM briefing_schedule WHERE token=? AND state='working'", (token,))
            return None
        return self.history.save(self.now(c), c, trigger, view, summary, token, mode == "show")

    def run_once(self):
        c = self.config()
        now = self.now(c)
        start = self.started.astimezone(now.tzinfo)
        target = datetime.combine(now.date(), time.fromisoformat(c.time), now.tzinfo)
        if not c.enabled or now < target:
            return
        late = start.replace(second=0, microsecond=0) > target
        if late and not c.recover_missed_briefing:
            return
        if late and now.timestamp() - start.timestamp() < c.startup_grace_period_seconds:
            return
        trigger = "startup" if late and c.announce_on_startup else "scheduled"
        token = self.history.reserve(now, c, trigger)
        if not token:
            return
        try:
            return self.generate(trigger=trigger, token=token, config=c)
        except Exception as exc:
            self.history.db.execute("""
                UPDATE briefing_schedule SET state='failed',error=?,retry_at=? WHERE token=?
            """, (type(exc).__name__, self.clock().timestamp() + 30, token))

    def status(self):
        c = self.config()
        today = self.now(c).date().isoformat()
        return dict(running=bool(self.thread and self.thread.is_alive()), enabled=c.enabled,
                    time=c.time, timezone=c.timezone, local_date=today,
                    today=self.history.db.fetch_one("""
                        SELECT state,attempts,trigger,retry_at,error FROM briefing_schedule WHERE day=?
                    """, (today,)))

    def _loop(self):
        while not self.stop_event.is_set():
            delay = 30
            try:
                self.run_once()
                config = self.config()
                delay = config.poll_interval_seconds
                grace = self.started.timestamp() + config.startup_grace_period_seconds - self.clock().timestamp()
                if 0 < grace < delay:
                    delay = grace
            except Exception as exc:
                logging.warning("Daily briefing unavailable (%s)", type(exc).__name__)
            self.stop_event.wait(delay)

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.started = self.clock()
            self.stop_event.clear()
            self.thread = Thread(target=self._loop, name="daily-briefing", daemon=True)
            self.thread.start()

    def stop(self):
        with self.lock:
            self.stop_event.set()
            if self.thread:
                self.thread.join(timeout=25)


scheduler = BriefingScheduler()
