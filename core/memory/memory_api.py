import json

from fastapi.responses import Response

from core.memory.memory_export import (
    memory_exporter
)

from core.memory.memory_maintenance import (
    memory_maintenance
)

from fastapi import (
    APIRouter,
    Query,
    HTTPException,
    Depends
)

from core.memory.memory_auth import (
    verify_memory_access
)

from core.memory.memory_manager import memory_manager

from core.memory.preference_manager import (
    preference_manager
)

from core.memory.session_manager import session_manager

from core.memory.conversation_manager import (
    conversation_manager
)

from core.memory.database import load_memory_settings


router = APIRouter(
    prefix="/api/memory",
    tags=["Memory Intelligence"],
    dependencies=[
        Depends(verify_memory_access)
    ]
)


def validate_result(result):

    if not result.get("success"):

        raise HTTPException(
            status_code=500,
            detail="Memory operation failed."
        )

    return result


@router.get("/memories")
def list_memories(

    memory_type: str | None = None,

    project: str | None = None,

    limit: int = Query(50, ge=1, le=200),

    offset: int = Query(0, ge=0)

):

    return validate_result(

        memory_manager.list_memories(
            memory_type=memory_type,
            project=project,
            limit=limit,
            offset=offset
        )
    )


@router.get("/search")
def search_memories(

    query: str = Query(
        ...,
        min_length=1,
        max_length=500
    ),

    limit: int = Query(20, ge=1, le=50)

):

    return validate_result(

        memory_manager.search_memories(
            query=query,
            limit=limit
        )
    )


@router.get("/preferences")
def get_preferences():

    return validate_result(
        preference_manager.list_preferences()
    )


@router.get("/sessions")
def get_sessions(

    limit: int = Query(20, ge=1, le=100)

):

    return validate_result(
        session_manager.list_sessions(
            limit=limit
        )
    )


@router.get("/sessions/{session_id}")
def get_session_messages(

    session_id: str,

    limit: int = Query(50, ge=1, le=200)

):

    return validate_result(

        conversation_manager.get_recent_messages(
            session_id=session_id,
            limit=limit
        )
    )


@router.get("/settings")
def get_memory_settings():

    settings = load_memory_settings()

    integration = settings.get(
        "integration",
        {}
    )

    return {

        "success": True,

        "memory_enabled": settings.get(
            "enabled",
            True
        ),

        "store_conversations": settings.get(
            "store_conversations",
            False
        ),

        "automatic_memory": settings.get(
            "automatic_memory",
            False
        ),

        "conversation_retention_days": settings.get(
            "conversation_retention_days",
            90
        ),

        "automatic_context_injection": integration.get(
            "automatic_context_injection",
            False
        ),

        "allow_external_memory_context": integration.get(
            "allow_external_memory_context",
            False
        ),

        "scheduler_enabled": integration.get(
            "enable_scheduler",
            False
        )
    }


@router.get("/export")
def export_memories(
    include_conversations: bool = False
):

    result = memory_exporter.export(
        include_conversations=include_conversations
    )

    validate_result(result)

    return Response(
        content=json.dumps(
            result["data"],
            indent=2,
            ensure_ascii=False
        ),
        media_type="application/json",
        headers={
            "Content-Disposition":
                'attachment; filename="jarvis_memory_export.json"',
            "Cache-Control": "no-store"
        }
    )


@router.get("/statistics")
def memory_statistics():

    return validate_result(
        memory_maintenance.statistics()
    )
