from dataclasses import asdict
import time
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from fastapi.responses import FileResponse,JSONResponse
from pydantic import BaseModel,Field,ConfigDict
from core.memory.memory_auth import verify_memory_access
from .analysis_manager import Manager
from .privacy_controller import CFG
from .vision_tools import diagnostics
from .window_detector import active

ROOT = Path(__file__).resolve().parents[2]/"static/vision"
HEADERS = {"Cache-Control":"no-store","Content-Security-Policy":
           "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    mode: Literal["active_window","monitor","primary","desktop","region"]="active_window"
    index: int = Field(default=0,ge=0,le=31)
    region: list[int]|None = Field(default=None,min_length=4,max_length=4)
    question: str = Field(default="",max_length=300)
    delay: int = Field(default=0,ge=0,le=10)
    token: str = Field(default="",max_length=80)


def response(data):
    return JSONResponse(data,headers=HEADERS)


def install(app):
    manager = Manager()
    app.state.vision = manager

    @app.on_event("shutdown")
    def close_vision():
        manager.stop(clear=True)
        manager.pool.shutdown(wait=True, cancel_futures=True)

    router = APIRouter(prefix="/api/vision",dependencies=[Depends(verify_memory_access)])

    @router.get("/status")
    def status():
        with manager.lock:
            if manager.offer and (not manager.context.value or manager.offer[3]<=time.monotonic()):
                manager.offer = None
                manager.state = "Approval expired"
            ctx = manager.context.value
            detail = manager.detail or (ctx.analysis.get("summary","")[:160]
                                        if ctx and manager.state=="ANALYSIS COMPLETE" else "")
            return response(dict(state=manager.state,busy=bool(manager.job),detail=detail,
                                 timestamp=getattr(manager.context.value,"timestamp",None)))

    @router.get("/context")
    def context():
        with manager.lock:
            ctx = manager.context.value
            return response(asdict(ctx) if ctx else {})

    @router.get("/window")
    def window():
        try:
            return response(active())
        except Exception:
            raise HTTPException(403,"Foreground window unavailable")

    @router.get("/settings")
    def settings():
        return response(dict(privacy=CFG["privacy"],capture=CFG["screen_capture"],
                             lifetime=CFG["screen_context"]["maximum_context_age_seconds"]))

    @router.get("/diagnostics")
    def info():
        return response(diagnostics(manager))

    @router.post("/{action}")
    def submit(action: Literal["capture","refresh","ocr","analyze","clear","cancel",
                               "preview","verify","approve"], body: Body):
        try:
            if action in ("clear","cancel"):
                return response(dict(state=manager.stop(action=="clear")))
            if action=="preview":
                return response(manager.preview())
            if body.mode=="region" and (not body.region or min(body.region[2:])<=0):
                raise HTTPException(422,"Specify x, y, width, height")
            scope = body.model_dump(include={"mode","index","region"})
            manager.start(action,body.question if action!="ocr" else "read",scope,
                          body.delay if action in ("capture","refresh","ocr") else 0,body.token)
            return response({"accepted":True})
        except PermissionError:
            raise HTTPException(403,"Disclosure unavailable or expired")
        except RuntimeError:
            raise HTTPException(429,"Vision busy. Try again shortly.")

    app.include_router(router)
    if CFG["dashboard"]["enabled"]:
        @app.get("/vision")
        def page():
            return FileResponse(ROOT/"index.html",headers=HEADERS)

        @app.get("/vision/{asset}")
        def assets(asset: Literal["vision.js","vision.css"]):
            return FileResponse(ROOT/asset,headers=HEADERS)
