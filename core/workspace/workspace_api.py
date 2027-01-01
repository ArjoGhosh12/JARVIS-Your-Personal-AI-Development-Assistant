from fastapi import APIRouter, Depends, HTTPException, Request, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictBool
from core.memory.memory_auth import verify_memory_access
from .workspace_scheduler import workspace
from .database import BASE

router = APIRouter()


@router.get("/workspace")
def page():
    return FileResponse(BASE/"static/workspace/index.html",headers={
        "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        "Cache-Control":"no-store"})


class Change(BaseModel):
    action: str = Field(max_length=20)
    value: str = Field("",max_length=500)
    project: str = Field("",max_length=100)
    kind: str = Field("",max_length=80)
    replacement: str = Field("",max_length=100)
    confirm: StrictBool = False


@router.get("/api/workspace",dependencies=[Depends(verify_memory_access)])
def state():
    if workspace.db is None:
        raise HTTPException(503,"Workspace unavailable")
    from fastapi.responses import JSONResponse
    from core.filesystem.filesystem_search import stats
    data = workspace.snapshot()
    data["filesystem"] = stats(workspace)
    return JSONResponse(data,headers={"Cache-Control":"no-store"})


@router.post("/api/workspace",dependencies=[Depends(verify_memory_access)])
def update(body: Change):
    if workspace.db is None:
        raise HTTPException(503,"Workspace unavailable")
    try:
        return workspace.change(**body.model_dump())
    except (ValueError,OverflowError):
        raise HTTPException(400,"Invalid workspace change or confirmation required")



@router.get("/api/workspace/files",dependencies=[Depends(verify_memory_access)])
def files(q: str="", parent: str | None=None, offset: int=0):
    from core.filesystem.filesystem_search import search
    from fastapi.responses import JSONResponse
    if workspace.db is None or workspace.index is None:
        raise HTTPException(503,"Workspace unavailable")
    if len(q)>200 or offset<0:
        raise HTTPException(400,"Invalid search")
    return JSONResponse(search(workspace,q,parent,offset),headers={"Cache-Control":"no-store"})


class FileCheck(BaseModel):
    entry_id: int
    path: str = Field(max_length=32767)
    phrase: str = Field(min_length=1,max_length=200)
    confirm: StrictBool


@router.post("/api/workspace/contains",dependencies=[Depends(verify_memory_access)])
def check_file(body: FileCheck):
    from core.filesystem.filesystem_search import contains
    if workspace.index is None or not body.confirm:
        raise HTTPException(400,"Select and authorize one indexed text file")
    try:
        return {"matched":contains(workspace,body.entry_id,body.path,body.phrase)}
    except (OSError,ValueError,OverflowError):
        raise HTTPException(400,"File unavailable, changed or unsupported")


@router.post("/api/workspace/restart",dependencies=[Depends(verify_memory_access)],status_code=202)
async def restart(request: Request, tasks: BackgroundTasks):
    import os
    state = request.app.state
    server = getattr(state,"restart_server",None)
    if server is None:
        raise HTTPException(409,"Restart requires the ORION desktop launcher.")
    if getattr(state,"restarting",False):
        raise HTTPException(409,"Restart already in progress.")
    state.restarting = True
    # Finish the response before asking Uvicorn to drain and shut down.
    tasks.add_task(setattr,server,"should_exit",True)
    return {"instance":os.getpid()}
