
from core.memory.memory_manager import memory_manager

from core.memory.preference_manager import preference_manager

from core.memory.semantic_memory import semantic_memory

from core.memory.memory_retriever import memory_retriever

from core.memory.memory_maintenance import memory_maintenance

from core.memory.memory_consolidator import memory_consolidator

from core.memory.memory_scheduler import memory_scheduler


# ==========================================================
# MEMORY OPERATIONS
# ==========================================================

def remember_information(
    content,
    project=None,
    importance=0.8
):

    arguments = {
        "content": content,
        "importance": importance
    }

    if project:
        arguments["project"] = project

    return memory_manager.remember(**arguments)


def recall_information(
    query,
    project=None,
    top_k=5
):

    return semantic_memory.search(
        query=query,
        project=project,
        top_k=max(1, min(int(top_k), 5)),
        track_access=True
    )


def forget_information(memory_id):

    return memory_manager.forget(memory_id)


def update_stored_memory(memory_id, content):

    return memory_manager.update_memory(
        memory_id,
        content=content
    )


def save_user_preference(
    key,
    value,
    category="general"
):

    return preference_manager.set_preference(
        key,
        value,
        category
    )


def list_user_preferences():

    return preference_manager.list_preferences()


def get_memory_statistics():

    return memory_maintenance.statistics()


def analyze_memory_duplicates():

    return memory_consolidator.analyze()


def preview_memory_maintenance():

    return memory_maintenance.run(
        dry_run=True
    )


def execute_memory_maintenance():

    return memory_maintenance.run(
        dry_run=False
    )


def get_memory_scheduler_status():

    return memory_scheduler.status()


# ==========================================================
# TOOL SCHEMA GENERATOR
# ==========================================================

def make_tool(
    name,
    description,
    properties=None,
    required=None
):

    return {
        "type": "function",

        "function": {

            "name": name,

            "description": description,

            "parameters": {

                "type": "object",

                "properties": properties or {},

                "required": required or [],

                "additionalProperties": False
            }
        }
    }


STRING = {"type": "string"}


# ==========================================================
# MEMORY TOOL DEFINITIONS
# ==========================================================

MEMORY_TOOLS = [

    make_tool(
        "remember_information",
        "Save information explicitly requested "
        "by the user for persistent memory.",
        {
            "content": STRING,
            "project": STRING,
            "importance": {
                "type": "number",
                "minimum": 0,
                "maximum": 1
            }
        },
        ["content"]
    ),

    make_tool(
        "recall_information",
        "Retrieve relevant stored memories "
        "using semantic similarity.",
        {
            "query": STRING,
            "project": STRING,
            "top_k": {
                "type": "integer",
                "minimum": 1,
                "maximum": 5
            }
        },
        ["query"]
    ),

    make_tool(
        "forget_information",
        "Permanently delete a specific memory "
        "using its verified memory ID.",
        {
            "memory_id": STRING
        },
        ["memory_id"]
    ),

    make_tool(
        "update_stored_memory",
        "Update an existing memory using "
        "its verified memory ID.",
        {
            "memory_id": STRING,
            "content": STRING
        },
        ["memory_id", "content"]
    ),

    make_tool(
        "save_user_preference",
        "Store an explicitly stated user preference.",
        {
            "key": STRING,
            "value": STRING,
            "category": STRING
        },
        ["key", "value"]
    ),

    make_tool(
        "list_user_preferences",
        "Retrieve stored user preferences."
    ),

    make_tool(
        "get_memory_statistics",
        "Retrieve memory database statistics."
    ),

    make_tool(
        "analyze_memory_duplicates",
        "Identify potential duplicate and "
        "contradictory memories without merging."
    ),

    make_tool(
        "preview_memory_maintenance",
        "Preview memory maintenance without "
        "deleting existing memories."
    ),

    make_tool(
        "execute_memory_maintenance",
        "Perform approved memory maintenance "
        "including expiration cleanup."
    ),

    make_tool(
        "get_memory_scheduler_status",
        "Check the background memory scheduler."
    )
]


# ==========================================================
# TOOL HANDLERS
# ==========================================================

MEMORY_HANDLERS = {

    "remember_information":
        remember_information,

    "recall_information":
        recall_information,

    "forget_information":
        forget_information,

    "update_stored_memory":
        update_stored_memory,

    "save_user_preference":
        save_user_preference,

    "list_user_preferences":
        list_user_preferences,

    "get_memory_statistics":
        get_memory_statistics,

    "analyze_memory_duplicates":
        analyze_memory_duplicates,

    "preview_memory_maintenance":
        preview_memory_maintenance,

    "execute_memory_maintenance":
        execute_memory_maintenance,

    "get_memory_scheduler_status":
        get_memory_scheduler_status
}


# ==========================================================
# APPROVAL REQUIRED
# ==========================================================

MEMORY_APPROVAL_TOOLS = {

    "remember_information",

    "recall_information",

    "forget_information",

    "update_stored_memory",

    "save_user_preference",

    "list_user_preferences",

    "analyze_memory_duplicates",

    "execute_memory_maintenance"
}
