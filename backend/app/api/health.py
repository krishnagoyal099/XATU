"""Health reporting backed by a real Relate query."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app import __version__
from app.core.exceptions import DatabaseError
from app.models.schemas import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


def unavailable_response() -> JSONResponse:
    payload = HealthResponse(
        status="error",
        database="unavailable",
        version=__version__,
    )
    return JSONResponse(status_code=503, content=payload.model_dump())


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={
        503: {
            "model": HealthResponse,
            "description": "The database connectivity check failed.",
        }
    },
)
async def health(request: Request):
    database = getattr(request.app.state, "database", None)
    if database is None:
        return unavailable_response()

    try:
        await run_in_threadpool(database.health_check)
    except DatabaseError:
        logger.warning("Relate health check failed.", exc_info=True)
        return unavailable_response()

    return HealthResponse(
        status="ok",
        database="connected",
        version=__version__,
    )