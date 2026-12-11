"""REST endpoints for graph visualization, entity inspection, and search."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from app.models.schemas import EntityDetail, EntitySearchResult, GraphData
from app.services.graph_service import EntityNotFoundError, GraphService

router = APIRouter(prefix="/graph", tags=["Graph"])


def get_graph_service(request: Request) -> GraphService:
    database = getattr(request.app.state, "database", None)
    if database is None:
        raise HTTPException(status_code=503, detail="Database is unavailable.")
    return GraphService(database)


@router.get("", response_model=GraphData)
async def get_graph(
    request: Request,
    node_type: str | None = Query(default=None, description="Filter by node label"),
    search: str | None = Query(default=None, description="Filter by name substring"),
    limit: int = Query(default=150, ge=1, le=500, description="Max nodes to return"),
):
    """Retrieve graph nodes and connecting edges for React Flow visualization."""
    service = get_graph_service(request)
    return await run_in_threadpool(service.get_graph, node_type, search, limit)


@router.get("/search", response_model=list[EntitySearchResult])
async def search_entities(
    request: Request,
    q: str = Query(min_length=1, description="Search string"),
    limit: int = Query(default=20, ge=1, le=100),
):
    """Search for entities by partial name match."""
    service = get_graph_service(request)
    return await run_in_threadpool(service.search_entities, q, limit)


@router.get("/entity/{entity_id}", response_model=EntityDetail)
async def get_entity_neighborhood(request: Request, entity_id: str):
    """Retrieve full details of an entity and its 1-hop connected neighborhood."""
    service = get_graph_service(request)
    try:
        return await run_in_threadpool(service.get_entity_neighborhood, entity_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc