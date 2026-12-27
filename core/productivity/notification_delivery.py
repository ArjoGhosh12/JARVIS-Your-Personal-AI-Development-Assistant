"""Leased delivery per occurrence and channel. Playback before commit can replay
after a crash or lease expiry. Successful commits suppress further claims.
"""
from datetime import datetime, timedelta
from uuid import uuid4

from .database import productivity_db, utc_now
from .notification_manager import NotificationManager


class NotificationDeliveryManager:
    def __init__(self, database=None):
        self.db = database or productivity_db
        self.config = self.db.settings["notification_delivery"]
        self.queue = NotificationManager(self.db)
        self.ready = False

    def initialize(self):
        if self.ready:
            return
        self.queue.initialize()
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS notification_delivery (
                notification_id TEXT REFERENCES notification_queue(id) ON DELETE CASCADE,
                channel TEXT NOT NULL CHECK(channel IN ('voice','visual')),
                state TEXT NOT NULL DEFAULT 'queued',
                attempts INTEGER NOT NULL DEFAULT 0,
                owner TEXT, token TEXT, expires TEXT, retry_at TEXT,
                snooze_until TEXT, delivered_at TEXT,
                PRIMARY KEY(notification_id, channel)
            )
        """)
        self.ready = True

    def enabled(self, channel):
        key = "voice" if channel == "voice" else "dynamic_island"
        settings = self.db.settings
        return (settings["enabled"] and self.config["enabled"]
                and settings["notifications"][key] and self.config[key + "_enabled"])

    def _next(self, conn, channel, now):
        # Missing rows are queued, including occurrences predating this migration.
        return conn.execute("""
            SELECT q.id FROM notification_queue q
            LEFT JOIN notification_delivery d ON d.notification_id=q.id AND d.channel=?
            WHERE q.status='pending' AND coalesce(d.snooze_until,q.occurrence_at)<=?
              AND coalesce(d.attempts,0) < ?
              AND (d.state IS NULL OR (d.state IN ('queued','retry') AND
                   (d.retry_at IS NULL OR d.retry_at<=?))
                   OR (d.state='claimed' AND d.expires<=?))
            ORDER BY CASE q.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1
                     WHEN 'normal' THEN 2 ELSE 3 END, q.created_at, q.id LIMIT 1
        """, (channel, now, self.config["maximum_delivery_attempts"], now, now)).fetchone()

    def _status(self, conn, nid, now):
        row = conn.execute("SELECT * FROM notification_queue WHERE id=?", (nid,)).fetchone()
        if not row:
            return None
        channels = {key: {"state": "queued", "attempts": 0} for key in ("voice", "visual")}
        scheduled = row["occurrence_at"]
        pending = row["status"] == "pending"
        for item in conn.execute("SELECT * FROM notification_delivery WHERE notification_id=?", (nid,)):
            info = dict(item)
            info.pop("token")
            scheduled = info["snooze_until"] or scheduled
            if info["state"] == "claimed" and info["expires"] <= now:
                info["state"] = ("failed" if info["attempts"] >=
                                 self.config["maximum_delivery_attempts"] else "expired")
            if not pending and info["state"] not in ("announced", "displayed", "failed"):
                info["state"] = "cancelled"
            channels[item["channel"]] = info
        voice = channels["voice"]["state"]
        visual = channels["visual"]["state"]
        status = "queued"
        if not pending:
            status = "acknowledged"
        elif scheduled > now:
            status = "snoozed"
        elif voice == "announced":
            status = "announced"
        elif "claimed" in (voice, visual):
            status = "claimed"
        elif visual == "displayed":
            status = "displayed"
        return dict(notification_id=nid, reminder_id=row["reminder_id"], title=row["title"],
                    message=row["message"], priority=row["priority"], scheduled_at=scheduled,
                    notification_status=status, voice_delivery_status=voice,
                    visual_delivery_status=visual, snooze_available=pending and scheduled <= now,
                    snooze_minutes=self.config["default_snooze_minutes"], channels=channels,
                    acknowledged_at=row["acknowledged_at"])

    def status(self, nid):
        self.initialize()
        with self.db.transaction() as conn:
            return self._status(conn, nid, utc_now())

    def _visible(self, conn, now):
        return conn.execute("""
            SELECT q.id,d.state FROM notification_queue q JOIN notification_delivery d
            ON q.id=d.notification_id WHERE q.status='pending' AND d.channel='visual'
            AND (d.state='displayed' OR (d.state='claimed' AND d.expires>?)) LIMIT 1
        """, (now,)).fetchone()

    @staticmethod
    def _now():
        return utc_now()

    def _claimed(self, conn, nid):
        pass

    def _receipt(self, conn, args):
        return conn.execute("""
            SELECT d.*,q.reminder_id,q.status FROM notification_delivery d
            JOIN notification_queue q ON q.id=d.notification_id
            WHERE notification_id=? AND channel=? AND owner=? AND token=?
        """, args).fetchone()

    def active(self, channel):
        self.initialize()
        if not self.enabled(channel):
            return None
        with self.db.transaction() as conn:
            now = self._now()
            row = self._visible(conn, now) if channel == "visual" else None
            row = row or self._next(conn, channel, now)
            return self._status(conn, row["id"], now) if row else None

    def claim(self, channel, owner):
        self.initialize()
        if not self.enabled(channel):
            return None
        with self.db.transaction(write=True) as conn:
            now = self._now()
            if channel == "visual" and self._visible(conn, now):
                return None
            row = self._next(conn, channel, now)
            if not row:
                return None
            nid = row["id"]
            token = uuid4().hex
            expires = self._later(now, self.config["claim_timeout_seconds"])
            conn.execute("""
                INSERT INTO notification_delivery
                (notification_id,channel,state,attempts,owner,token,expires)
                VALUES (?,?,'claimed',1,?,?,?)
                ON CONFLICT(notification_id,channel) DO UPDATE SET
                state='claimed', attempts=attempts+1, owner=excluded.owner,
                token=excluded.token, expires=excluded.expires, retry_at=NULL
            """, (nid, channel, owner, token, expires))
            self._claimed(conn, nid)
            return dict(self._status(conn, nid, now), token=token)

    @staticmethod
    def _later(now, seconds):
        return (datetime.fromisoformat(now) + timedelta(seconds=seconds)).isoformat(timespec="microseconds")

    def report(self, nid, channel, owner, token, success):
        self.initialize()
        with self.db.transaction(write=True) as conn:
            now = self._now()
            row = self._receipt(conn, (nid, channel, owner, token))
            if not row:
                return False
            state = "announced" if channel == "voice" else "displayed"
            retry = None
            if not success:
                state = "failed"
                if row["attempts"] < self.config["maximum_delivery_attempts"]:
                    state = "retry"
                    retry = self._later(now, self.config["retry_delay_seconds"])
            if row["state"] == state:
                return True
            if row["status"] != "pending" or row["state"] != "claimed" or row["expires"] <= now:
                return False
            conn.execute("""
                UPDATE notification_delivery SET state=?,retry_at=?,expires=NULL,delivered_at=?
                WHERE notification_id=? AND channel=?
            """, (state, retry, now if success else None, nid, channel))
            self._history(conn, row["reminder_id"], channel, state, nid, now)
            return True

    @staticmethod
    def _history(conn, rid, channel, state, message, now):
        conn.execute("""
            INSERT INTO notification_history(reminder_id,channel,status,message,created_at)
            VALUES (?,?,?,?,?)
        """, (rid, channel, state, message, now))

    def snooze(self, nid, minutes=None, scheduled_at=None):
        self.initialize()
        minutes = self.config["default_snooze_minutes"] if minutes is None else minutes
        if not 1 <= minutes <= 1440:
            return False
        with self.db.transaction(write=True) as conn:
            now = utc_now()
            item = self._status(conn, nid, now)
            if not item or not item["snooze_available"]:
                return False
            if scheduled_at and scheduled_at != item["scheduled_at"]:
                return False
            due = self._later(now, minutes * 60)
            for channel in ("voice", "visual"):
                conn.execute("""
                    INSERT INTO notification_delivery(notification_id,channel,snooze_until)
                    VALUES (?,?,?) ON CONFLICT(notification_id,channel) DO UPDATE SET
                    state='queued', attempts=0, owner=NULL, token=NULL, expires=NULL,
                    retry_at=NULL, delivered_at=NULL, snooze_until=excluded.snooze_until
                """, (nid, channel, due))
            self._history(conn, item["reminder_id"], "persistent_queue", "snoozed",
                          nid + " until " + due, now)
            return True


delivery = NotificationDeliveryManager()
