
import json
import tempfile

from pathlib import Path

from core.memory.database import (
    MemoryDatabase,
    utc_now
)

from core.memory.memory_classifier import (
    memory_classifier
)

from core.memory.memory_manager import (
    MemoryManager
)

from core.memory.preference_manager import (
    PreferenceManager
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
    print("JARVIS MEMORY MANAGER TEST")
    print("=" * 70)

    with tempfile.TemporaryDirectory() as directory:

        db = MemoryDatabase(
            Path(directory) / "test_memory.db"
        )

        db.initialize()

        manager = MemoryManager(db)

        preferences = PreferenceManager(db)

        # --------------------------------------------------
        # TEST 1: MEMORY CLASSIFICATION
        # --------------------------------------------------

        analysis = memory_classifier.analyze(
            "I prefer VS Code."
        )

        assert (
            analysis["memory_type"]
            == "preference"
        )

        print("[PASS] Memory classification")

        # --------------------------------------------------
        # TEST 2: PROJECT MEMORY
        # --------------------------------------------------

        result = manager.remember(
            content=(
                "FloodWatch uses FastAPI "
                "for its backend."
            ),
            project="FloodWatch"
        )

        assert result["success"]

        assert (
            result["memory_type"]
            == "project"
        )

        memory_id = result["memory_id"]

        print("[PASS] Project memory storage")

        print_json(result)

        # --------------------------------------------------
        # TEST 3: DUPLICATE DETECTION
        # --------------------------------------------------

        duplicate = manager.remember(
            content=(
                "FloodWatch uses FastAPI "
                "for its backend."
            ),
            project="FloodWatch"
        )

        assert duplicate["success"]

        assert duplicate["duplicate"]

        assert (
            duplicate["memory_id"]
            == memory_id
        )

        print("[PASS] Duplicate detection")

        # --------------------------------------------------
        # TEST 4: MEMORY RETRIEVAL
        # --------------------------------------------------

        stored = manager.get_memory(
            memory_id
        )

        assert stored["success"]

        assert (
            stored["memory"]["access_count"]
            == 1
        )

        print("[PASS] Memory retrieval")

        # --------------------------------------------------
        # TEST 5: KEYWORD SEARCH
        # --------------------------------------------------

        result = manager.search_memories(
            "FastAPI"
        )

        assert result["success"]

        assert result["total_results"] == 1

        print("[PASS] Keyword search")

        # --------------------------------------------------
        # TEST 6: PROJECT FILTERING
        # --------------------------------------------------

        result = manager.list_memories(
            project="FloodWatch"
        )

        assert result["total_results"] == 1

        print("[PASS] Project filtering")

        # --------------------------------------------------
        # TEST 7: MEMORY UPDATE
        # --------------------------------------------------

        result = manager.update_memory(
            memory_id=memory_id,
            content=(
                "FloodWatch uses FastAPI "
                "and Docker."
            ),
            importance=0.95
        )

        assert result["success"]

        updated = manager.get_memory(
            memory_id
        )

        assert (
            updated["memory"]["importance"]
            == 0.95
        )

        assert "Docker" in (
            updated["memory"]["content"]
        )

        print("[PASS] Memory update")

        # --------------------------------------------------
        # TEST 8: SENSITIVE MEMORY BLOCKING
        # --------------------------------------------------

        result = manager.remember(
            "My password is fake-test-password"
        )

        assert not result["success"]

        assert result["blocked"]

        print("[PASS] Sensitive memory blocking")

        # --------------------------------------------------
        # TEST 9: EXPIRATION
        # --------------------------------------------------

        temporary = manager.remember(
            content="Temporary test information.",
            expires_in_days=1
        )

        assert temporary["success"]

        temporary_id = temporary["memory_id"]

        # Simulate expiration without waiting.

        db.execute(
            """
            UPDATE memories
            SET expires_at = ?
            WHERE id = ?
            """,
            (
                "2000-01-01T00:00:00.000000+00:00",
                temporary_id
            )
        )

        expired = manager.get_memory(
            temporary_id
        )

        assert not expired["success"]

        cleanup = manager.cleanup_expired()

        assert cleanup["deleted"] == 1

        print("[PASS] Memory expiration")

        # --------------------------------------------------
        # TEST 10: PREFERENCE STORAGE
        # --------------------------------------------------

        result = preferences.set_preference(
            key="preferred_editor",
            value="VS Code",
            category="development"
        )

        assert result["success"]

        print("[PASS] Preference storage")

        # --------------------------------------------------
        # TEST 11: PREFERENCE UPDATE
        # --------------------------------------------------

        preferences.set_preference(
            "preferred_browser",
            "Chrome",
            "software"
        )

        preferences.set_preference(
            "preferred_browser",
            "Zen Browser",
            "software"
        )

        browser = preferences.get_preference(
            "preferred_browser"
        )

        assert browser["found"]

        assert (
            browser["value"]
            == "Zen Browser"
        )

        print("[PASS] Preference update")

        # --------------------------------------------------
        # TEST 12: CREDENTIAL PREFERENCE BLOCKING
        # --------------------------------------------------

        blocked = preferences.set_preference(
            "api_key",
            "fake-test-key"
        )

        assert not blocked["success"]

        print("[PASS] Credential blocking")

        # --------------------------------------------------
        # TEST 13: PERSISTENCE
        # --------------------------------------------------

        reopened = MemoryDatabase(
            Path(directory) / "test_memory.db"
        )

        new_manager = MemoryManager(
            reopened
        )

        retrieved = new_manager.get_memory(
            memory_id
        )

        assert retrieved["success"]

        assert "Docker" in (
            retrieved["memory"]["content"]
        )

        print("[PASS] Memory persistence")

        # --------------------------------------------------
        # TEST 14: DELETION
        # --------------------------------------------------

        deleted = manager.forget(
            memory_id
        )

        assert deleted["success"]

        assert not manager.get_memory(
            memory_id
        )["success"]

        print("[PASS] Memory deletion")

        # --------------------------------------------------
        # TEST 15: BULK DELETION PROTECTION
        # --------------------------------------------------

        blocked = manager.clear_memories()

        assert not blocked["success"]

        blocked = preferences.clear_preferences()

        assert not blocked["success"]

        print("[PASS] Bulk deletion protection")

        # --------------------------------------------------
        # TEST 16: DATABASE INTEGRITY
        # --------------------------------------------------

        assert db.integrity_check()["success"]

        print("[PASS] Database integrity")

        print("\nFINAL DATABASE STATISTICS")

        print_json(
            db.statistics()
        )

    print("\n" + "=" * 70)

    print("ALL 16 MEMORY MANAGER TESTS PASSED")

    print("=" * 70)


if __name__ == "__main__":

    main()
