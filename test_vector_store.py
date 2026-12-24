
import json
import time
from pathlib import Path

from core.developer.code_chunker import (
    code_chunker
)

from core.developer.vector_store import (
    vector_store
)


BASE_DIR = Path(__file__).resolve().parent

PROJECT = "JARVIS_TEST"

# Use an isolated test collection.
PROJECT_ROOT = (
    BASE_DIR / "vector_db" / "test_project"
)


TEST_FILES = [
    "jarvis.py",
    "main.py",
    "core/tool_router.py",
    "core/developer/embedding_engine.py",
    "voice/wake_word.py",
    "voice/text_to_speech.py"
]


QUERIES = [

    "How does Jarvis recognize its wake word?",

    "How are sensitive operations approved?",

    "How does the assistant handle API rate limits?",

    "How does text get converted into speech?",

    "How are tools selected based on user commands?"
]


def print_json(data):

    print(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        )
    )


def main():

    start = time.perf_counter()

    print("=" * 70)
    print("JARVIS VECTOR DATABASE TEST")
    print("=" * 70)

    vector_store.initialize()

    all_chunks = []

    # ------------------------------------------------------
    # GENERATE SOURCE CHUNKS
    # ------------------------------------------------------

    for relative_path in TEST_FILES:

        path = BASE_DIR / relative_path

        if not path.exists():

            print(
                f"[SKIPPED] {relative_path}"
            )

            continue

        chunks = code_chunker.chunk_file(
            file_path=path,
            project_root=BASE_DIR,
            project=PROJECT
        )

        print(
            f"[CHUNKER] {relative_path}: "
            f"{len(chunks)} chunks"
        )

        all_chunks.extend(chunks)

    if not all_chunks:

        raise RuntimeError(
            "No source chunks generated."
        )

    print(
        f"\nTotal chunks: {len(all_chunks)}"
    )

    # ------------------------------------------------------
    # INDEX SOURCE CODE
    # ------------------------------------------------------

    print("\n[TEST 1] Storing embeddings")

    result = vector_store.upsert_chunks(
        project=PROJECT,
        project_root=PROJECT_ROOT,
        chunks=all_chunks
    )

    print_json(result)

    assert result["success"]

    # ------------------------------------------------------
    # COLLECTION STATISTICS
    # ------------------------------------------------------

    print("\n[TEST 2] Collection statistics")

    stats = vector_store.project_statistics(
        PROJECT,
        PROJECT_ROOT
    )

    print_json(stats)

    assert stats["total_chunks"] > 0

    # ------------------------------------------------------
    # DUPLICATE PREVENTION
    # ------------------------------------------------------

    print("\n[TEST 3] Duplicate prevention")

    before = stats["total_chunks"]

    vector_store.upsert_chunks(
        project=PROJECT,
        project_root=PROJECT_ROOT,
        chunks=all_chunks[:3]
    )

    after = vector_store.project_statistics(
        PROJECT,
        PROJECT_ROOT
    )["total_chunks"]

    assert before == after

    print(
        f"[PASS] Chunk count unchanged: "
        f"{before} -> {after}"
    )

    # ------------------------------------------------------
    # SEMANTIC SEARCH
    # ------------------------------------------------------

    print("\n[TEST 4] Semantic retrieval")

    for query in QUERIES:

        print("\n" + "=" * 70)

        print(f"QUERY: {query}")

        response = vector_store.search(
            project=PROJECT,
            project_root=PROJECT_ROOT,
            query=query,
            top_k=3
        )

        assert response["success"]

        for item in response["results"]:

            print(
                f"\nRank: {item['rank']}"
            )

            print(
                f"Similarity: "
                f"{item['similarity']}"
            )

            print(
                f"File: {item['file_path']}"
            )

            print(
                f"Symbol: {item['symbol']}"
            )

            print(
                f"Lines: "
                f"{item['start_line']}-"
                f"{item['end_line']}"
            )

            print(
                item["document"][:350]
            )

    # ------------------------------------------------------
    # METADATA FILTERING
    # ------------------------------------------------------

    print("\n[TEST 5] Metadata filtering")

    filtered = vector_store.search(
        project=PROJECT,
        project_root=PROJECT_ROOT,
        query="Generate speech from text",
        top_k=3,
        where={
            "file_path": "voice/text_to_speech.py"
        }
    )

    assert filtered["success"]

    if (
        BASE_DIR / "voice/text_to_speech.py"
    ).exists():

        assert filtered["results"]

    for item in filtered["results"]:

        assert (
            item["file_path"]
            == "voice/text_to_speech.py"
        )

        print(
            item["file_path"],
            item["symbol"],
            item["similarity"]
        )

    print("[PASS] Metadata filtering")

    # ------------------------------------------------------
    # EXISTING HASHES
    # ------------------------------------------------------

    print("\n[TEST 6] Existing chunk hashes")

    existing = vector_store.get_existing_chunks(
        PROJECT,
        PROJECT_ROOT
    )

    print(
        f"Stored hashes: {len(existing)}"
    )

    for chunk in all_chunks:

        assert existing.get(
            chunk["chunk_id"]
        ) == chunk["content_hash"]

    print("[PASS] Hash verification")

    # ------------------------------------------------------
    # LIST COLLECTIONS
    # ------------------------------------------------------

    print("\n[TEST 7] Available collections")

    print_json(
        vector_store.list_collections()
    )

    print("\n" + "=" * 70)
    print("VECTOR DATABASE TEST COMPLETED")
    print("=" * 70)

    print(
        f"Execution time: "
        f"{time.perf_counter() - start:.2f}s"
    )


if __name__ == "__main__":
    main()
