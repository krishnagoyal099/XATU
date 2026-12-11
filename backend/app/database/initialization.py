"""Persistent database startup. No resetting, destructive cleanup, or seeding."""

from __future__ import annotations

import logging

from app.config import Settings
from app.core.exceptions import KnowBeforeError
from app.database.relate_adapter import RelateAdapter

logger = logging.getLogger(__name__)


def initialize_database(settings: Settings) -> RelateAdapter:
    try:
        settings.upload_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise KnowBeforeError(
            f"Cannot create or access uploads directory '{settings.upload_dir}'. "
            "Check filesystem permissions."
        ) from exc

    database = RelateAdapter(settings.relate_store_path)

    try:
        database.open()
        node_count = database.health_check()
    except Exception:
        try:
            database.close()
        except Exception:
            logger.exception("Database cleanup after startup failure also failed.")
        raise

    logger.info(
        "Relate connected: version=1.6.0 mode=directory store=%s nodes=%d",
        database.store_path,
        node_count,
    )
    return database