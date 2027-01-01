
from core import identity as brand
import re

from core.productivity.productivity_tools import (
    PRODUCTIVITY_HANDLERS
)


# ==========================================================
# TOOL GROUPS
# ==========================================================

TOOL_GROUPS = {
    "vision": {"handle", "diagnostics"},

    "desktop": {
        "open_app",
        "open_website",
        "web_search",
        "media",
        "system_info"
    },

    "projects": {
        "list_projects",
        "open_project",
        "open_project_folder",
        "discover_development_projects",
        "discover_project_services"
    },

    "servers": {
        "list_configured_services",
        "start_project",
        "open_and_start_project",
        "start_development_service",
        "stop_development_service",
        "restart_development_service",
        "development_service_status",
        "open_development_website",
        "read_development_logs",
        "monitor_development_services",
        "stop_all_development_services",
        "developer_system_resources"
    },

    "git": {
        "project_git_status",
        "project_git_branches",
        "project_git_history",
        "project_git_changes",
        "project_git_staged_changes"
    },

    "environment": {
        "inspect_project_environment"
    },

    "notes": {
        "add_note",
        "read_notes"
    },

    "codebase": {
        "inspect_project_structure",
        "search_project_code",
        "read_project_source",
        "find_project_todos",
        "list_python_symbols",
        "analyze_development_errors"
    },

    "advanced": {
        "read_file",
        "type_text",
        "run_command"
    },

    "live_information": {
        "get_city_time",
        "get_weather",
        "get_weather_forecast"
    },

    "internet": {
        "search_internet",
        "search_news"
    }
}

TOOL_GROUPS["rag"] = {
    "index_development_project",
    "get_project_index_status",
    "list_indexed_projects",
    "semantic_code_search",
    "explain_project_implementation"
}

# ==========================================================
# ROUTING KEYWORDS
# ==========================================================

KEYWORDS = {

    "desktop": [
        "calculator",
        "chrome",
        "notepad",
        "volume",
        "music",
        "cpu",
        "ram",
        "battery",
        "google",
        "browser",
        "application",
        "vs code",
        "task manager",
        "settings"
    ],

    "projects": [
        "project",
        "projects",
        "floodwatch",
        "visiondrive",
        brand.NAME.lower(),
        "cuda",
        "copilot",
        "workspace",
        "framework",
        "discover",
        "repository"
    ],

    "servers": [
        "server",
        "frontend",
        "backend",
        "localhost",
        "service",
        "services",
        "restart",
        "port",
        "logs",
        "running",
        "start",
        "stop"
    ],

    "git": [
        "git",
        "commit",
        "branch",
        "branches",
        "staged",
        "unstaged",
        "diff",
        "git status",
        "git history",
        "git changes"
    ],

    "environment": [
        "environment",
        "dependency",
        "dependencies",
        "interpreter",
        "virtualenv",
        "conda",
        "python version",
        "node version"
    ],

    "notes": [
        "note",
        "notes",
        "remember"
    ],

    "codebase": [
        "source code",
        "codebase",
        "function",
        "functions",
        "class",
        "classes",
        "method",
        "methods",
        "architecture",
        "implementation",
        "project structure",
        "file structure",
        "directory structure",
        "inspect",
        "todo",
        "fixme",
        "debug",
        "error",
        "traceback",
        "exception",
        "implemented",
        "syntax",
        "analyze",
        "analyse"
    ],

    "advanced": [
        "shell command",
        "powershell command",
        "terminal command",
        "read file",
        "type text",
        "execute command",
        "run command"
    ],

    "live_information": [
        "time",
        "timezone",
        "weather",
        "temperature",
        "humidity",
        "rain",
        "raining",
        "forecast",
        "wind",
        "sunny",
        "cloudy",
        "degrees",
        "hot",
        "cold",
        "climate",
        "snow"
    ],

    "internet": [
        "search the internet",
        "search online",
        "look up",
        "research",
        "latest",
        "recent",
        "news",
        "headlines",
        "current affairs",
        "who is",
        "who was",
        "what happened",
        "release date",
        "find information",
        "current version",
        "latest version"
    ]
}

KEYWORDS["rag"] = [
    "index project",
    "index my project",
    "index my",
    "index the project",
    "reindex",
    "reindex project",
    "update index",
    "update project index",
    "semantic search",
    "semantic code search",
    "semantic retrieval",
    "indexed projects",
    "index status",
    "index statistics",
    "knowledge base",
    "vector database",
    "codebase rag",
    "project rag",
    "explain how",
    "how does",
    "how is",
    "how are",
    "how was",
    "how it works",
    "how it is implemented",
    "implementation details",
    "explain implementation",
    "explain the architecture"
]


# ==========================================================
# KEYWORD MATCHING
# ==========================================================

TOOL_GROUPS["memory"] = {
    "remember_information", "recall_information", "forget_information",
    "update_stored_memory", "save_user_preference", "list_user_preferences",
    "get_memory_statistics", "analyze_memory_duplicates",
    "preview_memory_maintenance", "execute_memory_maintenance",
    "get_memory_scheduler_status"
}

KEYWORDS["memory"] = [
    "remember that", "remember this", "remember information", "recall",
    "stored memory", "stored memories", "what do you remember",
    "forget", "delete memory", "update memory", "memory statistics",
    "memory health", "memory maintenance", "memory scheduler",
    "optimize your memory", "my preferences", "save preference",
    "preferred editor", "preferred browser", "memory duplicates"
]

TOOL_GROUPS["productivity"] = set(
    PRODUCTIVITY_HANDLERS
)

KEYWORDS["productivity"] = [

    "reminder",
    "reminders",
    "remind me",
    "recurring reminder",
    "deadline",
    "deadlines",
    "task",
    "tasks",
    "overdue tasks",
    "pending tasks",
    "complete task",
    "cancel task",
    "productivity report",
    "productivity statistics",
    "daily agenda",
    "weekly agenda",
    "reminder scheduler"

]


def contains_keyword(text, keyword):

    pattern = (
        r"(?<!\w)"
        + re.escape(keyword)
        + r"(?!\w)"
    )

    return bool(re.search(pattern, text))


def matches_group(text, group):

    return any(
        contains_keyword(text, keyword)
        for keyword in KEYWORDS.get(group, [])
    )


# ==========================================================
# TOOL FILTERING
# ==========================================================

def filter_tools(all_tools, selected_names):

    return [
        tool
        for tool in all_tools
        if tool.get("function", {}).get("name")
        in selected_names
    ]


# ==========================================================
# MAIN TOOL ROUTER
# ==========================================================

def is_rag_query(text):

    text = " ".join(
        text.casefold().split()
    )

    explicit_rag_phrases = [

        "index project",
        "index my",
        "index the project",
        "reindex",
        "update project index",
        "semantic search",
        "semantic code search",
        "indexed projects",
        "index status",
        "index statistics",
        "knowledge base",
        "codebase rag",
        "project rag"
    ]

    if any(
        contains_keyword(text, phrase)
        for phrase in explicit_rag_phrases
    ):

        return True

    project_context = matches_group(
        text,
        "projects"
    )

    implementation_context = any(
        contains_keyword(text, phrase)
        for phrase in [

            "explain",
            "how does",
            "how is",
            "how are",
            "how was",
            "implementation",
            "architecture",
            "algorithm",
            "how it works"
        ]
    )

    return (
        project_context
        and implementation_context
    )


def select_tools(command, all_tools):

    text = " ".join(
        str(command).casefold().split()
    )

    from core.vision.vision_commands import match
    if match(command):
        return filter_tools(all_tools, TOOL_GROUPS["vision"])
    from core.context.intent_resolver import parse, clean
    intent = parse(clean(command))
    if intent and intent[0]=="open" and intent[2] in {"vscode","explorer"}:
        return filter_tools(all_tools, TOOL_GROUPS["projects"])
    selected_groups = set()

    explicit_browser_request = any(
        phrase in text
        for phrase in [
            "open google",
            "open browser",
            "open chrome",
            "open website",
            "search on google",
            "open in browser"
        ]
    )

    explicit_research_request = any(
        phrase in text
        for phrase in [
            "search the internet",
            "search online",
            "research",
            "look up"
        ]
    )

    research_request = matches_group(
        text, "internet"
    )

    git_request = matches_group(
        text, "git"
    )

    codebase_request = matches_group(
        text, "codebase"
    )

    project_request = matches_group(
        text, "projects"
    )

    live_request = matches_group(
        text, "live_information"
    )

    if matches_group(text, "productivity"):

        selected_groups.add("productivity")

    # Explicit browser commands
    elif matches_group(text, "memory"):

        selected_groups.add("memory")

    elif explicit_browser_request:

        selected_groups.add("desktop")

    # Git operations take priority over generic
    # words such as "latest" and "history".
    elif git_request and not explicit_research_request:

        selected_groups.add("git")

    # Weather and world clock
    elif live_request and not explicit_research_request:

        selected_groups.add("live_information")

    # Internet research
    elif research_request:

        selected_groups.add("internet")

    # RAG project analysis
    elif is_rag_query(text) and not explicit_research_request:

        selected_groups.add("rag")
        selected_groups.add("projects")

    # Private project analysis
    elif (
        codebase_request
        and project_request
        and not explicit_research_request
    ):

        selected_groups.add("codebase")
        selected_groups.add("projects")

    # General routing
    else:

        for group in TOOL_GROUPS:

            if matches_group(text, group):

                selected_groups.add(group)

    # Default tools
    if not selected_groups:

        selected_groups.add("desktop")

    selected_names = set()

    for group in selected_groups:

        selected_names.update(
            TOOL_GROUPS.get(group, set())
        )

    selected_tools = filter_tools(
        all_tools,
        selected_names
    )

    print(
        f"[ROUTER] Groups: "
        f"{', '.join(sorted(selected_groups))}",
        flush=True
    )

    print(
        f"[ROUTER] Selected "
        f"{len(selected_tools)} of "
        f"{len(all_tools)} tools",
        flush=True
    )

    return selected_tools
