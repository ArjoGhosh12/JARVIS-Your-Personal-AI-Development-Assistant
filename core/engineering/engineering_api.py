import time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from core.memory.memory_auth import verify_memory_access
from core.project_manager import load_projects
from .execution_policy import BASE_DIR, CFG
from .patch_engine import Patch
from .session_manager import public_view
from .engineering_tools import dispatch


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["create","analyze","generate","patch","test","rollback","approve","cancel"]
    id: str = Field(default="", max_length=32)
    token: str = Field(default="", max_length=32)
    project: str = Field(default="", max_length=120)
    objective: str = Field(default="", max_length=800)
    scope: list[str] = Field(default_factory=list, max_length=10)
    patch: Patch | None = None


LABELS = {"Analyzing":"Analyzing repository","Planning":"Planning implementation",
          "Executing":"Applying changes","Testing":"Running tests","Reviewing":"Reviewing results"}


def response(data):
    return JSONResponse(data, headers={"Cache-Control":"no-store"})


def router_for(get_agent):
    router = APIRouter(prefix="/api/engineering", dependencies=[Depends(verify_memory_access)])

    @router.get("/sessions")
    def sessions():
        agent = get_agent()
        from core.workspace.workspace_scheduler import workspace
        return response(dict(sessions=agent.sessions(), active=agent.active,
                             workspace_project=workspace.active_registered(),
                             projects=list(load_projects()), model=bool(agent.provider and
                             CFG["code_generation"]["enabled"] and CFG["code_generation"]["allow_external_model"])))

    @router.get("/progress")
    def progress():
        rows = get_agent().store.sessions()
        label = ""
        if rows and time.time()-rows[0]["updated"] < 60:
            state = rows[0]["state"]
            label = LABELS.get(state, state)
        return response({"label":label})

    @router.get("/sessions/{key}")
    def detail(key: str):
        try:
            task = get_agent().store.get(key)
        except ValueError:
            raise HTTPException(404)
        return response(public_view(task))

    @router.post("/actions")
    def action(body: RequestBody):
        agent = get_agent()
        try:
            key = dispatch(agent, body)
        except (ValueError, KeyError, OSError, RuntimeError):
            raise HTTPException(409, "Check project, scope, iteration limit and active session.")
        return response({"id":key})

    return router


def install(app, client, model, gate, pending):
    from .agent import create_agent

    def start():
        if CFG["enabled"]:
            app.state.engineering = create_agent(client, model, gate, pending)

    def stop():
        agent = getattr(app.state, "engineering", None)
        if agent:
            with agent.lock:
                if agent.active:
                    agent.stop.set()
            agent.pool.shutdown(wait=False)

    app.on_event("startup")(start)
    app.on_event("shutdown")(stop)
    if CFG["enabled"] and CFG["dashboard"]["enabled"]:
        app.include_router(router_for(lambda: app.state.engineering))

        @app.get("/engineering")
        def page():
            return FileResponse(BASE_DIR/"static/engineering/index.html", headers={
                "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"})

        @app.get("/engineering/{asset}")
        def assets(asset: Literal["engineering.js","engineering.css"]):
            return FileResponse(BASE_DIR/"static/engineering"/asset)
