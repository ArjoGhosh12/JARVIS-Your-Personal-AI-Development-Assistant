
from core.developer.developer_tools import (
    DEVELOPER_TOOLS,
    DEVELOPER_HANDLERS,
    DEVELOPER_APPROVAL_TOOLS
)

from core.tool_router import select_tools


EXPECTED_TOOLS = {

    "index_development_project",

    "get_project_index_status",

    "list_indexed_projects",

    "semantic_code_search",

    "explain_project_implementation"
}


registered = {

    tool["function"]["name"]

    for tool in DEVELOPER_TOOLS
}


print("=" * 65)

print("JARVIS RAG INTEGRATION TEST")

print("=" * 65)


for name in sorted(EXPECTED_TOOLS):

    assert name in registered, (
        f"Missing tool: {name}"
    )

    assert name in DEVELOPER_HANDLERS, (
        f"Missing handler: {name}"
    )

    assert name in DEVELOPER_APPROVAL_TOOLS, (
        f"Missing approval: {name}"
    )

    assert callable(
        DEVELOPER_HANDLERS[name]
    )

    print(f"[PASS] {name}")


QUERIES = [

    "Index my Jarvis project",

    "List my indexed projects",

    "Show the index status of Jarvis",

    "Explain how FloodWatch generates predictions",

    "How does VisionDrive calculate collision risk?",

    "Semantic search Jarvis for approval handling"
]


print("\nROUTING TESTS")


for query in QUERIES:

    selected = select_tools(
        query,
        DEVELOPER_TOOLS
    )

    names = {

        tool["function"]["name"]

        for tool in selected
    }

    rag_tools = names & EXPECTED_TOOLS

    print(f"\nQuery: {query}")

    print(
        "RAG tools:",
        sorted(rag_tools)
    )

    assert rag_tools, (
        f"RAG routing failed: {query}"
    )

    print("[PASS]")


print("\nALL RAG INTEGRATION TESTS PASSED")
