
from pathlib import Path

import numpy as np

from core.developer.code_chunker import (
    code_chunker
)

from core.developer.embedding_engine import (
    embedding_engine
)


BASE_DIR = Path(__file__).resolve().parent


chunks = code_chunker.chunk_file(
    file_path=BASE_DIR / "jarvis.py",
    project_root=BASE_DIR,
    project="JARVIS"
)

if not chunks:
    raise RuntimeError("No source chunks found.")


documents = [

    (
        f"File: {chunk['file_path']}\n"
        f"Symbol: {chunk['symbol']}\n"
        f"Type: {chunk['chunk_type']}\n"
        f"{chunk['content']}"
    )

    for chunk in chunks
]


print(f"Generating embeddings for {len(chunks)} chunks...")

vectors = embedding_engine.encode(
    documents
)

print(f"Embedding shape: {vectors.shape}")


QUERIES = [

    "How does Jarvis execute approved commands?",

    "How does the assistant handle API rate limits?",

    "How are pending operations rejected?",

    "How does Jarvis communicate with Groq?",

    "How does the assistant retrieve weather information?"
]


for query in QUERIES:

    print("\n" + "=" * 70)
    print(f"QUERY: {query}")
    print("=" * 70)

    query_vector = (
        embedding_engine.encode_query(query)
    )

    # Embeddings are normalized, so the dot
    # product equals cosine similarity.
    scores = vectors @ query_vector

    ranked = np.argsort(scores)[::-1]

    for rank, index in enumerate(
        ranked[:3],
        start=1
    ):

        chunk = chunks[index]

        print(f"\nRANK {rank}")

        print(
            f"Similarity: {scores[index]:.4f}"
        )

        print(
            f"File: {chunk['file_path']}"
        )

        print(
            f"Symbol: {chunk['symbol']}"
        )

        print(
            f"Lines: "
            f"{chunk['start_line']}-"
            f"{chunk['end_line']}"
        )

        print(
            chunk["content"][:400]
        )


print("\nSemantic source-code retrieval completed.")
