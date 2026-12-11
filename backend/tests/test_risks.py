"""Real integration tests for the deterministic knowledge risk engine."""

import pytest
from fastapi.testclient import TestClient

from app.models.enums import (
    EntityType,
    RelationshipType,
    RiskSeverity,
    RiskType,
)
from app.models.schemas import EvidenceItem
from app.services.graph_service import GraphService
from app.services.risk_service import RiskService


# ----------------------------------------------------------------------------
# Rule 1: single-person knowledge
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_single_person_knowledge_detected(database):
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(
        EntityType.PERSON, "Rahul Sharma", role="Backend Engineer"
    )
    api = gs.create_or_get_entity(
        EntityType.SYSTEM, "Payment API", criticality="HIGH"
    )
    gs.add_relationship(
        rahul.id,
        RelationshipType.KNOWS,
        api.id,
        evidence=EvidenceItem(
            id="ev-1",
            text="Rahul maintains the Payment API.",
            document_name="architecture.md",
        ),
    )

    rs.recalculate()
    risks = rs.list_risks()
    single = [r for r in risks if r.risk_type == RiskType.SINGLE_PERSON_KNOWLEDGE.value]

    assert len(single) == 1
    assert single[0].affected_entity_id == api.id
    assert single[0].severity == RiskSeverity.HIGH.value
    assert single[0].status == "OPEN"
    assert "No backup knowledge holder" in single[0].description


@pytest.mark.integration
def test_backup_prevents_single_person_risk(database):
    """Acceptance: verified backup prevents inappropriate single-person classification."""
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    arjun = gs.create_or_get_entity(EntityType.PERSON, "Arjun Verma")
    api = gs.create_or_get_entity(EntityType.SYSTEM, "Payment API", criticality="HIGH")

    gs.add_relationship(rahul.id, RelationshipType.KNOWS, api.id)
    gs.add_relationship(rahul.id, RelationshipType.BACKED_UP_BY, arjun.id)

    rs.recalculate()
    risks = rs.list_risks()
    single = [r for r in risks if r.risk_type == RiskType.SINGLE_PERSON_KNOWLEDGE.value]
    assert single == []


# ----------------------------------------------------------------------------
# Rule 4: critical system with no verified backup
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_critical_system_no_backup_detected_as_critical(database):
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    pipeline = gs.create_or_get_entity(
        EntityType.SYSTEM, "Production Pipeline", criticality="CRITICAL"
    )
    gs.add_relationship(rahul.id, RelationshipType.KNOWS, pipeline.id)

    rs.recalculate()
    risks = rs.list_risks()
    crit = [r for r in risks if r.risk_type == RiskType.CRITICAL_SYSTEM_NO_BACKUP.value]

    assert len(crit) == 1
    assert crit[0].severity == RiskSeverity.CRITICAL.value
    # Singular: no duplicate under SINGLE_PERSON_KNOWLEDGE for the same system.
    assert not [
        r for r in risks
        if r.risk_type == RiskType.SINGLE_PERSON_KNOWLEDGE.value
        and r.affected_entity_id == pipeline.id
    ]


# ----------------------------------------------------------------------------
# Rule 2: project ownership concentration
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_single_owner_project_detected(database):
    gs = GraphService(database)
    rs = RiskService(database)

    priya = gs.create_or_get_entity(EntityType.PERSON, "Priya Mehta")
    proj = gs.create_or_get_entity(
        EntityType.PROJECT, "Payment Migration", status="ACTIVE"
    )
    gs.add_relationship(priya.id, RelationshipType.OWNS, proj.id)

    rs.recalculate()
    risks = rs.list_risks()
    owners = [r for r in risks if r.risk_type == RiskType.SINGLE_OWNER_PROJECT.value]
    assert len(owners) == 1
    assert owners[0].affected_entity_id == proj.id
    assert owners[0].severity == RiskSeverity.HIGH.value


# ----------------------------------------------------------------------------
# Rule 3: undocumented process
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_undocumented_process_detected(database):
    gs = GraphService(database)
    rs = RiskService(database)

    proc = gs.create_or_get_entity(
        EntityType.PROCESS, "Database Backup", criticality="CRITICAL"
    )

    rs.recalculate()
    risks = rs.list_risks()
    undoc = [r for r in risks if r.risk_type == RiskType.UNDOCUMENTED_PROCESS.value]
    assert len(undoc) == 1
    assert undoc[0].affected_entity_id == proc.id
    assert undoc[0].severity == RiskSeverity.MEDIUM.value
    assert "No supporting document" in undoc[0].description


# ----------------------------------------------------------------------------
# Rule 5: unsupported decision
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_unsupported_decision_detected(database):
    gs = GraphService(database)
    rs = RiskService(database)

    priya = gs.create_or_get_entity(EntityType.PERSON, "Priya Mehta")
    decision = gs.create_or_get_entity(
        EntityType.DECISION,
        "Migrate Payment API to v2",
        title="Migrate Payment API to v2",
    )
    proj = gs.create_or_get_entity(EntityType.PROJECT, "Payment Migration")

    gs.add_relationship(priya.id, RelationshipType.DECIDED, decision.id)
    gs.add_relationship(decision.id, RelationshipType.AFFECTS, proj.id)

    rs.recalculate()
    risks = rs.list_risks()
    decision_risks = [
        r for r in risks if r.risk_type == RiskType.UNSUPPORTED_DECISION.value
    ]
    assert len(decision_risks) == 1
    assert decision_risks[0].affected_entity_id == decision.id
    assert decision_risks[0].severity == RiskSeverity.MEDIUM.value


# ----------------------------------------------------------------------------
# Determinism, deduplication, status preservation
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_no_duplicate_risks_on_repeat_recalculate(database):
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    api = gs.create_or_get_entity(EntityType.SYSTEM, "Payment API")
    gs.add_relationship(rahul.id, RelationshipType.KNOWS, api.id)

    first = rs.recalculate()
    count_after_first = len(rs.list_risks())
    second = rs.recalculate()
    count_after_second = len(rs.list_risks())

    assert count_after_first == count_after_second
    assert first.created == 1
    assert second.created == 0
    assert second.updated == 1
    assert second.removed == 0


@pytest.mark.integration
def test_risk_status_preserved_on_recalculate(database):
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    api = gs.create_or_get_entity(EntityType.SYSTEM, "Payment API")
    gs.add_relationship(rahul.id, RelationshipType.KNOWS, api.id)

    rs.recalculate()
    original = rs.list_risks()
    assert len(original) == 1
    risk_id = original[0].id

    rs.update_status(risk_id, "IN_PROGRESS")
    rs.recalculate()

    after = rs.list_risks()
    matching = [r for r in after if r.id == risk_id]
    assert len(matching) == 1
    assert matching[0].status == "IN_PROGRESS"


@pytest.mark.integration
def test_risk_removed_when_condition_resolves(database):
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    api = gs.create_or_get_entity(EntityType.SYSTEM, "Payment API")
    gs.add_relationship(rahul.id, RelationshipType.KNOWS, api.id)

    rs.recalculate()
    assert len(rs.list_risks()) == 1

    # Add a second holder via a fresh graph relationship
    karan = gs.create_or_get_entity(EntityType.PERSON, "Karan Patel")
    gs.add_relationship(karan.id, RelationshipType.KNOWS, api.id)

    result = rs.recalculate()
    assert result.removed == 1
    assert rs.list_risks() == []


# ----------------------------------------------------------------------------
# Evidence and detail endpoints
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_risk_detail_includes_evidence(database):
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    api = gs.create_or_get_entity(EntityType.SYSTEM, "Payment API")
    gs.add_relationship(
        rahul.id,
        RelationshipType.KNOWS,
        api.id,
        evidence=EvidenceItem(
            id="ev-42",
            document_id="doc-1",
            document_name="architecture.md",
            text="Rahul Sharma maintains the Payment API.",
            confidence=0.9,
        ),
    )

    rs.recalculate()
    risk_id = rs.list_risks()[0].id
    detail = rs.get_risk(risk_id)

    assert detail.supporting_relationship_ids, "Must reference the KNOWS edge"
    assert detail.evidence_references, "Must carry evidence from the relationship"
    assert any(
        "Rahul" in str(ref.get("text", ""))
        for ref in detail.evidence_references
    )
    assert 0.0 <= detail.completeness <= 1.0


# ----------------------------------------------------------------------------
# HTTP surface
# ----------------------------------------------------------------------------

@pytest.mark.integration
def test_http_risk_endpoints(client: TestClient):
    db = client.app.state.database
    gs = GraphService(db)

    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    api = gs.create_or_get_entity(EntityType.SYSTEM, "Payment API", criticality="HIGH")
    gs.add_relationship(rahul.id, RelationshipType.KNOWS, api.id)

    recalc = client.post("/api/risks/recalculate")
    assert recalc.status_code == 200
    assert recalc.json()["total_detected"] >= 1

    listing = client.get("/api/risks")
    assert listing.status_code == 200
    risks = listing.json()
    assert len(risks) >= 1
    risk_id = risks[0]["id"]

    detail = client.get(f"/api/risks/{risk_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == risk_id

    patched = client.patch(
        f"/api/risks/{risk_id}", json={"status": "RESOLVED"}
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "RESOLVED"

    filtered = client.get("/api/risks?severity=HIGH&status=RESOLVED")
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    missing = client.get("/api/risks/does-not-exist")
    assert missing.status_code == 404

    invalid = client.patch(
        f"/api/risks/{risk_id}", json={"status": "BOGUS"}
    )
    assert invalid.status_code == 422