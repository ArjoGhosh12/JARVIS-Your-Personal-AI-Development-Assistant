"""Validated public configuration. Serialize writers with the productivity DB."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator
from . import database


class Settings(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    enabled: bool = True
    time: str = Field("08:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    timezone: str = "Asia/Kolkata"
    announce_on_startup: bool = True
    announce_once_per_day: bool = Field(True, frozen=True)
    recover_missed_briefing: bool = True
    manual_counts_as_daily: bool = False
    startup_grace_period_seconds: int = Field(30, ge=0, le=3600)
    poll_interval_seconds: int = Field(30, ge=1, le=3600)
    include_weather: bool = True
    include_news: bool = True
    include_tasks: bool = True
    include_reminders: bool = True
    include_system_status: bool = True
    include_project_status: bool = True
    maximum_news_items: int = Field(5, ge=1, le=10)
    maximum_spoken_tasks: int = Field(3, ge=0, le=20)
    maximum_spoken_reminders: int = Field(3, ge=0, le=20)
    maximum_spoken_words: int = Field(150, ge=1, le=250)
    weather_location: str = Field("", max_length=150)
    news_topics: list[str] = Field(default_factory=list, max_length=12)
    history_retention_days: int = Field(30, ge=1, le=3650)
    voice_enabled: bool = True
    dynamic_island_enabled: bool = True

    @field_validator("announce_once_per_day")
    @classmethod
    def once_daily(cls, value):
        if not value:
            raise ValueError("Multiple automatic briefings per day are unsupported")
        return value

    @field_validator("timezone")
    @classmethod
    def valid_zone(cls, value):
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise ValueError("Invalid timezone") from None
        return value

    @field_validator("news_topics")
    @classmethod
    def valid_topics(cls, topics):
        if any(not topic or len(topic) > 80 for topic in topics):
            raise ValueError("Invalid news topic")
        return topics


def settings():
    return Settings.model_validate(database.load_productivity_settings().get("daily_briefing", {}))


def update_settings(changes, db=database.productivity_db):
    with db.transaction(write=True):
        data = database.load_productivity_settings()
        config = Settings.model_validate({**data.get("daily_briefing", {}), **changes})
        data["daily_briefing"] = config.model_dump()
        save_config(data)
        return config


def save_config(data):
    """Replace the file while the caller holds the shared database writer lock."""
    path = database.CONFIG_PATH
    f = NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf8")
    try:
        with f:
            json.dump(data, f, indent=4, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)
