"""Latest snapshot only. Never include this in public HUD snapshots."""
import asyncio
from time import monotonic
from fastapi import APIRouter, Depends, HTTPException
from core.memory.memory_auth import verify_memory_access
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix="/api/voice", dependencies=[Depends(verify_memory_access)])
latest = {}
expires = 0
stop_id = ""


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=400, allow_inf_nan=False)
    state: str
    device: str = ""
    available: bool = False
    rms: float = 0
    peak: float = 0
    clipping: bool = False
    calibration_peak: float = 0
    calibration_clipped: bool = False
    ambient: float = 0
    threshold: float = 0
    quality: str = ""
    active: bool = False
    wake_score: float = 0
    wake_phrase: str = ""
    duration: float = 0
    latency_ms: int = 0
    avg_logprob: float | None = None
    playback: str = "idle"
    play_id: str = ""
    waveform: list[float] = Field(default_factory=list, max_length=37)
    preview: str = ""
    final: str = ""
    message: str = ""
    cpu: float = 0
    rss_mb: float = 0
    truncated: bool = False


@router.post("/snapshot")
async def publish(item: Snapshot):
    global latest, expires
    latest = item.model_dump()
    expires = monotonic()+3
    asyncio.get_running_loop().call_later(3, expire_snapshot)
    from core.approval import voice_prompt
    return {"stop": bool(stop_id and stop_id == item.play_id), "engineering_prompt": voice_prompt()}


class VoiceDecision(BaseModel):
    token: str = Field(min_length=48, max_length=48)
    phrase: str = Field(max_length=32)


@router.post("/engineering-decision")
def engineering_decision(item: VoiceDecision):
    from core.approval import submit_voice
    if not submit_voice(item.token, item.phrase):
        raise HTTPException(409, "No matching active approval")
    return {"accepted": True}


def expire_snapshot():
    if monotonic() >= expires:
        latest.clear()


@router.get("/diagnostics")
async def diagnostics():
    if monotonic() >= expires:
        latest.clear()
    return latest


@router.post("/stop/{token}")
async def stop(token: str):
    global stop_id
    if monotonic() >= expires or token != latest.get("play_id"):
        raise HTTPException(409, "Playback ended")
    stop_id = token
    return {"accepted": True}
