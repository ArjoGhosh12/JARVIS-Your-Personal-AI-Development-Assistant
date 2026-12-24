
import json
import argparse

from pathlib import Path

from core.developer.codebase_analyzer import (
    get_project_root
)

from core.developer.codebase_indexer import (
    codebase_indexer
)

from core.developer.vector_store import (
    vector_store
)


def print_json(data):

    print(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            default=str
        )
    )


def index_project(project):

    print("\n" + "=" * 65)

    print(f"INDEXING PROJECT: {project}")

    print("=" * 65)

    result = codebase_indexer.index_project(
        project
    )

    print_json(result)

    return result


def index_status(project):

    result = codebase_indexer.index_status(
        project
    )

    print_json(result)


def list_projects():

    result = (
        codebase_indexer.list_indexed_projects()
    )

    print_json(result)


def search_project(project, query):

    root = Path(
        get_project_root(project)
    ).resolve()

    result = vector_store.search(
        project=root.name,
        project_root=root,
        query=query,
        top_k=5
    )

    if not result["success"]:

        print_json(result)

        return

    print(f"\nQUERY: {query}")

    for item in result["results"]:

        print("\n" + "-" * 65)

        print(
            f"Rank: {item['rank']}"
        )

        print(
            f"Similarity: {item['similarity']}"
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
            item["document"][:600]
        )


def test_incremental(project):

    print("\n[FIRST INDEXING PASS]")

    first = index_project(project)

    if not first["success"]:

        raise RuntimeError(
            "Initial indexing was incomplete."
        )

    print("\n[SECOND INDEXING PASS]")

    second = index_project(project)

    if not second["success"]:

        raise RuntimeError(
            "Second indexing was incomplete."
        )

    assert second["new_chunks"] == 0

    assert second["modified_chunks"] == 0

    assert second["deleted_chunks"] == 0

    assert second["embeddings_generated"] == 0

    assert (
        first["total_indexed_chunks"]
        == second["total_indexed_chunks"]
    )

    print("\n" + "=" * 65)

    print("[PASS] Incremental indexing")

    print(
        f"Reused chunks: "
        f"{second['unchanged_chunks']}"
    )

    print(
        "No unnecessary embeddings generated."
    )

    print("=" * 65)


def main():

    parser = argparse.ArgumentParser(
        description="JARVIS Codebase Indexer"
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    index_parser = subparsers.add_parser(
        "index"
    )

    index_parser.add_argument("project")

    status_parser = subparsers.add_parser(
        "status"
    )

    status_parser.add_argument("project")

    subparsers.add_parser("list")

    search_parser = subparsers.add_parser(
        "search"
    )

    search_parser.add_argument("project")

    search_parser.add_argument("query")

    incremental_parser = subparsers.add_parser(
        "incremental"
    )

    incremental_parser.add_argument("project")

    args = parser.parse_args()

    if args.command == "index":

        index_project(args.project)

    elif args.command == "status":

        index_status(args.project)

    elif args.command == "list":

        list_projects()

    elif args.command == "search":

        search_project(
            args.project,
            args.query
        )

    elif args.command == "incremental":

        test_incremental(args.project)


if __name__ == "__main__":
    main()
