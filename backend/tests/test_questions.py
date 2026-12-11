"""Real integration tests for the Ask KnowBefore question engine."""

import pytest
from fastapi.testclient import TestClient

from app.intelligence.question_classifier import (
    classify_question,
    resolve_entities,
)
from app.models.enums import (
    EntityType,
    QuestionIntent,
    RelationshipType,
    RiskSeverity,
    RiskType,
)
from app.models.schemas import EvidenceItem
from app.services.graph_service import GraphService
from app.services.question_service import UNSUPPORTED_ANSWER, QuestionService
from app.services.risk_service import RiskService


def _populate_workspace(database) -> dict:
    gs = GraphService(database)
    rs = RiskService(database)

    rahul = gs.create_or_get_entity(
        EntityType.PERSON, "Rahul Sharma", role="Senior Backend Engineer"
    )
    priya = gs.create_or_get_entity(
        EntityType.PERSON, "Priya Mehta", role="Engineering Manager"
    )
    karan = gs.create_or_get_entity(
        EntityType.PERSON, "Karan Patel", role="Backend Engineer"
    )

    api = gs.create_or_get_entity(
        EntityType.SYSTEM,
        "Payment API",
        criticality="CRITICAL",
    )
    recon = gs.create_or_get_entity(
        EntityType.PROCESS, "Payment Reconciliation", criticality="CRITICAL"
    )
    pipeline = gs.create_or_get_entity(
        EntityType.SYSTEM, "Deployment Pipeline", criticality="HIGH"
    )

    migration = gs.create_or_get_entity(
        EntityType.PROJECT, "Payment Migration", status="ACTIVE"
    )
    customer_portal = gs.create_or_get_entity(
        EntityType.PROJECT, "Customer Portal", status="ACTIVE"
    )

    gs.add_relationship(
        rahul.id,
        RelationshipType.OWNS,
        migration.id,
        evidence=EvidenceItem(
            id="ev-1",
            document_id="doc-1",
            document_name="payment_migration_notes.md",
            text="Rahul Sharma owns the Payment Migration project.",
            confidence=0.95,
        ),
    )
    gs.add_relationship(
        rahul.id,
        RelationshipType.KNOWS,
        api.id,
        evidence=EvidenceItem(
            id="ev-2",
            document_id="doc-2",
            document_name="architecture_overview.md",
            text="Rahul Sharma maintains the Payment API.",
            confidence=0.92,
        ),
    )
    gs.add_relationship(
        rahul.id,
        RelationshipType.KNOWS,
        recon.id,
        evidence=EvidenceItem(
            id="ev-3",
            document_id="doc-3",
            document_name="payment_reconciliation.md",
            text="Rahul Sharma performs payment reconciliation daily.",
            confidence=0.9,
        ),
    )
    gs.add_relationship(
        karan.id,
        RelationshipType.KNOWS,
        api.id,
    )
    gs.add_relationship(
        priya.id,
        RelationshipType.OWNS,
        customer_portal.id,
    )
    gs.add_relationship(
        priya.id,
        RelationshipType.KNOWS,
        pipeline.id,
    )

    rs.recalculate()

    return {
        "rahul": rahul,
        "priya": priya,
        "karan": karan,
        "api": api,
        "recon": recon,
        "pipeline": pipeline,
        "migration": migration,
        "customer_portal": customer_portal,
    }


# --- Classifier behavior ----------------------------------------------------

@pytest.mark.integration
def test_entity_resolution_finds_person(database):
    _populate_workspace(database)
    entities = resolve_entities(
        "What would happen if Rahul left the team?", database
    )
    names = [e.name for e in entities if e.entity_type == EntityType.PERSON]
    assert "Rahul Sharma" in names


@pytest.mark.integration
@pytest.mark.parametrize(
    "question,expected_intent",
    [
        ("What knowledge would we lose if Rahul left?", QuestionIntent.PERSON_DEPENDENCIES),
        ("Who owns the Payment Migration project?", QuestionIntent.PROJECT_OWNERS),
        ("Which systems have only one known knowledge holder?", QuestionIntent.SYSTEM_KNOWLEDGE_HOLDERS),
        ("Which critical processes are undocumented?", QuestionIntent.UNDOCUMENTED_PROCESSES),
        ("What decisions affected the Payment Migration project?", QuestionIntent.DECISION_HISTORY),
        ("Show all connections to the Payment API.", QuestionIntent.ENTITY_NEIGHBORS),
        ("Which risks affect our most critical systems?", QuestionIntent.RISK_SUMMARY),
    ],
)
def test_classifier_recognizes_supported_intents(
    database, question, expected_intent
):
    _populate_workspace(database)
    entities = resolve_entities(question, database)
    classified = classify_question(question, entities)
    assert classified.intent == expected_intent, (
        f"Expected {expected_intent}, got {classified.intent} for: {question}"
    )


@pytest.mark.integration
def test_unrelated_question_is_unsupported(database):
    _populate_workspace(database)
    entities = resolve_entities("Please tell me a joke about pizza.", database)
    classified = classify_question("Please tell me a joke about pizza.", entities)
    assert classified.intent == QuestionIntent.UNSUPPORTED


# --- Ask pipeline end to end ------------------------------------------------

@pytest.mark.integration
@pytest.mark.asyncio
async def test_person_dependencies_returns_grounded_answer(database):
    ctx = _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("What knowledge would we lose if Rahul left?")
    assert response.intent == QuestionIntent.PERSON_DEPENDENCIES.value
    assert response.answer_method == "template"
    assert response.classifier_method == "deterministic"

    section_names = {s.category for s in response.results}
    assert {"owned_projects", "known_systems", "known_processes"} <= section_names

    projects = next(s for s in response.results if s.category == "owned_projects")
    assert any(r["name"] == "Payment Migration" for r in projects.rows)

    systems = next(s for s in response.results if s.category == "known_systems")
    assert any(r["name"] == "Payment API" for r in systems.rows)

    assert any("Rahul Sharma" in e.name for e in response.entities)
    assert any("Payment API" in response.answer for _ in [0])
    assert response.confidence > 0.5


@pytest.mark.integration
@pytest.mark.asyncio
async def test_person_dependencies_includes_evidence(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("What knowledge would we lose if Rahul left?")

    assert response.evidence, "Expected evidence extracted from KNOWS/OWNS edges"
    doc_names = {e.document_name for e in response.evidence}
    assert "architecture_overview.md" in doc_names
    assert any("Payment API" in e.text for e in response.evidence)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_project_owners_returns_owner_name(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("Who owns the Payment Migration project?")
    assert response.intent == QuestionIntent.PROJECT_OWNERS.value
    assert "Rahul Sharma" in response.answer
    owners = next(r for r in response.results if r.category == "owners")
    assert any(r["name"] == "Rahul Sharma" for r in owners.rows)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_system_knowledge_holders_returns_systems(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask(
        "Which systems have only one known knowledge holder?"
    )
    assert response.intent == QuestionIntent.SYSTEM_KNOWLEDGE_HOLDERS.value
    assert any(
        r.category == "single_holder_systems" for r in response.results
    )
    # Both Payment API and Pipeline should appear (API has 2 holders, so not single)
    section = next(
        r for r in response.results if r.category == "single_holder_systems"
    )
    names = {r["name"] for r in section.rows}
    # Both Deployments Pipeline has only Priya. Payment API has Rahul+Karan, so excluded.
    assert "Deployment Pipeline" in names
    assert "Payment API" not in names


@pytest.mark.integration
@pytest.mark.asyncio
async def test_undocumented_processes_answer(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("Which critical processes are undocumented?")
    assert response.intent == QuestionIntent.UNDOCUMENTED_PROCESSES.value

    section = next(
        r for r in response.results if r.category == "undocumented_processes"
    )
    names = {r["name"] for r in section.rows}
    # Payment Reconciliation has one knowledgeable person, but no DOCUMENTED_IN edge
    assert "Payment Reconciliation" in names


@pytest.mark.integration
@pytest.mark.asyncio
async def test_entity_neighbors_returns_connections(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("Show all connections to Payment API.")
    assert response.intent == QuestionIntent.ENTITY_NEIGHBORS.value

    categories = {s.category for s in response.results}
    assert {"outgoing_relationships", "incoming_relationships"} <= categories

    names = {
        r["neighbor_name"]
        for s in response.results
        for r in s.rows
        if r.get("neighbor_name")
    }
    # Rahul knows and Karan knows → both should appear
    assert "Rahul Sharma" in names
    assert "Karan Patel" in names


@pytest.mark.integration
@pytest.mark.asyncio
async def test_risk_summary_returns_critical_risks(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("Which risks affect our most critical systems?")
    assert response.intent == QuestionIntent.RISK_SUMMARY.value

    section = next(r for r in response.results if r.category == "risks")
    assert section.rows, "Expected at least one detected risk in the workspace"
    severities = {r["severity"] for r in section.rows}
    assert RiskSeverity.CRITICAL.value in severities


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unsupported_question_returns_required_phrase(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("Please tell me a joke about pizza.")
    assert response.intent == QuestionIntent.UNSUPPORTED.value
    assert response.answer == UNSUPPORTED_ANSWER
    assert response.confidence == 0.0
    assert response.evidence == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unknown_person_returns_unsupported(database):
    _populate_workspace(database)
    service = QuestionService(database)

    response = await service.ask("What would happen if Unknown McAbsent left?")
    assert response.intent == QuestionIntent.UNSUPPORTED.value
    assert response.answer == UNSUPPORTED_ANSWER


@pytest.mark.integration
@pytest.mark.asyncio
async def test_no_evidence_still_answers_honestly(database):
    """When a dependency exists but has no evidence, we still answer — just note it."""
    gs = GraphService(database)
    rahul = gs.create_or_get_entity(EntityType.PERSON, "Rahul Sharma")
    api = gs.create_or_get_entity(EntityType.SYSTEM, "Payment API")
    gs.add_relationship(rahul.id, RelationshipType.KNOWS, api.id)  # no evidence

    service = QuestionService(database)
    response = await service.ask("What would we lose if Rahul left?")

    assert response.intent == QuestionIntent.PERSON_DEPENDENCIES.value
    assert response.evidence == []
    assert "Payment API" in response.answer
    assert response.confidence < 0.9  # reduced because evidence is absent


@pytest.mark.integration
def test_api_ask_endpoint(client: TestClient):
    db = client.app.state.database
    _populate_workspace(db)

    response = client.post(
        "/api/ask",
        json={"question": "Who owns the Payment Migration project?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == QuestionIntent.PROJECT_OWNERS.value
    assert body["answer_method"] in {"template", "llm"}
    assert body["classifier_method"] == "deterministic"
    assert "Rahul Sharma" in body["answer"]
    assert body["entities"], "Expected at least one resolved entity"


@pytest.mark.integration
def test_api_ask_unsupported(client: TestClient):
    _populate_workspace(client.app.state.database)

    response = client.post(
        "/api/ask",
        json={"question": "Sing me a song about turtles."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == QuestionIntent.UNSUPPORTED.value
    assert (
        body["answer"]
        == "I could not find enough connected information in the current workspace "
        "to answer that reliably."
    )
    assert body["confidence"] == 0.0


@pytest.mark.integration
def test_api_ask_rejects_empty_question(client: TestClient):
    response = client.post("/api/ask", json={"question": ""})
    assert response.status_code == 422


@pytest.mark.integration
def test_llm_falls_back_to_template_when_unset(client: TestClient, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    db = client.app.state.database
    _populate_workspace(db)

    response = client.post(
        "/api/ask",
        json={"question": "Who owns the Payment Migration project?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["answer_method"] == "template"