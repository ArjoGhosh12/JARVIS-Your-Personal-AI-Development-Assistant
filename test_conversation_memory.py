
import tempfile

from pathlib import Path

from datetime import (
    datetime,
    timezone,
    timedelta
)

from core.memory.database import (
    MemoryDatabase,
    load_memory_settings
)

from core.memory.session_manager import (
    SessionManager
)

from core.memory.conversation_manager import (
    ConversationManager
)

from core.memory.conversation_context import (
    ConversationContext
)


def main():

    print("=" * 70)
    print("JARVIS CONVERSATION MEMORY TEST")
    print("=" * 70)

    with tempfile.TemporaryDirectory() as directory:

        path = (
            Path(directory)
            / "conversation_test.db"
        )

        db = MemoryDatabase(path)

        settings = {
            **load_memory_settings(),

            "enabled": True,

            "store_conversations": True,

            "resume_previous_session": True,

            "session_timeout_minutes": 60,

            "max_session_messages": 200,

            "max_context_messages": 12,

            "max_conversation_context_characters": 6000
        }

        sessions = SessionManager(
            db,
            settings
        )

        conversations = ConversationManager(
            db,
            settings
        )

        context = ConversationContext(
            conversations,
            settings
        )

        # ==================================================
        # TEST 1: SESSION CREATION
        # ==================================================

        session = sessions.get_or_create_session()

        assert session["success"]

        session_id = session["session_id"]

        print("[PASS] Session creation")

        # ==================================================
        # TEST 2: SESSION RESTORATION
        # ==================================================

        resumed = sessions.get_or_create_session()

        assert resumed["resumed"]

        assert (
            resumed["session_id"]
            == session_id
        )

        print("[PASS] Session restoration")

        # ==================================================
        # TEST 3: CONVERSATION STORAGE
        # ==================================================

        messages = [

            (
                "user",
                "Explain the FloodWatch architecture."
            ),

            (
                "assistant",
                "FloodWatch combines machine learning "
                "and geospatial intelligence."
            ),

            (
                "user",
                "How is FastAPI used?"
            ),

            (
                "assistant",
                "FastAPI provides backend API endpoints."
            ),

            (
                "user",
                "What about Docker?"
            ),

            (
                "assistant",
                "Docker packages application services."
            )
        ]

        for role, content in messages:

            result = conversations.add_message(
                role=role,
                content=content,
                session_id=session_id
            )

            assert result["success"], result

        print("[PASS] Conversation storage")

        # ==================================================
        # TEST 4: RECENT HISTORY
        # ==================================================

        history = (
            conversations.get_recent_messages(
                session_id,
                limit=10
            )
        )

        assert history["total_messages"] == 6

        assert (
            history["messages"][0]["role"]
            == "user"
        )

        print("[PASS] Recent history retrieval")

        # ==================================================
        # TEST 5: HISTORICAL SEARCH
        # ==================================================

        results = (
            conversations.search_conversations(
                "FastAPI"
            )
        )

        assert results["total_results"] == 2

        print("[PASS] Conversation search")

        # ==================================================
        # TEST 6: CONTEXT GENERATION
        # ==================================================

        generated = context.build_context(
            session_id
        )

        assert generated["total_messages"] == 6

        assert (
            generated["context_characters"]
            <= 6000
        )

        print("[PASS] Context generation")

        # ==================================================
        # TEST 7: SENSITIVE CONTENT BLOCKING
        # ==================================================

        blocked = conversations.add_message(
            "user",
            "My password is fake-test-password",
            session_id
        )

        assert blocked["blocked"]

        print("[PASS] Credential filtering")

        # ==================================================
        # TEST 8: TOOL OUTPUT EXCLUSION
        # ==================================================

        skipped = conversations.add_message(
            "tool",
            "Example tool output",
            session_id
        )

        assert skipped["skipped"]

        print("[PASS] Tool output exclusion")

        # ==================================================
        # TEST 9: RESTART PERSISTENCE
        # ==================================================

        reopened_db = MemoryDatabase(path)

        reopened = ConversationManager(
            reopened_db,
            settings
        )

        restored = reopened.get_recent_messages(
            session_id
        )

        assert restored["total_messages"] == 6

        print("[PASS] Restart persistence")

        # ==================================================
        # TEST 10: DATE RANGE RETRIEVAL
        # ==================================================

        now = datetime.now(timezone.utc)

        result = (
            conversations.get_conversations_between(
                start=now - timedelta(days=1),
                end=now + timedelta(minutes=1)
            )
        )

        assert result["total_messages"] == 6

        print("[PASS] Date range retrieval")

        # ==================================================
        # TEST 11: SESSION TIMEOUT
        # ==================================================

        old_time = (
            datetime.now(timezone.utc)
            - timedelta(hours=2)
        ).isoformat(
            timespec="microseconds"
        )

        db.execute(
            """
            UPDATE sessions

            SET updated_at = ?

            WHERE id = ?
            """,
            (
                old_time,
                session_id
            )
        )

        new_session = (
            sessions.get_or_create_session()
        )

        assert (
            new_session["session_id"]
            != session_id
        )

        assert not new_session["resumed"]

        print("[PASS] Session timeout")

        # ==================================================
        # TEST 12: HISTORY RETENTION
        # ==================================================

        old_message = (
            datetime.now(timezone.utc)
            - timedelta(days=100)
        ).isoformat(
            timespec="microseconds"
        )

        db.execute(
            """
            UPDATE conversations

            SET created_at = ?

            WHERE id = (

                SELECT MIN(id)
                FROM conversations
            )
            """,
            (old_message,)
        )

        cleanup = (
            conversations.cleanup_old_conversations()
        )

        assert cleanup["deleted_messages"] == 1

        print("[PASS] History retention")

        # ==================================================
        # TEST 13: STORAGE DISABLED
        # ==================================================

        disabled = ConversationManager(
            db,
            {
                **settings,
                "store_conversations": False
            }
        )

        result = disabled.add_message(
            "user",
            "This message should not be stored."
        )

        assert result["skipped"]

        print("[PASS] Privacy configuration")

        # ==================================================
        # TEST 14: SESSION DELETION
        # ==================================================

        blocked = sessions.delete_session(
            session_id
        )

        assert not blocked["success"]

        deleted = sessions.delete_session(
            session_id,
            confirmed=True
        )

        assert deleted["success"]

        history = (
            conversations.get_recent_messages(
                session_id
            )
        )

        assert history["total_messages"] == 0

        print("[PASS] Session deletion")

        # ==================================================
        # TEST 15: DATABASE INTEGRITY
        # ==================================================

        assert db.integrity_check()["success"]

        print("[PASS] Database integrity")

    print("\n" + "=" * 70)

    print("ALL 15 CONVERSATION MEMORY TESTS PASSED")

    print("=" * 70)


if __name__ == "__main__":

    main()
