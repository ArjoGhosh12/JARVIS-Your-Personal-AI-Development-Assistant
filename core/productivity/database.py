
import json
import sqlite3
import threading

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parents[2]

CONFIG_PATH = (
    BASE_DIR / "config" / "productivity_settings.json"
)

SCHEMA_VERSION = 2


def load_productivity_settings():

    with CONFIG_PATH.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def utc_now():

    return datetime.now(timezone.utc).isoformat(
        timespec="microseconds"
    )


SCHEMA = """

CREATE TABLE IF NOT EXISTS reminders (

    id TEXT PRIMARY KEY,

    title TEXT NOT NULL,

    description TEXT NOT NULL DEFAULT '',

    scheduled_at TEXT NOT NULL,

    timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',

    priority TEXT NOT NULL DEFAULT 'normal'
        CHECK(priority IN ('low', 'normal', 'high', 'urgent')),

    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN (
            'pending',
            'processing',
            'delivered',
            'completed',
            'cancelled',
            'failed'
        )),

    recurrence TEXT,

    delivery_attempts INTEGER NOT NULL DEFAULT 0,

    last_attempt_at TEXT,

    delivered_at TEXT,

    completed_at TEXT,

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL

);


CREATE TABLE IF NOT EXISTS tasks (

    id TEXT PRIMARY KEY,

    title TEXT NOT NULL,

    description TEXT NOT NULL DEFAULT '',

    project TEXT NOT NULL DEFAULT '',

    priority TEXT NOT NULL DEFAULT 'normal'
        CHECK(priority IN ('low', 'normal', 'high', 'urgent')),

    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN (
            'pending',
            'in_progress',
            'completed',
            'cancelled'
        )),

    due_at TEXT,

    completed_at TEXT,

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL

);


CREATE TABLE IF NOT EXISTS notification_history (

    id INTEGER PRIMARY KEY AUTOINCREMENT,

    reminder_id TEXT NOT NULL,

    channel TEXT NOT NULL,

    status TEXT NOT NULL,

    message TEXT NOT NULL DEFAULT '',

    created_at TEXT NOT NULL,

    FOREIGN KEY(reminder_id)
        REFERENCES reminders(id)
        ON DELETE CASCADE

);


CREATE INDEX IF NOT EXISTS idx_reminders_due
ON reminders(status, scheduled_at);


CREATE INDEX IF NOT EXISTS idx_tasks_status
ON tasks(status, due_at);


CREATE INDEX IF NOT EXISTS idx_notifications_reminder
ON notification_history(reminder_id);


CREATE TABLE IF NOT EXISTS briefings (
    id TEXT PRIMARY KEY, local_date TEXT NOT NULL, created REAL NOT NULL,
    generated_at TEXT NOT NULL, content TEXT NOT NULL, spoken TEXT NOT NULL,
    trigger TEXT NOT NULL CHECK(trigger IN ('manual','scheduled','startup')), error TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS automatic_briefing_day
ON briefings(local_date) WHERE trigger!='manual';

CREATE TABLE IF NOT EXISTS briefing_schedule (
    day TEXT PRIMARY KEY, token TEXT NOT NULL, state TEXT NOT NULL,
    attempts INTEGER NOT NULL, retry_at REAL NOT NULL, trigger TEXT NOT NULL, error TEXT
);

CREATE TABLE IF NOT EXISTS briefing_delivery (
    briefing_id TEXT REFERENCES briefings(id) ON DELETE CASCADE,
    channel TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
    attempts INTEGER NOT NULL DEFAULT 0, available REAL NOT NULL DEFAULT 0,
    owner TEXT, token TEXT, delivered_at TEXT, error TEXT,
    PRIMARY KEY(briefing_id,channel)
);

PRAGMA user_version = 2;

"""


class ProductivityDatabase:

    def __init__(self, database_path=None):

        self.settings = load_productivity_settings()

        self.path = Path(
            database_path
            if database_path is not None
            else BASE_DIR / self.settings["database_path"]
        ).resolve()

        self.lock = threading.RLock()

        self.initialized = False

    def connect(self):

        connection = sqlite3.connect(
            str(self.path),
            timeout=10
        )

        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA foreign_keys = ON")

        connection.execute("PRAGMA busy_timeout = 10000")

        connection.execute("PRAGMA synchronous = NORMAL")

        return connection

    def initialize(self):

        with self.lock:

            if self.initialized:
                return

            self.path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            connection = self.connect()

            try:

                connection.execute(
                    "PRAGMA journal_mode = WAL"
                )

                version = connection.execute(
                    "PRAGMA user_version"
                ).fetchone()[0]

                if version > SCHEMA_VERSION:

                    raise RuntimeError(
                        "Unsupported productivity database version."
                    )

                connection.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + SCHEMA
                    + "\nCOMMIT;"
                )

                self.initialized = True

            finally:

                connection.close()

    @contextmanager
    def transaction(self, write=False):

        self.initialize()

        with self.lock:

            connection = self.connect()

            try:

                if write:

                    connection.execute(
                        "BEGIN IMMEDIATE"
                    )

                else:

                    connection.execute(
                        "PRAGMA query_only = ON"
                    )

                    connection.execute("BEGIN")

                yield connection

                connection.commit()

            except Exception:

                connection.rollback()

                raise

            finally:

                connection.close()

    def execute(self, query, parameters=()):

        with self.transaction(write=True) as connection:

            cursor = connection.execute(
                query,
                parameters
            )

            return {
                "rowcount": cursor.rowcount,
                "lastrowid": cursor.lastrowid
            }

    def fetch_one(self, query, parameters=()):

        with self.transaction() as connection:

            row = connection.execute(
                query,
                parameters
            ).fetchone()

            return dict(row) if row else None

    def fetch_all(self, query, parameters=()):

        with self.transaction() as connection:

            rows = connection.execute(
                query,
                parameters
            ).fetchall()

            return [dict(row) for row in rows]

    def statistics(self):

        with self.transaction() as connection:

            counts = {}

            for table in (
                "reminders",
                "tasks",
                "notification_history"
            ):

                counts[table] = connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

            reminder_status = connection.execute(
                """
                SELECT status, COUNT(*) AS total
                FROM reminders
                GROUP BY status
                """
            ).fetchall()

        return {

            "success": True,

            "database_path": str(self.path),

            "schema_version": SCHEMA_VERSION,

            "tables": counts,

            "reminder_status": {
                row["status"]: row["total"]
                for row in reminder_status
            }
        }

    def integrity_check(self):

        with self.transaction() as connection:

            results = connection.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            foreign_keys = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

        messages = [row[0] for row in results]

        return {
            "success": messages == ["ok"] and not foreign_keys,
            "results": messages,
            "foreign_key_errors": [
                tuple(row) for row in foreign_keys
            ]
        }


productivity_db = ProductivityDatabase()
