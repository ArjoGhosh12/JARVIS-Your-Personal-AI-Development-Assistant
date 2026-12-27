import json
from datetime import timedelta
from uuid import uuid4

from .database import productivity_db
from .briefing_formatter import card


class BriefingHistory:
    def __init__(self, db=productivity_db):
        self.db = db

    def list(self, limit=30):
        with self.db.transaction() as conn:
            records = [dict(r) for r in conn.execute(
                "SELECT * FROM briefings ORDER BY created DESC,rowid DESC LIMIT ?", (limit,))]
            for row in records:
                row["content"] = json.loads(row["content"])
                row["delivery"] = [dict(r) for r in conn.execute("""
                    SELECT channel,state,attempts,error,delivered_at FROM briefing_delivery WHERE briefing_id=?
                """, (row["id"],))]
                row["delivery_status"] = {r["channel"]: r["state"] for r in row["delivery"]}
            return records

    def reserve(self, now, config, trigger):
        day = now.date().isoformat()
        stamp = now.timestamp()
        token = uuid4().hex
        with self.db.transaction(write=True) as conn:
            conn.execute("""
                UPDATE briefing_delivery SET state='expired',error='Local day ended'
                WHERE state IN ('queued','retry','claimed') AND briefing_id IN
                (SELECT id FROM briefings WHERE local_date<?)
            """, (day,))
            conn.execute("""
                UPDATE briefing_delivery SET state='failed',error='Final lease expired'
                WHERE state='claimed' AND available<=? AND attempts>=?
            """, (stamp, self.db.settings["notification_delivery"]["maximum_delivery_attempts"]))
            if config.manual_counts_as_daily and conn.execute(
                    "SELECT 1 FROM briefings WHERE local_date=? AND trigger='manual'", (day,)).fetchone():
                return None
            conn.execute("""
                UPDATE briefing_schedule SET state='failed',error='Final generation lease expired'
                WHERE day=? AND state='working' AND attempts>=3 AND retry_at<=?
            """, (day, stamp))
            row = conn.execute("SELECT * FROM briefing_schedule WHERE day=?", (day,)).fetchone()
            if row and (row["state"] == "complete" or row["attempts"] >= 3 or row["retry_at"] > stamp):
                return None
            conn.execute("""
                INSERT INTO briefing_schedule(day,token,state,attempts,retry_at,trigger)
                VALUES(?,?,'working',1,?,?)
                ON CONFLICT(day) DO UPDATE SET state='working',token=excluded.token,
                    attempts=attempts+1,retry_at=excluded.retry_at
            """, (day, token, stamp + 120, trigger))
        return token

    def save(self, now, config, trigger, view, speech, token=None, show=False):
        day = now.date().isoformat()
        if day != view["local_date"]:
            raise ValueError("Briefing expired")
        nid = "brief-" + uuid4().hex
        channels = []
        if token and config.voice_enabled:
            channels.append("voice")
        if (token or show) and config.dynamic_island_enabled:
            channels.append("visual")
        unavailable = [k for k, v in view["sources"].items() if v["status"] == "unavailable"]
        with self.db.transaction(write=True) as conn:
            if token and config.manual_counts_as_daily and conn.execute(
                    "SELECT 1 FROM briefings WHERE local_date=? AND trigger='manual'", (day,)).fetchone():
                conn.execute("DELETE FROM briefing_schedule WHERE token=?", (token,))
                return None
            if token and not conn.execute("""
                UPDATE briefing_schedule SET state='complete',error=NULL WHERE day=? AND token=? AND state='working'
            """, (day, token)).rowcount:
                return None
            conn.execute("""
                INSERT INTO briefings(id,local_date,created,generated_at,content,spoken,trigger,error)
                VALUES(?,?,?,?,?,?,?,?)
            """, (nid, day, now.timestamp(), view["generated_at"], json.dumps(view), speech,
                  trigger, ", ".join(unavailable) or None))
            conn.executemany("INSERT INTO briefing_delivery(briefing_id,channel) VALUES(?,?)",
                             [(nid, channel) for channel in channels])
            cutoff = (now.date() - timedelta(days=config.history_retention_days)).isoformat()
            conn.execute("DELETE FROM briefings WHERE local_date<=?", (cutoff,))
            conn.execute("DELETE FROM briefing_schedule WHERE day<=?", (cutoff,))
        return dict(id=nid, content=view, spoken=speech, trigger=trigger)

    def notification(self, now, channel, owner=None, enabled=True):
        stamp = now.timestamp()
        config = self.db.settings["notification_delivery"]
        with self.db.transaction(write=bool(owner)) as conn:
            row = conn.execute("""
                SELECT b.*,d.state FROM briefings b JOIN briefing_delivery d ON b.id=d.briefing_id
                WHERE local_date=? AND channel=? AND (trigger='manual' OR ?)
                AND (state='displayed' OR (state IN ('queued','retry','claimed') AND available<=? AND attempts<?))
                ORDER BY created DESC LIMIT 1
            """, (now.date().isoformat(), channel, enabled, stamp, config["maximum_delivery_attempts"])).fetchone()
            if not row or (owner and row["state"] == "displayed"):
                return None
            view = json.loads(row["content"])
            item = dict(type="daily_briefing", notification_id=row["id"], title=view["greeting"],
                        visual_delivery_status=row["state"] if row["state"] == "displayed" else "queued")
            if channel == "visual":
                item["message"], item["detail"] = card(view)
            else:
                item["spoken"] = row["spoken"]
            if owner:
                item["token"] = uuid4().hex
                conn.execute("""
                    UPDATE briefing_delivery SET state='claimed',owner=?,token=?,attempts=attempts+1,available=?
                    WHERE briefing_id=? AND channel=?
                """, (owner, item["token"], stamp + config["claim_timeout_seconds"], row["id"], channel))
            return item

    def report(self, now, nid, channel, owner, token, success):
        config = self.db.settings["notification_delivery"]
        with self.db.transaction(write=True) as conn:
            row = conn.execute("""
                SELECT * FROM briefing_delivery WHERE briefing_id=? AND channel=? AND owner=? AND token=?
            """, (nid, channel, owner, token)).fetchone()
            if not row:
                return False
            state = "announced" if channel == "voice" else "displayed"
            if not success:
                state = "retry" if row["attempts"] < config["maximum_delivery_attempts"] else "failed"
            if row["state"] == state:
                return True
            if row["state"] != "claimed" or row["available"] <= now.timestamp():
                return False
            conn.execute("""
                UPDATE briefing_delivery SET state=?,available=?,error=?,delivered_at=?
                WHERE briefing_id=? AND channel=?
            """, (state, now.timestamp() + config["retry_delay_seconds"],
                  None if success else "Delivery failed", now.isoformat() if success else None, nid, channel))
            return True

    def dismiss(self, nid):
        return self.db.execute("""
            UPDATE briefing_delivery SET state='dismissed' WHERE briefing_id=? AND channel='visual'
        """, (nid,))["rowcount"]
