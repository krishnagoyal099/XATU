"""Application lifecycle and genuine database health tests."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import __version__
from app.config import Settings
from app.core.exceptions import DatabaseUnavailableError
from app.main import create_app


@pytest.mark.integration
def test_health_checks_real_database(client: TestClient):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "connected",
        "version": __version__,
    }

    # This is an actual second query, not a cached "connected" flag.
    assert client.app.state.database.health_check() == 0


@pytest.mark.integration
def test_health_reports_unavailable_after_database_closes(client: TestClient):
    client.app.state.database.close()

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json()["status"] == "error"
    assert response.json()["database"] == "unavailable"


@pytest.mark.integration
def test_cors_is_restricted_to_configured_origin(client: TestClient):
    allowed = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert (
        allowed.headers["access-control-allow-origin"]
        == "http://localhost:5173"
    )

    forbidden = client.get(
        "/api/health",
        headers={"Origin": "https://untrusted.example"},
    )
    assert "access-control-allow-origin" not in forbidden.headers


@pytest.mark.integration
def test_startup_does_not_replace_existing_file(tmp_path: Path):
    existing_file = tmp_path / "not-a-directory"
    existing_file.write_text("must remain unchanged", encoding="utf-8")

    settings = Settings(
        _env_file=None,
        relate_store_path=existing_file,
        upload_dir=tmp_path / "uploads",
        log_level="WARNING",
    )

    with pytest.raises(DatabaseUnavailableError, match="Relate directory"):
        with TestClient(create_app(settings)):
            pass

    assert existing_file.read_text(encoding="utf-8") == "must remain unchanged"