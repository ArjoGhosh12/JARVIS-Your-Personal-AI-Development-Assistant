
import json
import uuid
import hashlib
import unicodedata
import math

from datetime import datetime, timezone, timedelta

from core.memory.database import (
    memory_db,
    load_memory_settings,
    utc_now
)

from core.memory.memory_classifier import (
    memory_classifier
)


# ==========================================================
# MEMORY MANAGER
# ==========================================================

class MemoryManager:

    def __init__(self, database=None):

        self.db = (
            database
            if database is not None
            else memory_db
        )

        self.settings = load_memory_settings()

        self.max_characters = int(
            self.settings.get(
                "max_memory_characters",
                4000
            )
        )

        self.allowed_types = set(
            self.settings.get(
                "allowed_memory_types",
                [
                    "semantic",
                    "episodic",
                    "preference",
                    "procedural",
                    "project"
                ]
            )
        )

    # ------------------------------------------------------
    # VALIDATE MEMORY CONTENT
    # ------------------------------------------------------

    def validate_content(self, content):

        if not isinstance(content, str):

            raise ValueError(
                "Memory content must be a string."
            )

        content = content.strip()

        if not content:

            raise ValueError(
                "Memory content cannot be empty."
            )

        if len(content) > self.max_characters:

            raise ValueError(
                "Memory exceeds maximum length."
            )

        return content

    # ------------------------------------------------------
    # NORMALIZE AND HASH CONTENT
    # ------------------------------------------------------

    @staticmethod
    def normalize(content):

        content = unicodedata.normalize(
            "NFKC",
            content
        )

        return " ".join(
            content.casefold().split()
        )

    def content_hash(self, content):

        normalized = self.normalize(
            content
        )

        return hashlib.sha256(
            normalized.encode("utf-8")
        ).hexdigest()

    # ------------------------------------------------------
    # VALIDATE IMPORTANCE
    # ------------------------------------------------------

    @staticmethod
    def validate_importance(value):

        value = float(value)

        if (
            not math.isfinite(value)
            or not 0 <= value <= 1
        ):

            raise ValueError(
                "Importance must be between 0 and 1."
            )

        return value

    # ------------------------------------------------------
    # DECODE DATABASE RECORD
    # ------------------------------------------------------

    @staticmethod
    def decode_record(record):

        if record is None:

            return None

        record = dict(record)

        for field, default in [
            ("tags", []),
            ("metadata", {})
        ]:

            try:

                record[field] = json.loads(
                    record[field]
                )

            except (
                TypeError,
                ValueError,
                KeyError
            ):

                record[field] = default

        return record

    # ------------------------------------------------------
    # STORE MEMORY
    # ------------------------------------------------------

    def remember(
        self,
        content,
        memory_type=None,
        project=None,
        importance=None,
        source="user",
        tags=None,
        expires_in_days=None
    ):

        try:

            if not self.settings.get(
                "enabled",
                True
            ):

                return {
                    "success": False,
                    "error": "Memory is disabled."
                }

            content = self.validate_content(
                content
            )

            project = (
                str(project).strip().casefold()
                if project
                else ""
            )

            analysis = memory_classifier.analyze(
                content,
                project
            )

            # Never store detected credentials.
            if analysis["sensitive"]:

                return {
                    "success": False,
                    "blocked": True,
                    "error": (
                        "Potentially sensitive "
                        "information detected."
                    ),
                    "categories": analysis[
                        "sensitive_categories"
                    ]
                }

            memory_type = (
                memory_type
                or analysis["memory_type"]
            )

            if memory_type not in self.allowed_types:

                raise ValueError(
                    "Unsupported memory type."
                )

            importance = (
                analysis["importance"]
                if importance is None
                else importance
            )

            importance = (
                self.validate_importance(
                    importance
                )
            )

            combined_tags = set(
                analysis["tags"]
            )

            if tags:

                if not isinstance(tags, list):

                    raise ValueError(
                        "Tags must be a list."
                    )

                combined_tags.update(
                    str(tag).strip().casefold()
                    for tag in tags
                    if str(tag).strip()
                )

            # Validate auxiliary user-supplied fields.
            auxiliary = json.dumps(
                {
                    "project": project,
                    "source": source,
                    "tags": sorted(combined_tags)
                },
                ensure_ascii=False
            )

            if memory_classifier.detect_sensitive_information(
                auxiliary
            )["sensitive"]:

                return {
                    "success": False,
                    "blocked": True,
                    "error": "Sensitive metadata detected."
                }

            fingerprint = self.content_hash(
                content
            )

            now = utc_now()

            expires_at = None

            if expires_in_days is not None:

                days = int(expires_in_days)

                if not 1 <= days <= 36500:

                    raise ValueError(
                        "Invalid expiration period."
                    )

                expires_at = (
                    datetime.now(timezone.utc)
                    + timedelta(days=days)
                ).isoformat(
                    timespec="microseconds"
                )

            memory_id = str(uuid.uuid4())

            # Perform duplicate detection and insertion
            # inside the same write transaction.

            with self.db.transaction(
                write=True
            ) as connection:

                existing = connection.execute(
                    """
                    SELECT id, expires_at
                    FROM memories
                    WHERE memory_type = ?
                      AND project = ?
                      AND content_hash = ?
                    """,
                    (
                        memory_type,
                        project,
                        fingerprint
                    )
                ).fetchone()

                if existing:

                    expiration = existing[
                        "expires_at"
                    ]

                    if expiration and expiration <= now:

                        connection.execute(
                            """
                            DELETE FROM memories
                            WHERE id = ?
                            """,
                            (existing["id"],)
                        )

                    else:

                        return {
                            "success": True,
                            "duplicate": True,
                            "memory_id": existing["id"],
                            "message": (
                                "Memory already exists."
                            )
                        }

                connection.execute(
                    """
                    INSERT INTO memories (
                        id,
                        memory_type,
                        content,
                        content_hash,
                        importance,
                        project,
                        source,
                        tags,
                        metadata,
                        created_at,
                        updated_at,
                        expires_at
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        memory_id,
                        memory_type,
                        content,
                        fingerprint,
                        importance,
                        project,
                        source,
                        json.dumps(
                            sorted(combined_tags)
                        ),
                        "{}",
                        now,
                        now,
                        expires_at
                    )
                )

            return {
                "success": True,
                "duplicate": False,
                "memory_id": memory_id,
                "memory_type": memory_type,
                "importance": importance,
                "project": project,
                "tags": sorted(combined_tags),
                "message": "Memory stored successfully."
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ------------------------------------------------------
    # RETRIEVE MEMORY BY ID
    # ------------------------------------------------------

    def get_memory(
        self,
        memory_id,
        track_access=True
    ):

        now = utc_now()

        with self.db.transaction(
            write=track_access
        ) as connection:

            row = connection.execute(
                """
                SELECT *
                FROM memories

                WHERE id = ?

                  AND (
                      expires_at IS NULL
                      OR expires_at > ?
                  )
                """,
                (memory_id, now)
            ).fetchone()

            if row is None:

                return {
                    "success": False,
                    "error": "Memory not found."
                }

            if track_access:

                connection.execute(
                    """
                    UPDATE memories

                    SET access_count = access_count + 1,
                        last_accessed_at = ?

                    WHERE id = ?
                    """,
                    (now, memory_id)
                )

                row = connection.execute(
                    """
                    SELECT *
                    FROM memories
                    WHERE id = ?
                    """,
                    (memory_id,)
                ).fetchone()

            return {
                "success": True,
                "memory": self.decode_record(row)
            }

    # ------------------------------------------------------
    # LIST MEMORIES
    # ------------------------------------------------------

    def list_memories(
        self,
        memory_type=None,
        project=None,
        limit=50,
        offset=0
    ):

        limit = max(
            1,
            min(int(limit), 200)
        )

        offset = max(
            0,
            int(offset)
        )

        conditions = [
            "(expires_at IS NULL OR expires_at > ?)"
        ]

        parameters = [utc_now()]

        if memory_type:

            conditions.append(
                "memory_type = ?"
            )

            parameters.append(memory_type)

        if project is not None:

            conditions.append(
                "project = ?"
            )

            parameters.append(
                str(project).strip().casefold()
            )

        where = " AND ".join(
            conditions
        )

        parameters.extend([
            limit,
            offset
        ])

        rows = self.db.fetch_all(
            f"""
            SELECT *
            FROM memories

            WHERE {where}

            ORDER BY importance DESC,
                     updated_at DESC,
                     id

            LIMIT ? OFFSET ?
            """,
            tuple(parameters)
        )

        return {
            "success": True,
            "total_results": len(rows),
            "memories": [
                self.decode_record(row)
                for row in rows
            ]
        }

    # ------------------------------------------------------
    # KEYWORD MEMORY SEARCH
    # ------------------------------------------------------

    def search_memories(
        self,
        query,
        memory_type=None,
        project=None,
        limit=10
    ):

        query = str(query).strip()

        if not query:

            return {
                "success": False,
                "error": "Search query is empty."
            }

        if len(query) > 500:

            return {
                "success": False,
                "error": "Search query is too long."
            }

        limit = max(
            1,
            min(int(limit), 50)
        )

        # Escape SQL LIKE wildcard characters.
        escaped = (
            query.replace("\\", "\\\\")
                 .replace("%", "\\%")
                 .replace("_", "\\_")
        )

        pattern = f"%{escaped}%"

        conditions = [

            "(expires_at IS NULL OR expires_at > ?)",

            """
            (
                content LIKE ? ESCAPE '\\'
                OR tags LIKE ? ESCAPE '\\'
                OR project LIKE ? ESCAPE '\\'
            )
            """
        ]

        parameters = [
            utc_now(),
            pattern,
            pattern,
            pattern
        ]

        if memory_type:

            conditions.append(
                "memory_type = ?"
            )

            parameters.append(memory_type)

        if project is not None:

            conditions.append(
                "project = ?"
            )

            parameters.append(
                str(project).strip().casefold()
            )

        where = " AND ".join(
            conditions
        )

        parameters.append(limit)

        rows = self.db.fetch_all(
            f"""
            SELECT *
            FROM memories

            WHERE {where}

            ORDER BY importance DESC,
                     updated_at DESC

            LIMIT ?
            """,
            tuple(parameters)
        )

        return {
            "success": True,
            "query": query,
            "total_results": len(rows),
            "memories": [
                self.decode_record(row)
                for row in rows
            ]
        }

    # ------------------------------------------------------
    # UPDATE MEMORY
    # ------------------------------------------------------

    def update_memory(
        self,
        memory_id,
        content=None,
        importance=None
    ):

        try:

            with self.db.transaction(
                write=True
            ) as connection:

                existing = connection.execute(
                    """
                    SELECT *
                    FROM memories

                    WHERE id = ?

                    AND (
                        expires_at IS NULL
                        OR expires_at > ?
                    )
                    """,
                    (memory_id, utc_now())
                ).fetchone()

                if existing is None:

                    return {
                        "success": False,
                        "error": "Memory not found."
                    }

                new_content = existing["content"]

                new_importance = existing[
                    "importance"
                ]

                new_tags = json.loads(
                    existing["tags"]
                )

                if content is not None:

                    new_content = (
                        self.validate_content(content)
                    )

                    analysis = (
                        memory_classifier.analyze(
                            new_content,
                            existing["project"]
                        )
                    )

                    if analysis["sensitive"]:

                        return {
                            "success": False,
                            "blocked": True,
                            "error": (
                                "Sensitive content detected."
                            )
                        }

                    new_tags = (
                        memory_classifier.generate_tags(
                            new_content,
                            existing["memory_type"],
                            existing["project"]
                        )
                    )

                if importance is not None:

                    new_importance = (
                        self.validate_importance(
                            importance
                        )
                    )

                fingerprint = self.content_hash(
                    new_content
                )

                connection.execute(
                    """
                    UPDATE memories

                    SET content = ?,
                        content_hash = ?,
                        importance = ?,
                        tags = ?,
                        updated_at = ?

                    WHERE id = ?
                    """,
                    (
                        new_content,
                        fingerprint,
                        new_importance,
                        json.dumps(new_tags),
                        utc_now(),
                        memory_id
                    )
                )

            return {
                "success": True,
                "memory_id": memory_id,
                "message": "Memory updated."
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ------------------------------------------------------
    # DELETE SPECIFIC MEMORY
    # ------------------------------------------------------

    def forget(self, memory_id):

        result = self.db.execute(
            """
            DELETE FROM memories
            WHERE id = ?
            """,
            (memory_id,)
        )

        deleted = result["rowcount"]

        return {
            "success": deleted > 0,
            "deleted": deleted,
            "memory_id": memory_id,
            "message": (
                "Memory deleted."
                if deleted
                else "Memory not found."
            )
        }

    # ------------------------------------------------------
    # REMOVE EXPIRED MEMORIES
    # ------------------------------------------------------

    def cleanup_expired(self):

        result = self.db.execute(
            """
            DELETE FROM memories

            WHERE expires_at IS NOT NULL
              AND expires_at <= ?
            """,
            (utc_now(),)
        )

        return {
            "success": True,
            "deleted": result["rowcount"]
        }

    # ------------------------------------------------------
    # CLEAR ALL MEMORIES
    # ------------------------------------------------------

    def clear_memories(
        self,
        confirmed=False
    ):

        if confirmed is not True:

            return {
                "success": False,
                "error": (
                    "Explicit confirmation required."
                )
            }

        result = self.db.execute(
            "DELETE FROM memories"
        )

        self.db.checkpoint()

        return {
            "success": True,
            "deleted": result["rowcount"],
            "message": "All memory records deleted."
        }

    # ------------------------------------------------------
    # MEMORY STATISTICS
    # ------------------------------------------------------

    def statistics(self):

        return self.db.statistics()


memory_manager = MemoryManager()
