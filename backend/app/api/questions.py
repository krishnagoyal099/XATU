"""POST /api/ask — natural-language questions over the organization graph."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.models.schemas import AskRequest, AskResponse
from app.services.question_service import QuestionService

router = APIRouter(tags=["Ask"])


@router.post("/ask", response_model=AskResponse)
async def ask(request: Request, payload: AskRequest) -> AskResponse:
    db = getattr(request.app.state, "database", None)
    if db is None:
        raise HTTPException(status_code=503, detail="Database is unavailable.")

    service = QuestionService(db)
    return await service.ask(payload.question)