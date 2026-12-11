"""POST /api/demo/seed, DELETE /api/demo/reset, POST /api/demo/add-backup-evidence."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import KnowBeforeError
from app.demo.seed import (
    WorkspaceNotReadyError,
    add_backup_evidence,
    reset_workspace,
    seed_demo_workspace,
)
from app.models.schemas import (
    DemoAddBackupResult,
    DemoResetResult,
    DemoSeedResult,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/demo", tags=["Demo"])


def _db(request: Request):
    db = getattr(request.app.state, "database", None)
    if db is None:
        raise HTTPException(status_code=503, detail="Database is unavailable.")
    return db


def _settings(request: Request):
    settings = getattr(request.app.state, "settings", None)
    if settings is None:
        raise HTTPException(status_code=503, detail="Settings unavailable.")
    return settings


@router.post("/seed", response_model=DemoSeedResult)
async def seed_demo(
    request: Request,
    force: bool = Query(
        default=False,
        description="If true, reset the workspace before seeding.",
    ),
):
    db = _db(request)
    settings = _settings(request)

    try:
        result = await run_in_threadpool(
            seed_demo_workspace,
            db,
            settings.upload_dir,
            settings.sample_docs_dir,
            not force,
        )
    except WorkspaceNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except KnowBeforeError as exc:
        logger.exception("Demo seed failed.")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return result


@router.delete("/reset", response_model=DemoResetResult)
async def reset_demo(request: Request):
    db = _db(request)
    settings = _settings(request)

    return await run_in_threadpool(reset_workspace, db, settings.upload_dir)


@router.post("/add-backup-evidence", response_model=DemoAddBackupResult)
async def add_backup_demo(request: Request):
    db = _db(request)
    settings = _settings(request)

    try:
        return await run_in_threadpool(
            add_backup_evidence, db, settings.upload_dir
        )
    except WorkspaceNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc