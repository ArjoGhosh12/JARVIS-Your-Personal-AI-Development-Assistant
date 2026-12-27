import hashlib
import json
from uuid import uuid4
from .recommendation_engine import describe
from .rule_engine import RULES


class Engine:
    def __init__(self, db, config, clock):
        self.db, self.config, self.clock = db, config, clock

    def reconcile(self, source, findings, ttl):
        now = self.clock()
        seen = set()
        with self.db.transaction(True) as c:
            self.expire(c, now)
            for kind, key, evidence in findings:
                fp = hashlib.sha256(json.dumps([source, kind, key]).encode()).hexdigest()
                seen.add(fp)
                priority, confidence = RULES[kind][2:]
                c.execute("""INSERT INTO events
                    (id,type,source,severity,timestamp,metadata,fingerprint,status,last_seen,expires,confidence)
                    VALUES(?,?,?,?,?,?,?,'open',?,?,?)
                    ON CONFLICT(fingerprint) WHERE status='open' DO UPDATE SET
                    metadata=excluded.metadata,last_seen=excluded.last_seen,expires=excluded.expires""",
                    ("intel-"+uuid4().hex, kind, source, priority, now, json.dumps(evidence),
                     fp, now, now+ttl, confidence))
            for row in c.execute("SELECT id,fingerprint FROM events WHERE source=? AND status='open'", (source,)):
                if row["fingerprint"] not in seen:
                    c.execute("UPDATE events SET status='resolved',resolved_at=? WHERE id=?", (now,row["id"]))

    @staticmethod
    def expire(c, now):
        c.execute("UPDATE events SET status='expired',resolved_at=expires WHERE status='open' AND expires<=?", (now,))

    def clean(self):
        now = self.clock()
        with self.db.transaction(True) as c:
            self.expire(c, now)
            c.execute("DELETE FROM notices WHERE stamp<=?", (now-3600,))
            c.execute("DELETE FROM events WHERE resolved_at<?", (now-86400*self.config["event_retention_days"],))

    def active(self):
        cfg = self.config["recommendations"]
        if not self.config["enabled"] or not cfg["enabled"]:
            return []
        now = self.clock()
        return [describe(r) for r in self.db.rows("""SELECT * FROM events WHERE status='open'
            AND decision='active' AND snooze<=? AND expires>? AND confidence>=?
            ORDER BY severity='urgent' DESC,severity='high' DESC,timestamp LIMIT 100""",
            (now,now,cfg["minimum_confidence"]))]

    def decide(self, nid, action):
        now = self.clock()
        if action not in ("reject","dismiss","snooze","approved"):
            return False
        with self.db.transaction(True) as c:
            snooze = action == "snooze"
            changed = c.execute("""UPDATE events SET decision=?,snooze=? WHERE id=? AND
                status='open' AND decision='active' AND expires>? AND snooze<=?""",
                ("active" if snooze else action, now+900 if snooze else 0,nid,now,now)).rowcount
            if changed:
                if snooze:
                    c.execute("UPDATE events SET notified=NULL WHERE id=?", (nid,))
                c.execute("DELETE FROM notification_delivery WHERE notification_id=?", (nid,))
            return bool(changed)
