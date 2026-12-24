
import json
import time
from pathlib import Path

from core.developer.code_chunker import (
    code_chunker
)


BASE_DIR = Path(__file__).resolve().parent


TEST_FILES = [
    "jarvis.py",
    "main.py",
    "core/tool_router.py",
    "core/developer/embedding_engine.py",
    "core/developer/code_chunker.py",
    "voice/text_to_speech.py",
    "index.html"
]


def test_file(relative_path):

    path = BASE_DIR / relative_path

    print("\n" + "=" * 70)
    print(f"FILE: {relative_path}")
    print("=" * 70)

    if not path.exists():

        print("[SKIPPED] File not found")

        return []

    chunks = code_chunker.chunk_file(
        file_path=path,
        project_root=BASE_DIR,
        project="JARVIS"
    )

    print(f"Total chunks: {len(chunks)}")

    ids = set()

    for index, chunk in enumerate(
        chunks,
        start=1
    ):

        assert chunk["chunk_id"] not in ids

        ids.add(chunk["chunk_id"])

        assert chunk["content"].strip()

        assert (
            chunk["start_line"]
            <= chunk["end_line"]
        )

        assert (
            len(chunk["content"])
            <= code_chunker.chunk_size
        )

        print(f"\nCHUNK {index}")

        print(
            f"Type: {chunk['chunk_type']}"
        )

        print(
            f"Symbol: "
            f"{chunk['symbol'] or 'Module'}"
        )

        print(
            f"Lines: "
            f"{chunk['start_line']}-"
            f"{chunk['end_line']}"
        )

        print(
            f"Characters: "
            f"{len(chunk['content'])}"
        )

        print(
            f"Hash: "
            f"{chunk['content_hash'][:12]}"
        )

        print(
            f"Preview: "
            f"{chunk['content'][:100]!r}"
        )

    # Verify deterministic chunk generation.
    repeated = code_chunker.chunk_file(
        file_path=path,
        project_root=BASE_DIR,
        project="JARVIS"
    )

    assert chunks == repeated

    print("\n[PASS] Chunk validation successful")

    return chunks


def main():

    start = time.perf_counter()

    all_chunks = []

    print("=" * 70)
    print("JARVIS SOURCE CODE CHUNKING TEST")
    print("=" * 70)

    for file in TEST_FILES:

        all_chunks.extend(
            test_file(file)
        )

    output_dir = (
        BASE_DIR / "vector_db" / "tests"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        output_dir / "sample_chunks.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            all_chunks,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\n" + "=" * 70)
    print("FINAL REPORT")
    print("=" * 70)

    print(
        f"Total chunks: {len(all_chunks)}"
    )

    print(
        f"Total characters: "
        f"{sum(len(c['content']) for c in all_chunks)}"
    )

    print(
        f"Execution time: "
        f"{time.perf_counter() - start:.2f}s"
    )

    print(f"Output: {output_file}")


if __name__ == "__main__":
    main()
