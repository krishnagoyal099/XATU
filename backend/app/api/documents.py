"""Document upload, listing, detail, content, and delete endpoints."""

from __future__ import annotations

import logging

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    Request,
    UploadFile,
)
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.ingestion.pipeline import IngestionPipeline
from app.models.schemas import (
    DocumentContent,
    DocumentDetail,
    DocumentSummary,
    ImportReportItem,
)
from app.services.document_service import (
    DocumentNotFoundError,
    DocumentService,
)
from app.services.graph_service import GraphService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])

MAX_PER_REQUEST = 20


def _deps(request: Request) -> tuple[DocumentService, GraphService, Settings]:
    database = getattr(request.app.state, "database", None)
    settings = getattr(request.app.state, "settings", None)
    if database is None or settings is None:
        raise HTTPException(status_code=503, detail="Database is unavailable.")
    return DocumentService(database, settings), GraphService(database), settings


@router.post("/upload", response_model=list[ImportReportItem])
async def upload_documents(
    request: Request,
    files: list[UploadFile] = File(...),
):
    """Accepts multiple files. Each file produces an independent import report."""
    if not files:
        raise HTTPException(status_code=400, detail="No files were provided.")
    if len(files) > MAX_PER_REQUEST:
        raise HTTPException(
            status_code=400,
            detail=f"At most {MAX_PER_REQUEST} files per request.",
        )

    document_service, graph_service, settings = _deps(request)
    pipeline = IngestionPipeline(settings, graph_service)

    reports: list[ImportReportItem] = []
    for upload in files:
        try:
            content = await upload.read()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to read uploaded file stream.")
            reports.append(
                ImportReportItem(
                    document_id="",
                    filename=upload.filename or "",
                    status="failed",
                    error=f"Could not read upload: {exc}",
                )
            )
            continue

        try:
            report = await run_in_threadpool(
                pipeline.ingest,
                upload.filename or "",
                content,
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Unexpected ingestion exception.")
            report = ImportReportItem(
                document_id="",
                filename=upload.filename or "",
                status="failed",
                error=f"Unexpected ingestion error: {exc}",
            )

        reports.append(report)

    return reports


@router.get("", response_model=list[DocumentSummary])
async def list_documents(request: Request):
    document_service, _, _ = _deps(request)
    return await run_in_threadpool(document_service.list_documents)


@router.get("/{document_id}", response_model=DocumentDetail)
async def get_document(request: Request, document_id: str):
    document_service, _, _ = _deps(request)
    try:
        return await run_in_threadpool(
            document_service.get_document_detail, document_id
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{document_id}/content", response_model=DocumentContent)
async def get_document_content(request: Request, document_id: str):
    document_service, _, _ = _deps(request)
    try:
        return await run_in_threadpool(
            document_service.get_document_content, document_id
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{document_id}")
async def delete_document(request: Request, document_id: str):
    document_service, _, _ = _deps(request)
    deleted = await run_in_threadpool(
        document_service.delete_document, document_id
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"status": "deleted", "document_id": document_id}