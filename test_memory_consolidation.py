
import tempfile
import threading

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

from core.memory.memory_manager import (
    MemoryManager
)

from core.memory.memory_embeddings import (
    MemoryEmbeddingStore
)

from core.memory.memory_consolidator import (
    MemoryConsolidator
)

from core.memory.conversation_manager import (
    ConversationManager
)

from core.memory.memory_maintenance import (
    MemoryMaintenance
)

from core.memory.memory_scheduler import (
    MemoryScheduler
)


def main():

    print("=" * 65)

    print("JARVIS MEMORY CONSOLIDATION TEST")

    print("=" * 65)

    with tempfile.TemporaryDirectory() as directory:

        db = MemoryDatabase(
            Path(directory) / "consolidation_test.db"
        )

        settings = {

            **load_memory_settings(),

            "enabled": True,

            "store_conversations": False
        }

        manager = MemoryManager(db)

        store = MemoryEmbeddingStore(
            database=db,
            settings=settings
        )

        consolidator = MemoryConsolidator(
            store=store,
            settings=settings
        )

        conversations = ConversationManager(
            database=db,
            settings=settings
        )

        maintenance = MemoryMaintenance(
            database=db,
            store=store,
            consolidator=consolidator,
            conversations=conversations,
            settings=settings
        )

        # ==============================================
        # TEST 1: SAMPLE MEMORIES
        # ==============================================

        samples = [

            "I use VS Code for Python development.",

            "Visual Studio Code is my Python IDE.",

            "I use Docker for application deployment.",

            "I do not use Docker for application deployment.",

            "FloodWatch predicts flash flood hazards."
        ]

        ids = []

        for content in samples:

            result = manager.remember(
                content=content,
                importance=0.8
            )

            assert result["success"], result

            ids.append(
                result["memory_id"]
            )

        assert len(set(ids)) == 5

        print("[PASS] Sample memory storage")

        # ==============================================
        # TEST 2: EMBEDDING SYNCHRONIZATION
        # ==============================================

        sync = store.synchronize()

        assert sync["success"], sync

        assert sync["generated"] == 5

        print("[PASS] Embedding synchronization")

        # ==============================================
        # TEST 3: CONSOLIDATION ANALYSIS
        # ==============================================

        report = consolidator.analyze(
            synchronize=False
        )

        assert report["success"], report

        print("[PASS] Consolidation analysis")

        print(
            "Duplicate candidates:",
            report["duplicate_count"]
        )

        print(
            "Potential contradictions:",
            report["contradiction_count"]
        )

        for item in report["duplicates"]:

            print("\nDUPLICATE CANDIDATE")

            print(item["keep_content"])

            print(item["review_content"])

            print("Similarity:", item["similarity"])

        for item in report["contradictions"]:

            print("\nPOTENTIAL CONTRADICTION")

            print(item["keep_content"])

            print(item["review_content"])

        # ==============================================
        # TEST 4: CONTRADICTION HEURISTIC
        # ==============================================

        assert consolidator.possible_contradiction(
            {
                "content":
                    "I use Docker for deployment."
            },
            {
                "content":
                    "I do not use Docker for deployment."
            },
            similarity=0.90
        )

        print("[PASS] Contradiction heuristic")

        # ==============================================
        # TEST 5: MERGE APPROVAL
        # ==============================================

        blocked = consolidator.merge_duplicate(
            {},
            confirmed=False
        )

        assert not blocked["success"]

        print("[PASS] Merge approval protection")

        # ==============================================
        # TEST 6: EXPIRATION
        # ==============================================

        expired_at = (
            datetime.now(timezone.utc)
            - timedelta(days=1)
        ).isoformat(
            timespec="microseconds"
        )

        db.execute(
            """
            UPDATE memories

            SET expires_at = ?

            WHERE id = ?
            """,
            (
                expired_at,
                ids[-1]
            )
        )

        dry_run = maintenance.run(
            dry_run=True
        )

        assert dry_run["success"], dry_run

        assert dry_run["operations"][
            "expired_memories"
        ]["would_delete"] == 1

        print("[PASS] Maintenance dry run")

        # ==============================================
        # TEST 7: ACTUAL MAINTENANCE
        # ==============================================

        report = maintenance.run(
            dry_run=False
        )

        assert report["success"], report

        assert report["operations"][
            "expired_memories"
        ]["deleted_memories"] == 1

        print("[PASS] Expired memory cleanup")

        # ==============================================
        # TEST 8: EMBEDDING CLEANUP
        # ==============================================

        stats = store.statistics()

        assert stats["total_embeddings"] == 4

        print("[PASS] Embedding cleanup")

        # ==============================================
        # TEST 9: DATABASE INTEGRITY
        # ==============================================

        assert db.integrity_check()["success"]

        print("[PASS] Database integrity")

        # ==============================================
        # TEST 10: SCHEDULER START AND STOP
        # ==============================================

        scheduler = MemoryScheduler(
            maintenance=maintenance,
            settings={
                **settings,

                "maintenance": {
                    "enabled": True,
                    "interval_minutes": 60,
                    "run_on_startup": False
                }
            }
        )

        assert scheduler.start()["success"]

        assert scheduler.status()["running"]

        assert scheduler.stop()["success"]

        assert not scheduler.status()["running"]

        print("[PASS] Scheduler lifecycle")

        # ==============================================
        # TEST 11: SCHEDULED EXECUTION
        # ==============================================

        class FakeMaintenance:

            def __init__(self):

                self.called = threading.Event()

            def run(self, dry_run=True):

                self.called.set()

                return {"success": True}

        fake = FakeMaintenance()

        scheduler = MemoryScheduler(
            maintenance=fake,
            settings={
                **settings,

                "maintenance": {
                    "enabled": True,
                    "interval_minutes": 60,
                    "run_on_startup": True
                }
            }
        )

        assert scheduler.start()["success"]

        assert fake.called.wait(timeout=5)

        assert scheduler.stop()["success"]

        assert scheduler.status()["total_runs"] == 1

        print("[PASS] Scheduled maintenance execution")

    print("\n" + "=" * 65)

    print("ALL 11 MEMORY CONSOLIDATION TESTS PASSED")

    print("=" * 65)


if __name__ == "__main__":

    main()
