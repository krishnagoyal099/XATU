
"""FastAPI application factory and resource lifecycle."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app import __version__
from app.api.dashboard import router as dashboard_router
from app.api.demo import router as demo_router
from app.api.documents import router as documents_router
from app.api.graph import router as graph_router
from app.api.health import router as health_router
from app.api.questions import router as questions_router
from app.api.risks import router as risks_router
from app.config import Settings
from app.core.exceptions import DatabaseError, DatabaseUnavailableError
from app.core.logging import configure_logging
from app.database.initialization import initialize_database
from app.models.schemas import ErrorResponse

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        configure_logging(configuration.log_level)
        try:
            database = await run_in_threadpool(
                initialize_database, configuration
            )
        except Exception:
            logger.exception(
                "KnowBefore startup failed. Correct the error before restarting; "
                "no substitute database will be started."
            )
            raise

        application.state.database = database
        logger.info("KnowBefore %s started.", __version__)
        try:
            yield
        finally:
            try:
                await run_in_threadpool(database.close)
                logger.info("Relate closed cleanly.")
            finally:
                application.state.database = None

    application = FastAPI(
        title="KnowBefore API",
        description="Organizational knowledge risk intelligence backend.",
        version=__version__,
        lifespan=lifespan,
    )
    application.state.settings = configuration
    application.state.database = None

    application.add_middleware(
        CORSMiddleware,
        allow_origins=configuration.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @application.exception_handler(DatabaseError)
    async def database_error_handler(
        request: Request, exc: DatabaseError
    ) -> JSONResponse:
        logger.error(
            "Database failure: %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        unavailable = isinstance(exc, DatabaseUnavailableError)
        return JSONResponse(
            status_code=503 if unavailable else 500,
            content=ErrorResponse(
                code=(
                    "DATABASE_UNAVAILABLE"
                    if unavailable
                    else "DATABASE_QUERY_FAILED"
                ),
                message=str(exc),
            ).model_dump(),
        )

    application.include_router(health_router, prefix="/api")
    application.include_router(graph_router, prefix="/api")
    application.include_router(documents_router, prefix="/api")
    application.include_router(risks_router, prefix="/api")
    application.include_router(questions_router, prefix="/api")
    application.include_router(dashboard_router, prefix="/api")
    application.include_router(demo_router, prefix="/api")

    return application


app = create_app()
