
from core.productivity.reminder_manager import reminder_manager
from core.productivity.datetime_parser import datetime_parser
from core.productivity.recurrence_manager import recurrence_manager
from core.productivity.reminder_scheduler import reminder_scheduler
from core.productivity.notification_manager import notification_manager
from core.productivity.task_manager import task_manager
from core.productivity.task_analytics import task_analytics
from core.productivity.task_reminders import task_reminder_manager


# ==========================================================
# REMINDER OPERATIONS
# ==========================================================

def create_productivity_reminder(
    title,
    when,
    priority="normal"
):

    parsed = datetime_parser.parse(when)

    if not parsed["success"]:
        return parsed

    return reminder_manager.create_reminder(
        title=title,
        scheduled_at=parsed["scheduled_at"],
        priority=priority
    )


def create_recurring_productivity_reminder(
    title,
    expression
):

    return recurrence_manager.create_recurring_reminder(
        title,
        expression
    )


def list_productivity_reminders():

    return reminder_manager.list_reminders(
        status="pending",
        limit=20
    )


def cancel_productivity_reminder(reminder_id):

    return reminder_manager.cancel_reminder(
        reminder_id
    )


def get_reminder_scheduler_status():

    return reminder_scheduler.status()


def list_productivity_notifications():

    return notification_manager.list_pending(
        limit=20
    )


def acknowledge_productivity_notification(
    notification_id
):

    return notification_manager.acknowledge(
        notification_id
    )


# ==========================================================
# TASK OPERATIONS
# ==========================================================

def create_productivity_task(
    title,
    project="",
    priority="normal",
    due_at=None
):

    return task_manager.create_task(
        title=title,
        project=project,
        priority=priority,
        due_at=due_at
    )


def list_productivity_tasks(
    project=None,
    priority=None
):

    return task_manager.list_tasks(
        project=project,
        priority=priority,
        limit=20
    )


def search_productivity_tasks(query):

    return task_manager.search_tasks(
        query,
        limit=20
    )


def start_productivity_task(task_id):

    return task_manager.start_task(task_id)


def pause_productivity_task(task_id):

    return task_manager.pause_task(task_id)


def complete_productivity_task(task_id):

    return task_reminder_manager.close_task(
        task_id,
        status="completed"
    )


def cancel_productivity_task(task_id):

    return task_reminder_manager.close_task(
        task_id,
        status="cancelled"
    )


def get_overdue_productivity_tasks():

    return task_manager.get_overdue_tasks(
        limit=20
    )


def get_today_productivity_tasks():

    return task_manager.get_today_tasks()


def get_upcoming_productivity_tasks(days=7):

    return task_manager.get_upcoming_tasks(days)


def create_task_deadline_reminder(
    task_id,
    minutes_before=30
):

    return task_reminder_manager.create_deadline_reminder(
        task_id,
        minutes_before
    )


# ==========================================================
# ANALYTICS
# ==========================================================

def get_productivity_statistics():

    return task_analytics.statistics()


def get_project_productivity_statistics():

    return task_analytics.project_statistics()


def get_productivity_report(days=7):

    return task_analytics.productivity_report(days)


# ==========================================================
# TOOL SCHEMA
# ==========================================================

STRING = {"type": "string"}

INTEGER = {"type": "integer"}

PRIORITY = {
    "type": "string",
    "enum": ["low", "normal", "high", "urgent"]
}


def make_tool(
    handler,
    description,
    properties=None,
    required=None
):

    return {
        "type": "function",
        "function": {
            "name": handler.__name__,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": required or [],
                "additionalProperties": False
            }
        }
    }


PRODUCTIVITY_TOOLS = [

    make_tool(
        create_productivity_reminder,
        "Create a reminder using a natural-language time.",
        {
            "title": STRING,
            "when": STRING,
            "priority": PRIORITY
        },
        ["title", "when"]
    ),

    make_tool(
        create_recurring_productivity_reminder,
        "Create a recurring reminder.",
        {
            "title": STRING,
            "expression": STRING
        },
        ["title", "expression"]
    ),

    make_tool(
        list_productivity_reminders,
        "List pending reminders and their IDs."
    ),

    make_tool(
        cancel_productivity_reminder,
        "Cancel a reminder using its exact ID.",
        {"reminder_id": STRING},
        ["reminder_id"]
    ),

    make_tool(
        get_reminder_scheduler_status,
        "Check background reminder scheduler status."
    ),

    make_tool(
        list_productivity_notifications,
        "List pending productivity notifications."
    ),

    make_tool(
        acknowledge_productivity_notification,
        "Acknowledge a notification using its exact ID.",
        {"notification_id": STRING},
        ["notification_id"]
    ),

    make_tool(
        create_productivity_task,
        "Create a personal or development task.",
        {
            "title": STRING,
            "project": STRING,
            "priority": PRIORITY,
            "due_at": STRING
        },
        ["title"]
    ),

    make_tool(
        list_productivity_tasks,
        "List active tasks with optional filters.",
        {
            "project": STRING,
            "priority": PRIORITY
        }
    ),

    make_tool(
        search_productivity_tasks,
        "Search tasks by title, project or description.",
        {"query": STRING},
        ["query"]
    ),

    make_tool(
        start_productivity_task,
        "Mark a task as in progress.",
        {"task_id": STRING},
        ["task_id"]
    ),

    make_tool(
        pause_productivity_task,
        "Return an in-progress task to pending.",
        {"task_id": STRING},
        ["task_id"]
    ),

    make_tool(
        complete_productivity_task,
        "Complete a task and cancel pending linked reminders.",
        {"task_id": STRING},
        ["task_id"]
    ),

    make_tool(
        cancel_productivity_task,
        "Cancel a task and its pending linked reminders.",
        {"task_id": STRING},
        ["task_id"]
    ),

    make_tool(
        get_overdue_productivity_tasks,
        "List overdue active tasks."
    ),

    make_tool(
        get_today_productivity_tasks,
        "List tasks due today."
    ),

    make_tool(
        get_upcoming_productivity_tasks,
        "List tasks due within the next number of days.",
        {"days": INTEGER}
    ),

    make_tool(
        create_task_deadline_reminder,
        "Create a reminder before a task deadline.",
        {
            "task_id": STRING,
            "minutes_before": INTEGER
        },
        ["task_id"]
    ),

    make_tool(
        get_productivity_statistics,
        "Retrieve overall task statistics."
    ),

    make_tool(
        get_project_productivity_statistics,
        "Retrieve project-wise task statistics."
    ),

    make_tool(
        get_productivity_report,
        "Generate a recent productivity report.",
        {"days": INTEGER}
    )
]


PRODUCTIVITY_HANDLERS = {

    handler.__name__: handler

    for handler in [

        create_productivity_reminder,
        create_recurring_productivity_reminder,
        list_productivity_reminders,
        cancel_productivity_reminder,
        get_reminder_scheduler_status,
        list_productivity_notifications,
        acknowledge_productivity_notification,
        create_productivity_task,
        list_productivity_tasks,
        search_productivity_tasks,
        start_productivity_task,
        pause_productivity_task,
        complete_productivity_task,
        cancel_productivity_task,
        get_overdue_productivity_tasks,
        get_today_productivity_tasks,
        get_upcoming_productivity_tasks,
        create_task_deadline_reminder,
        get_productivity_statistics,
        get_project_productivity_statistics,
        get_productivity_report

    ]
}


# Require approval for LLM-mediated operations.
# Explicit local commands are handled separately.

PRODUCTIVITY_APPROVAL_TOOLS = set(
    PRODUCTIVITY_HANDLERS
)
