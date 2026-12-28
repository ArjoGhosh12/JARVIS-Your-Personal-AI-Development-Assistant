
from core import identity as brand
import uuid
import threading

from datetime import (
    datetime,
    timezone,
    timedelta
)

from core.memory.database import (
    memory_db,
    load_memory_settings,
    utc_now
)


class SessionManager:

    def __init__(
        self,
        database=None,
        settings=None
    ):

        self.db = (
            database
            if database is not None
            else memory_db
        )

        self.settings = (
            settings
            if settings is not None
            else load_memory_settings()
        )

        self.timeout_minutes = max(
            1,
            int(
                self.settings.get(
                    "session_timeout_minutes",
                    60
                )
            )
        )

        self.lock = threading.RLock()

    # ======================================================
    # CREATE SESSION
    # ======================================================

    def create_session(self, title=""):

        session_id = str(uuid.uuid4())

        now = utc_now()

        title = (
            str(title).strip()[:200]
            or brand.NAME+" Conversation"
        )

        with self.db.transaction(
            write=True
        ) as connection:

            # Single-user architecture:
            # close the previous active session.

            connection.execute(
                """
                UPDATE sessions

                SET status = 'closed'

                WHERE status = 'active'
                """
            )

            connection.execute(
                """
                INSERT INTO sessions (
                    id,
                    title,
                    created_at,
                    updated_at,
                    status
                )

                VALUES (?, ?, ?, ?, 'active')
                """,
                (
                    session_id,
                    title,
                    now,
                    now
                )
            )

        return {
            "success": True,
            "session_id": session_id,
            "title": title,
            "created_at": now,
            "status": "active"
        }

    # ======================================================
    # GET SESSION
    # ======================================================

    def get_session(self, session_id):

        record = self.db.fetch_one(
            """
            SELECT *
            FROM sessions
            WHERE id = ?
            """,
            (session_id,)
        )

        return {
            "success": record is not None,
            "session": record
        }

    # ======================================================
    # GET ACTIVE SESSION
    # ======================================================

    def get_active_session(self):

        return self.db.fetch_one(
            """
            SELECT *
            FROM sessions

            WHERE status = 'active'

            ORDER BY updated_at DESC

            LIMIT 1
            """
        )

    # ======================================================
    # CHECK SESSION EXPIRATION
    # ======================================================

    def is_expired(self, session):

        updated_at = datetime.fromisoformat(
            session["updated_at"]
        )

        elapsed = (
            datetime.now(timezone.utc)
            - updated_at
        )

        return elapsed >= timedelta(
            minutes=self.timeout_minutes
        )

    # ======================================================
    # RESTORE OR CREATE SESSION
    # ======================================================

    def get_or_create_session(self):

        with self.lock:

            active = self.get_active_session()

            resume = self.settings.get(
                "resume_previous_session",
                True
            )

            if (
                active
                and resume
                and not self.is_expired(active)
            ):

                return {
                    "success": True,
                    "session_id": active["id"],
                    "title": active["title"],
                    "resumed": True
                }

            created = self.create_session()

            return {
                **created,
                "resumed": False
            }

    # ======================================================
    # UPDATE SESSION TITLE
    # ======================================================

    def rename_session(
        self,
        session_id,
        title
    ):

        title = str(title).strip()[:200]

        if not title:

            return {
                "success": False,
                "error": "Session title is empty."
            }

        result = self.db.execute(
            """
            UPDATE sessions

            SET title = ?

            WHERE id = ?
            """,
            (title, session_id)
        )

        return {
            "success": result["rowcount"] > 0,
            "session_id": session_id,
            "title": title
        }

    # ======================================================
    # CLOSE SESSION
    # ======================================================

    def close_session(self, session_id):

        result = self.db.execute(
            """
            UPDATE sessions

            SET status = 'closed'

            WHERE id = ?
              AND status = 'active'
            """,
            (session_id,)
        )

        return {
            "success": result["rowcount"] > 0,
            "session_id": session_id
        }

    # ======================================================
    # LIST SESSIONS
    # ======================================================

    def list_sessions(self, limit=20):

        limit = max(
            1,
            min(int(limit), 100)
        )

        records = self.db.fetch_all(
            """
            SELECT
                s.*,

                (
                    SELECT COUNT(*)
                    FROM conversations c
                    WHERE c.session_id = s.id
                ) AS message_count

            FROM sessions s

            ORDER BY s.updated_at DESC

            LIMIT ?
            """,
            (limit,)
        )

        return {
            "success": True,
            "total_sessions": len(records),
            "sessions": records
        }

    # ======================================================
    # DELETE SESSION
    # ======================================================

    def delete_session(
        self,
        session_id,
        confirmed=False
    ):

        if confirmed is not True:

            return {
                "success": False,
                "error": "Confirmation required."
            }

        result = self.db.execute(
            """
            DELETE FROM sessions
            WHERE id = ?
            """,
            (session_id,)
        )

        # Conversation records are automatically
        # deleted through ON DELETE CASCADE.

        return {
            "success": result["rowcount"] > 0,
            "session_id": session_id,
            "deleted": result["rowcount"]
        }


session_manager = SessionManager()
