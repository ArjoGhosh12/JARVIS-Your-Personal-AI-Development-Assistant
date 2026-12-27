from fastapi import APIRouter, Depends, HTTPException, Query
from core.memory.memory_auth import verify_memory_access
from .briefing_scheduler import scheduler
from .briefing_settings import settings, update_settings

router = APIRouter(prefix="/api/productivity/briefings", tags=["Daily briefing"],
                   dependencies=[Depends(verify_memory_access)])


@router.get("/latest")
def latest():
    records = scheduler.history.list(1)
    if not records:
        raise HTTPException(404, "No briefings recorded.")
    return records[0]


@router.post("/generate")
def generate():
    return scheduler.generate()


@router.get("/history")
def history(limit: int = Query(30, ge=1, le=100)):
    return scheduler.history.list(limit)


@router.get("/status")
def status():
    return scheduler.status()


@router.get("/settings")
def get_settings():
    return settings()


@router.patch("/settings")
def patch_settings(changes: dict):
    try:
        return update_settings(changes, scheduler.history.db)
    except (ValueError, TypeError):
        raise HTTPException(422, "Invalid briefing settings.") from None
