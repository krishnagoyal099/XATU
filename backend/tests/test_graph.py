"""Real integration tests for Graph Model, Schema, and Normalization."""

import pytest
from fastapi.testclient import TestClient

from app.database.schema import SchemaValidationError
from app.ingestion.normalizer import generate_entity_id, normalize_entity_name
from app.models.entities import PersonNode, ProcessNode, SystemNode
from app.models.enums import CriticalityLevel, EntityType, RelationshipType
from app.models.schemas import EvidenceItem
from app.services.graph_service import GraphService


@pytest.mark.integration
def test_deterministic_normalization_and_id_generation():
    """Verify that casing and spaces produce stable UUIDs without false merges."""
    id1 = generate_entity_id(EntityType.PERSON, "Rahul Sharma")
    id2 = generate_entity_id(EntityType.PERSON, "  rahul   sharma ")
    assert id1 == id2, "Casing or whitespace variance must not create duplicate node IDs"

    # Distinct person must NOT merge
    id3 = generate_entity_id(EntityType.PERSON, "Priya Mehta")
    assert id1 != id3

    # Same name but distinct entity type must NOT merge
    id_sys = generate_entity_id(EntityType.SYSTEM, "Rahul Sharma")
    assert id1 != id_sys


@pytest.mark.integration
def test_create_and_retrieve_entities(database):
    """Verify entity persistence and serialization in Relate."""
    service = GraphService(database)

    rahul = service.create_or_get_entity(
        EntityType.PERSON,
        name="Rahul Sharma",
        description="Senior Backend Engineer",
        role="Senior Backend Engineer",
        department="Platform",
    )
    assert rahul.name == "Rahul Sharma"
    assert rahul.label == "PERSON"

    payment_api = service.create_or_get_entity(
        EntityType.SYSTEM,
        name="Payment API",
        description="Core transaction gateway",
        criticality="CRITICAL",
    )
    assert payment_api.name == "Payment API"
    assert payment_api.label == "SYSTEM"

    # Health check shows 2 nodes
    assert database.health_check() == 2


@pytest.mark.integration
def test_schema_topology_validation(database):
    """Verify that illegal edges are rejected by schema rules."""
    service = GraphService(database)

    p = service.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    s = service.create_or_get_entity(EntityType.SYSTEM, "Payment API")

    # VALID: PERSON - KNOWS -> SYSTEM
    service.add_relationship(p.id, RelationshipType.KNOWS, s.id)

    # INVALID: SYSTEM - OWNS -> PERSON
    with pytest.raises(SchemaValidationError, match="Invalid relationship connection"):
        service.add_relationship(s.id, RelationshipType.OWNS, p.id)


@pytest.mark.integration
def test_multi_document_evidence_preservation(database):
    """Verify that multiple documents provide additive evidence without overwriting."""
    service = GraphService(database)

    p = service.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    s = service.create_or_get_entity(EntityType.SYSTEM, "Payment API")

    # First evidence excerpt
    ev1 = EvidenceItem(
        id="ev-1",
        document_id="doc-101",
        document_name="architecture_notes.md",
        text="Rahul architected and maintains Payment API.",
        confidence=0.95,
    )
    edge1 = service.add_relationship(
        p.id,
        RelationshipType.KNOWS,
        s.id,
        evidence=ev1,
        confidence=0.95,
    )
    assert len(edge1.evidence) == 1
    assert edge1.evidence[0].document_name == "architecture_notes.md"

    # Second evidence excerpt from another file
    ev2 = EvidenceItem(
        id="ev-2",
        document_id="doc-102",
        document_name="incident_response.md",
        text="Rahul was on call as primary expert for Payment API outage.",
        confidence=0.90,
    )
    edge2 = service.add_relationship(
        p.id,
        RelationshipType.KNOWS,
        s.id,
        evidence=ev2,
        confidence=0.95,
    )

    # Must preserve both evidence items
    assert len(edge2.evidence) == 2
    doc_names = {e.document_name for e in edge2.evidence}
    assert doc_names == {"architecture_notes.md", "incident_response.md"}


@pytest.mark.integration
def test_api_graph_and_neighborhood(client: TestClient):
    """Verify HTTP /api/graph, neighborhood traversal, and search."""
    db = client.app.state.database
    service = GraphService(db)

    # Populate small connected graph
    rahul = service.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    api = service.create_or_get_entity(EntityType.SYSTEM, "Payment API")
    rec = service.create_or_get_entity(EntityType.PROCESS, "Payment Reconciliation")

    service.add_relationship(rahul.id, RelationshipType.KNOWS, api.id)
    service.add_relationship(rahul.id, RelationshipType.KNOWS, rec.id)

    # 1. GET /api/graph
    res = client.get("/api/graph")
    assert res.status_code == 200
    data = res.json()
    assert data["total_nodes"] == 3
    assert data["total_edges"] == 2

    # Filter by node_type
    res_sys = client.get("/api/graph?node_type=SYSTEM")
    assert res_sys.status_code == 200
    assert len(res_sys.json()["nodes"]) == 1
    assert res_sys.json()["nodes"][0]["name"] == "Payment API"

    # 2. GET /api/graph/entity/{id}
    res_entity = client.get(f"/api/graph/entity/{rahul.id}")
    assert res_entity.status_code == 200
    detail = res_entity.json()
    assert detail["node"]["name"] == "Rahul Sharma"
    assert len(detail["outgoing_edges"]) == 2
    assert len(detail["neighbors"]) == 2

    # 3. GET /api/graph/search
    res_search = client.get("/api/graph/search?q=payment")
    assert res_search.status_code == 200
    results = res_search.json()
    assert len(results) == 2
    found_names = {r["name"] for r in results}
    assert found_names == {"Payment API", "Payment Reconciliation"}

@pytest.mark.integration
def test_risk_affects_edges_have_ids_in_graph(client: TestClient):
    """Regression: AFFECTS relationships must carry an id so /api/graph and
    /api/graph/entity/{id} can serialize them."""
    from app.services.risk_service import RiskService

    db = client.app.state.database
    gs = GraphService(db)
    rs = RiskService(db)

    # Single-holder system → triggers CRITICAL_SYSTEM_NO_BACKUP risk
    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    pipeline = gs.create_or_get_entity(
        EntityType.SYSTEM, "Deployment Pipeline", criticality="CRITICAL"
    )
    gs.add_relationship(rahul.id, RelationshipType.KNOWS, pipeline.id)
    rs.recalculate()

    # AFFECTS edges must serialize in the full graph response.
    graph_res = client.get("/api/graph")
    assert graph_res.status_code == 200, graph_res.text
    payload = graph_res.json()

    affects_edges = [e for e in payload["edges"] if e["type"] == "AFFECTS"]
    assert affects_edges, "Expected at least one AFFECTS edge from the risk engine"

    for edge in affects_edges:
        assert edge["id"], f"AFFECTS edge is missing an id: {edge}"
        assert edge["source"], f"AFFECTS edge is missing source: {edge}"
        assert edge["target"], f"AFFECTS edge is missing target: {edge}"

    # The KNOWLEDGE_RISK node's neighborhood must also serialize.
    risk_nodes = [
        node for node in payload["nodes"]
        if node["label"] == "KNOWLEDGE_RISK"
    ]
    assert risk_nodes, "Expected at least one KNOWLEDGE_RISK node"

    detail_res = client.get(f"/api/graph/entity/{risk_nodes[0]['id']}")
    assert detail_res.status_code == 200, detail_res.text

    detail = detail_res.json()
    for edge in detail["outgoing_edges"] + detail["incoming_edges"]:
        assert edge["id"], f"Neighborhood edge missing id: {edge}"
