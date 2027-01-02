
from core import identity as brand
from core.developer.discovery import discover_projects

from core.developer.service_detector import (
    discover_all_services
)

from core.developer.server_manager import (
    server_manager
)

from core.developer.process_monitor import (
    monitor_services,
    system_resources
)

from core.developer.git_manager import (
    git_status,
    git_branches,
    git_history,
    git_changes,
    git_staged_changes
)

from core.developer.environment_manager import (
    inspect_environment
)


def make_tool(name, description, parameters=None,
              required=None):

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": parameters or {},
                "required": required or [],
                "additionalProperties": False
            }
        }
    }


PROJECT = {
    "type": "string",
    "description": "Verified project ID, name or contextual reference"
}

SERVICE = {
    "type": "string",
    "description": "Configured service name"
}


DEVELOPER_TOOLS = [

    make_tool(
        "discover_development_projects",
        "Discover development projects and their frameworks."
    ),

    make_tool(
        "discover_project_services",
        "Discover candidate development commands without executing them."
    ),

    make_tool(
        "list_configured_services",
        "List explicitly configured development services."
    ),

    make_tool(
        "start_development_service",
        "Start an enabled development service.",
        {"project": PROJECT, "service": SERVICE},
        ["project", "service"]
    ),

    make_tool(
        "stop_development_service",
        f"Stop a development service managed by {brand.NAME}.",
        {"project": PROJECT, "service": SERVICE},
        ["project", "service"]
    ),

    make_tool(
        "restart_development_service",
        "Restart a managed development service.",
        {"project": PROJECT, "service": SERVICE},
        ["project", "service"]
    ),

    make_tool(
        "development_service_status",
        "List managed development processes and their status."
    ),

    make_tool(
        "open_development_website",
        "Open a configured development website.",
        {"project": PROJECT, "service": SERVICE},
        ["project", "service"]
    ),

    make_tool(
        "read_development_logs",
        "Read recent logs of a managed development service.",
        {
            "project": PROJECT,
            "service": SERVICE,
            "lines": {"type": "integer"}
        },
        ["project", "service"]
    ),

    make_tool(
        "monitor_development_services",
        "Monitor CPU and RAM usage of managed services."
    ),

    make_tool(
        "developer_system_resources",
        "Inspect available CPU and memory resources."
    ),

    make_tool(
        "stop_all_development_services",
        f"Stop all development services owned by {brand.NAME}."
    ),

    make_tool(
        "project_git_status",
        "Inspect Git status and uncommitted changes.",
        {"project": PROJECT},
        ["project"]
    ),

    make_tool(
        "project_git_branches",
        "List local and remote Git branches.",
        {"project": PROJECT},
        ["project"]
    ),

    make_tool(
        "project_git_history",
        "Retrieve recent Git commits.",
        {
            "project": PROJECT,
            "limit": {"type": "integer"}
        },
        ["project"]
    ),

    make_tool(
        "project_git_changes",
        "Summarize unstaged Git changes.",
        {"project": PROJECT},
        ["project"]
    ),

    make_tool(
        "project_git_staged_changes",
        "Summarize staged Git changes.",
        {"project": PROJECT},
        ["project"]
    ),

    make_tool(
        "inspect_project_environment",
        "Inspect project environments and dependency files.",
        {"project": PROJECT},
        ["project"]
    )
]


DEVELOPER_HANDLERS = {

    "discover_development_projects":
        lambda: discover_projects(),

    "discover_project_services":
        lambda: discover_all_services(),

    "list_configured_services":
        lambda: server_manager.load_config(),

    "start_development_service":
        lambda project, service:
        server_manager.start(project, service),

    "stop_development_service":
        lambda project, service:
        server_manager.stop(project, service),

    "restart_development_service":
        lambda project, service:
        server_manager.restart(project, service),

    "development_service_status":
        lambda: server_manager.status(),

    "open_development_website":
        lambda project, service:
        server_manager.open_website(project, service),

    "read_development_logs":
        lambda project, service, lines=30:
        server_manager.read_logs(project, service, lines),

    "monitor_development_services":
        lambda: monitor_services(),

    "developer_system_resources":
        lambda: system_resources(),

    "stop_all_development_services":
        lambda: server_manager.stop_all(),

    "project_git_status":
        lambda project: git_status(project),

    "project_git_branches":
        lambda project: git_branches(project),

    "project_git_history":
        lambda project, limit=10:
        git_history(project, limit),

    "project_git_changes":
        lambda project: git_changes(project),

    "project_git_staged_changes":
        lambda project: git_staged_changes(project),

    "inspect_project_environment":
        lambda project: inspect_environment(project)
}


DEVELOPER_APPROVAL_TOOLS = {
    "start_development_service",
    "stop_development_service",
    "restart_development_service",
    "stop_all_development_services",
    "read_development_logs",
    "project_git_history"
}
from core.developer.discovery import (
    discover_project_summary
)

DEVELOPER_HANDLERS[
    "discover_development_projects"
] = discover_project_summary

from core.developer.codebase_analyzer import (
    inspect_project_structure,
    search_project_code,
    read_project_source,
    find_project_todos
)

from core.developer.symbol_analyzer import (
    list_python_symbols
)

from core.developer.log_analyzer import (
    analyze_development_errors
)


DEVELOPER_TOOLS.extend([

    make_tool(
        "inspect_project_structure",
        "Inspect project directories and source files.",
        {
            "project": {"type": "string"}
        },
        ["project"]
    ),

    make_tool(
        "search_project_code",
        "Search source code for a keyword or implementation.",
        {
            "project": {"type": "string"},
            "query": {"type": "string"}
        },
        ["project", "query"]
    ),

    make_tool(
        "read_project_source",
        "Read an approved source file inside a project.",
        {
            "project": {"type": "string"},
            "file": {"type": "string"}
        },
        ["project", "file"]
    ),

    make_tool(
        "find_project_todos",
        "Find TODO and FIXME comments in a project.",
        {
            "project": {"type": "string"}
        },
        ["project"]
    ),

    make_tool(
        "list_python_symbols",
        "Identify Python classes, functions and methods.",
        {
            "project": {"type": "string"},
            "query": {"type": "string"}
        },
        ["project"]
    ),

    make_tool(
        "analyze_development_errors",
        "Analyze recent development service errors.",
        {
            "project": {"type": "string"},
            "service": {"type": "string"}
        },
        ["project", "service"]
    )

])


DEVELOPER_HANDLERS.update({

    "inspect_project_structure":
        inspect_project_structure,

    "search_project_code":
        search_project_code,

    "read_project_source":
        read_project_source,

    "find_project_todos":
        find_project_todos,

    "list_python_symbols":
        list_python_symbols,

    "analyze_development_errors":
        analyze_development_errors

})


DEVELOPER_APPROVAL_TOOLS.update({

    "inspect_project_structure",
    "search_project_code",
    "read_project_source",
    "find_project_todos",
    "list_python_symbols",
    "analyze_development_errors"

})

# ==========================================================
# SEMANTIC CODEBASE RAG TOOLS
# ==========================================================

from core.developer.rag_tools import (
    index_development_project,
    get_project_index_status,
    list_indexed_projects,
    semantic_code_search,
    explain_project_implementation
)


RAG_TOOLS = [

    make_tool(
        "index_development_project",
        (
            "Build or incrementally update the local "
            "semantic source-code index of a development "
            "project. Requires user approval."
        ),
        {
            "project": {
                "type": "string",
                "description": (
                    "Name of the development project"
                )
            }
        },
        ["project"]
    ),

    make_tool(
        "get_project_index_status",
        (
            "Inspect the semantic index statistics "
            "of a development project."
        ),
        {
            "project": {
                "type": "string",
                "description": "Development project name"
            }
        },
        ["project"]
    ),

    make_tool(
        "list_indexed_projects",
        (
            "List projects with persistent "
            "semantic codebase indexes."
        )
    ),

    make_tool(
        "semantic_code_search",
        (
            "Search indexed project source code "
            "using semantic meaning, keyword "
            "relevance and symbol matching."
        ),
        {
            "project": {
                "type": "string",
                "description": "Development project name"
            },
            "query": {
                "type": "string",
                "description": "Natural language search query"
            },
            "top_k": {
                "type": "integer",
                "minimum": 1,
                "maximum": 5
            },
            "language": {
                "type": "string",
                "description": "Optional programming language"
            },
            "file_path": {
                "type": "string",
                "description": "Optional relative source path"
            },
            "symbol": {
                "type": "string",
                "description": "Optional exact symbol name"
            }
        },
        ["project", "query"]
    ),

    make_tool(
        "explain_project_implementation",
        (
            "Retrieve source-code evidence to explain "
            "how a feature, algorithm, architecture "
            "or component is implemented in a project."
        ),
        {
            "project": {
                "type": "string",
                "description": "Development project name"
            },
            "question": {
                "type": "string",
                "description": (
                    "Question about the project implementation"
                )
            }
        },
        ["project", "question"]
    )
]


DEVELOPER_TOOLS.extend(
    RAG_TOOLS
)


DEVELOPER_HANDLERS.update({

    "index_development_project":
        index_development_project,

    "get_project_index_status":
        get_project_index_status,

    "list_indexed_projects":
        list_indexed_projects,

    "semantic_code_search":
        semantic_code_search,

    "explain_project_implementation":
        explain_project_implementation
})


DEVELOPER_APPROVAL_TOOLS.update({

    "index_development_project",

    "get_project_index_status",

    "list_indexed_projects",

    "semantic_code_search",

    "explain_project_implementation"
})

