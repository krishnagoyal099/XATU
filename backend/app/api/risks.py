"""REST endpoints for knowledge risk detection and management."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from app.models.schemas import (
    RiskDetail,
    RiskRecalculateResult,
    RiskSummary,
    RiskUpdatePayload,
)
from app.services.risk_service import RiskNotFoundError, RiskService

router = APIRouter(prefix="/risks", tags=["Risks"])


def _get_service(request: Request) -> RiskService:
    db = getattr(request.app.state, "database", None)
    if db is None:
        raise HTTPException(status_code=503, detail="Database is unavailable.")
    return RiskService(db)


@router.get("", response_model=list[RiskSummary])
async def list_risks(
    request: Request,
    severity: str | None = Query(default=None, description="CRITICAL|HIGH|MEDIUM|LOW"),
    status: str | None = Query(default=None, description="OPEN|IN_PROGRESS|RESOLVED|ACCEPTED"),
    risk_type: str | None = Query(default=None, description="e.g. SINGLE_PERSON_KNOWLEDGE"),
):
    """List risks with optional filters. Deterministic, non-LLM results."""
    service = _get_service(request)
    return await run_in_threadpool(
        service.list_risks, severity, status, risk_type
    )


@router.post("/recalculate", response_model=RiskRecalculateResult)
async def recalculate_risks(request: Request):
    """Recompute risks from the current graph.

    Detected risks keep their existing status; missing risks are removed.
    """
    service = _get_service(request)
    return await run_in_threadpool(service.recalculate)


@router.get("/{risk_id}", response_model=RiskDetail)
async def get_risk(request: Request, risk_id: str):
    """Retrieve a risk with evidence references and supporting relationship IDs."""
    service = _get_service(request)
    try:
        return await run_in_threadpool(service.get_risk, risk_id)
    except RiskNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{risk_id}", response_model=RiskSummary)
async def update_risk_status(
    request: Request, risk_id: str, payload: RiskUpdatePayload
):
    """Update a risk's lifecycle status (OPEN / IN_PROGRESS / RESOLVED / ACCEPTED)."""
    service = _get_service(request)
    try:
        return await run_in_threadpool(
            service.update_status, risk_id, payload.status
        )
    except RiskNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc