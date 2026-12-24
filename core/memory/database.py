
import json
import sqlite3
import threading

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


# ==========================================================
# CONFIGURATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parents[2]

CONFIG_PATH = (
    BASE_DIR
    / "config"
    / "memory_settings.json"
)

SCHEMA_VERSION = 1


def load_memory_settings():

    with CONFIG_PATH.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat(timespec="microseconds")


# ==========================================================
# DATABASE SCHEMA
# ==========================================================

SCHEMA = """

CREATE TABLE IF NOT EXISTS memories (

    id TEXT PRIMARY KEY,

    memory_type TEXT NOT NULL CHECK (
        memory_type IN (
            'semantic',
            'episodic',
            'preference',
            'procedural',
            'project'
        )
    ),

    content TEXT NOT NULL,

    content_hash TEXT NOT NULL,

    importance REAL NOT NULL DEFAULT 0.5
        CHECK (
            importance >= 0
            AND importance <= 1
        ),

    project TEXT NOT NULL DEFAULT '',

    source TEXT NOT NULL DEFAULT 'user',

    tags TEXT NOT NULL DEFAULT '[]',

    metadata TEXT NOT NULL DEFAULT '{}',

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL,

    last_accessed_at TEXT,

    access_count INTEGER NOT NULL DEFAULT 0,

    expires_at TEXT,

    UNIQUE (
        memory_type,
        project,
        content_hash
    )
);


CREATE TABLE IF NOT EXISTS sessions (

    id TEXT PRIMARY KEY,

    title TEXT NOT NULL DEFAULT '',

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL,

    status TEXT NOT NULL DEFAULT 'active'
        CHECK (
            status IN (
                'active',
                'closed'
            )
        )
);


CREATE TABLE IF NOT EXISTS conversations (

    id INTEGER PRIMARY KEY AUTOINCREMENT,

    session_id TEXT NOT NULL,

    role TEXT NOT NULL CHECK (
        role IN (
            'user',
            'assistant',
            'system',
            'tool'
        )
    ),

    content TEXT NOT NULL,

    created_at TEXT NOT NULL,

    metadata TEXT NOT NULL DEFAULT '{}',

    FOREIGN KEY (session_id)
        REFERENCES sessions(id)
        ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS preferences (

    key TEXT PRIMARY KEY,

    value TEXT NOT NULL,

    category TEXT NOT NULL DEFAULT 'general',

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL
);


CREATE INDEX IF NOT EXISTS idx_memories_type
ON memories(memory_type);


CREATE INDEX IF NOT EXISTS idx_memories_project
ON memories(project);


CREATE INDEX IF NOT EXISTS idx_memories_importance
ON memories(importance DESC);


CREATE INDEX IF NOT EXISTS idx_memories_created
ON memories(created_at DESC);


CREATE INDEX IF NOT EXISTS idx_memories_expiration
ON memories(expires_at);


CREATE INDEX IF NOT EXISTS idx_conversations_session
ON conversations(session_id, id);


CREATE INDEX IF NOT EXISTS idx_conversations_created
ON conversations(created_at);


CREATE INDEX IF NOT EXISTS idx_preferences_category
ON preferences(category);

"""


# ==========================================================
# MEMORY DATABASE
# ==========================================================

class MemoryDatabase:

    def __init__(self, database_path=None):

        self.settings = load_memory_settings()

        configured_path = self.settings.get(
            "database_path",
            "storage/jarvis_memory.db"
        )

        self.path = Path(
            database_path
            if database_path is not None
            else BASE_DIR / configured_path
        ).resolve()

        self.lock = threading.RLock()

        self.initialized = False

    # ------------------------------------------------------
    # OPEN DATABASE CONNECTION
    # ------------------------------------------------------

    def connect(self):

        connection = sqlite3.connect(
            str(self.path),
            timeout=10.0
        )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        connection.execute(
            "PRAGMA busy_timeout = 10000"
        )

        connection.execute(
            "PRAGMA synchronous = NORMAL"
        )

        connection.execute(
            "PRAGMA secure_delete = ON"
        )

        return connection

    # ------------------------------------------------------
    # INITIALIZE DATABASE
    # ------------------------------------------------------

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

                version = connection.execute(
                    "PRAGMA user_version"
                ).fetchone()[0]

                if version > SCHEMA_VERSION:

                    raise RuntimeError(
                        "Database schema is newer "
                        "than this application."
                    )

                connection.execute(
                    "PRAGMA journal_mode = WAL"
                )

                if version == 0:

                    connection.executescript(
                        "BEGIN IMMEDIATE;\n"
                        + SCHEMA
                        + f"\nPRAGMA user_version = "
                          f"{SCHEMA_VERSION};\n"
                        + "COMMIT;"
                    )

                elif version != SCHEMA_VERSION:

                    raise RuntimeError(
                        "Database migration required."
                    )

                self.initialized = True

                print(
                    f"[MEMORY] Database ready: "
                    f"{self.path}",
                    flush=True
                )

            except Exception:

                connection.rollback()

                raise

            finally:

                connection.close()

    # ------------------------------------------------------
    # TRANSACTION MANAGEMENT
    # ------------------------------------------------------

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

                    connection.execute(
                        "BEGIN"
                    )

                yield connection

                connection.commit()

            except Exception:

                connection.rollback()

                raise

            finally:

                connection.close()

    # ------------------------------------------------------
    # EXECUTE WRITE QUERY
    # ------------------------------------------------------

    def execute(self, query, parameters=()):

        with self.transaction(
            write=True
        ) as connection:

            cursor = connection.execute(
                query,
                parameters
            )

            return {
                "rowcount": cursor.rowcount,
                "lastrowid": cursor.lastrowid
            }

    # ------------------------------------------------------
    # FETCH ONE RECORD
    # ------------------------------------------------------

    def fetch_one(self, query, parameters=()):

        with self.transaction() as connection:

            cursor = connection.execute(
                query,
                parameters
            )

            row = cursor.fetchone()

            return (
                dict(row)
                if row is not None
                else None
            )

    # ------------------------------------------------------
    # FETCH MULTIPLE RECORDS
    # ------------------------------------------------------

    def fetch_all(self, query, parameters=()):

        with self.transaction() as connection:

            cursor = connection.execute(
                query,
                parameters
            )

            return [
                dict(row)
                for row in cursor.fetchall()
            ]

    # ------------------------------------------------------
    # DATABASE STATISTICS
    # ------------------------------------------------------

    def statistics(self):

        with self.transaction() as connection:

            counts = {}

            for table in (
                "memories",
                "sessions",
                "conversations",
                "preferences"
            ):

                counts[table] = (
                    connection.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    ).fetchone()[0]
                )

            memory_types = [
                dict(row)

                for row in connection.execute(
                    """
                    SELECT
                        memory_type,
                        COUNT(*) AS count

                    FROM memories

                    GROUP BY memory_type
                    """
                ).fetchall()
            ]

            version = connection.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

        size = sum(
            path.stat().st_size

            for path in [
                self.path,
                Path(str(self.path) + "-wal"),
                Path(str(self.path) + "-shm")
            ]

            if path.exists()
        )

        return {
            "success": True,
            "database_path": str(self.path),
            "schema_version": version,
            "database_size_kb": round(
                size / 1024,
                2
            ),
            "total_memories": counts["memories"],
            "total_sessions": counts["sessions"],
            "total_conversations": (
                counts["conversations"]
            ),
            "total_preferences": (
                counts["preferences"]
            ),
            "memory_types": memory_types
        }

    # ------------------------------------------------------
    # DATABASE INTEGRITY CHECK
    # ------------------------------------------------------

    def integrity_check(self):

        with self.transaction() as connection:

            results = [
                row[0]

                for row in connection.execute(
                    "PRAGMA integrity_check"
                ).fetchall()
            ]

            foreign_key_errors = [
                dict(row)

                for row in connection.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()
            ]

        return {
            "success": (
                results == ["ok"]
                and not foreign_key_errors
            ),
            "results": results,
            "foreign_key_errors": (
                foreign_key_errors
            )
        }

    # ------------------------------------------------------
    # CHECKPOINT DATABASE
    # ------------------------------------------------------

    def checkpoint(self):

        self.initialize()

        with self.lock:

            connection = self.connect()

            try:

                result = connection.execute(
                    "PRAGMA wal_checkpoint(TRUNCATE)"
                ).fetchone()

                return {
                    "success": result[0] == 0,
                    "busy": result[0],
                    "log_frames": result[1],
                    "checkpointed_frames": result[2]
                }

            finally:

                connection.close()


# ==========================================================
# GLOBAL DATABASE INSTANCE
# ==========================================================

memory_db = MemoryDatabase()
