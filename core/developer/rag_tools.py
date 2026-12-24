
from core.developer.codebase_indexer import (
    codebase_indexer
)

from core.developer.semantic_search import (
    search_project_semantically
)


# ==========================================================
# INDEX DEVELOPMENT PROJECT
# ==========================================================

def index_development_project(project):

    return codebase_indexer.index_project(
        project
    )


# ==========================================================
# PROJECT INDEX STATUS
# ==========================================================

def get_project_index_status(project):

    return codebase_indexer.index_status(
        project
    )


# ==========================================================
# LIST INDEXED PROJECTS
# ==========================================================

def list_indexed_projects():

    return codebase_indexer.list_indexed_projects()


# ==========================================================
# SEMANTIC CODE SEARCH
# ==========================================================

def semantic_code_search(
    project,
    query,
    top_k=5,
    language=None,
    file_path=None,
    symbol=None
):

    result = search_project_semantically(
        project=project,
        query=query,
        top_k=min(max(int(top_k), 1), 5),
        language=language,
        file_path=file_path,
        symbol=symbol
    )

    if not result["success"]:

        return result

    results = []

    for item in result["results"]:

        results.append({
            "rank": item["rank"],
            "file_path": item["file_path"],
            "symbol": item["symbol"],
            "start_line": item["start_line"],
            "end_line": item["end_line"],
            "relevance_score": item[
                "relevance_score"
            ],
            "semantic_score": item[
                "semantic_score"
            ],
            "source_code": item["document"]
        })

    return {
        "success": True,
        "project": result["project"],
        "query": query,
        "total_results": len(results),
        "results": results,
        "message": result["message"]
    }


# ==========================================================
# EXPLAIN PROJECT IMPLEMENTATION
# ==========================================================

def explain_project_implementation(
    project,
    question
):

    result = search_project_semantically(
        project=project,
        query=question,
        top_k=4
    )

    if not result["success"]:

        return result

    if not result["sources"]:

        return {
            "success": False,
            "project": project,
            "error": (
                "No sufficiently relevant source "
                "code was found. Try a more specific "
                "question or update the project index."
            )
        }

    return {
        "success": True,
        "project": result["project"],
        "question": question,
        "sources": result["sources"],
        "source_context": result["context"],
        "context_characters": result[
            "context_characters"
        ],
        "message": (
            "Source-code evidence retrieved "
            "for implementation analysis."
        ),
        "index_warning": (
            "The index may not reflect recent "
            "source-code modifications."
        )
    }
