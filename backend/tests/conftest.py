
"""Shared fixtures. Integration fixtures use real Relate storage."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings  # noqa: E402
from app.database.initialization import initialize_database  # noqa: E402
from app.main import create_app  # noqa: E402


pytest_plugins = ["pytest_asyncio"]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        relate_store_path=tmp_path / "relate_store",
        upload_dir=tmp_path / "uploads",
        workspace_name="Integration test workspace",
        cors_origins=["http://localhost:5173"],
        log_level="WARNING",
    )


@pytest.fixture
def database(settings: Settings):
    adapter = initialize_database(settings)
    try:
        yield adapter
    finally:
        adapter.close()


@pytest.fixture
def client(settings: Settings):
    application = create_app(settings)
    with TestClient(application) as test_client:
        yield test_client
