
from typing import Literal
from pydantic import BaseModel, Field
from hud.state import hud_state
from .notification_delivery import delivery
from core.proactive.proactive_scheduler import scheduler as proactive
from .briefing_history import BriefingHistory
from .briefing_settings import settings as briefing_settings
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import (
    APIRouter,
    Depends,
    Query,
    HTTPException
)

from core.memory.memory_auth import (
    verify_memory_access
)

from core.productivity.reminder_manager import (
    reminder_manager
)

from core.productivity.recurrence_manager import (
    recurrence_manager
)

from core.productivity.reminder_scheduler import (
    reminder_scheduler
)

from core.productivity.notification_manager import (
    notification_manager
)

from core.productivity.task_manager import (
    task_manager
)

from core.productivity.task_analytics import (
    task_analytics
)

from core.productivity.database import (
    load_productivity_settings
)


router = APIRouter(

    prefix="/api/productivity",

    tags=["Productivity Intelligence"],

    dependencies=[
        Depends(verify_memory_access)
    ]

)


def validate_result(result):

    if not result.get("success"):

        raise HTTPException(
            status_code=400,
            detail=result.get(
                "error",
                "Productivity operation failed."
            )
        )

    return result


@router.get("/status")
def productivity_status():

    settings = load_productivity_settings()

    return {

        "success": True,

        "enabled": settings.get(
            "enabled", True
        ),

        "timezone": settings.get(
            "timezone", "Asia/Kolkata"
        ),

        "scheduler": reminder_scheduler.status(),

        "notifications": notification_manager.statistics(),

        "tasks": task_analytics.statistics()

    }


@router.get("/reminders")
def get_reminders(

    limit: int = Query(
        default=50,
        ge=1,
        le=100
    )

):

    return validate_result(
        reminder_manager.list_reminders(
            status="pending",
            limit=limit
        )
    )


@router.get("/reminders/recurring")
def get_recurring_reminders():

    return validate_result(
        recurrence_manager.list_recurring_reminders()
    )


@router.get("/tasks")
def get_tasks(

    project: str | None = None,

    priority: str | None = None,

    status: str = "active",

    limit: int = Query(
        default=50,
        ge=1,
        le=100
    )

):

    return validate_result(
        task_manager.list_tasks(
            project=project,
            priority=priority,
            status=status,
            limit=limit
        )
    )


@router.get("/tasks/today")
def get_today_tasks():

    return validate_result(
        task_manager.get_today_tasks()
    )


@router.get("/tasks/overdue")
def get_overdue_tasks():

    return validate_result(
        task_manager.get_overdue_tasks()
    )


@router.get("/tasks/upcoming")
def get_upcoming_tasks(

    days: int = Query(
        default=7,
        ge=1,
        le=365
    )

):

    return validate_result(
        task_manager.get_upcoming_tasks(days)
    )


@router.get("/notifications")
def get_notifications():

    return validate_result(
        notification_manager.list_pending()
    )


@router.post("/notifications/{notification_id}/acknowledge")
def acknowledge_notification(notification_id: str):

    if notification_id.startswith("intel-"):
        if not proactive.ready or not proactive.authorize("dismiss", {"nid": notification_id}):
            raise HTTPException(409,"Recommendation no longer active.")
        return {"success":True}
    if notification_id.startswith("brief-"):
        return {"success": bool(BriefingHistory(delivery.db).dismiss(notification_id))}
    return validate_result(
        notification_manager.acknowledge(
            notification_id
        )
    )


@router.get("/analytics")
def get_analytics():

    return validate_result(
        task_analytics.statistics()
    )


@router.get("/analytics/projects")
def get_project_analytics():

    return validate_result(
        task_analytics.project_statistics()
    )


@router.get("/analytics/report")
def get_report(

    days: int = Query(
        default=7,
        ge=1,
        le=365
    )

):

    return validate_result(
        task_analytics.productivity_report(days)
    )


Channel = Literal["voice", "visual"]


class Claim(BaseModel):
    channel: Channel
    owner: str = Field(min_length=1, max_length=100)


class Receipt(Claim):
    token: str = Field(min_length=32, max_length=32)


def next_notification(channel, owner=None):
    item = delivery.claim(channel, owner) if owner else delivery.active(channel)
    if item or not delivery.enabled(channel):
        return item
    if channel == "voice" and hud_state.notification_snapshot(None)["status"] not in ("STANDBY", "OFFLINE"):
        return None
    item = next_briefing(channel, owner)
    if item or not proactive.ready:
        return item
    try:
        alerts = proactive.alerts
        result = alerts.claim(channel, owner) if owner else alerts.active(channel)
        proactive.errors.pop("delivery", None)
        return result
    except Exception as exc:
        proactive.errors["delivery"] = type(exc).__name__
        return None


def next_briefing(channel, owner):
    try:
        config = briefing_settings()
    except ValueError:
        return None
    if channel == "voice":
        if not config.voice_enabled or hud_state.notification_snapshot(None)["status"] not in ("STANDBY", "OFFLINE"):
            return None
    elif not config.dynamic_island_enabled:
        return None
    return BriefingHistory(delivery.db).notification(
        datetime.now(ZoneInfo(config.timezone)), channel, owner, config.enabled)


@router.get("/notifications/active")
def active_notification(channel: Channel = "visual"):
    return hud_state.notification_snapshot(next_notification(channel))


@router.post("/notifications/claim")
def claim_notification(body: Claim):
    return {"notification": next_notification(body.channel, body.owner)}


@router.post("/notifications/{notification_id}/delivery/{outcome}")
def report_notification(notification_id: str, body: Receipt, outcome: Literal["success", "failure"]):
    args = (notification_id, body.channel, body.owner, body.token, outcome == "success")
    if notification_id.startswith("intel-"):
        accepted = proactive.ready and proactive.alerts.report(*args)
    elif notification_id.startswith("brief-"):
        accepted = BriefingHistory(delivery.db).report(datetime.now().astimezone(), *args)
    else:
        accepted = delivery.report(*args)
    if not accepted:
        raise HTTPException(409, "Claim expired or superseded.")
    return {"success": True}


@router.post("/notifications/{notification_id}/snooze")
def snooze_notification(notification_id: str, minutes: int | None = Query(None, ge=1, le=1440),
                        scheduled_at: str | None = None):
    if notification_id.startswith("intel-"):
        if not proactive.ready or not proactive.authorize("snooze", {"nid": notification_id}):
            raise HTTPException(409,"Recommendation no longer active.")
        return {"success":True}
    if not delivery.snooze(notification_id, minutes, scheduled_at):
        raise HTTPException(409, "Notification no longer active.")
    return {"success": True}


@router.get("/notifications/{notification_id}/status")
def notification_status(notification_id: str):
    if notification_id.startswith("intel-") and proactive.ready:
        item = proactive.alerts.status(notification_id)
    else:
        item = delivery.status(notification_id)
    if not item:
        raise HTTPException(404, "Unknown notification.")
    return item
