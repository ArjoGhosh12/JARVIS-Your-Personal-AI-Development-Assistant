
import os
import secrets

from fastapi import HTTPException, Security, Request
from fastapi.security import APIKeyHeader

from dotenv import load_dotenv
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


memory_key_header = APIKeyHeader(
    name="X-Memory-Key",
    auto_error=False
)


def verify_memory_access(
    request: Request,
    api_key: str | None = Security(memory_key_header)
):

    # Restrict access to the local machine.
    if request.client is None or request.client.host not in {
        "127.0.0.1",
        "::1"
    }:

        raise HTTPException(
            status_code=403,
            detail="Local access required."
        )

    expected_key = os.getenv(
        "JARVIS_MEMORY_KEY",
        ""
    )

    if len(expected_key) < 32:

        raise HTTPException(
            status_code=503,
            detail="Memory authentication is not configured."
        )

    if not api_key or not secrets.compare_digest(
        api_key.encode("utf-8"),
        expected_key.encode("utf-8")
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid memory access key."
        )

    return True
