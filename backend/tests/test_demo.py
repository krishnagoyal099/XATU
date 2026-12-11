"""Integration tests for the Northstar demo dataset and workflow."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.demo.seed import (
    WorkspaceNotReadyError,
    add_backup_evidence,
    reset_workspace,
    seed_demo_workspace,
)
from app.database.initialization import initialize_database
from app.models.enums import QuestionIntent
from app.services.question_service import QuestionService
from app.services.risk_service import RiskService


@pytest.fixture
def workspace(tmp_path: Path):
    """Isolated Relate store + uploads + sample docs for each test."""
    settings = Settings(
        _env_file=None,
        relate_store_path=tmp_path / "relate_store",
        upload_dir=tmp_path / "uploads",
        sample_docs_dir=tmp_path / "sample_documents",
    )
    db = initialize_database(settings)
    try:
        yield db, settings
    finally:
        db.close()


# --- Seeding --------------------------------------------------------------

@pytest.mark.integration
def test_seed_populates_expected_node_counts(workspace):
    db, settings = workspace
    result = seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    assert result.seeded is True
    assert result.people == 5
    assert result.projects == 3
    assert result.clients == 2
    assert result.systems == 4
    assert result.processes == 4
    assert result.decisions == 1
    assert result.vendors == 1
    assert result.documents == 5
    assert result.chunks == 5
    assert result.relationships >= 25
    assert result.risks_detected >= 5


@pytest.mark.integration
def test_seed_writes_sample_documents_to_disk(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    expected_files = {
        "payment_migration_notes.md",
        "deployment_runbook.md",
        "payment_reconciliation.md",
        "architecture_overview.md",
        "incident_response.md",
    }
    present_in_uploads = {p.name for p in settings.upload_dir.iterdir()}
    present_in_samples = {p.name for p in settings.sample_docs_dir.iterdir()}
    assert expected_files <= present_in_uploads
    assert expected_files <= present_in_samples


@pytest.mark.integration
def test_seed_on_non_empty_workspace_raises(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    with pytest.raises(WorkspaceNotReadyError, match="not empty"):
        seed_demo_workspace(
            db, settings.upload_dir, settings.sample_docs_dir, require_empty=True
        )


@pytest.mark.integration
def test_seed_with_force_overwrites(workspace):
    db, settings = workspace
    first = seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)
    second = seed_demo_workspace(
        db, settings.upload_dir, settings.sample_docs_dir, require_empty=False
    )
    # Node counts stay consistent — no duplicates from re-seeding
    assert second.people == first.people
    assert second.relationships == first.relationships


# --- Expected risks -------------------------------------------------------

@pytest.mark.integration
def test_demo_risks_match_expected_scenarios(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    rs = RiskService(db)
    risks = rs.list_risks()

    types_by_entity = {
        (r.risk_type, r.affected_entity_name)
        for r in risks
    }

    # The two mandated demo risks (spec §9)
    assert (
        "SINGLE_PERSON_KNOWLEDGE",
        "Payment Reconciliation",
    ) in types_by_entity
    assert (
        "UNDOCUMENTED_PROCESS",
        "Production Deployment",
    ) in types_by_entity

    # The CRITICAL severity system risk
    assert (
        "CRITICAL_SYSTEM_NO_BACKUP",
        "Deployment Pipeline",
    ) in types_by_entity

    # Visible concentration: three single-owner projects
    assert ("SINGLE_OWNER_PROJECT", "Payment Migration") in types_by_entity
    assert ("SINGLE_OWNER_PROJECT", "Customer Portal") in types_by_entity
    assert ("SINGLE_OWNER_PROJECT", "Analytics Platform") in types_by_entity

    # Stale decision without supporting chunks
    assert (
        "UNSUPPORTED_DECISION",
        "Migrate Payment API to v2",
    ) in types_by_entity

    # Incident Response is documented AND multi-held — no risk on it
    assert not any(
        r.affected_entity_name == "Incident Response" for r in risks
    )


@pytest.mark.integration
def test_payment_reconciliation_risk_is_critical(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    rs = RiskService(db)
    risks = [
        r for r in rs.list_risks()
        if r.affected_entity_name == "Payment Reconciliation"
        and r.risk_type == "SINGLE_PERSON_KNOWLEDGE"
    ]
    assert len(risks) == 1
    assert risks[0].severity == "CRITICAL"
    assert "Rahul Sharma" in risks[0].description
    assert "No backup knowledge holder" in risks[0].description


# --- Ask over the demo graph ---------------------------------------------

@pytest.mark.integration
@pytest.mark.asyncio
async def test_ask_person_dependencies_over_demo_data(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    service = QuestionService(db)
    response = await service.ask("What knowledge would we lose if Rahul left?")

    assert response.intent == QuestionIntent.PERSON_DEPENDENCIES.value
    assert response.answer_method == "template"

    section_categories = {s.category for s in response.results}
    assert {
        "owned_projects",
        "known_systems",
        "known_processes",
    } <= section_categories

    projects = next(s for s in response.results if s.category == "owned_projects")
    assert any(r["name"] == "Payment Migration" for r in projects.rows)

    processes = next(s for s in response.results if s.category == "known_processes")
    assert any(r["name"] == "Payment Reconciliation" for r in processes.rows)

    assert response.evidence, "Seeded relationships should carry evidence"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_ask_undocumented_processes_over_demo_data(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    service = QuestionService(db)
    response = await service.ask("Which critical processes are undocumented?")
    assert response.intent == QuestionIntent.UNDOCUMENTED_PROCESSES.value

    section = next(
        s for s in response.results if s.category == "undocumented_processes"
    )
    names = {r["name"] for r in section.rows}
    assert "Production Deployment" in names
    assert "Payment Reconciliation" not in names  # it IS documented


# --- Backup upgrade -------------------------------------------------------

@pytest.mark.integration
def test_add_backup_evidence_removes_payment_reconciliation_risk(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    rs = RiskService(db)
    before = [
        r for r in rs.list_risks()
        if r.affected_entity_name == "Payment Reconciliation"
        and r.risk_type == "SINGLE_PERSON_KNOWLEDGE"
    ]
    assert len(before) == 1

    result = add_backup_evidence(db, settings.upload_dir)
    assert result.added is True
    assert result.risks_after < result.risks_before
    assert result.risks_removed >= 1

    after = [
        r for r in rs.list_risks()
        if r.affected_entity_name == "Payment Reconciliation"
        and r.risk_type == "SINGLE_PERSON_KNOWLEDGE"
    ]
    assert after == []

    # The document should be visible and stored on disk
    assert (settings.upload_dir / "payment_reconciliation_backup.md").exists()


@pytest.mark.integration
def test_add_backup_evidence_requires_seeded_workspace(workspace):
    db, settings = workspace
    with pytest.raises(WorkspaceNotReadyError, match="Seed the demo workspace first"):
        add_backup_evidence(db, settings.upload_dir)


# --- Reset ----------------------------------------------------------------

@pytest.mark.integration
def test_reset_clears_graph_and_uploads(workspace):
    db, settings = workspace
    seed_demo_workspace(db, settings.upload_dir, settings.sample_docs_dir)

    result = reset_workspace(db, settings.upload_dir)
    assert result.reset is True
    assert result.nodes_deleted > 0
    assert result.uploads_deleted > 0

    count = db.query("MATCH (n) RETURN count(n) AS c")[0]["c"]
    assert count == 0
    assert list(settings.upload_dir.iterdir()) == []


@pytest.mark.integration
def test_reset_empty_workspace_is_safe(workspace):
    db, settings = workspace
    result = reset_workspace(db, settings.upload_dir)
    assert result.reset is True
    assert result.nodes_deleted == 0
    assert result.uploads_deleted == 0


# --- HTTP surface ---------------------------------------------------------

@pytest.mark.integration
def test_demo_http_lifecycle(workspace):
    """Full HTTP flow: seed → verify via /api → add-backup → reset."""
    from app.main import create_app

    db, settings = workspace
    db.close()

    app = create_app(settings)
    with TestClient(app) as client:
        # Fresh workspace is empty — /api/demo/seed should succeed
        seed = client.post("/api/demo/seed")
        assert seed.status_code == 200
        body = seed.json()
        assert body["seeded"] is True
        assert body["people"] == 5

        # Seed again → 409
        conflict = client.post("/api/demo/seed")
        assert conflict.status_code == 409

        # Force re-seed → 200
        forced = client.post("/api/demo/seed?force=true")
        assert forced.status_code == 200

        # Dashboard reflects the seed
        summary = client.get("/api/dashboard/summary").json()
        assert summary["people"] == 5
        assert summary["systems"] == 4

        # Risk recalculate is idempotent
        recalc = client.post("/api/risks/recalculate").json()
        assert recalc["created"] == 0
        assert recalc["updated"] == recalc["total_detected"]

        # Ask a demo question
        ask = client.post(
            "/api/ask",
            json={"question": "What knowledge would we lose if Rahul left?"},
        )
        assert ask.status_code == 200
        assert ask.json()["intent"] == "PERSON_DEPENDENCIES"

        # Add backup → payment reconciliation risk disappears
        upgrade = client.post("/api/demo/add-backup-evidence")
        assert upgrade.status_code == 200
        assert upgrade.json()["risks_removed"] >= 1

        # Reset → clean
        reset = client.delete("/api/demo/reset")
        assert reset.status_code == 200
        assert reset.json()["reset"] is True

        summary_empty = client.get("/api/dashboard/summary").json()
        assert summary_empty["people"] == 0
        assert summary_empty["systems"] == 0


@pytest.mark.integration
def test_demo_add_backup_without_seed_returns_409(workspace):
    from app.main import create_app

    db, settings = workspace
    db.close()

    app = create_app(settings)
    with TestClient(app) as client:
        response = client.post("/api/demo/add-backup-evidence")
        assert response.status_code == 409