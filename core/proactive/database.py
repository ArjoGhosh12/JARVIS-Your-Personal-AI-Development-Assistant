import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def defaults():
    return json.loads((ROOT / "config/proactive_settings.json").read_text("utf8"))


class Database:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def transaction(self, write=False):
        with closing(sqlite3.connect(self.path, timeout=3)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield conn

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS events(
              id TEXT PRIMARY KEY,type TEXT,source TEXT,severity TEXT,timestamp REAL,
              metadata TEXT,fingerprint TEXT,status TEXT,resolved_at REAL,last_seen REAL,
              expires REAL,decision TEXT DEFAULT 'active',snooze REAL DEFAULT 0,
              notified REAL,confidence REAL);
            CREATE UNIQUE INDEX IF NOT EXISTS live ON events(fingerprint) WHERE status='open';
            CREATE TABLE IF NOT EXISTS notification_delivery(
              notification_id TEXT REFERENCES events(id) ON DELETE CASCADE,
              channel TEXT,state TEXT,attempts INTEGER,owner TEXT,token TEXT,
              expires TEXT,retry_at TEXT,delivered_at TEXT,PRIMARY KEY(notification_id,channel));
            CREATE TABLE IF NOT EXISTS notices(
              event_id TEXT REFERENCES events(id) ON DELETE CASCADE,stamp REAL);
            CREATE INDEX IF NOT EXISTS notice_time ON notices(stamp);
            CREATE TABLE IF NOT EXISTS usage(day TEXT,kind TEXT,name TEXT,samples INTEGER,
              PRIMARY KEY(day,kind,name));
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
            """)

    def rows(self, sql, args=()):
        with self.transaction() as c:
            return [dict(r) for r in c.execute(sql, args)]
