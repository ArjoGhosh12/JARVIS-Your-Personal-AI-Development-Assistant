
import json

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

from core.memory.session_manager import (
    SessionManager
)

from core.memory.memory_classifier import (
    memory_classifier
)


class ConversationManager:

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

        self.sessions = SessionManager(
            self.db,
            self.settings
        )

        self.max_characters = int(
            self.settings.get(
                "max_conversation_characters",
                12000
            )
        )

        self.max_session_messages = max(
            2,
            int(
                self.settings.get(
                    "max_session_messages",
                    200
                )
            )
        )

    # ======================================================
    # STORE CONVERSATION MESSAGE
    # ======================================================

    def add_message(
        self,
        role,
        content,
        session_id=None
    ):

        if not self.settings.get(
            "enabled",
            True
        ):

            return {
                "success": False,
                "skipped": True,
                "reason": "Memory disabled."
            }

        if not self.settings.get(
            "store_conversations",
            False
        ):

            return {
                "success": False,
                "skipped": True,
                "reason": "Conversation storage disabled."
            }

        allowed_roles = {
            "user",
            "assistant"
        }

        if self.settings.get(
            "store_tool_messages",
            False
        ):

            allowed_roles.add("tool")

        if self.settings.get(
            "store_system_messages",
            False
        ):

            allowed_roles.add("system")

        if role not in allowed_roles:

            return {
                "success": False,
                "skipped": True,
                "reason": "Message role excluded."
            }

        if not isinstance(content, str):

            return {
                "success": False,
                "error": "Content must be a string."
            }

        content = content.strip()

        if not content:

            return {
                "success": False,
                "error": "Message is empty."
            }

        if len(content) > self.max_characters:

            return {
                "success": False,
                "skipped": True,
                "reason": "Message exceeds storage limit."
            }

        sensitive = (
            memory_classifier
            .detect_sensitive_information(content)
        )

        if sensitive["sensitive"]:

            return {
                "success": False,
                "blocked": True,
                "reason": (
                    "Potential credentials detected."
                )
            }

        if session_id is None:

            session = (
                self.sessions
                .get_or_create_session()
            )

            session_id = session["session_id"]

        now = utc_now()

        with self.db.transaction(
            write=True
        ) as connection:

            session = connection.execute(
                """
                SELECT id
                FROM sessions

                WHERE id = ?
                  AND status = 'active'
                """,
                (session_id,)
            ).fetchone()

            if session is None:

                return {
                    "success": False,
                    "error": "Active session not found."
                }

            cursor = connection.execute(
                """
                INSERT INTO conversations (
                    session_id,
                    role,
                    content,
                    created_at,
                    metadata
                )

                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    role,
                    content,
                    now,
                    "{}"
                )
            )

            message_id = cursor.lastrowid

            connection.execute(
                """
                UPDATE sessions

                SET updated_at = ?

                WHERE id = ?
                """,
                (now, session_id)
            )

            # Keep only the newest configured
            # number of messages in this session.

            connection.execute(
                """
                DELETE FROM conversations

                WHERE session_id = ?

                  AND id NOT IN (

                    SELECT id
                    FROM conversations

                    WHERE session_id = ?

                    ORDER BY id DESC

                    LIMIT ?
                  )
                """,
                (
                    session_id,
                    session_id,
                    self.max_session_messages
                )
            )

        return {
            "success": True,
            "message_id": message_id,
            "session_id": session_id,
            "role": role,
            "created_at": now
        }

    # ======================================================
    # GET RECENT MESSAGES
    # ======================================================

    def get_recent_messages(
        self,
        session_id,
        limit=12
    ):

        limit = max(
            1,
            min(int(limit), 200)
        )

        rows = self.db.fetch_all(
            """
            SELECT
                id,
                session_id,
                role,
                content,
                created_at

            FROM conversations

            WHERE session_id = ?

            ORDER BY id DESC

            LIMIT ?
            """,
            (
                session_id,
                limit
            )
        )

        # Restore chronological order.

        rows.reverse()

        return {
            "success": True,
            "session_id": session_id,
            "total_messages": len(rows),
            "messages": rows
        }

    # ======================================================
    # SEARCH CONVERSATION HISTORY
    # ======================================================

    def search_conversations(
        self,
        query,
        session_id=None,
        role=None,
        limit=20
    ):

        query = str(query).strip()

        if not query or len(query) > 500:

            return {
                "success": False,
                "error": "Invalid search query."
            }

        limit = max(
            1,
            min(int(limit), 100)
        )

        escaped = (
            query.replace("\\", "\\\\")
                 .replace("%", "\\%")
                 .replace("_", "\\_")
        )

        conditions = [
            "c.content LIKE ? ESCAPE '\\'"
        ]

        parameters = [
            f"%{escaped}%"
        ]

        if session_id:

            conditions.append(
                "c.session_id = ?"
            )

            parameters.append(session_id)

        if role:

            conditions.append(
                "c.role = ?"
            )

            parameters.append(role)

        where = " AND ".join(
            conditions
        )

        parameters.append(limit)

        rows = self.db.fetch_all(
            f"""
            SELECT
                c.id,
                c.session_id,
                c.role,
                c.content,
                c.created_at,
                s.title AS session_title

            FROM conversations c

            JOIN sessions s
              ON s.id = c.session_id

            WHERE {where}

            ORDER BY c.created_at DESC,
                     c.id DESC

            LIMIT ?
            """,
            tuple(parameters)
        )

        return {
            "success": True,
            "query": query,
            "total_results": len(rows),
            "messages": rows
        }

    # ======================================================
    # RETRIEVE CONVERSATIONS BY DATE RANGE
    # ======================================================

    def get_conversations_between(
        self,
        start,
        end,
        limit=100
    ):

        if (
            start.tzinfo is None
            or end.tzinfo is None
        ):

            raise ValueError(
                "Timezone-aware datetimes required."
            )

        if start >= end:

            raise ValueError(
                "Invalid date range."
            )

        start = start.astimezone(
            timezone.utc
        ).isoformat(
            timespec="microseconds"
        )

        end = end.astimezone(
            timezone.utc
        ).isoformat(
            timespec="microseconds"
        )

        limit = max(
            1,
            min(int(limit), 500)
        )

        rows = self.db.fetch_all(
            """
            SELECT
                c.id,
                c.session_id,
                c.role,
                c.content,
                c.created_at,
                s.title AS session_title

            FROM conversations c

            JOIN sessions s
              ON s.id = c.session_id

            WHERE c.created_at >= ?
              AND c.created_at < ?

            ORDER BY c.created_at ASC,
                     c.id ASC

            LIMIT ?
            """,
            (
                start,
                end,
                limit
            )
        )

        return {
            "success": True,
            "total_messages": len(rows),
            "messages": rows
        }

    # ======================================================
    # RETRIEVE YESTERDAY'S CONVERSATIONS
    # ======================================================

    def get_yesterday(self, limit=100):

        # Use the computer's local calendar date,
        # then convert the boundaries to UTC.

        local_now = datetime.now()

        today = local_now.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        yesterday = today - timedelta(
            days=1
        )

        return self.get_conversations_between(
            start=yesterday.astimezone(),
            end=today.astimezone(),
            limit=limit
        )

    # ======================================================
    # HISTORY RETENTION
    # ======================================================

    def cleanup_old_conversations(self):

        retention_days = max(
            1,
            int(
                self.settings.get(
                    "conversation_retention_days",
                    90
                )
            )
        )

        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(days=retention_days)
        ).isoformat(
            timespec="microseconds"
        )

        with self.db.transaction(
            write=True
        ) as connection:

            messages = connection.execute(
                """
                DELETE FROM conversations

                WHERE created_at < ?
                """,
                (cutoff,)
            ).rowcount

            sessions = connection.execute(
                """
                DELETE FROM sessions

                WHERE status = 'closed'

                  AND updated_at < ?

                  AND NOT EXISTS (

                    SELECT 1
                    FROM conversations c

                    WHERE c.session_id = sessions.id
                  )
                """,
                (cutoff,)
            ).rowcount

        return {
            "success": True,
            "deleted_messages": messages,
            "deleted_sessions": sessions,
            "retention_days": retention_days
        }

    # ======================================================
    # DELETE CONVERSATION MESSAGE
    # ======================================================

    def delete_message(
        self,
        message_id,
        confirmed=False
    ):

        if confirmed is not True:

            return {
                "success": False,
                "error": "Confirmation required."
            }

        result = self.db.execute(
            """
            DELETE FROM conversations
            WHERE id = ?
            """,
            (message_id,)
        )

        return {
            "success": result["rowcount"] > 0,
            "deleted": result["rowcount"]
        }

    # ======================================================
    # CLEAR CONVERSATION HISTORY
    # ======================================================

    def clear_history(
        self,
        confirmed=False
    ):

        if confirmed is not True:

            return {
                "success": False,
                "error": "Confirmation required."
            }

        with self.db.transaction(
            write=True
        ) as connection:

            messages = connection.execute(
                "DELETE FROM conversations"
            ).rowcount

            sessions = connection.execute(
                "DELETE FROM sessions"
            ).rowcount

        self.db.checkpoint()

        return {
            "success": True,
            "deleted_messages": messages,
            "deleted_sessions": sessions
        }


conversation_manager = ConversationManager()
