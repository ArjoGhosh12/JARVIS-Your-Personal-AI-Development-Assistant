
from core import identity as brand
import json

from datetime import datetime, timezone

from core.memory.database import memory_db


class MemoryExporter:

    def __init__(self, database=None):
        self.db = database or memory_db

    @staticmethod
    def decode_records(records):

        decoded = []

        for record in records:

            item = dict(record)

            for key in ("tags", "metadata", "value"):

                if key in item and isinstance(item[key], str):

                    try:
                        item[key] = json.loads(item[key])

                    except (ValueError, TypeError):
                        pass

            decoded.append(item)

        return decoded

    def export(self, include_conversations=False):

        try:

            now = datetime.now(timezone.utc).isoformat(
                timespec="microseconds"
            )

            with self.db.transaction() as connection:

                memories = connection.execute(
                    """
                    SELECT *
                    FROM memories
                    WHERE expires_at IS NULL
                       OR expires_at > ?
                    ORDER BY created_at
                    """,
                    (now,)
                ).fetchall()

                preferences = connection.execute(
                    """
                    SELECT *
                    FROM preferences
                    ORDER BY key
                    """
                ).fetchall()

                payload = {

                    "application": brand.NAME,

                    "export_version": 1,

                    "exported_at": now,

                    "memories": self.decode_records(
                        memories
                    ),

                    "preferences": self.decode_records(
                        preferences
                    )
                }

                if include_conversations:

                    sessions = connection.execute(
                        """
                        SELECT *
                        FROM sessions
                        ORDER BY created_at
                        """
                    ).fetchall()

                    conversations = connection.execute(
                        """
                        SELECT *
                        FROM conversations
                        ORDER BY id
                        """
                    ).fetchall()

                    payload["sessions"] = (
                        self.decode_records(sessions)
                    )

                    payload["conversations"] = (
                        self.decode_records(conversations)
                    )

            return {
                "success": True,
                "data": payload
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }


memory_exporter = MemoryExporter()
