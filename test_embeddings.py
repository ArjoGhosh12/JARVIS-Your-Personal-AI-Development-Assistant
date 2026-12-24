
import time
import numpy as np

from core.developer.embedding_engine import (
    embedding_engine
)


DOCUMENTS = [

    "Calculate the collision risk of an approaching vehicle "
    "using relative speed, distance and time to collision.",

    "Predict flash flood susceptibility using rainfall, "
    "soil moisture, terrain and hydrological features.",

    "Detect the Hey Jarvis wake word using OpenWakeWord "
    "and activate the voice assistant.",

    "Authenticate users using JSON Web Tokens and "
    "validate their login credentials.",

    "Inspect Git repository status and identify "
    "modified, staged and untracked files.",

    "Estimate the distance of detected vehicles "
    "using monocular depth estimation."
]


QUERIES = [

    "How does the system detect possible car accidents?",

    "How are floods predicted in mountainous regions?",

    "How does Jarvis recognize its activation phrase?",

    "How can I check modified repository files?"
]


EXPECTED = [0, 1, 2, 4]


def main():

    print("=" * 65)
    print("JARVIS SEMANTIC EMBEDDING TEST")
    print("=" * 65)

    start = time.perf_counter()

    embedding_engine.initialize()

    print("\nMODEL STATUS:")

    for key, value in embedding_engine.status().items():
        print(f"{key}: {value}")

    print(
        "\nEmbedding dimensions:",
        embedding_engine.dimension()
    )

    document_vectors = embedding_engine.encode(
        DOCUMENTS
    )

    print(
        "Document embedding shape:",
        document_vectors.shape
    )

    assert document_vectors.shape == (6, 384)

    assert np.isfinite(document_vectors).all()

    assert np.allclose(
        np.linalg.norm(document_vectors, axis=1),
        1.0,
        atol=1e-5
    )

    passed = 0

    for index, query in enumerate(QUERIES):

        print("\n" + "=" * 65)

        print(f"QUERY: {query}")

        query_vector = embedding_engine.encode_query(
            query
        )

        scores = [
            embedding_engine.similarity(
                query_vector,
                vector
            )
            for vector in document_vectors
        ]

        ranked = np.argsort(scores)[::-1]

        for rank, document_index in enumerate(
            ranked[:3],
            start=1
        ):

            print(
                f"\nRank {rank} | "
                f"Similarity: {scores[document_index]:.4f}"
            )

            print(DOCUMENTS[document_index])

        if ranked[0] == EXPECTED[index]:

            print("\n[PASS]")

            passed += 1

        else:

            print("\n[REVIEW] Unexpected top result")

    print("\n" + "=" * 65)

    print(
        f"Retrieval tests: {passed}/{len(QUERIES)}"
    )

    print(
        f"Total duration: "
        f"{time.perf_counter() - start:.2f}s"
    )

    print("=" * 65)


if __name__ == "__main__":
    main()
