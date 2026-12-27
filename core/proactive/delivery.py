"""Reuse reminder leases, retries and receipts against the independent event store."""
from datetime import datetime, timezone
from core.productivity.notification_delivery import NotificationDeliveryManager
from .recommendation_engine import quiet
from .rule_engine import RULES


class Alerts(NotificationDeliveryManager):
    def __init__(self, engine, transport):
        self.engine = engine
        self.db = engine.db
        self.transport = transport
        self.config = transport.config
        self.ready = True

    def _now(self):
        return datetime.fromtimestamp(self.engine.clock(), timezone.utc).isoformat(timespec="microseconds")

    def enabled(self, channel):
        cfg = self.engine.config
        rec = cfg["recommendations"]
        return (cfg["enabled"] and rec["enabled"] and self.transport.enabled(channel)
                and rec["voice_enabled" if channel=="voice" else "dynamic_island_enabled"]
                and not quiet(cfg["quiet_hours"], self.engine.clock()))

    def _visible(self, conn, now):
        return conn.execute("""SELECT e.id FROM events e JOIN notification_delivery d
            ON e.id=d.notification_id WHERE channel='visual' AND (state='displayed'
            OR (state='claimed' AND d.expires>?)) AND e.status='open' AND e.expires>?
            AND decision='active' LIMIT 1""",(now,self.engine.clock())).fetchone()

    def _next(self, conn, channel, now):
        cfg = self.engine.config["recommendations"]
        t = self.engine.clock()
        return conn.execute("""SELECT e.id FROM events e LEFT JOIN notification_delivery d
            ON d.notification_id=e.id AND d.channel=? WHERE e.status='open' AND decision='active'
            AND snooze<=? AND e.expires>? AND confidence>=? AND
            (d.state IS NULL OR (attempts<? AND ((state='retry' AND retry_at<=?)
            OR (state='claimed' AND d.expires<=?))))
            AND (notified IS NOT NULL OR (
             (SELECT count(*) FROM notices WHERE stamp>?)<?
             AND NOT EXISTS(SELECT 1 FROM events p WHERE p.fingerprint=e.fingerprint AND p.notified>?)))
            ORDER BY severity='urgent' DESC,severity='high' DESC,timestamp LIMIT 1""",
            (channel,t,t,cfg["minimum_confidence"],self.config["maximum_delivery_attempts"],
             now,now,t-3600,cfg["maximum_notifications_per_hour"],t-cfg["cooldown_seconds"])).fetchone()

    def _status(self, conn, nid, now):
        row = conn.execute("""SELECT e.type,d.state,d.expires AS lease,e.status,e.decision,e.snooze FROM events e LEFT JOIN notification_delivery d
            ON e.id=d.notification_id AND channel='visual' WHERE e.id=?""",(nid,)).fetchone()
        if not row:
            return None
        title = RULES[row["type"]][0]
        visual = row["state"] or "queued"
        if visual == "claimed" and row["lease"] <= now:
            visual = "expired"
        status = row["decision"] if row["status"] == "open" else row["status"]
        if row["snooze"] > self.engine.clock() and status == "active":
            status = "snoozed"
        return dict(type="proactive",notification_status=status,notification_id=nid,title=title,
                    message="Review evidence and actions in Intelligence.",
                    spoken=title+". Open Intelligence for details.",
                    visual_delivery_status=visual)

    def _claimed(self, conn, nid):
        now = self.engine.clock()
        if conn.execute("UPDATE events SET notified=? WHERE id=? AND notified IS NULL", (now,nid)).rowcount:
            conn.execute("INSERT INTO notices VALUES(?,?)", (nid,now))

    def _receipt(self, conn, args):
        return conn.execute("""SELECT d.*,NULL AS reminder_id,'pending' AS status
            FROM notification_delivery d JOIN events e ON e.id=d.notification_id
            WHERE notification_id=? AND channel=? AND owner=? AND token=?
            AND e.status='open' AND e.expires>? AND decision='active'""", (*args,self.engine.clock())).fetchone()

    def _history(self, *args):
        # Channel history stays in notification_delivery, separate from reminders.
        pass
