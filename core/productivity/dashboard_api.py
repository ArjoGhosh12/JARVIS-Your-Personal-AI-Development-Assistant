from datetime import date
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from core.memory.memory_auth import verify_memory_access
from . import database
from .briefing_settings import save_config
from .dashboard_service import Dashboard
from .task_manager import TaskManager
from .task_reminders import TaskReminderManager
from .reminder_manager import ReminderManager
from .recurrence_manager import RecurrenceManager
from .productivity_api import validate_result

Page = Literal["overview","tasks","reminders","calendar","notifications","briefing","analytics","settings"]
Priority = Literal["low","normal","high","urgent"]
Kind = Literal["tasks","reminders","notifications"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Preferences(Strict):
    refresh_interval_seconds: int = Field(ge=5, le=300)
    default_page: Page
    default_task_filter: Literal["active","all","pending","in_progress","completed","cancelled","overdue"]
    default_calendar_view: Literal["month","week"]
    default_analytics_period_days: Literal[7,30,90]
    maximum_page_size: int = Field(ge=1, le=100)
    enable_live_updates: bool
    enable_desktop_integration: bool
    enable_keyboard_shortcuts: bool
    animations_enabled: bool


def config():
    data = database.load_productivity_settings()
    if not data["enabled"] or not data["dashboard"]["enabled"]:
        raise HTTPException(403, "Dashboard disabled.")
    return data["dashboard"]


@lru_cache
def service():
    return Dashboard(database.productivity_db)


router = APIRouter(prefix="/api/productivity/dashboard",
                   dependencies=[Depends(verify_memory_access), Depends(config)])


@router.get("/settings")
def preferences(c=Depends(config), s=Depends(service)):
    return dict(timezone=str(s.zone), dashboard=Preferences(**{k:c[k] for k in Preferences.model_fields}))


@router.put("/settings")
def change_preferences(body: Preferences, s=Depends(service)):
    with s.db.transaction(write=True):
        data = database.load_productivity_settings()
        data["dashboard"].update(body.model_dump())
        save_config(data)
    return body


@router.get("/overview")
def overview(s=Depends(service)):
    return s.overview()


@router.get("/calendar")
def calendar(start: date, end: date, s=Depends(service)):
    if not 1 <= (end-start).days <= 42 or start.year < 1900 or end.year > 2200:
        raise HTTPException(422, "Choose 1–42 days between 1900 and 2200.")
    return s.calendar(start,end)


@router.get("/analytics")
def analytics(days: int = 7, s=Depends(service)):
    if days not in (7,30,90):
        raise HTTPException(422, "Choose 7, 30 or 90 days.")
    return s.analytics(days)


@router.get("/records/{kind}")
def records(kind: Kind, q: str = Query("",max_length=200), priority: Priority | None = None,
            status: Literal["all","active","pending","completed","in_progress","overdue","cancelled",
                            "processing","delivered","failed","acknowledged"] = "all",
            sort: Literal["date","created","priority"] = "date",
            offset: int = Query(0,ge=0,le=1000000), limit: int = Query(25,ge=1,le=100),
            item_id: str | None = Query(None,max_length=64), c=Depends(config), s=Depends(service)):
    return s.records(kind,q,status,priority,sort,offset,min(limit,c["maximum_page_size"]),item_id)


class Details(Strict):
    title: str = Field(min_length=1,max_length=200)
    description: str = Field("",max_length=4000)
    priority: Priority = "normal"


class Task(Details):
    project: str = Field("",max_length=150)
    due_at: str | None = Field(None,min_length=1,max_length=120)


class Reminder(Details):
    description: str = Field("",max_length=2000)
    scheduled_at: str | None = Field(None,min_length=1,max_length=120)


class NewReminder(Reminder):
    expression: str | None = Field(None,min_length=1,max_length=150)


@router.post("/tasks",status_code=201)
def create_task(body: Task, s=Depends(service)):
    return validate_result(TaskManager(s.db).create_task(**body.model_dump()))


@router.put("/tasks/{item}")
def edit_task(item: str, body: Task, s=Depends(service)):
    return validate_result(TaskManager(s.db).update_task(
        item, **body.model_dump(), clear_deadline="due_at" in body.model_fields_set and body.due_at is None))


@router.post("/tasks/{item}/{action}")
def transition(item: str, action: Literal["start","pause","complete","cancel","deadline"],
               minutes: int = Query(30,ge=0,le=10080), s=Depends(service)):
    tasks = TaskManager(s.db)
    links = TaskReminderManager(s.db)
    if action == "deadline":
        result = links.create_deadline_reminder(item,minutes)
    elif action in ("complete","cancel"):
        result = links.close_task(item,"completed" if action=="complete" else "cancelled")
    else:
        result = (tasks.start_task if action=="start" else tasks.pause_task)(item)
    return validate_result(result)


def parse_time(s, value):
    try:
        return TaskManager(s.db).normalize_deadline(value)
    except ValueError as error:
        raise HTTPException(422,str(error)) from None


@router.post("/reminders",status_code=201)
def create_reminder(body: NewReminder, s=Depends(service)):
    fields = body.model_dump(exclude={"scheduled_at","expression"})
    if bool(body.expression) == bool(body.scheduled_at):
        raise HTTPException(422,"Choose one schedule or recurrence.")
    if body.expression:
        return validate_result(RecurrenceManager(s.db).create_recurring_reminder(
            expression=body.expression, **fields))
    return validate_result(ReminderManager(s.db).create_reminder(
        scheduled_at=parse_time(s,body.scheduled_at), **fields))


@router.put("/reminders/{item}")
def edit_reminder(item: str, body: Reminder, s=Depends(service)):
    try:
        return ReminderManager(s.db).edit_pending(item, **body.model_dump(exclude={"scheduled_at"}),
                                                  scheduled_at=parse_time(s,body.scheduled_at))
    except ValueError as error:
        raise HTTPException(422,str(error)) from None


@router.post("/reminders/{item}/cancel")
def cancel(item: str, s=Depends(service)):
    return validate_result(ReminderManager(s.db).cancel_reminder(item))
