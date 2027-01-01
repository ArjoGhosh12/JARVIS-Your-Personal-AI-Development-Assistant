from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool
from core.memory.memory_auth import verify_memory_access
from .proactive_scheduler import scheduler
from .recommendation_engine import describe

router = APIRouter(prefix="/api/productivity/proactive",dependencies=[Depends(verify_memory_access)])


class Settings(BaseModel):
    enabled: StrictBool | None = None
    tracking: StrictBool | None = None
    monitor_interval_seconds: int | None = Field(None,ge=5,le=600)
    retention_days: int | None = Field(None,ge=1,le=90)
    event_retention_days: int | None = Field(None,ge=1,le=365)

    class Config:
        extra = "forbid"


@router.get("/status")
def status():
    return dict(ready=scheduler.ready,running=bool(scheduler.worker and scheduler.worker.is_alive()),
                enabled=scheduler.cfg["enabled"],errors=scheduler.errors.copy())


@router.get("/observations")
def observations():
    from core.workspace.workspace_scheduler import workspace
    return dict(system=scheduler.metrics,context=scheduler.context,
                workspace=workspace.status,active_editor=bool(workspace.current),
                discovery=dict(scanning=workspace.full_scan,last_scan=getattr(workspace.index,"last",None),
                               watch_errors=workspace.watcher.failed,overflow=workspace.watcher.dropped))


@router.get("/events")
def events():
    return [describe(r) for r in scheduler.db.rows("SELECT * FROM events ORDER BY timestamp DESC LIMIT 100")]


@router.get("/recommendations")
def recommendations():
    return scheduler.engine.active()


@router.get("/recommendations/{nid}")
def detail(nid: str):
    rows = scheduler.db.rows("SELECT * FROM events WHERE id=?",(nid,))
    if not rows:
        raise HTTPException(404,"Unknown recommendation")
    return describe(rows[0])


def approved(action, **args):
    if not scheduler.authorize(action,args):
        raise HTTPException(409,"Declined, expired, busy or check failed. Refresh for details.")
    return {"success":True}


@router.post("/recommendations/{nid}/{action}")
def decide(nid: str, action: Literal["approve","reject","dismiss","snooze"]):
    detail(nid)
    return approved("recheck" if action=="approve" else action,nid=nid)


@router.get("/config")
def config():
    return {k:v for k,v in scheduler.cfg.items() if k!="database_path"}


@router.post("/config")
def configure(body: Settings):
    values = body.model_dump(exclude_none=True) if hasattr(body,"model_dump") else body.dict(exclude_none=True)
    if not values:
        raise HTTPException(422,"No changes")
    return approved("configure",**values)


@router.get("/usage")
def usage():
    return scheduler.db.rows("SELECT * FROM usage ORDER BY day DESC,samples DESC LIMIT 500")


@router.delete("/usage")
def erase():
    return approved("erase_usage")


@router.get("")
def overview():
    if not scheduler.ready:
        raise HTTPException(503,"Intelligence is starting or unavailable.")
    return dict(status=status(),observations=observations(),events=events(),
                recommendations=recommendations(),config=config(),usage=usage())
