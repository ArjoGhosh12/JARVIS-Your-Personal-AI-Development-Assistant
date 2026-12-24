
import json
import tempfile

from pathlib import Path

from core.memory.database import (
    MemoryDatabase,
    load_memory_settings
)

from core.memory.memory_manager import (
    MemoryManager
)

from core.memory.preference_manager import (
    PreferenceManager
)

from core.memory.memory_embeddings import (
    MemoryEmbeddingStore
)

from core.memory.semantic_memory import (
    SemanticMemory
)

from core.memory.memory_retriever import (
    MemoryRetriever
)


def main():

    print("=" * 70)
    print("JARVIS SEMANTIC MEMORY TEST")
    print("=" * 70)

    with tempfile.TemporaryDirectory() as directory:

        path = (
            Path(directory)
            / "semantic_memory_test.db"
        )

        db = MemoryDatabase(path)

        settings = load_memory_settings()

        manager = MemoryManager(db)

        preferences = PreferenceManager(db)

        store = MemoryEmbeddingStore(
            database=db,
            settings=settings
        )

        semantic = SemanticMemory(
            store=store,
            settings=settings
        )

        retriever = MemoryRetriever(
            semantic=semantic,
            manager=manager,
            preferences=preferences,
            settings=settings
        )

        # ==================================================
        # TEST 1: STORE SAMPLE MEMORIES
        # ==================================================

        samples = [

            {
                "content": (
                    "My primary code editor is "
                    "Visual Studio Code."
                ),
                "importance": 0.9
            },

            {
                "content": (
                    "FloodWatch predicts flash flood "
                    "hazards using machine learning "
                    "and satellite observations."
                ),
                "project": "FloodWatch",
                "importance": 0.95
            },

            {
                "content": (
                    "VisionDrive estimates collision "
                    "risk using object detection "
                    "and depth estimation."
                ),
                "project": "VisionDrive",
                "importance": 0.9
            },

            {
                "content": (
                    "JARVIS uses Faster Whisper "
                    "for speech recognition."
                ),
                "project": "JARVIS",
                "importance": 0.85
            },

            {
                "content": (
                    "First activate the Conda "
                    "environment, then launch "
                    "start_island.bat."
                ),
                "project": "JARVIS",
                "memory_type": "procedural",
                "importance": 0.8
            }
        ]

        ids = []

        for sample in samples:

            result = manager.remember(
                **sample
            )

            assert result["success"], result

            ids.append(
                result["memory_id"]
            )

        print("[PASS] Sample memory storage")

        # ==================================================
        # TEST 2: INITIAL EMBEDDING GENERATION
        # ==================================================

        first = store.synchronize()

        assert first["success"]

        assert first["generated"] == 5

        print("[PASS] Initial embeddings")

        print(
            json.dumps(first, indent=2)
        )

        # ==================================================
        # TEST 3: INCREMENTAL SYNCHRONIZATION
        # ==================================================

        second = store.synchronize()

        assert second["generated"] == 0

        assert second["reused"] == 5

        print("[PASS] Incremental synchronization")

        # ==================================================
        # TEST 4: SEMANTIC SEARCH
        # ==================================================

        queries = [

            "Which IDE do I normally use?",

            "How do I start my personal assistant?",

            "Which project predicts natural disasters?",

            "How does my driving assistant assess danger?",

            "What converts my voice into text?"
        ]

        for query in queries:

            result = semantic.search(
                query,
                top_k=3
            )

            assert result["success"], result

            print(f"\nQUERY: {query}")

            for memory in result["memories"]:

                print(
                    f"Score: "
                    f"{memory['relevance_score']}"
                )

                print(memory["content"])

            scores = [

                memory["relevance_score"]

                for memory in result["memories"]
            ]

            assert scores == sorted(
                scores,
                reverse=True
            )

        print(
            "\n[PASS] Semantic search execution "
            "and ranking"
        )

        # ==================================================
        # TEST 5: PROJECT FILTER
        # ==================================================

        result = semantic.search(
            "flash flood prediction",
            project="FloodWatch"
        )

        assert result["success"]

        assert result["memories"]

        assert all(

            memory["project"] == "floodwatch"

            for memory in result["memories"]
        )

        print("[PASS] Project filtering")

        # ==================================================
        # TEST 6: MEMORY UPDATE
        # ==================================================

        updated = manager.update_memory(
            ids[0],
            content=(
                "My primary code editor is "
                "Visual Studio Code with "
                "Python extensions."
            )
        )

        assert updated["success"]

        sync = store.synchronize()

        assert sync["generated"] == 1

        assert sync["reused"] == 4

        print("[PASS] Updated memory re-embedding")

        # ==================================================
        # TEST 7: PREFERENCE RETRIEVAL
        # ==================================================

        saved = preferences.set_preference(
            "preferred_editor",
            "VS Code",
            "development"
        )

        assert saved["success"]

        result = retriever.retrieve(
            "Which IDE do I normally use?"
        )

        assert result["success"]

        assert result["preference_count"] >= 1

        print("[PASS] Preference retrieval")

        # ==================================================
        # TEST 8: CONTEXT GENERATION
        # ==================================================

        assert (
            result["context_characters"]
            <= retriever.max_characters
        )

        context = json.loads(
            result["context"]
        )

        assert "memories" in context

        assert "preferences" in context

        print("[PASS] Bounded memory context")

        print(
            json.dumps(
                context,
                indent=2
            )
        )

        # ==================================================
        # TEST 9: PERSISTENCE
        # ==================================================

        reopened = MemoryDatabase(path)

        reopened_store = MemoryEmbeddingStore(
            database=reopened,
            settings=settings
        )

        stats = reopened_store.statistics()

        assert stats["total_embeddings"] == 5

        print("[PASS] Embedding persistence")

        # ==================================================
        # TEST 10: CASCADE EMBEDDING DELETION
        # ==================================================

        deleted = manager.forget(
            ids[2]
        )

        assert deleted["success"]

        stats = store.statistics()

        assert stats["total_embeddings"] == 4

        print("[PASS] Automatic embedding deletion")

        # ==================================================
        # TEST 11: DATABASE INTEGRITY
        # ==================================================

        assert db.integrity_check()["success"]

        print("[PASS] Database integrity")

        print("\nFINAL EMBEDDING STATISTICS")

        print(
            json.dumps(
                store.statistics(),
                indent=2
            )
        )

    print("\n" + "=" * 70)

    print("ALL 11 SEMANTIC MEMORY TESTS PASSED")

    print("=" * 70)


if __name__ == "__main__":

    main()
