"""GET /api/dashboard/{summary,risks,concentration} — real aggregate views."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.models.schemas import (
    ConcentrationRow,
    DashboardSummary,
    RiskDistribution,
)
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _service(request: Request) -> DashboardService:
    db = getattr(request.app.state, "database", None)
    if db is None:
        raise HTTPException(status_code=503, detail="Database is unavailable.")
    return DashboardService(db)


@router.get("/summary", response_model=DashboardSummary)
async def summary(request: Request):
    return await run_in_threadpool(_service(request).summary)


@router.get("/risks", response_model=RiskDistribution)
async def risks(request: Request):
    return await run_in_threadpool(_service(request).risk_distribution)


@router.get("/concentration", response_model=list[ConcentrationRow])
async def concentration(request: Request):
    return await run_in_threadpool(_service(request).concentration)