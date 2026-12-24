
import json
import uuid
import hashlib
import sqlite3
import tempfile

from pathlib import Path

from core.memory.database import (
    MemoryDatabase,
    utc_now
)


def print_json(data):

    print(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        )
    )


def main():

    print("=" * 70)

    print("JARVIS MEMORY DATABASE TEST")

    print("=" * 70)

    with tempfile.TemporaryDirectory() as directory:

        path = (
            Path(directory)
            / "test_memory.db"
        )

        db = MemoryDatabase(
            database_path=path
        )

        # --------------------------------------------------
        # TEST 1: INITIALIZATION
        # --------------------------------------------------

        db.initialize()

        assert path.exists()

        print("\n[PASS] Database initialization")

        # --------------------------------------------------
        # TEST 2: STORE MEMORY
        # --------------------------------------------------

        memory_id = str(uuid.uuid4())

        content = (
            "FloodWatch is a machine learning "
            "flash flood prediction system."
        )

        content_hash = hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

        now = utc_now()

        db.execute(
            """
            INSERT INTO memories (
                id,
                memory_type,
                content,
                content_hash,
                importance,
                project,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                memory_id,
                "project",
                content,
                content_hash,
                0.9,
                "FloodWatch",
                now,
                now
            )
        )

        memory = db.fetch_one(
            """
            SELECT *
            FROM memories
            WHERE id = ?
            """,
            (memory_id,)
        )

        assert memory is not None

        assert memory["content"] == content

        print("\n[PASS] Memory insertion")

        print_json(memory)

        # --------------------------------------------------
        # TEST 3: DUPLICATE PREVENTION
        # --------------------------------------------------

        try:

            db.execute(
                """
                INSERT INTO memories (
                    id,
                    memory_type,
                    content,
                    content_hash,
                    importance,
                    project,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    "project",
                    content,
                    content_hash,
                    0.9,
                    "FloodWatch",
                    now,
                    now
                )
            )

        except sqlite3.IntegrityError:

            print(
                "\n[PASS] Duplicate prevention"
            )

        else:

            raise AssertionError(
                "Duplicate memory was accepted."
            )

        # --------------------------------------------------
        # TEST 4: CREATE SESSION
        # --------------------------------------------------

        session_id = str(uuid.uuid4())

        db.execute(
            """
            INSERT INTO sessions (
                id,
                title,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                session_id,
                "Development discussion",
                now,
                now
            )
        )

        print("\n[PASS] Session creation")

        # --------------------------------------------------
        # TEST 5: STORE CONVERSATION
        # --------------------------------------------------

        messages = [

            (
                "user",
                "Explain the FloodWatch architecture."
            ),

            (
                "assistant",
                "FloodWatch combines machine learning "
                "and geospatial intelligence."
            )
        ]

        for role, text in messages:

            db.execute(
                """
                INSERT INTO conversations (
                    session_id,
                    role,
                    content,
                    created_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    session_id,
                    role,
                    text,
                    utc_now()
                )
            )

        conversations = db.fetch_all(
            """
            SELECT *
            FROM conversations

            WHERE session_id = ?

            ORDER BY id
            """,
            (session_id,)
        )

        assert len(conversations) == 2

        print("\n[PASS] Conversation storage")

        # --------------------------------------------------
        # TEST 6: STORE PREFERENCE
        # --------------------------------------------------

        db.execute(
            """
            INSERT INTO preferences (
                key,
                value,
                category,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "preferred_editor",
                json.dumps("VS Code"),
                "development",
                now,
                now
            )
        )

        preference = db.fetch_one(
            """
            SELECT *
            FROM preferences

            WHERE key = ?
            """,
            ("preferred_editor",)
        )

        assert (
            json.loads(preference["value"])
            == "VS Code"
        )

        print("\n[PASS] Preference storage")

        # --------------------------------------------------
        # TEST 7: DATABASE PERSISTENCE
        # --------------------------------------------------

        reopened = MemoryDatabase(
            database_path=path
        )

        reopened.initialize()

        stored_memory = reopened.fetch_one(
            """
            SELECT content
            FROM memories
            WHERE id = ?
            """,
            (memory_id,)
        )

        assert (
            stored_memory["content"]
            == content
        )

        print("\n[PASS] Database persistence")

        # --------------------------------------------------
        # TEST 8: TRANSACTION ROLLBACK
        # --------------------------------------------------

        try:

            with db.transaction(
                write=True
            ) as connection:

                connection.execute(
                    """
                    DELETE FROM memories
                    WHERE id = ?
                    """,
                    (memory_id,)
                )

                raise RuntimeError(
                    "Simulated transaction failure"
                )

        except RuntimeError:

            pass

        restored = db.fetch_one(
            """
            SELECT id
            FROM memories
            WHERE id = ?
            """,
            (memory_id,)
        )

        assert restored is not None

        print("\n[PASS] Transaction rollback")

        # --------------------------------------------------
        # TEST 9: DATABASE STATISTICS
        # --------------------------------------------------

        stats = db.statistics()

        assert stats["total_memories"] == 1

        assert stats["total_sessions"] == 1

        assert stats["total_conversations"] == 2

        assert stats["total_preferences"] == 1

        print("\n[PASS] Database statistics")

        print_json(stats)

        # --------------------------------------------------
        # TEST 10: CASCADE DELETION
        # --------------------------------------------------

        db.execute(
            """
            DELETE FROM sessions
            WHERE id = ?
            """,
            (session_id,)
        )

        remaining = db.fetch_all(
            """
            SELECT *
            FROM conversations
            WHERE session_id = ?
            """,
            (session_id,)
        )

        assert not remaining

        print("\n[PASS] Cascade deletion")

        # --------------------------------------------------
        # TEST 11: INTEGRITY CHECK
        # --------------------------------------------------

        integrity = db.integrity_check()

        assert integrity["success"]

        print("\n[PASS] Database integrity")

        print_json(integrity)

        db.checkpoint()

    print("\n" + "=" * 70)

    print("ALL 11 MEMORY DATABASE TESTS PASSED")

    print("=" * 70)


if __name__ == "__main__":

    main()
