
import json
import argparse
import time

from core.developer.semantic_search import (
    search_project_semantically
)


def main():

    parser = argparse.ArgumentParser(
        description="JARVIS Hybrid Semantic Search"
    )

    parser.add_argument("project")

    parser.add_argument("query")

    parser.add_argument(
        "--top-k",
        type=int,
        default=5
    )

    parser.add_argument(
        "--language",
        default=None
    )

    parser.add_argument(
        "--file",
        default=None
    )

    parser.add_argument(
        "--symbol",
        default=None
    )

    parser.add_argument(
        "--context",
        action="store_true"
    )

    args = parser.parse_args()

    started = time.perf_counter()

    print("=" * 75)

    print("JARVIS HYBRID SEMANTIC SEARCH")

    print("=" * 75)

    print(f"Project: {args.project}")

    print(f"Query: {args.query}")

    response = search_project_semantically(
        project=args.project,
        query=args.query,
        top_k=args.top_k,
        language=args.language,
        file_path=args.file,
        symbol=args.symbol
    )

    if not response["success"]:

        print(
            json.dumps(
                response,
                indent=2,
                ensure_ascii=False
            )
        )

        raise SystemExit(1)

    print(
        f"\nCandidates: "
        f"{response['candidate_count']}"
    )

    print(
        f"Selected results: "
        f"{response['total_results']}"
    )

    if not response["results"]:

        print(response["message"])

        return

    for item in response["results"]:

        print("\n" + "-" * 75)

        print(f"RANK: {item['rank']}")

        print(
            f"File: {item['file_path']}"
        )

        print(
            f"Symbol: {item['symbol']}"
        )

        print(
            f"Lines: {item['start_line']}-"
            f"{item['end_line']}"
        )

        print(
            f"Semantic score: "
            f"{item['semantic_score']}"
        )

        print(
            f"Keyword score: "
            f"{item['keyword_score']}"
        )

        print(
            f"Symbol score: "
            f"{item['symbol_score']}"
        )

        print(
            f"Final relevance: "
            f"{item['relevance_score']}"
        )

        print("\nSOURCE PREVIEW:")

        print(item["document"][:600])

    # Validate descending relevance.
    scores = [
        item["relevance_score"]
        for item in response["results"]
    ]

    assert scores == sorted(
        scores,
        reverse=True
    )

    # Validate unique chunk IDs.
    ids = [
        item["chunk_id"]
        for item in response["results"]
    ]

    assert len(ids) == len(set(ids))

    print("\n" + "=" * 75)

    print("SOURCE REFERENCES")

    print("=" * 75)

    for source in response["sources"]:

        print(
            f"[{source['reference']}] "
            f"{source['file_path']}:"
            f"{source['start_line']}-"
            f"{source['end_line']}"
        )

    if args.context:

        print("\n" + "=" * 75)

        print("GENERATED LLM CONTEXT")

        print("=" * 75)

        print(response["context"])

    print(
        f"\nContext characters: "
        f"{response['context_characters']}"
    )

    print(
        f"Execution time: "
        f"{time.perf_counter() - started:.2f}s"
    )

    print("\n[PASS] Retrieval validation completed.")


if __name__ == "__main__":
    main()
